"""Resolve Nuke check inputs from node metadata and launcher configuration."""

from os import fspath
from pathlib import PureWindowsPath
import re


REQUIREMENTS_OVERRIDE_KNOB = "domino_upd_requirements"
_DEFAULT_REQUIREMENTS_KNOB = "domino_upd_default_requirements"
_LOCAL_DRIVE = re.compile(r"[A-Za-z]:")
_INVALID_PATH_CHARACTERS = re.compile(r'[<>:"|?*\x00-\x1f]')
_PORT_DIGITS = re.compile(r"[0-9]{1,5}")


def resolve_context(node, environ, provider=None):
    """Return the local workspace, port, shot identity, and receiver contract.

    Each identity field uses its node knob first and its environment variable
    second. Empty fields are returned as None so the caller can supply them.
    Context source describes where the identity fields came from and is one of
    node, environment, mixed, or None.

    Requirements use the node override, node default, provider, or environment
    in that order. An optional provider receives a copy of the context with
    unresolved requirements and returns an absolute Windows path or None. A
    missing contract leaves requirements and requirements_source as None so the
    caller can prompt for one. Invalid inputs raise ValueError.

    Paths are checked lexically without filesystem access. The caller resolves
    any links and checks physical containment before opening a contract.
    """
    workspace = environ.get("DOMINO_UPD_WORKSPACE")
    if _optional_string(workspace, "DOMINO_UPD_WORKSPACE") is None:
        raise ValueError("Set DOMINO_UPD_WORKSPACE to the folder used to start Domino UPD.")
    workspace = _local_path(workspace, "DOMINO_UPD_WORKSPACE")
    context = {
        "workspace": str(workspace),
        "port": _resolve_port(environ.get("DOMINO_UPD_PORT", "8765")),
        "requirements": None,
        "requirements_source": None,
    }
    sources = set()
    for field in ("project", "shot", "task"):
        knob_name = f"domino_upd_{field}"
        variable = f"DOMINO_UPD_{field.upper()}"
        value = _optional_string(_knob_value(node, knob_name), knob_name)
        if value is not None:
            sources.add("node")
        else:
            value = _optional_string(environ.get(variable), variable)
            if value is not None:
                sources.add("environment")
        context[field] = value.strip() if value is not None else None
    context["context_source"] = "mixed" if len(sources) > 1 else next(iter(sources), None)

    value, source, label = _requirements_input(node, environ, provider, context)
    if source is not None:
        path = _local_path(value, label)
        if path == workspace or not path.is_relative_to(workspace):
            raise ValueError(f"{label} must point to a file inside {workspace}.")
        if path.suffix.lower() != ".json":
            raise ValueError(f"{label} must point to a receiver requirements JSON file.")
        context["requirements"] = str(path)
        context["requirements_source"] = source
    return context


def _requirements_input(node, environ, provider, context):
    for name, source in (
        (REQUIREMENTS_OVERRIDE_KNOB, "node_override"),
        (_DEFAULT_REQUIREMENTS_KNOB, "node_default"),
    ):
        value = _optional_string(_knob_value(node, name), name)
        if value is not None:
            return value, source, name
    if provider is not None:
        try:
            value = provider(dict(context))
        except Exception as exc:
            raise ValueError(f"The context provider could not resolve receiver requirements. {exc}") from exc
        if value is not None:
            return value, "provider", "The context provider's requirements"
    variable = "DOMINO_UPD_REQUIREMENTS"
    value = _optional_string(environ.get(variable), variable)
    if value is not None:
        return value, "environment", variable
    return None, None, None


def _knob_value(node, name):
    knob = node.knob(name) if node is not None else None
    if knob is None:
        return None
    for accessor in ("value", "getValue"):
        read = getattr(knob, accessor, None)
        if callable(read):
            return read()
    raise ValueError(f"The {name} knob does not provide a readable value.")


def _optional_string(value, label):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text.")
    return value if value.strip() else None


def _local_path(value, label):
    message = f"{label} must use an absolute local Windows path without parent traversal."
    try:
        path = PureWindowsPath(fspath(value))
    except TypeError as exc:
        raise ValueError(message) from exc
    if not path.is_absolute() or not _LOCAL_DRIVE.fullmatch(path.drive) or ".." in path.parts:
        raise ValueError(message)
    for part in path.parts[1:]:
        if _INVALID_PATH_CHARACTERS.search(part) or part.endswith((" ", ".")) or PureWindowsPath(part).is_reserved():
            raise ValueError(f"{label} contains an invalid Windows path component.")
    return path


def _resolve_port(value):
    if isinstance(value, str):
        digits = value.lstrip("0")
        if _PORT_DIGITS.fullmatch(digits):
            port = int(digits)
            if port <= 65535:
                return port
    raise ValueError("Set DOMINO_UPD_PORT to the local Domino UPD port (1 to 65535).")
