from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from domino_upd.evidence_verification import verify_evidence_bundle
from domino_upd.run_evidence import build_evidence_bundle


class EvidenceBundleTests(unittest.TestCase):
    def test_older_run_can_export_its_saved_evidence(self):
        record = {
            "id": "2" * 32,
            "created_at": "2026-11-15T12:00:00Z",
            "contract_path": "old-contract.json",
            "delivery_path": "delivery",
            "report": {
                "report_version": "0.1",
                "contract_version": "0.1",
                "contract_id": "original-run",
                "status": "fail",
                "artifacts": [],
            },
        }
        content = build_evidence_bundle(record)
        self.assertEqual(build_evidence_bundle(record), content)
        verification = verify_evidence_bundle(content)
        self.assertEqual((verification["status"], verification["run_status"]), ("pass", "fail"))
        self.assertEqual([file["code"] for file in verification["files"]], ["match", "match"])
        with ZipFile(BytesIO(content)) as bundle:
            self.assertEqual(bundle.namelist(), ["manifest.json", "report.json", "report.html"])
            manifest = json.loads(bundle.read("manifest.json"))
            self.assertEqual(manifest["inputs"]["contract_path"], record["contract_path"])
            self.assertEqual(manifest["status"], "fail")

    def test_verification_reports_changed_and_missing_files(self):
        record = {
            "id": "1" * 32,
            "created_at": "2026-11-16T12:00:00Z",
            "contract_path": None,
            "delivery_path": "delivery",
            "contract": {"contract_version": "0.2"},
            "report": {
                "report_version": "0.1",
                "contract_version": "0.1",
                "contract_id": "fixture",
                "status": "pass",
                "artifacts": [],
            },
        }
        buffer = BytesIO()
        with ZipFile(BytesIO(build_evidence_bundle(record))) as original, ZipFile(buffer, "w") as changed:
            report = original.read("report.json")
            changed.writestr("manifest.json", original.read("manifest.json"))
            changed.writestr("report.html", original.read("report.html"))
            changed.writestr("report.json", b"X" + report[1:])
        result = verify_evidence_bundle(buffer.getvalue())
        self.assertEqual(result["status"], "fail")
        self.assertEqual({item["name"]: item["code"] for item in result["files"]}, {
            "report.json": "changed",
            "report.html": "match",
            "requirements.json": "missing",
        })

    def test_verification_rejects_other_zip_layouts(self):
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            archive.writestr("../outside.html", "<p>Outside</p>")
            archive.writestr("manifest.json", "{}")
        for content in (b"not a ZIP", buffer.getvalue()):
            with self.subTest(content=content[:8]), self.assertRaises(ValueError):
                verify_evidence_bundle(content)
