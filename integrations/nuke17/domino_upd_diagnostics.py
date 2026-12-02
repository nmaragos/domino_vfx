"""Offline setup checks and an opt-in, read-only localhost identity probe."""

import argparse
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path


def check_context(context, *, probe=False):
    checks = []

    def add(name, passed, message):
        checks.append({"name": name, "status": "pass" if passed else "fail", "message": message})

    workspace = Path(context["workspace"])
    try:
        root = workspace.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Configured workspace is not a directory.")
        add("workspace", True, "Configured workspace exists.")
    except (OSError, ValueError) as exc:
        add("workspace", False, str(exc))
        return {"ready": False, "checks": checks}

    requirements = context["requirements"]
    try:
        if not requirements:
            raise ValueError("No receiver contract resolved. Choose a per-Write override or configure a provider.")
        contract = Path(requirements).resolve(strict=True)
        if not contract.is_relative_to(root):
            raise ValueError("Receiver contract resolves outside the workspace.")
        with contract.open("rb") as stream:
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError("Receiver contract exceeds the setup check's 1 MiB limit.")
        value = json.loads(raw)
        if (not isinstance(value, dict) or value.get("contract_version") != "0.2"
                or not isinstance(value.get("sequences"), list) or len(value["sequences"]) != 1
                or not isinstance(value["sequences"][0], dict) or value["sequences"][0].get("padding") != 4):
            raise ValueError("Nuke requires a 0.2 receiver contract with one four-digit sequence.")
        add("requirements", True, f"Receiver JSON is readable; source: {context['requirements_source']}. Full conformance is checked when validation runs.")
    except (OSError, ValueError) as exc:
        add("requirements", False, str(exc))

    if probe:
        connection = HTTPConnection("127.0.0.1", context["port"], timeout=3)
        try:
            connection.request("GET", "/api/health")
            response = connection.getresponse()
            raw = response.read(65_537)
            if response.status != 200 or len(raw) > 65_536:
                raise ValueError("Local service does not expose the expected health interface; update or start the matching service.")
            identity = json.loads(raw)
            if (not isinstance(identity, dict) or identity.get("service") != "domino-upd"
                    or type(identity.get("api_version")) is not int or identity.get("api_version") != 1
                    or not isinstance(identity.get("capabilities"), list)
                    or "nuke-output-binding" not in identity.get("capabilities", [])
                    or "receiver-digest-binding" not in identity.get("capabilities", [])):
                raise ValueError("The local port is not a compatible Domino UPD service.")
            expected = sha256(os.path.normcase(str(root)).encode("utf-8")).hexdigest()
            if identity.get("workspace_fingerprint") != expected:
                raise ValueError("Nuke and the local service use different workspaces.")
            add("service", True, "Compatible local service and matching workspace; no run was created.")
        except Exception as exc:
            add("service", False, str(exc))
        finally:
            connection.close()
    return {"ready": all(check["status"] == "pass" for check in checks), "checks": checks}


class _RequirementsOverride:
    def __init__(self, node, path):
        self.node = node
        self.path = path

    def knob(self, name):
        if name == "domino_upd_requirements":
            return self
        return self.node.knob(name) if self.node is not None else None

    def value(self):
        return self.path


def diagnose(environment=None, *, probe=False, requirements_override=None):
    environment = dict(os.environ if environment is None else environment)
    try:
        if __package__:
            from .domino_upd_context import resolve_context
            from .domino_upd_studio import load_configuration, make_context_adapter, make_requirements_provider
        else:
            from domino_upd_context import resolve_context
            from domino_upd_studio import load_configuration, make_context_adapter, make_requirements_provider
        node, provider = None, None
        path = environment.get("DOMINO_UPD_STUDIO_CONFIG")
        if path:
            config = load_configuration(path)
            node, environment = make_context_adapter(config)(None, environment)
            provider = make_requirements_provider(config)
        if requirements_override is not None:
            node = _RequirementsOverride(node, requirements_override)
        context = resolve_context(node, environment, provider)
        return check_context(context, probe=probe)
    except Exception as exc:
        return {"ready": False, "checks": [{"name": "configuration", "status": "fail", "message": str(exc)}]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("workspace", "port", "requirements"):
        parser.add_argument("--" + option)
    parser.add_argument("--config")
    parser.add_argument("--probe", action="store_true", help="GET local service identity only; never start validation")
    args = parser.parse_args()
    environment = dict(os.environ)
    for option in ("workspace", "port", "requirements"):
        value = getattr(args, option)
        if value is not None:
            environment["DOMINO_UPD_" + option.upper()] = value
    if args.config is not None:
        environment["DOMINO_UPD_STUDIO_CONFIG"] = args.config
    result = diagnose(environment, probe=args.probe, requirements_override=args.requirements)
    print(json.dumps(result, indent=2))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
