"""Read-only Houdini delivery preparation with explicit USD product binding."""

from dataclasses import dataclass
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
from threading import Lock

if __package__:
    from ..shared import domino_upd_client as client
    from . import domino_upd_usd as usd
else:
    try:
        import domino_upd_client as client
    except ModuleNotFoundError:
        source = Path(__file__).resolve().parent.parent / "shared/domino_upd_client.py"
        spec = importlib.util.spec_from_file_location("domino_upd_client", source)
        client = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(client)
    import domino_upd_usd as usd

_provider = None
_stage_adapters = {}
_panel = None
_panel_pending = False
_panel_lock = Lock()


@dataclass(frozen=True)
class UsdSource:
    stage_at_frame: object
    settings_path: str | None = None
    output_override: object = None
    expand: object = None
    kind: str = "usd_lop"
    label: str = ""
    strict_override: bool = False
    render_pass_path: object = None


def register_requirements_provider(provider):
    global _provider
    if provider is not None and not callable(provider):
        raise TypeError("Supply a receiver requirements resolver or None.")
    _provider = provider


def register_stage_adapter(node_type, resolver):
    """Register callable(node, hou) -> UsdSource for a studio USD render entry point."""
    if not isinstance(node_type, str) or not node_type or not callable(resolver):
        raise TypeError("Supply a Houdini node type and USD source resolver.")
    _stage_adapters[node_type] = resolver


def _metadata(node, name):
    if node is None:
        return None
    value = node.userData(name)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{name} must be text.")
    if value is None or not value.strip():
        parm = node.parm(name)
        value = parm.evalAsString() if parm is not None else None
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{name} must be text.")
    return value.strip() if value and value.strip() else None


def resolve_context(node=None, environment=None, *, product_path=None, requirements=None):
    environment = dict(os.environ if environment is None else environment)
    if requirements is not None and not isinstance(requirements, str):
        raise ValueError("The explicit receiver contract must be a path string.")
    workspace = environment.get("DOMINO_UPD_WORKSPACE")
    if not isinstance(workspace, str) or not Path(workspace).is_absolute() or ".." in Path(workspace).parts:
        raise ValueError("Set DOMINO_UPD_WORKSPACE to the local service's absolute workspace.")
    port = environment.get("DOMINO_UPD_PORT", "8765")
    if not isinstance(port, str) or not port.isascii() or not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise ValueError("Set DOMINO_UPD_PORT to a local port from 1 to 65535.")
    product_path = product_path or _metadata(node, "domino_upd_usd_product")
    context = {"workspace": workspace, "port": int(port), "usd_product": product_path}
    for field in ("project", "shot", "task"):
        context[field] = _metadata(node, "domino_upd_" + field) or environment.get("DOMINO_UPD_" + field.upper())
        if context[field] is not None and not isinstance(context[field], str):
            raise ValueError(f"{field} context must be text.")
        if context[field] is not None:
            context[field] = context[field].strip() or None
    contract, source = requirements, "panel override"
    if not contract and product_path:
        raw = node.userData("domino_upd_product_requirements") if node is not None else None
        if raw:
            entries = json.loads(raw)
            if not isinstance(entries, dict):
                raise ValueError("Product requirements metadata must be a JSON object.")
            contract = entries.get(product_path)
            if product_path in entries and (not isinstance(contract, str) or not contract.strip()):
                raise ValueError("The product override must name a receiver contract.")
            source = "product override"
    if not contract:
        contract, source = _metadata(node, "domino_upd_requirements"), "node override"
    if not contract:
        contract, source = _metadata(node, "domino_upd_default_requirements"), "node default"
    if not contract and _provider is not None:
        contract, source = _provider(dict(context)), "receiver resolver"
        if contract is not None and (not isinstance(contract, str) or not contract.strip()):
            raise ValueError("The receiver resolver returned an invalid contract path.")
    if not contract:
        contract, source = environment.get("DOMINO_UPD_REQUIREMENTS"), "configured contract"
    if contract is not None and (not isinstance(contract, str) or not contract.strip()):
        raise ValueError("The selected receiver contract must be a nonempty path.")
    context.update(requirements=contract, requirements_source=source if contract else None)
    return context


