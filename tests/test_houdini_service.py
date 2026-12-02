from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from domino_upd.local_app import LocalHandler, LocalServer
from domino_upd.run_workspace import RunWorkspace
from domino_upd.evidence_verification import verify_evidence_bundle


class HoudiniServiceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        source = Path(__file__).resolve().parents[1] / "fixtures/exr"
        shutil.copyfile(source / "contract.json", self.root / "receiver.json")
        shutil.copytree(source / "delivery", self.root / "delivery")
        self.source = {"host": "houdini", "source_kind": "usd_lop", "node_path": "/stage/final",
                       "stage_source": "/stage/final", "settings_path": "/Render/Settings",
                       "product_path": "/Render/Products/Beauty", "evaluated_frames": 3,
                       "output_paths_sha256": "a"*64, "output_override": False}
        self.payload = {"contract_path": "receiver.json", "delivery_path": "delivery",
                        "workspace_path": str(self.root), "output_pattern": "images/shot.{frame}.exr",
                        "requirements_sha256": sha256((self.root / "receiver.json").read_bytes()).hexdigest(),
                        "integration_context": self.source}
        self.enterContext(patch.object(LocalHandler, "log_message"))

    @contextmanager
    def server(self):
        with LocalServer(RunWorkspace(self.root), 0) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
            thread.start()
            try:
                yield server
            finally:
                server.shutdown()
                thread.join()

    def request(self, server, method, path, payload=None):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            connection.request(method, path, json.dumps(payload) if payload is not None else None,
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            data = response.read()
            return response.status, json.loads(data) if response.headers.get_content_type() == "application/json" else data
        finally:
            connection.close()

    def test_saved_evidence_retains_the_exact_usd_product_and_offline_source(self):
        from integrations.shared.domino_upd_client import probe_service
        with self.server() as server:
            identity = probe_service(server.server_port, self.root, capability="usd-product-provenance")
            self.assertIn("houdini-output-binding", identity["capabilities"])
            self.assertEqual(server.workspace.list_runs(), [])
            other = self.root / "other"
            other.mkdir()
            with self.assertRaisesRegex(ValueError, "different workspaces"):
                probe_service(server.server_port, other)
            with self.assertRaisesRegex(ValueError, "does not support"):
                probe_service(server.server_port, self.root, capability="unknown-capability")
            status, record = self.request(server, "POST", "/api/runs", self.payload)
            self.assertEqual(status, 201)
            self.assertEqual(record["report"]["status"], "pass")
            self.assertEqual(server.workspace.load(record["id"])["integration_context"], self.source)
            status, html = self.request(server, "GET", f"/api/runs/{record['id']}/html")
            self.assertEqual(status, 200)
            self.assertIn(b"/Render/Products/Beauty", html)
            status, bundle = self.request(server, "GET", f"/api/runs/{record['id']}/evidence")
            self.assertEqual(status, 200)
            with ZipFile(BytesIO(bundle)) as archive:
                manifest = json.loads(archive.read("manifest.json"))
                self.assertEqual(manifest["inputs"]["integration_context"], self.source)
                self.assertIn(b"/Render/Products/Beauty", archive.read("report.html"))
            # The verifier checks archive integrity separately from recorded conformance.
            verified = verify_evidence_bundle(bundle)
            self.assertEqual(verified["status"], "pass")
            self.assertEqual(verified["run_status"], "pass")

    def test_changed_contract_and_incomplete_coverage_create_no_saved_run(self):
        cases = [
            {**self.payload, "requirements_sha256": "0"*64},
            {**self.payload, "integration_context": {**self.source, "evaluated_frames": 1}},
            {**self.payload, "integration_context": {**self.source, "product_path": "/Render/*"}},
            {**self.payload, "integration_context": {**self.source, "output_override": "false"}},
        ]
        with self.server() as server:
            for payload in cases:
                with self.subTest(payload=payload):
                    status, _ = self.request(server, "POST", "/api/runs", payload)
                    self.assertEqual(status, 400)
            self.assertEqual(server.workspace.list_runs(), [])

    def test_nuke_can_require_the_prepared_receiver_digest_without_usd_metadata(self):
        payload = {key: value for key, value in self.payload.items() if key != "integration_context"}
        with self.server() as server:
            status, _ = self.request(server, "POST", "/api/runs", {**payload, "requirements_sha256": "0"*64})
            self.assertEqual(status, 400)
            self.assertEqual(server.workspace.list_runs(), [])
            status, record = self.request(server, "POST", "/api/runs", payload)
            self.assertEqual(status, 201)
            self.assertEqual(record["report"]["status"], "pass")

    def test_source_metadata_is_html_escaped_in_saved_report(self):
        from domino_upd.run_evidence import render_run_html
        from domino_upd.delivery import read_contract, validate
        from dataclasses import asdict
        checked = validate(read_contract(self.root / "receiver.json"), self.root / "delivery")
        report = json.loads(json.dumps(asdict(checked)))
        html = render_run_html({"report": report, "integration_context": {"node_path": '<script>alert("x")</script>'}})
        self.assertNotIn('<script>alert("x")</script>', html)
        self.assertIn("&lt;script&gt;", html)
