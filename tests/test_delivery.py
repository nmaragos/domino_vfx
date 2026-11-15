from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from domino_upd import __main__ as cli
from domino_upd.delivery import ContractError, read_contract, validate


REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "fixtures"
KNOWN_EMPTY_DIGEST = hashlib.sha256(b"").hexdigest()


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        workspace = Path(temporary.name)
        self.contract_path = workspace / "contract.json"
        self.root = workspace / "delivery"
        shutil.copyfile(FIXTURES / "contract.json", self.contract_path)
        shutil.copytree(FIXTURES / "delivery", self.root)
        self.artifact = self.root / "payload/empty.txt"

    def write_contract(self, data):
        self.contract_path.write_text(json.dumps(data), encoding="utf-8")

    def validate_delivery(self):
        return validate(read_contract(self.contract_path), self.root)

    def run_cli(self):
        return subprocess.run(
            [sys.executable, "-m", "domino_upd", "validate", self.contract_path, self.root],
            cwd=REPO,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cli_validates_fixture_and_emits_repeatable_json(self):
        first = self.run_cli()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stderr, "")
        self.assertEqual(first.stdout, self.run_cli().stdout)
        self.assertEqual(
            json.loads(first.stdout),
            {
                "report_version": "0.1",
                "contract_version": "0.1",
                "contract_id": "m01-synthetic-delivery",
                "status": "pass",
                "artifacts": [{
                    "path": "payload/empty.txt",
                    "status": "pass",
                    "code": "match",
                    "expected_sha256": KNOWN_EMPTY_DIGEST,
                    "observed_sha256": KNOWN_EMPTY_DIGEST,
                }],
            },
        )

    def test_cli_reports_changed_bytes(self):
        content = b"\x00altered\n"
        self.artifact.write_bytes(content)
        output = self.run_cli()
        self.assertEqual(output.returncode, 1, output.stderr)
        evidence = json.loads(output.stdout)["artifacts"][0]
        self.assertEqual(evidence["code"], "sha256_mismatch")
        self.assertEqual(evidence["observed_sha256"], hashlib.sha256(content).hexdigest())

    def test_missing_artifact(self):
        self.artifact.unlink()
        evidence = self.validate_delivery().artifacts[0]
        self.assertEqual((evidence.status, evidence.code), ("fail", "missing"))
        self.assertIsNone(evidence.observed_sha256)

    def test_directory_in_place_of_required_file(self):
        self.artifact.unlink()
        self.artifact.mkdir()
        self.assertEqual(self.validate_delivery().artifacts[0].code, "wrong_path_type")

    def test_file_in_place_of_required_directory(self):
        self.artifact.unlink()
        self.artifact.parent.rmdir()
        self.artifact.parent.write_bytes(b"file")
        self.assertEqual(self.validate_delivery().artifacts[0].code, "wrong_path_type")

    def test_relative_link_and_reparse_point_are_rejected(self):
        original_lstat = Path.lstat
        for metadata in (
            SimpleNamespace(st_mode=stat.S_IFLNK),
            SimpleNamespace(
                st_mode=stat.S_IFDIR,
                st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
            ),
        ):
            with self.subTest(metadata=metadata):
                def lstat(path):
                    if path == self.artifact.parent:
                        return metadata
                    return original_lstat(path)

                with patch.object(Path, "lstat", lstat):
                    evidence = self.validate_delivery().artifacts[0]
                self.assertEqual((evidence.status, evidence.code), ("fail", "linked_path"))

    def test_unreadable_artifact_exits_review(self):
        original_open = Path.open

        def open_path(path, *args, **kwargs):
            if path == self.artifact:
                raise PermissionError("synthetic read failure")
            return original_open(path, *args, **kwargs)

        stdout = StringIO()
        with (
            patch.object(Path, "open", open_path),
            patch.object(sys, "argv", ["upd", "validate", str(self.contract_path), str(self.root)]),
            redirect_stdout(stdout),
        ):
            self.assertEqual(cli.main(), 3)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["status"], "review")
        self.assertEqual(report["artifacts"][0]["code"], "unreadable")
        self.assertIsNone(report["artifacts"][0]["observed_sha256"])

    def test_fail_takes_precedence_and_report_keeps_contract_order(self):
        data = json.loads(self.contract_path.read_text(encoding="utf-8"))
        data["artifacts"].append({"path": "missing.txt", "sha256": KNOWN_EMPTY_DIGEST})
        self.write_contract(data)
        contract = read_contract(self.contract_path)
        with patch.object(Path, "open", side_effect=PermissionError):
            report = validate(contract, self.root)
        self.assertEqual(report.status, "fail")
        self.assertEqual([item.path for item in report.artifacts], ["payload/empty.txt", "missing.txt"])
        self.assertEqual([item.status for item in report.artifacts], ["review", "fail"])

    def test_invalid_contract_fields_and_artifacts(self):
        data = json.loads(self.contract_path.read_text(encoding="utf-8"))
        artifact = data["artifacts"][0]
        variants = [
            {**data, "contract_version": "1.0"},
            {**data, "contract_id": None},
            {**data, "artifacts": []},
            {**data, "extra": True},
            {**data, "artifacts": [{**artifact, "sha256": "wrong"}]},
            {**data, "artifacts": [{**artifact, "sha256": KNOWN_EMPTY_DIGEST.upper()}]},
            {**data, "artifacts": [artifact, {**artifact, "path": "PAYLOAD/empty.txt"}]},
        ]
        for path in ("../escape.txt", "/absolute.txt", "C:/file", "a\\b.txt", "a//b", "NUL.txt", "com1.txt", "lpt0", "dir."):
            variants.append({**data, "artifacts": [{**artifact, "path": path}]})
        for variant in variants:
            with self.subTest(variant=variant):
                self.write_contract(variant)
                with self.assertRaises(ContractError):
                    read_contract(self.contract_path)

    def test_cli_rejects_bad_json_or_duplicate_keys(self):
        for invalid in ("{", '{"contract_id": "one", "contract_id": "two"}'):
            with self.subTest(invalid=invalid):
                self.contract_path.write_text(invalid, encoding="utf-8")
                result = self.run_cli()
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr)

    def test_cli_rejects_invalid_delivery_root(self):
        self.root.rename(self.root.with_name("moved"))
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr)