def remember_requirements(node, path, product_path=None):
    if node is None:
        return
    if product_path:
        raw = node.userData("domino_upd_product_requirements")
        entries = json.loads(raw) if raw else {}
        if not isinstance(entries, dict):
            raise ValueError("Product requirements metadata must be a JSON object.")
        if path:
            entries[product_path] = path
        else:
            entries.pop(product_path, None)
        node.setUserData("domino_upd_product_requirements", json.dumps(entries, sort_keys=True))
    else:
        node.setUserData("domino_upd_requirements", path or "")


def read_receiver(context):
    root = Path(context["workspace"]).resolve(strict=True)
    if not context["requirements"]:
        raise ValueError("Choose receiver requirements or configure a receiver resolver.")
    selected = Path(context["requirements"])
    if not selected.is_absolute() or ".." in selected.parts:
        raise ValueError("Choose an absolute receiver JSON inside the workspace.")
    contract = selected.resolve(strict=True)
    if not contract.is_relative_to(root) or contract.suffix.lower() != ".json":
        raise ValueError("Receiver requirements must resolve inside the configured workspace.")
    raw = contract.read_bytes()
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate receiver field: " + key)
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=unique)
    if (not isinstance(value, dict) or value.get("contract_version") != "0.2"
            or not isinstance(value.get("sequences"), list) or len(value["sequences"]) != 1):
        raise ValueError("Choose a 0.2 contract with one EXR sequence.")
    sequence = value["sequences"][0]
    if not isinstance(sequence, dict):
        raise ValueError("Receiver sequence must be an object.")
    first, last = sequence.get("first_frame"), sequence.get("last_frame")
    pattern = sequence.get("pattern")
    if (type(first) is not int or type(last) is not int or not 0 <= first <= last < 10000
            or last - first >= 10000 or sequence.get("padding") != 4
            or not isinstance(pattern, str) or pattern.count("{frame}") != 1
            or not pattern.lower().endswith(".exr") or "\\" in pattern or "{frame}" not in pattern.split("/")[-1]
            or any(part in ("", ".", "..") for part in pattern.split("/"))
            or PurePosixPath(pattern).is_absolute()):
        raise ValueError("Use a relative EXR receiver pattern, four-digit padding and a bounded inclusive range.")
    return root, contract, sequence, sha256(raw).hexdigest()


def expand_output(hou, raw, frame):
    # $N is a render ordinal, not a receiver frame; no render job is executed here.
    if re.search(r"\$(?:\{)?N\d*\b|<N\d*>", raw):
        raise ValueError("Render-ordinal output tokens need a studio adapter with the actual render job context.")
    if "`" in raw:
        raise ValueError("Unevaluated HScript output expressions need a studio adapter.")
    expander = getattr(getattr(hou, "text", None), "expandHuskFilePath", None)
    if expander is None:
        raise ValueError("This Houdini version lacks hou.text.expandHuskFilePath; provide a studio output adapter.")
    return expander(raw, frame_start=frame, frame_inc=1.0, frame_idx=0)


def _parameter(node, label):
    matches = [parm for parm in node.parms() if parm.parmTemplate().label() == label]
    if len(matches) > 1:
        raise ValueError(f"Ambiguous parameter label {label}; register a studio USD adapter.")
    return matches[0] if matches else None


def _concrete_settings(value):
    if value and (not value.startswith("/") or any(char in value for char in "*?[]{} ")):
        raise ValueError("Select one concrete RenderSettings prim; patterns need a studio adapter.")
    return value or None


