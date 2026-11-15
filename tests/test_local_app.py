from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from domino_upd.local_app import LocalHandler, LocalServer
from domino_upd.run_workspace import RunWorkspace


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
INPUTS = {"contract_path": "contract.json", "delivery_path": "delivery"}


class LocalBrowserAppTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        shutil.copyfile(FIXTURES / "contract.json", self.root / "contract.json")
        shutil.copytree(FIXTURES / "delivery", self.root / "delivery")
        patcher = patch.object(LocalHandler, "log_message")
        patcher.start()
        self.addCleanup(patcher.stop)

    @contextmanager
    def server(self):
        with LocalServer(RunWorkspace(self.root), 0) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
            thread.start()
            try:
                yield server
            finally:
                server.shutdown()
                thread.join()

    def request(self, server, method, path, payload=None, headers=None):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            headers = dict(headers or {})
            body = None
            if payload is not None:
                headers["Content-Type"] = "application/json"
                body = json.dumps(payload).encode()
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            content = response.read()
            if response.headers.get_content_type() == "application/json":
                content = json.loads(content)
            return response.status, content, response.headers
        finally:
            connection.close()

    def test_serves_application_assets(self):
        with self.server() as server:
            for path, mime in (("/", "text/html"), ("/app.js", "text/javascript"), ("/styles.css", "text/css")):
                with self.subTest(path=path):
                    status, body, headers = self.request(server, "GET", path)
                    self.assertEqual(status, 200)
                    self.assertEqual(headers.get_content_type(), mime)
                    self.assertTrue(body)

    def test_browsing_lists_workspace_directories_and_json_only(self):
        (self.root / "editor.txt").touch()
        (self.root / ".internal.json").touch()
        with self.server() as server:
            status, result, _ = self.request(server, "GET", "/api/browse?path=")
            self.assertEqual(status, 200)
            self.assertEqual(result, {
                "path": "",
                "entries": [
                    {"name": "delivery", "path": "delivery", "kind": "directory"},
                    {"name": "contract.json", "path": "contract.json", "kind": "file"},
                ],
            })
            for path in ("../", "/delivery", ".domino-upd", "C:/Windows"):
                with self.subTest(path=path):
                    query = urlencode({"path": path})
                    self.assertEqual(self.request(server, "GET", f"/api/browse?{query}")[0], 400)

    def test_records_pass_and_fail_and_reopens_them_after_restart(self):
        with self.server() as server:
            self.assertEqual(self.request(server, "GET", "/api/runs")[1], {"runs": []})
            status, passed, _ = self.request(server, "POST", "/api/runs", INPUTS)
            self.assertEqual(status, 201)
            self.assertEqual(passed["report"]["status"], "pass")

            (self.root / "delivery/payload/empty.txt").write_bytes(b"changed")
            status, failed, _ = self.request(server, "POST", "/api/runs", INPUTS)
            self.assertEqual(status, 201)
            self.assertEqual(failed["report"]["status"], "fail")
            self.assertNotEqual(passed["id"], failed["id"])

        with self.server() as server:
            status, history, _ = self.request(server, "GET", "/api/runs")
            self.assertEqual(status, 200)
            self.assertEqual([run["id"] for run in history["runs"]], [failed["id"], passed["id"]])
            for record in (passed, failed):
                path = "/api/runs/" + record["id"]
                status, reopened, _ = self.request(server, "GET", path)
                self.assertEqual((status, reopened), (200, record))
                status, report, headers = self.request(server, "GET", path + "/download")
                self.assertEqual((status, report), (200, record["report"]))
                self.assertIn("attachment", headers["Content-Disposition"])

    def test_invalid_or_cross_origin_request_does_not_create_a_saved_run(self):
        (self.root / "contract.json").write_text("{", encoding="utf-8")
        with self.server() as server:
            status, body, _ = self.request(server, "POST", "/api/runs", INPUTS)
            self.assertEqual(status, 400)
            self.assertTrue(body["error"])
            status, _, _ = self.request(
                server, "POST", "/api/runs", INPUTS, {"Origin": "https://example.invalid"},
            )
            self.assertEqual(status, 403)
            self.assertEqual(self.request(server, "GET", "/api/runs", headers={"Host": "bad.invalid"})[0], 403)
            self.assertEqual(self.request(server, "GET", "/api/runs")[1], {"runs": []})

    def test_saved_run_paths_are_limited_to_run_identifiers(self):
        with self.server() as server:
            for path in ("/api/runs/contract.json/download", "/api/runs/" + "f" * 32):
                with self.subTest(path=path):
                    self.assertEqual(self.request(server, "GET", path)[0], 404)
