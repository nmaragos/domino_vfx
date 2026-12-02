"""Reference studio adapters: trusted JSON configuration, no launcher dependency."""

import json
import os
from pathlib import Path, PureWindowsPath
import re


_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NODE_PATH = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
_ENVIRONMENT = {"DOMINO_UPD_" + key for key in ("WORKSPACE", "PORT", "PROJECT", "SHOT", "TASK", "REQUIREMENTS")}
_KNOBS = {"domino_upd_" + key for key in ("project", "shot", "task", "default_requirements")}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate studio configuration key: {key}")
        result[key] = value
    return result


def load_configuration(path):
    """Read one explicitly configured, trusted studio JSON file (maximum 1 MiB)."""
    with Path(path).open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("Studio configuration exceeds 1 MiB.")
    return validate_configuration(json.loads(raw.decode("utf-8"), object_pairs_hook=_unique))


def validate_configuration(config):
    allowed = {"version", "environment_aliases", "node_aliases", "requirements", "output_nodes"}
    if not isinstance(config, dict) or set(config) - allowed or type(config.get("version")) is not int or config["version"] != 1:
        raise ValueError("Use studio configuration version 1 with documented fields only.")
    result = {"version": 1}
    for field, keys in (("environment_aliases", _ENVIRONMENT), ("node_aliases", _KNOBS)):
        aliases = config.get(field, {})
        if (not isinstance(aliases, dict) or set(aliases) - keys
                or any(not isinstance(value, str) or not _NAME.fullmatch(value) for value in aliases.values())):
            raise ValueError(f"{field} must map documented Domino names to studio names.")
        result[field] = dict(aliases)
    outputs = config.get("output_nodes", {})
    if (not isinstance(outputs, dict) or any(not isinstance(key, str) or not _NAME.fullmatch(key)
            or not isinstance(value, str) or not _NODE_PATH.fullmatch(value) for key, value in outputs.items())):
        raise ValueError("output_nodes must map node classes to literal internal Write names.")
    result["output_nodes"] = dict(outputs)
    entries = config.get("requirements", [])
    if not isinstance(entries, list):
        raise ValueError("requirements must be a list of exact project, shot, task and contract mappings.")
    result["requirements"] = []
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"project", "shot", "task", "contract"}:
            raise ValueError("Each receiver mapping needs project, shot, task and contract.")
        if any(not isinstance(value, str) or not value.strip() for value in entry.values()):
            raise ValueError("Receiver mappings must contain nonempty text.")
        identity = tuple(entry[key].strip() for key in ("project", "shot", "task"))
        path = entry["contract"]
        relative = PureWindowsPath(path)
        if (relative.drive or relative.root or "\\" in path
                or any(part in ("", ".", "..") for part in path.split("/"))
                or relative.suffix.lower() != ".json"):
            raise ValueError("Receiver contract mappings must be workspace-relative JSON paths without traversal.")
        if identity in seen:
            raise ValueError("Duplicate project/shot/task receiver mapping.")
        seen.add(identity)
        result["requirements"].append({**dict(zip(("project", "shot", "task"), identity)), "contract": path})
    return result


class NodeContext:
    """Read canonical knobs first, then their studio aliases; never mutate the node."""

    def __init__(self, node, aliases):
        self.node = node
        self.aliases = aliases

    def knob(self, name):
        original = self.node.knob(name) if self.node is not None else None
        if original is not None:
            reader = getattr(original, "value", None) or getattr(original, "getValue", None)
            if not callable(reader):
                raise ValueError(f"The {name} knob does not provide a readable value.")
            value = reader()
            if value is not None and (not isinstance(value, str) or value.strip()):
                return original
        alias = self.aliases.get(name)
        return self.node.knob(alias) if alias and self.node is not None else original


def make_context_adapter(config):
    config = validate_configuration(config)

    def adapt(node, environment):
        mapped = dict(environment)
        lookup = {name.upper(): value for name, value in environment.items()} if os.name == "nt" else environment
        for target, source in config["environment_aliases"].items():
            current = lookup.get(target)
            source_key = source.upper() if os.name == "nt" else source
            if current is None or (isinstance(current, str) and not current.strip()):
                if source_key in lookup:
                    mapped[target] = lookup[source_key]
            else:
                mapped[target] = current
        return NodeContext(node, config["node_aliases"]), mapped
    return adapt


def make_requirements_provider(config):
    config = validate_configuration(config)
    entries = {tuple(entry[key] for key in ("project", "shot", "task")): entry["contract"]
               for entry in config["requirements"]}

    def resolve(context):
        relative = entries.get(tuple(context.get(key) for key in ("project", "shot", "task")))
        return str(PureWindowsPath(context["workspace"]) / relative) if relative else None
    return resolve


def configure(path, integration=None):
    """Register reference adapters before installing the native controls."""
    config = load_configuration(path)
    if integration is None:
        if __package__:
            from . import domino_upd_nuke as integration
        else:
            import domino_upd_nuke as integration
    integration.register_context_adapter(make_context_adapter(config), watched_knobs=config["node_aliases"].values())
    integration.register_requirements_provider(make_requirements_provider(config))
    for node_class, internal in config["output_nodes"].items():
        def output(node, name=internal):
            return node.node(name)
        integration.register_output_adapter(node_class, output)
    integration.install()
    integration.refresh_all_contexts()


def bootstrap():
    """Startup entry point. Invalid studio configuration stays visible and blocks checks."""
    if __package__:
        from . import domino_upd_nuke as integration
    else:
        import domino_upd_nuke as integration
    path = os.environ.get("DOMINO_UPD_STUDIO_CONFIG")
    if not path:
        integration.install()
        return
    try:
        configure(path, integration)
    except Exception as exc:
        message = f"Studio configuration could not load: {exc}"
        def invalid_context(node, environment):
            raise ValueError(message)
        integration.register_context_adapter(invalid_context)
        integration.install()
