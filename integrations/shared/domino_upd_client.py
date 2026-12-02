"""Prepare and submit local Domino UPD checks without importing a DCC host."""

from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path, PureWindowsPath
import re


_NUKE_FRAME_TOKEN = re.compile(r"####|%04d")
_FRAME_TOKEN = re.compile(r"\{frame\}|####|%04d")
_EXPRESSION_CHARACTERS = re.compile(r"[\[\]$%#{}\r\n]")
_RUN_ID = re.compile(r"[0-9a-f]{32}")
_STATUS = {"pass": "Passed", "fail": "Failed", "review": "Needs review"}


def _local_path(value):
    path = PureWindowsPath(value)
    if not path.is_absolute() or len(path.drive) != 2 or ".." in path.parts:
        raise ValueError("Use an absolute local Windows path without parent traversal.")
    return path


def _relative(path, root, label):
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        raise ValueError(f"{label} must be inside {root}.") from None


def _native_path(value):
    path = Path(value)
    if isinstance(path, PureWindowsPath):
        return Path(_local_path(path))
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("Use an absolute local path without parent traversal.")
    return path


def _normalize_name(path, token):
    name, count = token.subn("{frame}", path.name)
    if count == 1 and not _EXPRESSION_CHARACTERS.search(token.sub("", path.name)):
        return path.with_name(name)
    return None


def normalize_pattern(value, frame_token=None):
    """Normalize an absolute local EXR path on the current operating system.

    Accept {frame}, ####, or %04d by default. A host adapter can supply a
    different literal token after resolving the rest of its filename.
    """
    path = _native_path(value)
    if path.suffix.lower() != ".exr" or _EXPRESSION_CHARACTERS.search(str(path.parent)):
        raise ValueError("Use a literal local EXR output path.")
    token = _FRAME_TOKEN if frame_token is None else re.compile(re.escape(frame_token))
    output = _normalize_name(path, token)
    if output is None or output.suffix.lower() != ".exr":
        raise ValueError("Use exactly one four-digit frame token in the EXR filename.")
    return output


def _sequence_path(value):
    """Normalize the original Nuke Write syntax without evaluating expressions."""
    path = _local_path(value)
    if path.suffix.lower() != ".exr" or _EXPRESSION_CHARACTERS.search(str(path.parent)):
        raise ValueError("Set a literal local EXR output path on the Write node.")
    output = _normalize_name(path, _NUKE_FRAME_TOKEN)
    if output is None:
        raise ValueError("Use exactly one #### or %04d frame token and a literal EXR filename.")
    return output


def _infer_delivery(output, contract, output_label, path_label):
    if not isinstance(contract, dict):
        raise ValueError("Choose a receiver requirements JSON object.")
    sequences = contract.get("sequences", [])
    if (contract.get("contract_version") != "0.2" or not isinstance(sequences, list)
            or len(sequences) != 1 or not isinstance(sequences[0], dict)
            or type(sequences[0].get("padding")) is not int or sequences[0]["padding"] != 4):
        raise ValueError("Choose a 0.2 requirements file with one four-digit EXR sequence.")
    pattern = sequences[0].get("pattern")
    if (not isinstance(pattern, str) or "\\" in pattern or pattern.count("{frame}") != 1
            or any(part in ("", ".", "..") for part in pattern.split("/"))
            or PureWindowsPath(pattern).drive or PureWindowsPath(pattern).root):
        raise ValueError("The requirements contain an unsupported sequence pattern.")
    relative_pattern = type(output)(pattern)
    parts = relative_pattern.parts
    if len(output.parts) <= len(parts) or type(output)(*output.parts[-len(parts):]) != relative_pattern:
        raise ValueError(
            f"{output_label} does not match the receiver sequence. "
            f"Choose matching requirements or update the {path_label} path."
        )
    return output.parents[len(parts) - 1]


def infer_delivery(write_path, contract):
    """Find the delivery root by matching the entire receiver sequence suffix."""
    return _infer_delivery(_sequence_path(write_path), contract, "The Write output", "Write")


def _build_request(root, folder, contract, output, output_label):
    if contract.suffix.lower() != ".json":
        raise ValueError("Choose a receiver requirements JSON file.")
    return {
        "workspace_path": str(root),
        "delivery_path": _relative(folder, root, "The delivery folder"),
        "contract_path": _relative(contract, root, "The requirements file"),
        "output_pattern": _relative(output, folder, output_label),
    }


def build_request(workspace, delivery, requirements, write_path):
    """Build a Windows Nuke request from literal Write and receiver paths."""
    return _build_request(
        _local_path(workspace), _local_path(delivery), _local_path(requirements),
        _sequence_path(write_path), "The Write output",
    )


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate requirements key: {key}")
        result[key] = value
    return result