def usd_source(node, hou, *, lop_path="", usd_file="", settings_path="", output_override="", render_pass_path=""):
    if node is not None and node.type().name() in _stage_adapters:
        source = _stage_adapters[node.type().name()](node, hou)
        if not isinstance(source, UsdSource):
            raise ValueError("The studio USD adapter must return UsdSource.")
        return source
    settings = _concrete_settings(settings_path)
    selected_pass = _concrete_settings(render_pass_path)
    override = output_override or None
    kind = "usd_lop"
    is_rop = node is not None and not callable(getattr(node, "stage", None))
    if is_rop:
        render_pass = _parameter(node, "Render Pass")
        if render_pass is not None:
            def pass_at_frame(frame):
                value = _concrete_settings(render_pass.evalAsStringAtFrame(frame).strip())
                if render_pass_path and value != render_pass_path:
                    raise ValueError("The selected RenderPass differs from the ROP at this frame.")
                return value
            selected_pass = pass_at_frame
        setting_parm = _parameter(node, "Render Settings")
        if setting_parm is not None:
            configured = _concrete_settings(setting_parm.evalAsString().strip())
            if settings and configured and settings != configured:
                raise ValueError("The chosen RenderSettings differ from the selected ROP. Use its effective settings.")
            def settings_at_frame(frame):
                value = _concrete_settings(setting_parm.evalAsStringAtFrame(frame).strip())
                if settings_path and not value:
                    raise ValueError("The ROP uses default settings. Clear the panel settings path to follow its effective default.")
                if settings_path and settings_path != value:
                    raise ValueError("The selected RenderSettings differ from the ROP at this frame.")
                return settings_path or value
            settings = settings_at_frame
        output = _parameter(node, "Override Output Image")
        if output is not None:
            manual = override
            def effective_override(frame):
                configured = output.evalAsStringAtFrame(frame).strip() or None
                if manual and (not configured or expand_output(hou, manual, frame) != expand_output(hou, configured, frame)):
                    raise ValueError("The panel image override differs from the selected ROP's effective override.")
                return configured
            override = effective_override
        lop_parm = _parameter(node, "LOP Path")
        configured_lop = lop_parm.evalAsString().strip() if lop_parm is not None else ""
        if lop_path and configured_lop and lop_path != configured_lop:
            raise ValueError("The selected LOP source differs from the ROP's effective source.")
        lop_path = lop_path or configured_lop
        existing = _parameter(node, "Render Existing File")
        if existing is not None and existing.eval() and not usd_file:
            raise ValueError("The ROP renders an existing USD file. Select that effective USD file explicitly.")
        kind = "usd_rop"
    if usd_file:
        from pxr import Usd
        path = Path(usd_file)
        if not path.is_absolute() or not path.is_file() or path.suffix.lower() not in (".usd", ".usda", ".usdc"):
            raise ValueError("Choose an existing absolute USD stage file.")
        stage = Usd.Stage.Open(str(path), load=Usd.Stage.LoadNone)
        if stage is None:
            raise ValueError("Could not compose the selected USD stage.")
        return UsdSource(lambda frame: stage, settings, override,
                         lambda raw, frame: expand_output(hou, raw, frame), "usd_file", str(path), is_rop, selected_pass)
    lop = hou.node(lop_path) if lop_path else node
    if lop is None or not callable(getattr(lop, "stage", None)):
        raise ValueError("Select a LOP stage node or supply its exact path. USD export filenames are not image outputs.")
    def stage_at_frame(frame):
        if is_rop and not lop_path:
            raise ValueError("Specify the effective LOP source for the ROP.")
        if is_rop and lop_parm is not None and configured_lop:
            if lop_parm.evalAsStringAtFrame(frame).strip() != configured_lop:
                raise ValueError("The ROP's LOP source changes across frames; a studio adapter is required.")
        stage = lop.stage(frame=frame, apply_viewport_overrides=False, ignore_errors=False)
        if stage is None:
            raise ValueError("The LOP did not produce a stage.")
        if abs(stage.GetTimeCodesPerSecond() - hou.fps()) > 1e-6:
            raise ValueError("USD timeCodesPerSecond differs from Houdini FPS; a studio time-mapping adapter is required.")
        return stage
    return UsdSource(stage_at_frame, settings, override,
                     lambda raw, frame: expand_output(hou, raw, frame), kind, lop.path(), is_rop, selected_pass)


def source_selection(source, stage, frame):
    settings = source.settings_path(frame) if callable(source.settings_path) else source.settings_path
    render_pass = source.render_pass_path(frame) if callable(source.render_pass_path) else source.render_pass_path
    if render_pass:
        settings = usd.resolve_pass_settings(stage, pass_path=render_pass, settings_path=settings, frame=frame)
    return settings, render_pass or ""


