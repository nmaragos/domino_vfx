from io import BytesIO
import json
import unittest
from zipfile import ZipFile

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
        with ZipFile(BytesIO(content)) as bundle:
            self.assertEqual(bundle.namelist(), ["manifest.json", "report.json", "report.html"])
            manifest = json.loads(bundle.read("manifest.json"))
            self.assertEqual(manifest["inputs"]["contract_path"], record["contract_path"])
            self.assertEqual(manifest["status"], "fail")
