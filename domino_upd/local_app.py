"""Loopback HTTP entry point for the Domino UPD browser app."""

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from .delivery import unique_object
from .run_workspace import RunWorkspace


ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
RUN_PATH = re.compile(r"/api/runs/([0-9a-f]{32})(/download)?")
MAX_REQUEST_BYTES = 16_384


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
            self.dispatch(self.create_run)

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
        match = RUN_PATH.fullmatch(path)
        if match:
            run_id, download = match.groups()
            record = workspace.load(run_id)
            if download:
                self.reply_json(HTTPStatus.OK, record["report"], filename=f"upd-{run_id}.json")
            else:
                self.reply_json(HTTPStatus.OK, record)
            return
        raise FileNotFoundError("Page not found.")

    def create_run(self):
        if self.path != "/api/runs":
            raise FileNotFoundError("Page not found.")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Send validation inputs as JSON.")
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= MAX_REQUEST_BYTES:
            raise ValueError("The validation request is empty or too large.")
        body = json.loads(self.rfile.read(length).decode("utf-8"), object_pairs_hook=unique_object)
        if not isinstance(body, dict) or body.keys() != {"contract_path", "delivery_path"}:
            raise ValueError("Choose a requirements file and a delivery folder.")
        workspace = self.server.workspace
        self.reply_json(HTTPStatus.CREATED, workspace.run(body["contract_path"], body["delivery_path"]))

    def reply_json(self, status: HTTPStatus, payload: dict, *, filename: str | None = None):
        content = json.dumps(payload, indent=2).encode("utf-8")
        self.reply(status, content, "application/json; charset=utf-8", filename=filename)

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
