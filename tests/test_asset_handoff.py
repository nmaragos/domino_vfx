import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from domino_upd.asset_handoff import validate_asset_handoff
from domino_upd.delivery import read_contract


REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "fixtures/openassetio"
OPENASSETIO_INSTALLED = importlib.util.find_spec("openassetio") is not None
CURRENT = "domino://shot/current"


class AssetHandoffTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name) / "catalog"
        shutil.copytree(FIXTURES, self.root)
        self.before = self.root / "catalog-v001.json"
        self.after = self.root / "catalog-v002.json"
        self.contract = self.root / "contract.json"

    def run_cli(self, catalog, reference=CURRENT):
        return subprocess.run(
            [sys.executable, "-B", "-m", "domino_upd", "validate-asset",
             self.contract, catalog, reference],
            cwd=REPO,
            capture_output=True,
            check=False,
        )

    def test_missing_openassetio_yields_review_without_delivery_check(self):
        contract = read_contract(self.contract)
        with patch.dict(sys.modules, {"domino_upd.openassetio_bridge": None}):
            report = validate_asset_handoff(contract, self.before, CURRENT)
        self.assertEqual(report.status, "review")
        self.assertEqual(report.resolution.code, "openassetio_unavailable")
        self.assertIsNone(report.delivery)

    def test_catalog_rejects_unsafe_roots_and_unknown_current(self):
        data = json.loads(self.before.read_bytes())
        invalid_catalogs = (
            {**data, "versions": {**data["versions"], "v001": "../escape"}},
            {**data, "current": "v999"},
            {**data, "catalog_version": "0.2"},
        )
        for invalid in invalid_catalogs:
            with self.subTest(invalid=invalid):
                self.before.write_text(json.dumps(invalid), encoding="utf-8")
                result = self.run_cli(self.before)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, b"")

    @unittest.skipUnless(OPENASSETIO_INSTALLED, "install requirements-openassetio.txt")
    def test_moving_current_preserves_version_and_checked_bytes_in_saved_evidence(self):
        original_catalog = self.before.read_bytes()
        initial = self.run_cli(self.before)
        self.assertEqual(initial.returncode, 0, initial.stderr)
        saved = self.root / "earlier-report.json"
        saved.write_bytes(initial.stdout)

        self.before.write_bytes(self.after.read_bytes())
        changed = self.run_cli(self.before)
        self.assertEqual(changed.returncode, 1, changed.stderr)
        earlier_report = json.loads(saved.read_bytes())
        changed_report = json.loads(changed.stdout)
        self.assertEqual(earlier_report["asset_handoff_report_version"], "0.1")
        for report, version, catalog, status in (
            (earlier_report, "v001", original_catalog, "pass"),
            (changed_report, "v002", self.after.read_bytes(), "fail"),
        ):
            with self.subTest(version=version):
                resolution = report["resolution"]
                self.assertEqual(report["status"], status)
                self.assertEqual(resolution["status"], "pass")
                self.assertEqual(resolution["openassetio_version"], "1.0.2")
                self.assertEqual(resolution["requested_reference"], CURRENT)
                self.assertEqual(resolution["resolved_reference"], f"domino://shot/{version}")
                self.assertEqual(resolution["catalog_sha256"], hashlib.sha256(catalog).hexdigest())
                self.assertEqual(resolution["manager_identifier"], "org.domino.upd.synthetic")
                directory = self.root / resolution["delivery_root"]
                payload = (directory / "payload.txt").read_bytes()
                self.assertEqual(
                    report["delivery"]["artifacts"][0]["observed_sha256"],
                    hashlib.sha256(payload).hexdigest(),
                )

        replay = self.run_cli(self.before, "domino://shot/v001")
        self.assertEqual(replay.returncode, 0, replay.stderr)
        self.assertEqual(json.loads(replay.stdout)["delivery"], earlier_report["delivery"])
        self.assertEqual(saved.read_bytes(), initial.stdout)

    @unittest.skipUnless(OPENASSETIO_INSTALLED, "install requirements-openassetio.txt")
    def test_unknown_version_fails_at_resolution(self):
        result = self.run_cli(self.before, "domino://shot/v999")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["resolution"]["code"], "entity_not_found")
        self.assertIsNone(report["delivery"])

    @unittest.skipUnless(OPENASSETIO_INSTALLED, "install requirements-openassetio.txt")
    def test_invalid_reference_is_a_cli_input_error(self):
        result = self.run_cli(self.before, "file:///shot/current")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertFalse(result.stdout)
        self.assertTrue(result.stderr)

    @unittest.skipUnless(OPENASSETIO_INSTALLED, "install requirements-openassetio.txt")
    def test_resolved_root_must_be_a_directory(self):
        root = self.root / "versions/v001"
        (root / "payload.txt").unlink()
        root.rmdir()
        root.write_bytes(b"file in place of version directory")
        result = self.run_cli(self.before)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["resolution"]["code"], "wrong_path_type")
        self.assertEqual(report["resolution"]["resolved_reference"], "domino://shot/v001")
        self.assertIsNone(report["delivery"])