def iter_prepare(context, *, source=None, product_path=None, explicit_pattern=None, expand=None, node_path=""):
    product_path = product_path or context.get("usd_product")
    root, contract, sequence, digest = read_receiver(context)
    frames = range(sequence["first_frame"], sequence["last_frame"] + 1)
    outputs, delivery, membership = [], None, None
    effective_settings = effective_product = ""
    effective_pass = ""
    used_override = False
    for index, frame in enumerate(frames):
        if source is not None:
            stage = source.stage_at_frame(frame)
            settings, effective_pass = source_selection(source, stage, frame)
            current = (usd.product_membership(stage, settings_path=settings, frame=frame), effective_pass)
            if membership is not None and current != membership:
                raise ValueError("USD render settings/products changed across the receiver frame range.")
            membership = current
            override = source.output_override(frame) if callable(source.output_override) else source.output_override
            if override and source.strict_override and len(current[0][1]) != 1:
                raise ValueError("The ROP output override has multiple products; provide an effective studio product mapping.")
            used_override = used_override or bool(override)
            if product_path is None:
                raster = [path for path, kind in current[0][1] if kind == "raster"]
                if len(raster) != 1:
                    raise ValueError("Select exactly one USD raster product and its receiver contract.")
                product_path = raster[0]
            selected = usd.resolve_products(stage, settings_path=settings, frame=frame,
                                            product_path=product_path, override=override, expand=source.expand)
            product = selected[0]
            actual = product.output_path
            effective_settings, effective_product = product.settings_path, product.product_path
        else:
            if not explicit_pattern or expand is None:
                raise ValueError("Supply an explicit image sequence and frame-expansion function.")
            actual = expand(explicit_pattern, frame)
        path = Path(str(actual))
        if not path.is_absolute() or ".." in path.parts or any(char in str(path) for char in "$%{}<>#`"):
            raise ValueError(f"Frame {frame} did not resolve to one absolute literal image path.")
        path = path.resolve(strict=False)
        relative = Path(*PurePosixPath(sequence["pattern"].replace("{frame}", f"{frame:04d}")).parts)
        if delivery is None:
            if len(path.parts) <= len(relative.parts) or Path(*path.parts[-len(relative.parts):]) != relative:
                raise ValueError("Effective USD/image output does not match the full receiver sequence pattern.")
            delivery = path.parents[len(relative.parts)-1].resolve(strict=True)
            if not delivery.is_relative_to(root):
                raise ValueError("Effective image output resolves outside the configured workspace.")
        if path != (delivery / relative).resolve(strict=False):
            raise ValueError(f"Frame {frame} changes filename, padding or folder outside the receiver sequence.")
        outputs.append(str(path))
        yield "progress", {"frame": frame, "index": index + 1, "total": len(frames)}
    canonical = delivery / Path(*PurePosixPath(sequence["pattern"]).parts)
    payload, signature = client.prepare_request(str(root), str(contract), str(canonical))
    if signature[1] != digest:
        raise ValueError("Receiver requirements changed during USD preparation. Refresh and check again.")
    provenance = {"host": "houdini", "source_kind": source.kind if source else "explicit", "node_path": node_path,
                  "stage_source": source.label if source else "", "settings_path": effective_settings,
                  "product_path": effective_product, "evaluated_frames": len(outputs),
                  "output_paths_sha256": sha256(json.dumps(outputs, separators=(",", ":")).encode()).hexdigest(),
                  "output_override": used_override}
    if effective_pass:
        provenance["render_pass_path"] = effective_pass
    payload.update(integration_context=provenance, requirements_sha256=digest)
    yield "ready", {"payload": payload, "signature": (signature, context["port"]), "context": context}


def prepare_request(context, **options):
    prepared = None
    for kind, value in iter_prepare(context, **options):
        if kind == "ready":
            prepared = value
    return prepared


def _show_panel_on_ui_thread():
    """Called only by Houdini's main-loop dispatcher, never the console caller."""
    global _panel, _panel_pending
    try:
        if __package__:
            from .domino_upd_houdini_ui import create_panel
        else:
            from domino_upd_houdini_ui import create_panel
        if _panel is None:
            _panel = create_panel()
        else:
            _panel.sync_selection()
        _panel.show()
        _panel.raise_()
    finally:
        with _panel_lock:
            _panel_pending = False


def show_panel():
    """Schedule a modeless panel without creating Qt objects in the caller thread."""
    import hou
    if not hou.isUIAvailable():
        raise RuntimeError("The Domino UPD panel requires a graphical Houdini session.")
    import hdefereval
    global _panel_pending
    with _panel_lock:
        if _panel_pending:
            return
        _panel_pending = True
    try:
        hdefereval.executeDeferred(_show_panel_on_ui_thread)
    except Exception:
        with _panel_lock:
            _panel_pending = False
        raise
