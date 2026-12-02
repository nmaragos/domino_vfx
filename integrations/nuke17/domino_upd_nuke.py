"""Check a literal Write output using the running local Domino UPD service."""

from html import escape
from http.client import HTTPConnection
from importlib import import_module
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
from threading import Thread
import webbrowser


if __package__:
    from ..shared import domino_upd_client as _client
else:
    try:
        import domino_upd_client as _client
    except ModuleNotFoundError as exc:
        if exc.name != "domino_upd_client":
            raise
        source = Path(__file__).resolve().parent.parent / "shared" / "domino_upd_client.py"
        spec = spec_from_file_location("domino_upd_client", source)
        _client = module_from_spec(spec)
        spec.loader.exec_module(_client)


_STATUS = _client._STATUS
_local_path = _client._local_path
_relative = _client._relative
_sequence_path = _client._sequence_path
build_request = _client.build_request
infer_delivery = _client.infer_delivery
result_summary = _client.result_summary
_running = False
_CONTRACT_KNOB = "domino_upd_requirements"
_installed = False
_requirements_provider = None
_context_adapter = None
_context_knobs = set()
_output_adapters = {}
_last_results = {}
_attached_nodes = {}
_panel_contexts = {}
_panel_statuses = {}
_panels = {}
_checking_node = None


def _context(node):
    if __package__:
        from .domino_upd_context import resolve_context
    else:
        from domino_upd_context import resolve_context
    environment = dict(os.environ)
    if _context_adapter is not None:
        node, environment = _context_adapter(node, environment)
    return resolve_context(node, environment, provider=_requirements_provider)


def register_context_adapter(adapter, *, watched_knobs=()):
    """Translate studio knobs/environment to the canonical context inputs."""
    global _context_adapter, _context_knobs
    if adapter is not None and not callable(adapter):
        raise TypeError("A context adapter must be callable or None.")
    _context_adapter = adapter
    _context_knobs = set(watched_knobs)


def refresh_all_contexts():
    """Invalidate session results after explicit studio configuration changes."""
    for node in tuple(_attached_nodes.values()):
        try:
            refresh_node(node)
        except (RuntimeError, ValueError):
            pass


def register_requirements_provider(provider):
    """Supply callable(context) -> receiver contract path or None; no UI dependency."""
    global _requirements_provider
    if provider is not None and not callable(provider):
        raise TypeError("A requirements provider must be callable or None.")
    _requirements_provider = provider


def register_output_adapter(node_class, resolver):
    """Map a studio output node to its native Write node; context stays on the outer node."""
    if not isinstance(node_class, str) or not node_class or not callable(resolver):
        raise TypeError("Supply a node class name and a callable returning a Write node.")
    _output_adapters[node_class] = resolver


def _output_node(node):
    if node.Class() == "Write":
        return node
    resolver = _output_adapters.get(node.Class())
    if resolver is None:
        raise ValueError("Select a Write node or an output node with a registered Domino adapter.")
    output = resolver(node)
    if output is None or output.Class() != "Write":
        raise ValueError("The output adapter must return one native Write node.")
    return output


def submit_check(port, payload):
    return _client.submit_check(port, payload, connection_factory=HTTPConnection)


def _set_text(node, name, text):
    node[name].setValue(escape(str(text)).replace("\n", "<br>"))


def _set_status(node, title, detail="", *, state="ready"):
    _set_text(node, "domino_upd_result", title + ("\n" + detail if detail else ""))
    _panel_statuses[id(node)] = (state, title, detail)
    for panel in tuple(_panels.get(id(node), {}).values()):
        _present_status(node, panel)


def _present_status(node, panel):
    state, title, detail = _panel_statuses[id(node)]
    if state in ("result", "previous"):
        _, port, record = _last_results[id(node)]
        panel.show_result(port, record, previous_inputs=state == "previous")
    elif state == "activity":
        panel.widget.set_activity(title, detail)
    elif state == "error":
        panel.widget.set_error(title, detail)
    else:
        panel.clear_result()


