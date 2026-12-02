"""Loopback HTTP entry point for the Domino UPD browser app."""

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from .delivery import unique_object
from .evidence_verification import MAX_BUNDLE_BYTES, verify_evidence_bundle
from .html_report import render_comparison_html, render_html
from .run_evidence import build_evidence_bundle, json_bytes, saved_requirements, render_run_html
from .run_comparison import compare_saved_runs
from .run_workspace import RunWorkspace
from .service_health import health
from .shot_lists import CSV_FIELDS, MAX_CSV_BYTES, inspect_shot_list
from .show_requirements import IMPORTED_SHOT_FIELDS, SHOT_FIELDS


ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/batch.js": ("batch.js", "text/javascript; charset=utf-8"),
    "/batch_summary.js": ("batch_summary.js", "text/javascript; charset=utf-8"),
    "/verify_evidence.js": ("verify_evidence.js", "text/javascript; charset=utf-8"),
    "/compare_runs.js": ("compare_runs.js", "text/javascript; charset=utf-8"),
}
RUN_PATH = re.compile(r"/api/runs/([0-9a-f]{32})(?:/(download|html|contract|evidence|compare|compare-html|frame-preview))?")
SHOT_LIST_PATH = re.compile(r"/api/shot-lists/([0-9a-f]{32})")
MAX_REQUEST_BYTES = 16_384
CSV_COLUMN_PARAMS = {f"{field}_column": field for field in CSV_FIELDS}


class LocalServer(ThreadingHTTPServer):
    def __init__(self, workspace: RunWorkspace, port: int):
        self.workspace = workspace
        super().__init__(("127.0.0.1", port), LocalHandler)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"