def prepare_request(workspace, requirements, output_pattern, *, normalize=normalize_pattern,
                    output_label="The output", path_label="output"):
    """Resolve native paths and bind the output to the entire receiver suffix.

    The result includes the service payload and a signature of the payload
    and receiver bytes for checking whether inputs changed during a run.
    """
    root = _native_path(_native_path(workspace).resolve(strict=True))
    if not root.is_dir():
        raise ValueError("Choose an existing workspace directory.")
    contract = _native_path(_native_path(requirements).resolve(strict=True))
    if not contract.is_relative_to(root):
        raise ValueError("The receiver requirements must resolve inside the configured workspace.")
    if contract.suffix.lower() != ".json" or not contract.is_file():
        raise ValueError("Choose a receiver requirements JSON file.")

    raw = contract.read_bytes()
    receiver = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    output = normalize(output_pattern)
    delivery_path = _infer_delivery(output, receiver, output_label, path_label)
    delivery = _native_path(Path(delivery_path).resolve(strict=True))
    if not delivery.is_relative_to(root):
        raise ValueError("The delivery must resolve inside the configured workspace.")
    if not delivery.is_dir():
        raise ValueError("Choose an existing delivery directory.")
    payload = _build_request(root, delivery, contract, output, output_label)
    return payload, (json.dumps(payload, sort_keys=True), sha256(raw).hexdigest())


def result_summary(report):
    lines = []
    frames = [frame for sequence in report.get("sequences", []) for frame in sequence.get("frames", [])]
    if frames:
        passed = sum(frame["status"] == "pass" for frame in frames)
        lines.append(f"{passed} of {len(frames)} frames passed.")
    findings = []
    for frame in frames:
        if frame["status"] != "pass":
            label = "Missing frame" if frame["code"] == "missing" else frame["code"].replace("_", " ").capitalize() + " — frame"
            finding = f"{label} {frame['frame']}"
            if frame["code"] == "header_mismatch" and isinstance(frame.get("observed"), dict):
                differences = [f"{key}: expected {value}, found {frame['observed'].get(key)}"
                               for key, value in frame.get("expected", {}).items()
                               if frame["observed"].get(key) != value]
                finding += ": " + "; ".join(differences)
            findings.append(finding)
    for artifact in report.get("artifacts", []):
        if artifact["status"] != "pass":
            findings.append(f"{artifact['path']}: {artifact['code'].replace('_', ' ')}")
    lines.extend(findings[:20])
    if len(findings) > 20:
        lines.append(f"{len(findings) - 20} more findings. View the full report for details.")
    return "\n".join(lines)


def probe_service(port, workspace, *, capability="saved-runs", connection_factory=None):
    """Read-only service/capability/workspace check; never list or validate deliveries."""
    import os
    expected = sha256(os.path.normcase(str(Path(workspace).resolve(strict=True))).encode()).hexdigest()
    connection = (connection_factory or HTTPConnection)("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", "/api/health")
        response = connection.getresponse()
        raw = response.read(65_537)
        if response.status != 200 or len(raw) > 65_536:
            raise ValueError("Start a current Domino UPD service with DCC output support.")
        value = json.loads(raw)
        if (not isinstance(value, dict) or value.get("service") != "domino-upd"
                or type(value.get("api_version")) is not int or value.get("api_version") != 1
                or not isinstance(value.get("capabilities"), list) or capability not in value["capabilities"]):
            raise ValueError("The local Domino UPD service does not support this integration. Update or restart it.")
        if value.get("workspace_fingerprint") != expected:
            raise ValueError("The DCC and local service use different workspaces.")
        return value
    except (OSError, HTTPException) as exc:
        raise ValueError("Could not reach the local Domino UPD service. Start it and check its port.") from exc
    finally:
        connection.close()


def fetch_frame_preview(port, run_id, frame, *, connection_factory=None):
    """Inspect one saved run's current on-disk frame through the local service."""
    if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id) or type(frame) is not int or not 0 <= frame < 10000:
        raise ValueError("Choose a saved run and one integer receiver frame.")
    connection = (connection_factory or HTTPConnection)("127.0.0.1", port, timeout=20)
    try:
        connection.request("GET", f"/api/runs/{run_id}/frame-preview?frame={frame}")
        response = connection.getresponse()
        raw = response.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("Frame evidence exceeds the preview size limit.")
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("Unexpected frame evidence response. Update the local service.")
        if response.status != 200:
            raise ValueError(value.get("error", "Could not inspect this frame."))
        if (not isinstance(value, dict) or value.get("run_id") != run_id or value.get("frame") != frame
                or value.get("observation") != "current_file"):
            raise ValueError("Unexpected frame evidence response. Update the local service.")
        return value
    except (OSError, HTTPException) as exc:
        raise ValueError("Could not reach the local frame evidence service.") from exc
    finally:
        connection.close()


def submit_check(port, payload, *, connection_factory=None):
    connection_factory = connection_factory or HTTPConnection
    connection = connection_factory("127.0.0.1", port, timeout=120)
    try:
        connection.request("POST", "/api/runs", json.dumps(payload), {"Content-Type": "application/json"})
        response = connection.getresponse()
        data = response.read()
        status = response.status
    except TimeoutError as exc:
        raise ValueError("Domino UPD timed out. Check Saved runs before retrying.") from exc
    except (OSError, HTTPException) as exc:
        raise ValueError("Could not reach Domino UPD. Start the local app and check its port.") from exc
    finally:
        connection.close()

    try:
        record = json.loads(data)
        if status in (400, 404) and isinstance(record.get("error"), str):
            raise ValueError(record["error"])
        if status == 201 and _RUN_ID.fullmatch(record["id"]) and record["report"]["status"] in _STATUS:
            return record
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        pass
    raise ValueError("Domino UPD returned an unexpected response. Check Saved runs before retrying.")