def _forget_result(node):
    _last_results.pop(id(node), None)
    node["domino_upd_report"].setEnabled(False)
    for panel in tuple(_panels.get(id(node), {}).values()):
        panel.clear_result()


def _prepare(nuke, node):
    context = _context(node)
    if not context["requirements"]:
        raise ValueError("Choose receiver requirements or configure a requirements provider.")
    output_node = _output_node(node)
    if nuke.root().proxy() or len(nuke.views()) != 1:
        raise ValueError("Use a single-view script with proxy mode off.")
    if (output_node["frame_mode"].value().lower() != "expression"
            or output_node["frame"].value().strip() not in ("", "frame")):
        raise ValueError("Disable frame renumbering on the Write node.")
    write_path = output_node["file"].getText()
    payload, (binding, requirements_hash) = _client.prepare_request(
        context["workspace"], context["requirements"], write_path,
        normalize=_sequence_path, output_label="The Write output", path_label="Write",
    )
    payload["requirements_sha256"] = requirements_hash
    signature = (binding, context["port"], requirements_hash)
    return context, payload, signature


def refresh_node(node=None):
    import nuke
    node = node or nuke.thisNode()
    _forget_result(node)
    panel_context = {"node_name": node.name()}
    try:
        panel_context["output_pattern"] = _output_node(node)["file"].getText()
        context = _context(node)
        panel_context.update(context)
        identity = " / ".join(context[key] for key in ("project", "shot", "task") if context[key])
        _set_text(node, "domino_upd_context", identity or "Shot context not supplied")
        contract = context["requirements"]
        source = {"node_override": "per-Write override", "node_default": "node default",
                  "provider": "receiver requirements resolver", "environment": "configured contract"}.get(
                      context["requirements_source"], "not supplied")
        _set_text(node, "domino_upd_active_requirements", (
            f"{contract}\nSource: {source}" if contract else "No receiver requirements resolved"))
    except Exception as exc:
        contract = None
        context_error = str(exc)
        _set_text(node, "domino_upd_context", "Context could not be resolved")
        _set_text(node, "domino_upd_active_requirements", "No valid receiver requirements resolved")
    else:
        context_error = None
    _panel_contexts[id(node)] = panel_context
    for panel in tuple(_panels.get(id(node), {}).values()):
        panel.set_context(panel_context)
    if _checking_node is node:
        _set_status(node, "Checking rendered files…", "You can continue working in Nuke.", state="activity")
    elif context_error:
        _set_status(node, "Setup needed", context_error, state="error")
    elif not contract:
        _set_status(node, "Receiver requirements needed", "Choose a requirements JSON file for this Write node.",
                    state="error")
    else:
        _set_status(node, "Ready to check", "No check has been run for these inputs in this session.")


def choose_requirements(node):
    import nuke
    context = _panel_contexts.get(id(node), {})
    default = context.get("requirements") or context.get("workspace") or ""
    selected = nuke.getFilename("Choose receiver requirements", "*.json", default)
    if selected:
        node[_CONTRACT_KNOB].setValue(selected)
        refresh_node(node)


def use_resolved_requirements(node=None):
    import nuke
    node = node or nuke.thisNode()
    node[_CONTRACT_KNOB].setValue("")
    refresh_node(node)


def diagnose_node(node=None):
    import nuke
    node = node or nuke.thisNode()
    if __package__:
        from .domino_upd_diagnostics import check_context
    else:
        from domino_upd_diagnostics import check_context
    try:
        result = check_context(_context(node))
        text = "\n".join(f"{item['name']}: {item['message']}" for item in result["checks"])
        if result["ready"]:
            _prepare(nuke, node)
            text += "\nOutput matches the receiver pattern. No validation was run."
    except Exception as exc:
        text = str(exc)
    _set_text(node, "domino_upd_setup", text)
    return text


def open_report(node=None):
    import nuke
    node = node or nuke.thisNode()
    saved = _last_results.get(id(node))
    if saved is None:
        return
    _, port, record = saved
    webbrowser.open(f"http://127.0.0.1:{port}/?run={record['id']}")


