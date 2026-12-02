"""Modeless host UI. USD/HOM calls stay on the UI thread; HTTP runs in workers."""

from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import webbrowser


LIVE_STAGE = 0
STAGE_FILE = 1
EXR_SEQUENCE = 2


def _submit(client, prepared, results):
    try:
        context = prepared["context"]
        client.probe_service(context["port"], context["workspace"], capability="usd-product-provenance")
        results.put((client.submit_check(context["port"], prepared["payload"]), None))
    except Exception as exc:
        results.put((None, str(exc)))


def _load_preview(client, request, results):
    port, run_id, frame = request
    try:
        evidence = client.fetch_frame_preview(port, run_id, frame)
    except Exception as exc:
        evidence = {"run_id": run_id, "frame": frame, "preview_error": str(exc)}
    results.put((request, evidence))


def _delivery_panel():
    if __package__:
        from ..shared.domino_upd_widgets import DeliveryPanel
    else:
        try:
            from domino_upd_widgets import DeliveryPanel
        except ModuleNotFoundError as exc:
            if exc.name != "domino_upd_widgets":
                raise
            source = Path(__file__).resolve().parent.parent / "shared/domino_upd_widgets.py"
            spec = spec_from_file_location("domino_upd_widgets", source)
            module = module_from_spec(spec)
            spec.loader.exec_module(module)
            DeliveryPanel = module.DeliveryPanel
    return DeliveryPanel


