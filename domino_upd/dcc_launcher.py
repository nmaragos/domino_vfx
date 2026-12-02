"""Launch a configured DCC with a local Domino UPD validation session."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from importlib.util import find_spec
import json
import os
from pathlib import Path
import re
from subprocess import Popen
import sys
from tempfile import mkdtemp
from threading import Lock, Thread

from .dcc_launcher_demo import prepare_demo
from .local_app import LocalServer
from .run_workspace import RunWorkspace
from .service_health import health


HOSTS = {"nuke": "Nuke 17", "houdini": "Houdini"}
INTEGRATIONS = Path(__file__).resolve().parents[1] / "integrations"
CONTEXT_FIELDS = ("project", "shot", "task")
DEMO_CONTEXT = {
    "nuke": ("COPPERLINE", "CLP_010", "Comp"),
    "houdini": ("COPPERLINE", "CLP_010", "Lighting"),
}


@dataclass(frozen=True)
class LaunchContext:
    project: str
    shot: str
    task: str


@dataclass(frozen=True)
class Session:
    host: str
    demo: bool
    workspace: Path
    url: str
    process: Popen


def inherited_context() -> LaunchContext | None:
    values = [os.environ.get(f"DOMINO_UPD_{field.upper()}", "").strip() for field in CONTEXT_FIELDS]
    return LaunchContext(*values) if any(values) else None


def read_catalog(path: Path) -> tuple[LaunchContext, ...]:
    contexts = set()
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.DictReader(stream, strict=True)
            fields = rows.fieldnames or []
            if any(fields.count(field) != 1 for field in CONTEXT_FIELDS):
                raise ValueError("The CSV catalog needs one column each for project, shot, and task.")
            for row in rows:
                values = [(row.get(field) or "").strip() for field in CONTEXT_FIELDS]
                if not all(values) or None in row or any("\x00" in value for value in values):
                    raise ValueError(f"Check the project, shot, and task on CSV line {rows.line_num}.")
                contexts.add(LaunchContext(*values))
    except csv.Error as error:
        raise ValueError(f"Check the catalog's CSV formatting. {error}") from error
    if not contexts:
        raise ValueError("The CSV catalog has no project, shot, and task rows.")
    return tuple(sorted(contexts, key=lambda row: (row.project, row.shot, row.task)))


def discover_executable(host: str) -> Path | None:
    if host not in HOSTS:
        raise ValueError(f"Unknown DCC: {host}")
    install_roots = dict.fromkeys(
        Path(value) for name in ("ProgramW6432", "ProgramFiles") if (value := os.environ.get(name))
    )
    if host == "nuke":
        candidates = (
            (path, path.parent.name)
            for root in install_roots for path in root.glob("Nuke17.*/Nuke17.*.exe")
            if re.fullmatch(r"Nuke17\.\d+\.exe", path.name, re.IGNORECASE)
        )
    else:
        candidates = (
            (path, path.parents[1].name)
            for root in install_roots
            for path in root.glob("Side Effects Software/Houdini */bin/houdini.exe")
        )
    versions = [
        (tuple(int(part) for part in re.findall(r"\d+", version)), path)
        for path, version in candidates if path.is_file()
    ]
    return max(versions, key=lambda item: item[0])[1] if versions else None


def _environment(host: str, workspace: Path, port: int, context: LaunchContext | None, demo: bool) -> dict:
    environment = dict(os.environ)
    environment.pop("DOMINO_UPD_LAUNCHER_DEMO", None)
    if demo:
        for name in (
            "DOMINO_UPD_REQUIREMENTS", "DOMINO_UPD_STUDIO_CONFIG", "DOMINO_UPD_USD_FILE", "DOMINO_UPD_USD_PRODUCT",
            "NUKE_PATH", "HOUDINI_PACKAGE_DIR", "HOUDINI_PATH", "HSITE",
            "PYTHONHOME", "PYTHONPATH", "JOB", "HIP", "OCIO",
        ):
            environment.pop(name, None)
        environment["DOMINO_UPD_LAUNCHER_DEMO"] = "1"
        if host == "houdini":
            # Resolve factory UI resources from the executable's own installation.
            for name in (
                "HFS", "HH", "HHP", "HOUDINI_UI_PATH", "HOUDINI_UI_APP_PATH",
                "HOUDINI_UI_RESOURCES", "HOUDINI_TOOLBAR_PATH",
            ):
                environment.pop(name, None)
            environment["HOUDINI_USER_PREF_DIR"] = str(workspace / "preferences" / "houdini__HVER__")
            environment["DOMINO_UPD_USD_FILE"] = str(workspace / "original.usda")
            environment["DOMINO_UPD_USD_PRODUCT"] = "/Render/Products/Beauty"
            environment["DOMINO_UPD_REQUIREMENTS"] = str(workspace / "contracts" / "beauty.json")

    # The repository's uv interpreter is separate from the host's embedded Python.
    if environment.get("VIRTUAL_ENV") and Path(environment["VIRTUAL_ENV"]) == Path(sys.prefix):
        environment.pop("VIRTUAL_ENV")
        scripts = Path(sys.executable).parent
        paths = environment.get("PATH", "").split(os.pathsep)
        environment["PATH"] = os.pathsep.join(path for path in paths if Path(path) != scripts)

    environment["DOMINO_UPD_WORKSPACE"] = str(workspace)
    environment["DOMINO_UPD_PORT"] = str(port)
    for field in CONTEXT_FIELDS:
        name = f"DOMINO_UPD_{field.upper()}"
        value = getattr(context, field, "")
        if value:
            environment[name] = value
        else:
            environment.pop(name, None)

    if host == "nuke":
        name, integration = "NUKE_PATH", INTEGRATIONS / "nuke17"
    else:
        root = INTEGRATIONS / "houdini"
        environment["DOMINO_UPD_HOUDINI"] = str(root)
        name, integration = "HOUDINI_PACKAGE_DIR", root / "packages"
    if not integration.is_dir():
        raise RuntimeError(f"The {HOSTS[host]} integration is missing from {integration.parent}.")
    existing = environment.get(name, "").split(os.pathsep)
    environment[name] = os.pathsep.join([str(integration), *(
        path for path in existing if path and Path(path) != integration
    )])
    return environment


def _configured_port() -> int:
    value = os.environ.get("DOMINO_UPD_PORT", "")
    if not value:
        return 0
    try:
        port = int(value)
    except ValueError:
        port = 0
    if not 1 <= port <= 65535:
        raise ValueError("DOMINO_UPD_PORT must be a TCP port between 1 and 65535.")
    return port


def _reuse_service(workspace: Path, port: int) -> bool:
    connection = HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        connection.request("GET", "/api/health")
        response = connection.getresponse()
        identity = json.loads(response.read(8192)) if response.status == 200 else None
    except ConnectionRefusedError:
        return False
    except (OSError, HTTPException, ValueError):
        identity = None
    finally:
        connection.close()
    expected = health(workspace)
    fields = ("service", "api_version", "workspace_fingerprint")
    if isinstance(identity, dict) and all(identity.get(key) == expected[key] for key in fields):
        capabilities = identity.get("capabilities")
        if isinstance(capabilities, list) and all(item in capabilities for item in expected["capabilities"]):
            return True
    raise ValueError(f"Port {port} is in use by a different workspace or an incompatible service.")


class Launcher:
    """Own the local services started by this launcher and spawn independent DCCs."""

    def __init__(self):
        self._lock = Lock()
        self._servers: dict[tuple[Path, int], LocalServer] = {}
        self._closed = False

    def launch(
        self, host: str, executable: Path, *, demo: bool, workspace: Path | None = None,
        context: LaunchContext | None = None, arguments: tuple[str, ...] = (),
    ) -> Session:
        if host not in HOSTS:
            raise ValueError(f"Unknown DCC: {host}")
        executable = executable.expanduser().resolve()
        if not executable.is_file() or executable.suffix.lower() != ".exe":
            raise ValueError(f"Choose an installed {HOSTS[host]} .exe in Launch settings.")
        if find_spec("OpenEXR") is None:
            raise RuntimeError("Install the EXR requirements with uv pip install -r requirements-exr.txt.")

        with self._lock:
            if self._closed:
                raise RuntimeError("The launcher has been closed.")
            if demo:
                workspace = Path(mkdtemp(prefix=f"domino-upd-{host}-")) / "demo"
                prepare_demo(host, workspace)
                context = LaunchContext(*DEMO_CONTEXT[host])
                arguments = ()
                port = 0
            else:
                source = os.environ.get("DOMINO_UPD_WORKSPACE", "").strip()
                if source:
                    inherited_workspace = Path(source).expanduser().resolve()
                    if workspace is not None and workspace.expanduser().resolve() != inherited_workspace:
                        raise ValueError("Use the workspace supplied by the calling pipeline.")
                    workspace = inherited_workspace
                if workspace is None or not workspace.expanduser().is_dir():
                    raise ValueError("Choose an existing local Domino UPD workspace in Launch settings.")
                source_context = inherited_context()
                if source_context is not None:
                    if context is not None and context != source_context:
                        raise ValueError("Use the project, shot, and task supplied by the calling pipeline.")
                    context = source_context
                port = _configured_port()

            workspace = workspace.expanduser().resolve(strict=True)
            key = (workspace, port)
            server = self._servers.get(key)
            new_server = server is None and (port == 0 or not _reuse_service(workspace, port))
            if new_server:
                server = LocalServer(RunWorkspace(workspace), port)
                thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
                try:
                    thread.start()
                except RuntimeError:
                    server.server_close()
                    raise
                self._servers[key] = server
            if server is not None:
                port = server.server_port
            try:
                environment = _environment(host, workspace, port, context, demo)
                process = Popen([str(executable), *arguments], cwd=workspace, env=environment)
            except (OSError, RuntimeError, ValueError):
                if new_server:
                    self._stop_server(self._servers.pop(key))
                raise
            return Session(host, demo, workspace, f"http://127.0.0.1:{port}", process)

    def close(self) -> None:
        with self._lock:
            self._closed = True
            for server in self._servers.values():
                self._stop_server(server)
            self._servers.clear()

    @staticmethod
    def _stop_server(server: LocalServer) -> None:
        server.shutdown()
        server.server_close()