def _finish(nuke, node, port, signature, record, error):
    global _running, _checking_node
    _running = False
    _checking_node = None
    if _attached_nodes.get(id(node)) is not node:
        return
    try:
        node["domino_upd_check"].setEnabled(True)
        if error is not None:
            _set_status(node, "Check could not complete", error, state="error")
            return
        try:
            current_signature = _prepare(nuke, node)[2]
        except Exception:
            current_signature = None
        status = _STATUS[record["report"]["status"]]
        summary = result_summary(record["report"])
        previous_inputs = signature != current_signature
        if previous_inputs:
            status = "Previous inputs: " + status
            summary += "\nInputs changed during the check. Check again for the current output."
        _last_results[id(node)] = (node, port, record)
        node["domino_upd_report"].setEnabled(True)
        _set_status(node, status, summary, state="previous" if previous_inputs else "result")
    except (ValueError, RuntimeError):
        # The artist may have deleted the node or closed the script while checking.
        pass


def _check_in_background(nuke, node, port, payload, signature):
    try:
        record = submit_check(port, payload)
    except Exception as exc:
        nuke.executeInMainThread(_finish, args=(nuke, node, port, signature, None, str(exc)))
    else:
        nuke.executeInMainThread(_finish, args=(nuke, node, port, signature, record, None))


def check_node(node=None):
    import nuke
    global _running, _checking_node
    node = node or nuke.thisNode()
    if _running:
        if _checking_node is not node:
            _set_status(node, "A check is already running", "Wait for it to finish before starting another check.",
                        state="error")
        return
    _forget_result(node)
    try:
        context, payload, signature = _prepare(nuke, node)
        refresh_node(node)
    except Exception as exc:
        _set_status(node, "Check needs attention", str(exc), state="error")
        return
    _running = True
    _checking_node = node
    node["domino_upd_check"].setEnabled(False)
    _set_status(node, "Checking rendered files…", "You can continue working in Nuke.", state="activity")
    try:
        Thread(target=_check_in_background, args=(nuke, node, context["port"], payload, signature), daemon=True).start()
    except RuntimeError as exc:
        _running = False
        _checking_node = None
        node["domino_upd_check"].setEnabled(True)
        _set_status(node, "Check could not start", str(exc), state="error")


def _command(action):
    return f"import importlib, nuke\nimportlib.import_module({__name__!r}).{action}(nuke.thisNode())"


def make_panel_knob(node):
    """Entry point evaluated by Nuke for the serialized PyCustom_Knob."""
    if __package__:
        from .domino_upd_nuke_ui import NukePanelKnob
    else:
        from domino_upd_nuke_ui import NukePanelKnob
    return NukePanelKnob(node, backend=import_module(__name__))


def _bind_panel(node, controller):
    if id(node) not in _panel_contexts:
        refresh_node(node)
    key = id(controller.widget)
    _panels.setdefault(id(node), {})[key] = controller
    controller.widget.destroyed.connect(lambda *_: _unbind_panel(node, key))
    controller.set_context(_panel_contexts[id(node)])
    _present_status(node, controller)


def _unbind_panel(node, key):
    controllers = _panels.get(id(node), {})
    controller = controllers.pop(key, None)
    if controller is not None:
        controller.release_widget()
    if not controllers:
        _panels.pop(id(node), None)


def _remove_node():
    import nuke
    node_id = id(nuke.thisNode())
    for controller in _panels.pop(node_id, {}).values():
        controller.release_widget()
    _panel_statuses.pop(node_id, None)
    _panel_contexts.pop(node_id, None)
    _last_results.pop(node_id, None)
    _attached_nodes.pop(node_id, None)