def create_panel():
    import hou
    try:
        from PySide6 import QtCore, QtWidgets
    except ImportError:
        from PySide2 import QtCore, QtWidgets
    if __package__:
        from . import domino_upd_houdini as core
    else:
        import domino_upd_houdini as core

    class CheckPanel(QtWidgets.QDialog):
        def __init__(self):
            super().__init__(hou.qt.mainWindow())
            self.setWindowTitle("Domino UPD • Delivery check")
            self.node = None
            self.selection_valid = False
            self.iterator = None
            self.prepared = self.record = None
            self.busy = False
            self.results = Queue()
            self.preview_results = Queue()
            self.preview_requested = self.preview_active = None
            self.local_requirements = {}
            self.product = ""
            self.product_required = False
            self.context = {}

            self.timer = QtCore.QTimer(self)
            self.timer.timeout.connect(self.tick)
            self.preview_timer = QtCore.QTimer(self)
            self.preview_timer.setInterval(40)
            self.preview_timer.timeout.connect(self.poll_preview)

            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            scroll = QtWidgets.QScrollArea()
            scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            scroll.setWidgetResizable(True)
            self.delivery = _delivery_panel()(host_label="Houdini")
            scroll.setWidget(self.delivery)
            layout.addWidget(scroll)
            self.delivery.check_requested.connect(self.start_check)
            self.delivery.cancel_requested.connect(self.stop_preparation)
            self.delivery.report_requested.connect(self.open_report)
            self.delivery.refresh_requested.connect(self.use_selection)
            self.delivery.requirements_requested.connect(self.choose_requirements)
            self.delivery.defaults_requested.connect(self.reset_requirements)
            self.delivery.product_selected.connect(self.product_changed)
            self.delivery.frame_selected.connect(self.request_preview)

            self.build_source_controls()
            self.use_selection()
            height = 650 if self.delivery.source_toggle.isChecked() else 480
            self.resize(self.size_for_display(940, height))
            self.delivery.settings_requested.connect(self.expand_source_setup)

        def size_for_display(self, width, height):
            screen = self.screen()
            if screen is not None:
                area = screen.availableGeometry()
                width = min(width, area.width() - 24)
                height = min(height, area.height() - 56)
            return QtCore.QSize(width, height)

        def grow_for_content(self, height):
            target_height = self.size_for_display(self.width(), height).height()
            if self.height() >= target_height:
                return
            self.resize(self.width(), target_height)
            screen = self.screen()
            if self.isVisible() and screen is not None:
                overhang = self.frameGeometry().bottom() - screen.availableGeometry().bottom()
                if overhang > 0:
                    self.move(self.x(), self.y() - overhang)

        def expand_source_setup(self):
            self.grow_for_content(650)

        def build_source_controls(self):
            self.source_controls = QtWidgets.QWidget()
            form = QtWidgets.QFormLayout(self.source_controls)
            form.setContentsMargins(0, 0, 0, 0)
            self.delivery.source_layout.addWidget(self.source_controls)

            self.mode = QtWidgets.QComboBox()
            self.mode.addItems(["Solaris node", "USD stage file", "Explicit EXR sequence"])
            form.addRow("Source type", self.mode)

            self.source_path = QtWidgets.QLineEdit()
            self.stage_browse = QtWidgets.QPushButton("Browse…")
            self.stage_browse.clicked.connect(self.choose_stage)
            source_row = QtWidgets.QWidget()
            source_layout = QtWidgets.QHBoxLayout(source_row)
            source_layout.setContentsMargins(0, 0, 0, 0)
            source_layout.addWidget(self.source_path)
            source_layout.addWidget(self.stage_browse)
            self.source_label = QtWidgets.QLabel()
            form.addRow(self.source_label, source_row)

            self.settings = QtWidgets.QLineEdit()
            self.settings.setPlaceholderText("Effective RenderSettings")
            form.addRow("Render settings", self.settings)
            self.render_pass = QtWidgets.QLineEdit()
            self.render_pass.setPlaceholderText("Optional same-stage RenderPass path")
            form.addRow("Render pass", self.render_pass)
            self.discover = QtWidgets.QPushButton("Read USD products")
            self.discover.clicked.connect(self.read_products)
            form.addRow("", self.discover)
            self.usd_fields = (source_row, self.settings, self.render_pass, self.discover)
            self.usd_labels = tuple(
                label for field in self.usd_fields if (label := form.labelForField(field)) is not None
            )

            self.output = QtWidgets.QLineEdit()
            self.output_label = QtWidgets.QLabel()
            form.addRow(self.output_label, self.output)
            self.requirements = QtWidgets.QLineEdit()
            self.requirements.setPlaceholderText("Absolute path to a receiver JSON in this workspace")
            form.addRow("Receiver contract", self.requirements)

            self.mode.currentIndexChanged.connect(self.mode_changed)
            for field in (self.source_path, self.settings, self.render_pass):
                field.textEdited.connect(self.invalidate)
                field.editingFinished.connect(self.source_binding_changed)
            for field in (self.output, self.requirements):
                field.textEdited.connect(self.invalidate)
                field.editingFinished.connect(self.refresh_context)

        def node_path(self):
            return self.node.path() if self.node is not None else ""

        def product_path(self):
            return (self.product or None) if self.mode.currentIndex() != EXR_SEQUENCE else None

        def requirements_key(self):
            return (self.mode.currentIndex(), self.source_path.text(), self.settings.text(),
                    self.render_pass.text(), self.product_path(), self.node_path())

        def source_key(self):
            return (self.mode.currentIndex(), self.source_path.text(), self.settings.text(), self.render_pass.text())

        def invalidate(self, *_args):
            self.prepared = self.record = None
            self.preview_requested = None
            self.delivery.set_result(None)

        def sync_selection(self):
            if self.busy:
                return
            nodes = hou.selectedNodes()
            if self.selection_valid and ((not nodes and self.node is None) or (len(nodes) == 1 and nodes[0] == self.node)):
                return
            self.use_selection()

        def configure_source_fields(self):
            mode = self.mode.currentIndex()
            explicit = mode == EXR_SEQUENCE
            for field in (*self.usd_fields, *self.usd_labels):
                field.setVisible(not explicit)
            usd_file = mode == STAGE_FILE
            self.stage_browse.setVisible(usd_file)
            self.source_label.setText("USD file" if usd_file else "Source LOP")
            self.source_path.setPlaceholderText("Absolute USD stage path" if usd_file else "Selected node or exact LOP path")
            self.output_label.setText("EXR sequence" if explicit else "Image output override")
            self.output.setPlaceholderText("Absolute EXR pattern using the Houdini frame token" if explicit
                                           else "Leave blank to use the effective USD output")

        def mode_changed(self):
            self.configure_source_fields()
            self.source_binding_changed()

        def source_binding_changed(self):
            if self.binding != self.source_key():
                self.binding = self.source_key()
                self.product = ""
                self.product_required = False
                self.delivery.set_products([], "")
                self.reload_requirements()

        def update_context(self):
            source_type = self.mode.currentIndex()
            source_name = self.source_path.text().strip()
            if source_type == LIVE_STAGE:
                source_name = source_name or self.node_path() or "Solaris node"
            elif source_type == STAGE_FILE:
                source_name = source_name or "USD stage file"
            else:
                source_name = self.node_path() or "Explicit EXR sequence"
            output = self.output.text().strip()
            if self.prepared is not None:
                output = self.prepared["payload"]["output_pattern"]
            self.delivery.set_context({
                **self.context,
                "source": source_name,
                "output_pattern": output,
            })

        def refresh_context(self):
            path = self.requirements.text().strip()
            try:
                if path != (self.context.get("requirements") or ""):
                    self.context = core.resolve_context(self.node, product_path=self.product_path(), requirements=path or None)
                    self.requirements.setText(self.context["requirements"] or "")
                self.update_context()
            except Exception as exc:
                self.delivery.set_error("Receiver requirements unavailable", str(exc))

        def use_selection(self):
            if self.busy:
                return
            self.invalidate()
            nodes = hou.selectedNodes()
            self.selection_valid = len(nodes) <= 1
            self.node = nodes[0] if len(nodes) == 1 else None
            self.context = {}
            self.source_path.clear()
            self.settings.clear()
            self.render_pass.clear()
            self.output.clear()
            self.product = ""
            self.product_required = False
            configured_stage = os.environ.get("DOMINO_UPD_USD_FILE", "").strip() if not nodes else ""
            mode = STAGE_FILE if configured_stage else LIVE_STAGE if self.node is not None else EXR_SEQUENCE
            self.mode.blockSignals(True)
            self.mode.setCurrentIndex(mode)
            self.mode.blockSignals(False)
            self.requirements.clear()
            try:
                if self.node is not None:
                    self.settings.setText(core._metadata(self.node, "domino_upd_usd_settings") or "")
                    self.render_pass.setText(core._metadata(self.node, "domino_upd_usd_pass") or "")
                    self.product = core._metadata(self.node, "domino_upd_usd_product") or ""
                elif configured_stage:
                    self.source_path.setText(configured_stage)
                    self.product = os.environ.get("DOMINO_UPD_USD_PRODUCT", "").strip()
                else:
                    self.delivery.set_source_open(True)
                products = [(self.product, self.product)] if self.product else []
                self.delivery.set_products(products, self.product)
                self.reload_requirements()
                if not self.selection_valid:
                    self.delivery.set_error("Select one Houdini node",
                                            "Select a single output or LOP node, or deselect all for an explicit source.")
            except Exception as exc:
                self.delivery.set_error("Source settings unavailable", str(exc))
            finally:
                self.binding = self.source_key()
                self.configure_source_fields()

        def choose_stage(self):
            path, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, "Choose composed USD stage", self.source_path.text() or self.context.get("workspace", ""),
                "USD stages (*.usd *.usda *.usdc)",
            )
            if path:
                self.source_path.setText(path)
                self.invalidate()
                self.source_binding_changed()

        def source(self):
            return core.usd_source(
                self.node, hou,
                lop_path=self.source_path.text().strip() if self.mode.currentIndex() == LIVE_STAGE else "",
                usd_file=self.source_path.text().strip() if self.mode.currentIndex() == STAGE_FILE else "",
                settings_path=self.settings.text().strip(),
                output_override=self.output.text().strip(),
                render_pass_path=self.render_pass.text().strip(),
            )

        def read_products(self):
            if self.busy or self.mode.currentIndex() == EXR_SEQUENCE:
                return
            try:
                source = self.source()
                frame = int(hou.frame())
                stage = source.stage_at_frame(frame)
                selected_settings, _ = core.source_selection(source, stage, frame)
                _, products = core.usd.product_membership(stage, settings_path=selected_settings, frame=frame)
                self.product_required = len(products) > 1
                options = [("Choose a render product…", "")] if self.product_required else []
                for path, kind in products:
                    options.append((path if kind == "raster" else f"{path} ({kind}, unsupported)", path))
                selected = options[0][1] if options else ""
                if any(path == self.product for path, _ in products):
                    selected = self.product
                self.delivery.set_products(options, selected)
                self.product_changed(selected)
            except Exception as exc:
                self.delivery.set_error("USD products unavailable", str(exc))

        def product_changed(self, path):
            self.product = path
            self.reload_requirements()

        def reload_requirements(self):
            self.invalidate()
            self.context = {}
            override = self.local_requirements.get(self.requirements_key())
            self.requirements.clear()
            try:
                self.context = core.resolve_context(self.node, product_path=self.product_path(), requirements=override)
                self.requirements.setText(self.context["requirements"] or "")
            except Exception as exc:
                self.delivery.set_error("Receiver requirements unavailable", str(exc))
            if not self.requirements.text():
                self.delivery.set_source_open(True)
            self.update_context()

        def choose_requirements(self):
            if self.busy:
                return
            path, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, "Choose receiver requirements", self.requirements.text() or self.context.get("workspace", ""),
                "JSON files (*.json)",
            )
            if not path:
                return
            self.local_requirements[self.requirements_key()] = path
            self.reload_requirements()
            try:
                core.remember_requirements(self.node, path, self.product_path())
            except Exception as exc:
                self.delivery.set_error("Receiver contract selected for this panel", f"Could not save node metadata. {exc}")

        def reset_requirements(self):
            if self.busy:
                return
            try:
                core.remember_requirements(self.node, "", self.product_path())
                self.local_requirements.pop(self.requirements_key(), None)
                self.reload_requirements()
            except Exception as exc:
                self.delivery.set_error("Could not restore resolved requirements", str(exc))

        def start_check(self):
            if self.busy:
                return
            self.invalidate()
            try:
                if not self.selection_valid:
                    raise ValueError("Select one output or LOP node, or deselect all and refresh the source.")
                if self.product_required and not self.product_path():
                    raise ValueError("Choose a render product for this receiver contract.")
                if not self.requirements.text().strip() or (
                    self.mode.currentIndex() == EXR_SEQUENCE and not self.output.text().strip()
                ):
                    self.delivery.set_source_open(True)
                context = core.resolve_context(
                    self.node, product_path=self.product_path(),
                    requirements=self.requirements.text().strip() or None,
                )
                options = {"node_path": self.node_path()}
                if self.mode.currentIndex() == EXR_SEQUENCE:
                    options.update(explicit_pattern=self.output.text().strip(),
                                   expand=lambda raw, frame: core.expand_output(hou, raw, frame))
                else:
                    options.update(source=self.source(), product_path=self.product_path())
                self.iterator = core.iter_prepare(context, **options)
                self.busy = True
                self.source_controls.setEnabled(False)
                self.delivery.set_activity("Resolving receiver frames", can_cancel=True)
                self.timer.start(20)
            except Exception as exc:
                self.finish_check()
                self.delivery.set_source_open(True)
                self.delivery.set_error("Could not prepare delivery", str(exc))

        def finish_check(self):
            self.iterator = None
            self.timer.stop()
            self.busy = False
            self.source_controls.setEnabled(True)

        def tick(self):
            if self.iterator is not None:
                try:
                    kind, value = next(self.iterator)
                    if kind == "progress":
                        index, total = value["index"], value["total"]
                        self.delivery.set_activity("Resolving receiver frames",
                                                   f"Frame {value['frame']} · {index} of {total}",
                                                   progress=round(100 * index / total), can_cancel=True)
                    else:
                        self.prepared = value
                        self.iterator = None
                        self.timer.setInterval(40)
                        self.delivery.set_activity("Checking rendered files", "Validating the resolved output with the local service.")
                        Thread(target=_submit, args=(core.client, value, self.results), daemon=True).start()
                except Exception as exc:
                    self.finish_check()
                    self.delivery.set_source_open(True)
                    self.delivery.set_error("Could not prepare delivery", str(exc))
                return
            try:
                record, error = self.results.get_nowait()
            except Empty:
                return
            self.finish_check()
            if error:
                self.delivery.set_error("Delivery check unavailable", error)
                return
            self.record = record
            self.update_context()
            self.delivery.set_result(record)
            self.grow_for_content(840)
            if self.delivery.selected_frame is not None:
                self.request_preview(self.delivery.selected_frame)

        def stop_preparation(self):
            if self.iterator is not None:
                self.finish_check()
                self.delivery.set_error("Preparation stopped", "No validation request was submitted.")

        def request_preview(self, frame):
            if self.record is not None:
                self.preview_requested = (self.prepared["context"]["port"], self.record["id"], frame)
                self.delivery.set_frame_evidence({"frame": frame, "loading": True})
                self.start_preview()

        def start_preview(self):
            if self.preview_active is None and self.preview_requested is not None:
                self.preview_active = self.preview_requested
                Thread(target=_load_preview, args=(core.client, self.preview_active, self.preview_results), daemon=True).start()
                self.preview_timer.start()

        def poll_preview(self):
            try:
                request, evidence = self.preview_results.get_nowait()
            except Empty:
                return
            self.preview_active = None
            self.preview_timer.stop()
            if request == self.preview_requested:
                self.preview_requested = None
                self.delivery.set_frame_evidence(evidence)
            self.start_preview()

        def open_report(self):
            if self.record is not None:
                webbrowser.open(f"http://127.0.0.1:{self.prepared['context']['port']}/?run={self.record['id']}")

        def closeEvent(self, event):
            self.stop_preparation()
            event.accept()

    return CheckPanel()