class LocalHandler(BaseHTTPRequestHandler):
    server: LocalServer

    def do_GET(self):
        if self.check_request():
            self.dispatch(self.get_resource)

    def do_POST(self):
        if self.check_request():
            self.dispatch(self.post_resource)

    def check_request(self) -> bool:
        host = self.headers.get("Host")
        port = self.server.server_port
        if host not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            self.reply_json(HTTPStatus.FORBIDDEN, {"error": "Open Domino UPD at its local address."})
            return False
        if self.headers.get("Origin") not in {None, f"http://{host}"}:
            self.reply_json(HTTPStatus.FORBIDDEN, {"error": "This request came from another site."})
            return False
        return True

    def dispatch(self, handler):
        try:
            handler()
        except FileNotFoundError as exc:
            self.reply_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        except ValueError as exc:
            self.reply_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except (OSError, KeyError, TypeError) as exc:
            self.log_error("%s", exc)
            self.reply_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Could not read or save data in this workspace."},
            )

    def get_resource(self):
        url = urlsplit(self.path)
        path = url.path
        workspace = self.server.workspace
        if path == "/api/health":
            self.reply_json(HTTPStatus.OK, health(workspace.root))
            return
        if path in ASSETS:
            filename, content_type = ASSETS[path]
            content = (Path(__file__).with_name("web") / filename).read_bytes()
            self.reply(HTTPStatus.OK, content, content_type)
            return
        if path == "/api/browse":
            query = parse_qs(url.query, keep_blank_values=True, max_num_fields=4)
            selected = query.get("path", [""])[0]
            self.reply_json(HTTPStatus.OK, workspace.browse(selected))
            return
        if path == "/api/runs":
            self.reply_json(HTTPStatus.OK, {"runs": workspace.list_runs()})
            return
        if path == "/api/profiles":
            self.reply_json(HTTPStatus.OK, {"profiles": workspace.list_profiles()})
            return
        if path == "/api/shot-lists":
            self.reply_json(HTTPStatus.OK, {"lists": workspace.list_shot_lists()})
            return
        shot_list = SHOT_LIST_PATH.fullmatch(path)
        if shot_list:
            self.reply_json(HTTPStatus.OK, workspace.load_shot_list(shot_list.group(1)))
            return
        match = RUN_PATH.fullmatch(path)
        if match:
            run_id, export = match.groups()
            if export == "frame-preview":
                query = parse_qs(url.query, keep_blank_values=True, max_num_fields=1)
                values = query.get("frame", [])
                if query.keys() != {"frame"} or len(values) != 1 or not re.fullmatch(r"[0-9]{1,4}", values[0]):
                    raise ValueError("Choose one integer receiver frame.")
                self.reply_json(HTTPStatus.OK, workspace.frame_preview(run_id, int(values[0])))
                return
            record = workspace.load(run_id)
            if export == "download":
                self.reply_json(HTTPStatus.OK, record["report"], filename=f"upd-{run_id}.json")
            elif export == "html":
                content = render_run_html(record).encode("utf-8")
                self.reply(HTTPStatus.OK, content, "text/html; charset=utf-8", filename=f"upd-{run_id}.html")
            elif export == "contract":
                source = saved_requirements(record)
                if source is None:
                    raise FileNotFoundError("This run does not have saved requirements.")
                self.reply(
                    HTTPStatus.OK, source, "application/json; charset=utf-8",
                    filename=f"requirements-{run_id}.json",
                )
            elif export == "evidence":
                content = build_evidence_bundle(record)
                self.reply(HTTPStatus.OK, content, "application/zip", filename=f"upd-{run_id}.zip")
            elif export in ("compare", "compare-html"):
                query = parse_qs(url.query, keep_blank_values=True, max_num_fields=1)
                previous_ids = query.get("previous", [])
                if len(previous_ids) != 1 or not previous_ids[0]:
                    raise ValueError("Choose an earlier saved run.")
                previous_id = previous_ids[0]
                comparison = compare_saved_runs(workspace.load(previous_id), record)
                if export == "compare-html":
                    self.reply(
                        HTTPStatus.OK, render_comparison_html(comparison).encode("utf-8"),
                        "text/html; charset=utf-8", filename=f"upd-compare-{previous_id}-{run_id}.html",
                    )
                else:
                    self.reply_json(HTTPStatus.OK, comparison)
            else:
                self.reply_json(HTTPStatus.OK, record)
            return
        raise FileNotFoundError("Page not found.")

    def read_body(self, limit: int, error: str) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= limit:
            raise ValueError(error)
        body = self.rfile.read(length)
        if len(body) != length:
            raise ValueError("The request ended before all data was received.")
        return body

    def read_json(self) -> dict:
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Send validation inputs as JSON.")
        content = self.read_body(MAX_REQUEST_BYTES, "The validation request is empty or too large.")
        body = json.loads(content.decode("utf-8"), object_pairs_hook=unique_object)
        if not isinstance(body, dict):
            raise ValueError("Enter valid inputs.")
        return body

    def post_resource(self):
        workspace = self.server.workspace
        url = urlsplit(self.path)
        if self.path == "/api/evidence/verify":
            if self.headers.get_content_type() != "application/zip":
                raise ValueError("Choose an evidence ZIP file.")
            content = self.read_body(MAX_BUNDLE_BYTES, "Choose a non-empty evidence ZIP up to 32 MiB.")
            self.reply_json(HTTPStatus.OK, verify_evidence_bundle(content))
        elif self.path == "/api/rehearsal":
            if self.read_json():
                raise ValueError("Load the studio rehearsal using the bundled inputs.")
            self.reply_json(HTTPStatus.OK, workspace.load_rehearsal())
        elif url.path in ("/api/shot-lists", "/api/shot-lists/preview"):
            self.accept_shot_list(url.path, url.query)
        elif self.path == "/api/profiles":
            self.reply_json(HTTPStatus.CREATED, workspace.create_profile(self.read_json()))
        elif self.path == "/api/requirements/preview":
            body = self.read_json()
            if body.keys() - {"delivery_path"} not in (SHOT_FIELDS, IMPORTED_SHOT_FIELDS):
                raise ValueError("Choose a show profile and enter the shot and frame range.")
            _, requirements, contract, source = workspace.prepare_requirements(body)
            response = {"contract": requirements}
            if source is not None:
                response["shot_source"] = source
            if "delivery_path" in body:
                response["frame_presence"] = workspace.preview_frames(contract, body["delivery_path"])
            self.reply_json(HTTPStatus.OK, response)
        elif self.path == "/api/runs":
            body = self.read_json()
            if body.keys() == {"contract_path", "delivery_path", "output_pattern", "workspace_path",
                               "integration_context", "requirements_sha256"}:
                record = workspace.run_houdini(**body)
                self.reply_json(HTTPStatus.CREATED, record)
                return
            if body.keys() in ({"contract_path", "delivery_path", "output_pattern", "workspace_path"},
                               {"contract_path", "delivery_path", "output_pattern", "workspace_path", "requirements_sha256"}):
                record = workspace.run_nuke(
                    body["contract_path"], body["delivery_path"],
                    body["output_pattern"], body["workspace_path"],
                    requirements_sha256=body.get("requirements_sha256"),
                )
            elif body.keys() == {"contract_path", "delivery_path"}:
                record = workspace.run(body["contract_path"], body["delivery_path"])
            elif body.keys() == {"contract_path", "bag_path"}:
                record = workspace.run(body["contract_path"], body["bag_path"], bagit=True)
            elif body.keys() in (SHOT_FIELDS | {"delivery_path"}, IMPORTED_SHOT_FIELDS | {"delivery_path"}):
                record = workspace.run_generated(body)
            else:
                raise ValueError("Choose requirements and a delivery folder.")
            self.reply_json(HTTPStatus.CREATED, record)
        else:
            raise FileNotFoundError("Page not found.")

    def accept_shot_list(self, path: str, query: str):
        parameters = parse_qs(query, keep_blank_values=True, max_num_fields=4)
        preview = path == "/api/shot-lists/preview"
        plain = parameters.keys() == {"filename"}
        mapped = parameters.keys() == {"filename", *CSV_COLUMN_PARAMS}
        if (
            self.headers.get_content_type() != "text/csv"
            or any(len(values) != 1 for values in parameters.values())
            or not (plain or (mapped and not preview))
        ):
            raise ValueError("Choose a CSV shot list and its three columns.")
        content = self.read_body(MAX_CSV_BYTES, "Choose a non-empty CSV file up to 1 MiB.")
        filename = parameters["filename"][0]
        if preview:
            self.reply_json(HTTPStatus.OK, inspect_shot_list(filename, content))
            return
        columns = {field: parameters[key][0] for key, field in CSV_COLUMN_PARAMS.items()} if mapped else None
        record = self.server.workspace.import_shot_list(filename, content, columns)
        self.reply_json(HTTPStatus.CREATED, record)

    def reply_json(self, status: HTTPStatus, payload: dict, *, filename: str | None = None):
        self.reply(status, json_bytes(payload), "application/json; charset=utf-8", filename=filename)

    def reply(self, status, content, content_type, *, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(content)


def serve(workspace: Path, port: int) -> None:
    with LocalServer(RunWorkspace(workspace), port) as server:
        print(f"Open Domino UPD at {server.url}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return