def _attach_hidden_knobs(nuke, node):
    def ensure(factory, name):
        knob = node.knob(name)
        if knob is None:
            knob = factory(name, "")
            knob.setVisible(False)
            node.addKnob(knob)
        else:
            knob.setVisible(False)
        return knob

    ensure(nuke.File_Knob, _CONTRACT_KNOB)
    for name in ("context", "active_requirements", "result", "setup"):
        ensure(nuke.Text_Knob, "domino_upd_" + name).setFlag(nuke.DO_NOT_WRITE)
    for name, action in (("check", "check_node"), ("report", "open_report"),
                         ("refresh", "refresh_node"), ("reset", "use_resolved_requirements"),
                         ("diagnose", "diagnose_node")):
        ensure(nuke.PyScript_Knob, "domino_upd_" + name).setValue(_command(action))


def attach_to_node(node=None):
    """Attach one Qt view while retaining saved requirements and backend knobs."""
    import nuke
    node = node or nuke.thisNode()
    _output_node(node)
    known = _attached_nodes.get(id(node)) is node
    _attached_nodes[id(node)] = node
    tab = node.knob("domino_upd_tab")
    if tab is None:
        node.addKnob(nuke.Tab_Knob("domino_upd_tab", "Domino UPD"))
    _attach_hidden_knobs(nuke, node)
    if not known:
        node["domino_upd_check"].setEnabled(True)
        refresh_node(node)
    command = (
        f"__import__('importlib').import_module({__name__!r})."
        "make_panel_knob(__import__('nuke').thisNode())"
    )
    panel = node.knob("domino_upd_panel")
    if panel is not None:
        if panel.value() != command:
            panel.setCommand(command)
        return

    # Nuke appends user knobs. Keep the new view adjacent to its tab even if a
    # studio has added tabs since the older Domino UPD controls were saved.
    if tab is not None:
        for name in ("domino_upd_settings_end", "domino_upd_settings", "domino_upd_help"):
            obsolete = node.knob(name)
            if obsolete is not None:
                node.removeKnob(obsolete)
        node.removeKnob(tab)
        node.addKnob(nuke.Tab_Knob("domino_upd_tab", "Domino UPD"))
    panel = nuke.PyCustom_Knob("domino_upd_panel", "", command)
    panel.setFlag(nuke.STARTLINE)
    node.addKnob(panel)


def check_selected_write():
    import nuke
    selected = nuke.selectedNodes()
    if len(selected) != 1:
        nuke.message("Select exactly one Write or registered studio output node.")
        return
    try:
        attach_to_node(selected[0])
    except Exception as exc:
        nuke.message(str(exc))
        return
    nuke.show(selected[0])


def _refresh_existing(reset_results=True):
    import nuke
    if reset_results:
        _last_results.clear()
        _attached_nodes.clear()
        _panel_contexts.clear()
        _panel_statuses.clear()
    for node in nuke.allNodes(recurseGroups=True):
        if node.Class() == "Write" or node.knob("domino_upd_tab") is not None:
            try:
                attach_to_node(node)
            except Exception as exc:
                if node.knob("domino_upd_result") is not None:
                    _forget_result(node)
                    _set_status(node, "Setup needed", str(exc), state="error")


def _knob_changed():
    import nuke
    node = nuke.thisNode()
    if nuke.thisKnob().name() in _context_knobs or nuke.thisKnob().name() in (_CONTRACT_KNOB, "name", "file", "frame", "frame_mode",
                                  "domino_upd_project", "domino_upd_shot", "domino_upd_task",
                                  "domino_upd_default_requirements"):
        for owner in tuple(_attached_nodes.values()):
            try:
                if owner is node or _output_node(owner) is node:
                    refresh_node(owner)
            except (RuntimeError, ValueError):
                pass


def install():
    import nuke
    global _installed
    if not _installed:
        nuke.menu("Nuke").addCommand("Domino UPD/Show check tab on selected output", check_selected_write)
        nuke.addOnUserCreate(attach_to_node, nodeClass="Write")
        nuke.addOnScriptLoad(_refresh_existing)
        nuke.addKnobChanged(_knob_changed)
        nuke.addOnDestroy(_remove_node)
        _installed = True
    _refresh_existing(reset_results=False)
