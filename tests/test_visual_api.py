from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from domino_upd.local_app import LocalHandler, LocalServer
from domino_upd.run_workspace import RunWorkspace
from integrations.shared.domino_upd_client import fetch_frame_preview


class VisualAPITests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        fixture = Path(__file__).resolve().parents[1] / "fixtures/exr"
        shutil.copyfile(fixture / "contract.json", self.root / "receiver.json")
        shutil.copytree(fixture / "delivery", self.root / "delivery")
        self.workspace = RunWorkspace(self.root)
        self.record = self.workspace.run("receiver.json", "delivery")
        self.enterContext(patch.object(LocalHandler, "log_message"))

    @contextmanager
    def server(self):
        with LocalServer(self.workspace, 0) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
            thread.start()
            try:
                yield server
            finally:
                server.shutdown()
                thread.join()

    def test_preview_is_current_disk_evidence_and_never_rewrites_saved_findings(self):
        import numpy as np
        import OpenEXR
        with self.server() as server:
            evidence = fetch_frame_preview(server.server_port, self.record["id"], 1001)
            self.assertEqual(evidence["observation"], "current_file")
            self.assertTrue(evidence["preview_available"])
            self.assertEqual(evidence["path"], "delivery/images/shot.1001.exr")
            self.assertEqual(evidence["recorded"]["status"], "pass")
            image = self.root / evidence["path"]
            with OpenEXR.File({"type": OpenEXR.scanlineimage, "colorInteropID": "lin_rec709_scene"},
                              {"R": np.ones((3, 4), dtype=np.float32), "G": np.zeros((3, 4), dtype=np.float32)}) as exr:
                exr.write(str(image))
            changed = fetch_frame_preview(server.server_port, self.record["id"], 1001)
            self.assertNotEqual(changed["sha256"], evidence["sha256"])
            self.assertEqual(changed["channels"], ["G", "R"])
            self.assertEqual(changed["recorded"]["status"], "pass")
            self.assertEqual(self.workspace.load(self.record["id"])["report"]["status"], "pass")
            rerun = self.workspace.run("receiver.json", "delivery")
            self.assertEqual(rerun["report"]["status"], "fail")
            self.assertEqual(rerun["report"]["sequences"][0]["frames"][0]["code"], "header_mismatch")

    def test_missing_frame_has_no_fabricated_image(self):
        (self.root / "delivery/images/shot.1002.exr").unlink()
        evidence = self.workspace.frame_preview(self.record["id"], 1002)
        self.assertFalse(evidence["exists"])
        self.assertFalse(evidence["preview_available"])
        self.assertIsNone(evidence["sha256"])
        self.assertIsNone(evidence["preview_data_url"])

    def test_arbitrary_frame_queries_and_history_traversal_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "declared"):
            self.workspace.frame_preview(self.record["id"], 9999)
        saved = self.workspace.load(self.record["id"])
        saved["report"]["sequences"][0]["frames"][0]["path"] = "../../outside.exr"
        (self.workspace.history / (self.record["id"] + ".json")).write_text(json.dumps(saved), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "safe relative"):
            self.workspace.frame_preview(self.record["id"], 1001)

    def test_linked_paths_are_not_decoded_and_queries_are_strict(self):
        from domino_upd.delivery import check_path as actual_check
        def check(root, path, **kwargs):
            return "linked_path" if path.endswith("shot.1001.exr") else actual_check(root, path, **kwargs)
        with patch("domino_upd.run_workspace.check_path", side_effect=check), patch("domino_upd.visual_evidence.inspect_frame") as inspect:
            with self.assertRaisesRegex(ValueError, "safe local"):
                self.workspace.frame_preview(self.record["id"], 1001)
            inspect.assert_not_called()
        with self.server() as server:
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            try:
                connection.request("GET", f"/api/runs/{self.record['id']}/frame-preview?frame=1001&path=outside.exr")
                response = connection.getresponse()
                self.assertEqual(response.status, 400)
                response.read()
            finally:
                connection.close()
