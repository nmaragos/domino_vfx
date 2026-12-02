from contextlib import contextmanager
import hashlib
from http.client import HTTPConnection
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from zipfile import ZipFile

from domino_upd.local_app import LocalHandler, LocalServer
from domino_upd.run_workspace import RunWorkspace
from domino_upd.show_requirements import SAMPLE_PROFILE


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
INPUTS = {"contract_path": "contract.json", "delivery_path": "delivery"}
PROFILE_INPUTS = {
    **{key: value for key, value in SAMPLE_PROFILE.items() if key != "id"},
    "name": "Example show",
}
OPENEXR_INSTALLED = find_spec("OpenEXR") is not None
BAGIT_INSTALLED = find_spec("bagit") is not None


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

    def request(self, server, method, path, payload=None, headers=None, *, raw=False):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            headers = dict(headers or {})
            body = None
            if isinstance(payload, bytes):
                headers.setdefault("Content-Type", "text/csv")
                body = payload
            elif payload is not None:
                headers["Content-Type"] = "application/json"
                body = json.dumps(payload).encode()
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            content = response.read()
            if response.headers.get_content_type() == "application/json" and not raw:
                content = json.loads(content)
            return response.status, content, response.headers
        finally:
            connection.close()

    def test_serves_application_assets(self):
        with self.server() as server:
            assets = (
                ("/", "text/html"), ("/app.js", "text/javascript"),
                ("/batch.js", "text/javascript"), ("/styles.css", "text/css"),
                ("/batch_summary.js", "text/javascript"),
                ("/verify_evidence.js", "text/javascript"),
                ("/compare_runs.js", "text/javascript"),
            )
            for path, mime in assets:
                with self.subTest(path=path):
                    status, body, headers = self.request(server, "GET", path)
                    self.assertEqual(status, 200)
                    self.assertEqual(headers.get_content_type(), mime)
                    self.assertTrue(body)

    def test_health_identifies_the_workspace_without_creating_a_run(self):
        from domino_upd.service_health import workspace_fingerprint
        with self.server() as server:
            before = set(self.root.rglob("*"))
            status, identity, _ = self.request(server, "GET", "/api/health")
            self.assertEqual(status, 200)
            self.assertEqual(identity["service"], "domino-upd")
            self.assertEqual(identity["api_version"], 1)
            self.assertEqual(identity["workspace_fingerprint"], workspace_fingerprint(self.root))
            self.assertNotIn(str(self.root), json.dumps(identity))
            self.assertEqual(server.workspace.list_runs(), [])
            self.assertEqual(set(self.root.rglob("*")), before)
            status, _, _ = self.request(server, "GET", "/api/health", headers={"Origin": "https://other.example"})
            self.assertEqual(status, 403)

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
        source_path = self.root / "contract.json"
        original = source_path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        source_path.write_bytes(original)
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

        source_path.write_text("{}", encoding="utf-8")
        with self.server() as server:
            status, history, _ = self.request(server, "GET", "/api/runs")
            self.assertEqual(status, 200)
            self.assertEqual([run["id"] for run in history["runs"]], [failed["id"], passed["id"]])
            for record in (passed, failed):
                path = "/api/runs/" + record["id"]
                status, reopened, _ = self.request(server, "GET", path)
                self.assertEqual((status, reopened), (200, record))
                self.assertEqual(reopened["requirements_sha256"], hashlib.sha256(original).hexdigest())
                status, contract_bytes, headers = self.request(server, "GET", path + "/contract", raw=True)
                self.assertEqual((status, contract_bytes), (200, original))
                self.assertIn("attachment", headers["Content-Disposition"])
                status, report, headers = self.request(server, "GET", path + "/download")
                self.assertEqual((status, report), (200, record["report"]))
                self.assertIn("attachment", headers["Content-Disposition"])
                status, html, headers = self.request(server, "GET", path + "/html")
                self.assertEqual((status, headers.get_content_type()), (200, "text/html"))
                self.assertIn(".html", headers["Content-Disposition"])
                self.assertIn(b"payload/empty.txt", html)
                self.assertIn(f'class="{record["report"]["status"]}"'.encode(), html)
                status, archive, headers = self.request(server, "GET", path + "/evidence")
                self.assertEqual((status, headers.get_content_type()), (200, "application/zip"))
                self.assertIn(".zip", headers["Content-Disposition"])
                status, verified, _ = self.request(
                    server, "POST", "/api/evidence/verify", archive, {"Content-Type": "application/zip"},
                )
                self.assertEqual((status, verified["status"], verified["run_status"]), (
                    200, "pass", record["report"]["status"],
                ))
                with ZipFile(BytesIO(archive)) as bundle:
                    manifest = json.loads(bundle.read("manifest.json"))
                    self.assertEqual(manifest["run_id"], record["id"])
                    self.assertEqual(manifest["inputs"]["contract_path"], "contract.json")
                    self.assertEqual(bundle.read("requirements.json"), original)
                    self.assertEqual(bundle.read("report.html"), html)
                    self.assertEqual(json.loads(bundle.read("report.json")), record["report"])
                    for entry in manifest["files"]:
                        content = bundle.read(entry["name"])
                        self.assertEqual((entry["bytes"], entry["sha256"]), (
                            len(content), hashlib.sha256(content).hexdigest(),
                        ))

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

    @unittest.skipUnless(OPENEXR_INSTALLED, "install requirements-exr.txt")
    def test_nuke_run_requires_matching_workspace_and_contract_pattern(self):
        shutil.copyfile(FIXTURES / "exr/contract.json", self.root / "contract.json")
        shutil.rmtree(self.root / "delivery")
        shutil.copytree(FIXTURES / "exr/delivery", self.root / "delivery")
        with self.server() as server:
            inputs = {
                "contract_path": "contract.json", "delivery_path": "delivery",
                "output_pattern": "images/shot.{frame}.exr",
                "workspace_path": str(self.root),
            }
            status, error, _ = self.request(
                server, "POST", "/api/runs", {**inputs, "workspace_path": str(self.root.parent / "elsewhere")},
            )
            self.assertEqual(status, 400)
            self.assertIn("workspace", error["error"])
            self.assertEqual(self.request(server, "GET", "/api/runs")[1], {"runs": []})

            status, error, _ = self.request(
                server, "POST", "/api/runs", {**inputs, "output_pattern": "images/other.{frame}.exr"},
            )
            self.assertEqual(status, 400)
            self.assertEqual(self.request(server, "GET", "/api/runs")[1], {"runs": []})

            status, run, _ = self.request(server, "POST", "/api/runs", inputs)
            self.assertEqual((status, run["report"]["status"]), (201, "pass"))

    def test_saved_run_paths_are_limited_to_run_identifiers(self):
        with self.server() as server:
            for path in ("/api/runs/contract.json/download", "/api/runs/" + "f" * 32):
                with self.subTest(path=path):
                    self.assertEqual(self.request(server, "GET", path)[0], 404)

    def test_comparison_download_uses_saved_checks_and_rejects_incompatible_runs(self):
        artifact = self.root / "delivery/payload/empty.txt"
        artifact.unlink()
        with self.server() as server:
            status, earlier, _ = self.request(server, "POST", "/api/runs", INPUTS)
            self.assertEqual((status, earlier["report"]["status"]), (201, "fail"))
            artifact.touch()
            status, later, _ = self.request(server, "POST", "/api/runs", INPUTS)
            self.assertEqual((status, later["report"]["status"]), (201, "pass"))
            contract = self.root / "contract.json"
            contract.write_bytes(contract.read_bytes() + b"\n")
            status, changed, _ = self.request(server, "POST", "/api/runs", INPUTS)
            self.assertEqual(status, 201)

            shutil.rmtree(self.root / "delivery")
            query = f"?previous={earlier['id']}"
            status, document, headers = self.request(
                server, "GET", f"/api/runs/{later['id']}/compare-html{query}",
            )
            self.assertEqual((status, headers.get_content_type()), (200, "text/html"))
            self.assertEqual(
                headers["Content-Disposition"],
                f'attachment; filename="upd-compare-{earlier["id"]}-{later["id"]}.html"',
            )
            for value in ("Resolved", "Remaining", "New issues", "payload/empty.txt", earlier["id"], later["id"]):
                self.assertIn(value.encode(), document)

            status, error, headers = self.request(
                server, "GET", f"/api/runs/{changed['id']}/compare-html{query}",
            )
            self.assertEqual(status, 400)
            self.assertIn("same saved requirements", error["error"])
            self.assertIsNone(headers["Content-Disposition"])

    @unittest.skipUnless(OPENEXR_INSTALLED, "install requirements-exr.txt")
    def test_studio_rehearsal_reuses_inputs_and_distinguishes_delivery_failures(self):
        shutil.copytree(FIXTURES / "rehearsal", self.root / "fixtures/rehearsal")
        with self.server() as server:
            status, rehearsal, _ = self.request(server, "POST", "/api/rehearsal", {})
            self.assertEqual(status, 200)
            self.assertEqual(self.request(server, "POST", "/api/rehearsal", {})[1], rehearsal)
            self.assertEqual(self.request(server, "GET", "/api/runs")[1], {"runs": []})
            profile, shot_list = rehearsal["profile"], rehearsal["shot_list"]
            self.assertEqual((profile["width"], profile["height"]), (1920, 1080))
            self.assertEqual(shot_list["columns"]["first_frame"], "Delivery In")
            expected = (
                ("NTH_010_0010", "pass", []),
                ("NTH_010_0020", "fail", [(1018, "missing")]),
                ("NTH_020_0010", "fail", [(1025, "header_mismatch")]),
            )
            for shot, outcome, issues in expected:
                with self.subTest(shot=shot):
                    inputs = {
                        "profile_id": profile["id"],
                        "shot_list_id": shot_list["id"],
                        "shot": shot,
                        "delivery_path": rehearsal["delivery_path"],
                    }
                    status, run, _ = self.request(server, "POST", "/api/runs", inputs)
                    self.assertEqual((status, run["report"]["status"]), (201, outcome))
                    frames = run["report"]["sequences"][0]["frames"]
                    self.assertEqual(len(frames), 8)
                    self.assertEqual([(frame["frame"], frame["code"]) for frame in frames if frame["status"] != "pass"], issues)
                    if outcome == "fail":
                        status, redelivery, _ = self.request(server, "POST", "/api/runs", {
                            **inputs, "delivery_path": "fixtures/rehearsal/redelivery",
                        })
                        self.assertEqual((status, redelivery["report"]["status"]), (201, "pass"))
                        self.assertEqual(redelivery["contract"], run["contract"])
                        self.assertEqual(redelivery["shot_source"], run["shot_source"])
                        self.assertEqual(self.request(server, "GET", f"/api/runs/{run['id']}")[1], run)
                        compare = f"/api/runs/{redelivery['id']}/compare?previous={run['id']}"
                        status, difference, _ = self.request(server, "GET", compare)
                        self.assertEqual((status, difference["checked"]), (200, 8))
                        self.assertEqual(difference["resolved"], [{
                            "path": f"images/{shot}.{issues[0][0]}.exr",
                            "previous_code": issues[0][1],
                            "current_code": "match",
                        }])
                        self.assertEqual(difference["remaining"], [])
                        self.assertEqual(difference["new_issues"], [])

    @unittest.skipUnless(BAGIT_INSTALLED and OPENEXR_INSTALLED, "install the BagIt and EXR requirements")
    def test_bagit_checks_keep_both_outcomes_in_the_browser_and_downloads(self):
        contract = FIXTURES / "exr/contract.json"
        shutil.copyfile(contract, self.root / "exr.json")
        shutil.copytree(FIXTURES / "bagit/missing-frame", self.root / "bag")
        inputs = {"contract_path": "exr.json", "bag_path": "bag"}

        with self.server() as server:
            status, delivery_failed, _ = self.request(server, "POST", "/api/runs", inputs)
            self.assertEqual(status, 201)
            report = delivery_failed["report"]
            self.assertEqual((report["status"], report["package"]["status"]), ("fail", "pass"))
            self.assertEqual(report["delivery"]["status"], "fail")
            frames = report["delivery"]["sequences"][0]["frames"]
            self.assertEqual([frame["path"] for frame in frames if frame["code"] == "missing"], [
                "images/shot.1002.exr",
            ])

            payload = self.root / "bag/data/metadata/color.json"
            original = payload.read_bytes()
            payload.write_bytes(b"X" + original[1:])
            status, package_failed, _ = self.request(server, "POST", "/api/runs", inputs)
            self.assertEqual(status, 201)
            report = package_failed["report"]
            self.assertEqual((report["status"], report["package"]["status"]), ("fail", "fail"))
            self.assertIsNone(report["delivery"])

        with self.server() as server:
            summaries = self.request(server, "GET", "/api/runs")[1]["runs"]
            self.assertEqual([item["package_kind"] for item in summaries], ["bagit", "bagit"])
            for run in (delivery_failed, package_failed):
                path = "/api/runs/" + run["id"]
                self.assertEqual(self.request(server, "GET", path + "/download")[1], run["report"])
                status, downloaded, _ = self.request(server, "GET", path + "/contract", raw=True)
                self.assertEqual((status, downloaded), (200, contract.read_bytes()))
                status, html, headers = self.request(server, "GET", path + "/html")
                self.assertEqual((status, headers.get_content_type()), (200, "text/html"))
                self.assertIn(b"Package integrity", html)
                expected = (
                    b"images/shot.1002.exr" if run is delivery_failed
                    else b"Delivery checks begin after the package passes."
                )
                self.assertIn(expected, html)
                status, archive, _ = self.request(server, "GET", path + "/evidence")
                self.assertEqual(status, 200)
                with ZipFile(BytesIO(archive)) as bundle:
                    self.assertEqual(json.loads(bundle.read("report.json")), run["report"])
                    self.assertIn(expected, bundle.read("report.html"))

    def test_preview_validates_shot_and_profile_fields_without_saving_a_run(self):
        with self.server() as server:
            preview_path = "/api/requirements/preview"
            sample = {"profile_id": "sample-exr", "shot": "shot", "first_frame": 1001, "last_frame": 1003}
            for changes in (
                {"shot": "../elsewhere"},
                {"first_frame": True},
                {"last_frame": 1000},
            ):
                with self.subTest(changes=changes):
                    self.assertEqual(self.request(server, "POST", preview_path, {**sample, **changes})[0], 400)
            unknown_profile = {**sample, "profile_id": "f" * 32}
            self.assertEqual(self.request(server, "POST", preview_path, unknown_profile)[0], 404)
            bad_profile = {**PROFILE_INPUTS, "pattern": "../{shot}.{frame}.exr"}
            self.assertEqual(self.request(server, "POST", "/api/profiles", bad_profile)[0], 400)
            self.assertEqual(self.request(server, "GET", "/api/profiles")[1], {"profiles": [SAMPLE_PROFILE]})
            self.assertEqual(self.request(server, "GET", "/api/runs")[1], {"runs": []})

    @unittest.skipUnless(OPENEXR_INSTALLED, "install requirements-exr.txt")
    def test_reuses_saved_profile_and_reopens_exact_contract_for_each_shot(self):
        shutil.copytree(FIXTURES / "exr/delivery", self.root / "shot-one")
        shutil.copytree(FIXTURES / "exr-second/delivery", self.root / "shot-two")
        jobs = [
            ("shot", 1001, 1003, "shot-one"),
            ("shot_020", 1010, 1011, "shot-two"),
        ]
        saved = []
        with self.server() as server:
            status, profile, _ = self.request(server, "POST", "/api/profiles", PROFILE_INPUTS)
            self.assertEqual(status, 201)
            for shot, first, last, folder in jobs:
                with self.subTest(shot=shot):
                    inputs = {"profile_id": profile["id"], "shot": shot, "first_frame": first, "last_frame": last}
                    status, preview, _ = self.request(server, "POST", "/api/requirements/preview", inputs)
                    self.assertEqual(status, 200)
                    self.assertEqual(
                        preview["contract"]["sequences"][0]["pattern"], f"images/{shot}.{{frame}}.exr"
                    )
                    status, run, _ = self.request(server, "POST", "/api/runs", {**inputs, "delivery_path": folder})
                    self.assertEqual(status, 201)
                    self.assertEqual(run["report"]["status"], "pass")
                    self.assertEqual(run["contract"], preview["contract"])
                    frames = run["report"]["sequences"][0]["frames"]
                    self.assertEqual([frame["frame"] for frame in frames], list(range(first, last + 1)))
                    self.assertIsNone(run["contract_path"])
                    saved.append(run)

        with self.server() as server:
            self.assertIn(profile, self.request(server, "GET", "/api/profiles")[1]["profiles"])
            history = self.request(server, "GET", "/api/runs")[1]["runs"]
            self.assertEqual([run["shot"] for run in history], ["shot_020", "shot"])
            for run in saved:
                path = "/api/runs/" + run["id"]
                self.assertEqual(self.request(server, "GET", path)[1], run)
                status, contract, headers = self.request(server, "GET", path + "/contract")
                self.assertEqual((status, contract), (200, run["contract"]))
                self.assertIn("attachment", headers["Content-Disposition"])

    def test_rejects_bad_imports_and_client_supplied_ranges_for_imported_shots(self):
        valid = b"shot,first_frame,last_frame\nshot,1001,1003\n"
        with self.server() as server:
            self.assertEqual(self.request(server, "POST", "/api/shot-lists?filename=../shots.csv", valid)[0], 400)
            invalid = b"shot,first_frame,last_frame\nshot,1003,1001\n"
            self.assertEqual(self.request(server, "POST", "/api/shot-lists?filename=shots.csv", invalid)[0], 400)
            self.assertEqual(self.request(server, "GET", "/api/shot-lists")[1], {"lists": []})

            status, shot_list, _ = self.request(server, "POST", "/api/shot-lists?filename=shots.csv", valid)
            self.assertEqual(status, 201)
            inputs = {"profile_id": "sample-exr", "shot_list_id": shot_list["id"], "shot": "missing"}
            self.assertEqual(self.request(server, "POST", "/api/requirements/preview", inputs)[0], 400)
            forged = {**inputs, "shot": "shot", "first_frame": 1000, "last_frame": 1001}
            self.assertEqual(self.request(server, "POST", "/api/requirements/preview", forged)[0], 400)
            self.assertEqual(self.request(server, "GET", "/api/runs")[1], {"runs": []})

    def test_preview_counts_expected_frames_in_the_selected_delivery_folder(self):
        shutil.copytree(FIXTURES / "exr/delivery", self.root / "sample")
        with self.server() as server:
            content = (FIXTURES / "shots.csv").read_bytes()
            _, shot_list, _ = self.request(server, "POST", "/api/shot-lists?filename=shots.csv", content)
            inputs = {"profile_id": "sample-exr", "shot_list_id": shot_list["id"], "shot": "shot_020"}
            route = "/api/requirements/preview"

            status, response, _ = self.request(server, "POST", route, inputs)
            self.assertEqual(status, 200)
            self.assertNotIn("frame_presence", response)

            status, response, _ = self.request(server, "POST", route, {**inputs, "delivery_path": "sample/images"})
            self.assertEqual(status, 200)
            self.assertEqual(response["frame_presence"], {
                "expected": 2,
                "found": 0,
                "examples": [
                    {"path": "images/shot_020.1010.exr", "code": "missing"},
                    {"path": "images/shot_020.1011.exr", "code": "missing"},
                ],
            })
            status, response, _ = self.request(server, "POST", route, {**inputs, "delivery_path": "sample"})
            self.assertEqual(status, 200)
            self.assertEqual(response["frame_presence"], {"expected": 2, "found": 2, "examples": []})

            (self.root / "sample/images/shot_020.1011.exr").unlink()
            status, response, _ = self.request(server, "POST", route, {**inputs, "delivery_path": "sample"})
            self.assertEqual(status, 200)
            self.assertEqual(response["frame_presence"], {
                "expected": 2, "found": 1,
                "examples": [{"path": "images/shot_020.1011.exr", "code": "missing"}],
            })
            self.assertEqual(self.request(server, "GET", "/api/runs")[1], {"runs": []})

    @unittest.skipUnless(OPENEXR_INSTALLED, "install requirements-exr.txt")
    def test_imported_shot_source_survives_an_updated_list_and_restart(self):
        shutil.copytree(FIXTURES / "exr/delivery", self.root / "sample-delivery")
        content = (FIXTURES / "shots.csv").read_bytes()
        origin = "/api/shot-lists?filename=shots.csv"
        runs = []
        with self.server() as server:
            status, shot_list, _ = self.request(server, "POST", origin, content)
            self.assertEqual(status, 201)
            self.assertEqual(shot_list["sha256"], hashlib.sha256(content).hexdigest())
            for shot, first, last in (("shot", 1001, 1003), ("shot_020", 1010, 1011)):
                inputs = {"profile_id": "sample-exr", "shot_list_id": shot_list["id"], "shot": shot}
                status, preview, _ = self.request(server, "POST", "/api/requirements/preview", inputs)
                self.assertEqual(status, 200)
                sequence = preview["contract"]["sequences"][0]
                self.assertEqual((sequence["first_frame"], sequence["last_frame"]), (first, last))
                status, run, _ = self.request(
                    server, "POST", "/api/runs", {**inputs, "delivery_path": "sample-delivery"}
                )
                self.assertEqual(status, 201)
                self.assertEqual(run["report"]["status"], "pass")
                self.assertEqual(run["contract"], preview["contract"])
                self.assertEqual(run["shot_source"], {
                    "type": "csv", "shot_list_id": shot_list["id"], "filename": "shots.csv",
                    "sha256": shot_list["sha256"], "shot": shot, "first_frame": first, "last_frame": last,
                    "columns": {"shot": "shot", "first_frame": "first_frame", "last_frame": "last_frame"},
                })
                runs.append(run)

            revised = b"shot,first_frame,last_frame\nshot,1001,1002\n"
            status, later, _ = self.request(server, "POST", origin, revised)
            self.assertEqual(status, 201)
            self.assertNotEqual(shot_list["id"], later["id"])
            self.assertNotEqual(shot_list["sha256"], later["sha256"])

        with self.server() as server:
            summaries = self.request(server, "GET", "/api/shot-lists")[1]["lists"]
            self.assertEqual([item["id"] for item in summaries], [later["id"], shot_list["id"]])
            self.assertEqual(self.request(server, "GET", f"/api/shot-lists/{shot_list['id']}")[1], shot_list)
            for run in runs:
                self.assertEqual(self.request(server, "GET", f"/api/runs/{run['id']}")[1], run)

    def test_mapped_delivery_fields_are_saved_separately_from_cut_fields(self):
        shutil.copytree(FIXTURES / "exr/delivery", self.root / "sample")
        raw = (FIXTURES / "shots-export.csv").read_bytes()
        delivery = {"shot": "Shot Name", "first_frame": "Delivery In", "last_frame": "Delivery Out"}
        cut = {**delivery, "first_frame": "Cut In", "last_frame": "Cut Out"}
        with self.server() as server:
            status, preview, _ = self.request(server, "POST", "/api/shot-lists/preview?filename=export.csv", raw)
            self.assertEqual(status, 200)
            self.assertIsNone(preview["default_mapping"])
            self.assertEqual(preview["headings"], ["Shot Name", "Cut In", "Cut Out", "Delivery In", "Delivery Out"])
            self.assertEqual(self.request(server, "GET", "/api/shot-lists")[1], {"lists": []})

            imports = []
            for mapping in (delivery, cut):
                query = urlencode({"filename": "export.csv", **{f"{key}_column": value for key, value in mapping.items()}})
                status, record, _ = self.request(server, "POST", "/api/shot-lists?" + query, raw)
                self.assertEqual(status, 201)
                self.assertEqual(record["columns"], mapping)
                imports.append(record)
            self.assertEqual(imports[0]["sha256"], imports[1]["sha256"])
            self.assertNotEqual(imports[0]["id"], imports[1]["id"])
            summaries = self.request(server, "GET", "/api/shot-lists")[1]["lists"]
            self.assertEqual([item["columns"] for item in summaries], [cut, delivery])
            for imported, last in zip(imports, (1011, 1010)):
                inputs = {"profile_id": "sample-exr", "shot_list_id": imported["id"], "shot": "shot_020"}
                status, result, _ = self.request(server, "POST", "/api/runs", {**inputs, "delivery_path": "sample"})
                self.assertEqual(status, 201)
                self.assertEqual(result["contract"]["sequences"][0]["last_frame"], last)
                self.assertEqual(result["shot_source"]["columns"], imported["columns"])
                round_trip = self.request(server, "GET", f"/api/runs/{result['id']}")[1]
                self.assertEqual(round_trip, result)
                status, archive, _ = self.request(server, "GET", f"/api/runs/{result['id']}/evidence")
                self.assertEqual(status, 200)
                with ZipFile(BytesIO(archive)) as bundle:
                    manifest = json.loads(bundle.read("manifest.json"))
                    self.assertEqual(manifest["inputs"]["shot_source"], result["shot_source"])
                    self.assertEqual(json.loads(bundle.read("requirements.json")), result["contract"])
