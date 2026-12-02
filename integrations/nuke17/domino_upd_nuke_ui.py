"""Connect the shared delivery widget to Nuke's custom Write knob."""

from functools import cache
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Thread


@cache
def _panel_class():
    try:
        if __package__:
            from ..shared.domino_upd_widgets import DeliveryPanel
        else:
            try:
                from domino_upd_widgets import DeliveryPanel
            except ModuleNotFoundError as exc:
                if exc.name != "domino_upd_widgets":
                    raise
                source = Path(__file__).resolve().parent.parent / "shared" / "domino_upd_widgets.py"
                if not source.is_file():
                    raise ImportError("Reinstall the full Domino UPD Nuke bundle to restore its delivery panel.") from exc
                spec = spec_from_file_location("domino_upd_widgets", source)
                widgets = module_from_spec(spec)
                spec.loader.exec_module(widgets)
                DeliveryPanel = widgets.DeliveryPanel
    except ImportError as exc:
        if (exc.name or "").startswith(("PySide6", "shiboken6")):
            raise RuntimeError("The Domino UPD panel requires Nuke 17's bundled PySide6. Repair the Nuke installation and restart.") from exc
        raise
    return DeliveryPanel


class NukePanelKnob:
    """Factory object whose makeUI method is called by Nuke on its UI thread."""

    def __init__(self, node, *, backend):
        self.node = node
        self.backend = backend

    def makeUI(self):
        widget = _panel_class()(host_label="Nuke")
        controller = _PanelBinding(self.node, self.backend, widget)
        self.backend._bind_panel(self.node, controller)
        return widget


class _PanelBinding:
    def __init__(self, node, backend, widget):
        self.node = node
        self.backend = backend
        self.widget = widget
        self._run = None
        self._request = None
        self._fetching = False
        widget.check_requested.connect(lambda: self.backend.check_node(self.node))
        widget.report_requested.connect(lambda: self.backend.open_report(self.node))
        widget.refresh_requested.connect(lambda: self.backend.refresh_node(self.node))
        widget.requirements_requested.connect(lambda: self.backend.choose_requirements(self.node))
        widget.defaults_requested.connect(lambda: self.backend.use_resolved_requirements(self.node))
        widget.frame_selected.connect(self._select_frame)
        self._setup_output = self._add_setup_controls()

    def _add_setup_controls(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QLabel, QPushButton

        output = QLabel()
        output.setObjectName("secondary")
        output.setTextFormat(Qt.PlainText)
        output.setWordWrap(True)
        output.setTextInteractionFlags(Qt.TextSelectableByMouse)
        output.hide()
        check = QPushButton("Check setup")

        def diagnose():
            output.setText(self.backend.diagnose_node(self.node))
            output.show()

        check.clicked.connect(diagnose)
        self.widget.source_layout.addWidget(check, 0, Qt.AlignLeft)
        self.widget.source_layout.addWidget(output)
        return output

    def set_context(self, context):
        self.widget.set_context(context)
        self._setup_output.clear()
        self._setup_output.hide()

    def clear_result(self):
        self._run = None
        self._request = None
        self.widget.set_result(None)

    def release_widget(self):
        self._run = None
        self._request = None
        self.widget = None

    def show_result(self, port, record, *, previous_inputs=False):
        self._run = None if previous_inputs else (port, record["id"])
        self._request = None
        self.widget.set_result(record)
        if previous_inputs:
            self.widget.set_result_notice("Previous inputs", "Inputs changed during the check. Check again for the current output.")
        elif self.widget.selected_frame is not None:
            self._select_frame(self.widget.selected_frame)

    def _select_frame(self, frame):
        if self._run is None:
            return
        port, run_id = self._run
        self._request = (port, run_id, frame)
        self.widget.set_frame_evidence({"frame": frame, "loading": True})
        if not self._fetching:
            self._start_preview()

    def _start_preview(self):
        import nuke
        request = self._request
        self._fetching = True
        try:
            Thread(target=self._fetch_preview, args=(nuke, request), daemon=True).start()
        except RuntimeError as exc:
            self._finish_preview(request, {"frame": request[2], "preview_error": str(exc)})

    def _fetch_preview(self, nuke, request):
        # Run the HTTP request in a worker. The completion callback owns all
        # access to widgets and to the mutable request state.
        try:
            evidence = self.backend._client.fetch_frame_preview(*request)
        except (OSError, ValueError) as exc:
            evidence = {"frame": request[2], "preview_error": str(exc)}
        nuke.executeInMainThread(self._finish_preview, args=(request, evidence))

    def _finish_preview(self, request, evidence):
        self._fetching = False
        if self.widget is None or self._request is None:
            return
        if request is self._request:
            self._request = None
            self.widget.set_frame_evidence(evidence)
        else:
            self._start_preview()
