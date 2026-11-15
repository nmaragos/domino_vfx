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

from domino_upd.bag_handoff import validate_bag_handoff
from domino_upd.delivery import read_contract


REPO = Path(__file__).resolve().parents[1]
BAG = REPO / "fixtures/bagit/missing-frame"
EXR = REPO / "fixtures/exr"
BAGIT_INSTALLED = importlib.util.find_spec("bagit") is not None
EXR_INSTALLED = importlib.util.find_spec("OpenEXR") is not None


class HandoffTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.bag = self.root / "missing-frame"
        shutil.copytree(BAG, self.bag)
        self.contract = read_contract(EXR / "contract.json")

    def run_cli(self, contract=EXR / "contract.json"):
        return subprocess.run(
            [sys.executable, "-B", "-m", "domino_upd", "validate-bag", contract, self.bag],
            cwd=REPO,
            capture_output=True,
            check=False,
        )

    def test_no_bagit_reader_yields_review_without_delivery_evidence(self):
        with patch.dict(sys.modules, {"bagit": None}):
            report = validate_bag_handoff(self.contract, self.bag)
        self.assertEqual(report.status, "review")
        self.assertEqual(report.package.code, "bagit_reader_unavailable")
        self.assertIsNone(report.delivery)

    def test_invalid_contract_is_a_cli_input_error(self):
        malformed = self.root / "invalid.json"
        malformed.write_text("{", encoding="utf-8")
        result = self.run_cli(malformed)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(result.stdout)
        self.assertTrue(result.stderr)

    @unittest.skipUnless(BAGIT_INSTALLED and EXR_INSTALLED, "install the BagIt and EXR requirements")
    def test_valid_bag_fails_receiver_requirement_for_missing_frame(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["handoff_report_version"], "0.1")
        self.assertEqual(report["status"], "fail")
        manifest = (self.bag / "manifest-sha256.txt").read_bytes()
        self.assertEqual(report["package"], {
            "status": "pass",
            "code": "valid_bag",
            "validator_version": "1.9.0",
            "bagit_version": "1.0",
            "payload_manifests": ["manifest-sha256.txt"],
            "diagnostic": None,
            "payload_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        })
        self.assertEqual(report["delivery"]["status"], "fail")
        self.assertEqual(report["delivery"]["artifacts"][0]["code"], "match")
        frames = report["delivery"]["sequences"][0]["frames"]
        self.assertEqual([frame["code"] for frame in frames], ["match", "missing", "match"])
        self.assertEqual(frames[1]["path"], "images/shot.1002.exr")

    @unittest.skipUnless(BAGIT_INSTALLED and EXR_INSTALLED, "install the BagIt and EXR requirements")
    def test_complete_bag_passes_both_checks(self):
        import bagit

        frame = Path("images/shot.1002.exr")
        shutil.copyfile(EXR / "delivery" / frame, self.bag / "data" / frame)
        bagit.Bag(str(self.bag)).save(manifests=True)
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["package"]["status"], "pass")
        self.assertEqual(report["delivery"]["status"], "pass")

    @unittest.skipUnless(BAGIT_INSTALLED, "install requirements-bagit.txt")
    def test_tampered_bag_blocks_delivery_check(self):
        sidecar = self.bag / "data/metadata/color.json"
        original = sidecar.read_bytes()
        sidecar.write_bytes(b"X" + original[1:])
        result = self.run_cli()
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["package"]["code"], "invalid_bag")
        self.assertIn("sha256 validation failed", report["package"]["diagnostic"])
        self.assertIsNone(report["delivery"])

    @unittest.skipUnless(BAGIT_INSTALLED, "install requirements-bagit.txt")
    def test_fetch_list_is_outside_local_profile(self):
        (self.bag / "fetch.txt").write_text("https://example.invalid/image 1 data/image\n", encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 3, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["package"]["code"], "unsupported_bag_profile")
        self.assertIsNone(report["delivery"])

    @unittest.skipUnless(BAGIT_INSTALLED, "install requirements-bagit.txt")
    def test_tag_manifest_cannot_reference_a_sibling_file(self):
        sibling = self.root / "missing-frame-neighbor"
        sibling.mkdir()
        (sibling / "sentinel.txt").write_bytes(b"synthetic")
        with (self.bag / "tagmanifest-sha256.txt").open("ab") as tagmanifest:
            tagmanifest.write(b"0" * 64 + b"  ../missing-frame-neighbor/sentinel.txt\n")
        result = self.run_cli()
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["package"]["status"], "fail")
        self.assertIn(report["package"]["code"], ("invalid_bag", "unsafe_bag_path"))
        self.assertIsNone(report["delivery"])
