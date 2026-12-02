"""Shared Qt presentation for DCC delivery review. No host or network operations."""

import base64
from pathlib import PureWindowsPath

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets


def preferred_frame(record):
    frames = [frame for sequence in (record or {}).get("report", {}).get("sequences", [])
              for frame in sequence.get("frames", [])]
    readable = [frame for frame in frames if frame.get("code") != "missing"]
    failed = [frame for frame in readable if frame.get("status") != "pass"]
    choice = (failed or readable or frames)
    return choice[0]["frame"] if choice else None


def frame_problem(frame):
    if frame.get("code") == "missing":
        return "File missing", PureWindowsPath(frame.get("path", "")).name
    expected, observed = frame.get("expected") or {}, frame.get("observed") or {}
    if frame.get("code") == "header_mismatch":
        missing = sorted(set(expected.get("channels", [])) - set(observed.get("channels", [])))
        if missing:
            return "Missing channel " + ", ".join(missing), "Expected " + " ".join(expected["channels"]) + " · found " + " ".join(observed.get("channels", []))
        for key, label in (("width", "Width"), ("height", "Height"), ("color_interop_id", "Color ID")):
            if key in expected and expected[key] != observed.get(key):
                return label + " mismatch", f"Expected {expected[key]} · found {observed.get(key)}"
    return frame.get("code", "review").replace("_", " ").capitalize(), PureWindowsPath(frame.get("path", "")).name


def _label(text="", name="", wrap=False):
    label = QtWidgets.QLabel(str(text))
    label.setTextFormat(QtCore.Qt.PlainText)
    label.setWordWrap(wrap)
    if name:
        label.setObjectName(name)
    return label


class FrameImage(QtWidgets.QLabel):
    def __init__(self):
        super().__init__()
        self.setObjectName("frameImage")
        self.setAlignment(QtCore.Qt.AlignCenter)
        self.setMinimumSize(220, 150)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.original = None
        self.setText("Frame evidence appears after a check")

    def show_image(self, data_url):
        if not isinstance(data_url, str) or not data_url.startswith("data:image/png;base64,"):
            raise ValueError("Expected a PNG frame preview.")
        image = QtGui.QImage()
        if not image.loadFromData(base64.b64decode(data_url.partition(",")[2]), "PNG"):
            raise ValueError("Could not decode the frame preview.")
        self.original = QtGui.QPixmap.fromImage(image)
        self._fit()

    def show_message(self, message):
        self.original = None
        self.clear()
        self.setText(message)

    def _fit(self):
        if self.original is not None:
            self.setPixmap(self.original.scaled(self.size(), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))

    def sizeHint(self):
        # A pixmap's native dimensions must not resize the host panel as frames change.
        return QtCore.QSize(640, 360)

    def minimumSizeHint(self):
        return QtCore.QSize(220, 150)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()


class FrameMap(QtWidgets.QWidget):
    """A compact, clickable sequence map for deliveries too long for frame buttons."""

    frame_selected = QtCore.Signal(int)

    _COLORS = {
        "pass": QtGui.QColor("#31574d"),
        "fail": QtGui.QColor("#bd7658"),
        "review": QtGui.QColor("#9e884a"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frames = []
        self.selected = None
        self.setObjectName("frameMap")
        self.setMinimumHeight(26)
        self.setMaximumHeight(26)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setAccessibleName("Frame map")
        self.setAccessibleDescription("Each mark represents one frame. Click a mark to inspect that frame.")

    def set_frames(self, frames, selected):
        self.frames = list(frames)
        self.selected = selected
        selected_frame = next((frame for frame in self.frames if frame.get("frame") == selected), None)
        self.setToolTip(self._description(selected_frame))
        self.update()

    def _frame_at(self, x):
        if not self.frames or self.width() <= 0:
            return None
        index = max(0, min(len(self.frames) - 1, int(x * len(self.frames) / self.width())))
        return self.frames[index]

    @staticmethod
    def _description(frame):
        if not frame:
            return "No saved frame evidence"
        return f"Frame {frame['frame']}: {frame.get('code', 'review').replace('_', ' ')}"

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.fillRect(self.rect(), QtGui.QColor("#20252d"))
        if not self.frames:
            return
        width, height, count = self.width(), self.height(), len(self.frames)
        selected_x = None
        for index, frame in enumerate(self.frames):
            left = round(index * width / count)
            right = max(left + 1, round((index + 1) * width / count))
            painter.fillRect(left, 2, right - left, height - 4, self._COLORS.get(frame.get("status"), self._COLORS["review"]))
            if frame.get("frame") == self.selected:
                selected_x = (left, right)
        if selected_x:
            painter.setPen(QtGui.QPen(QtGui.QColor("#d5e7fa"), 2))
            painter.drawRect(selected_x[0], 1, max(1, selected_x[1] - selected_x[0] - 1), height - 3)

    def mouseMoveEvent(self, event):
        self.setToolTip(self._description(self._frame_at(event.pos().x())))
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        frame = self._frame_at(event.pos().x())
        if frame is not None:
            self.frame_selected.emit(int(frame["frame"]))
        super().mousePressEvent(event)


STYLE = """
QWidget#DominoDeliveryPanel { background:#25282e; color:#e7ebf0; font-family:'Segoe UI',sans-serif; font-size:13px; }
#DominoDeliveryPanel QLabel { background:transparent; color:#dce2ea; }
#DominoDeliveryPanel QLabel#eyebrow { color:#8ea0b6; font-size:11px; font-weight:600; letter-spacing:1px; }
#DominoDeliveryPanel QLabel#panelTitle { color:#f2f5fa; font-size:23px; font-weight:600; }
#DominoDeliveryPanel QLabel#context { color:#b9c5d4; font-size:13px; }
#DominoDeliveryPanel QLabel#hostBadge { color:#b8cce5; background:#303a48; padding:5px 10px; border-radius:4px; font-size:11px; font-weight:600; }
#DominoDeliveryPanel QLabel#sequenceName { color:#eef2f8; font-size:15px; font-weight:600; }
#DominoDeliveryPanel QLabel#secondary { color:#a4b1c2; font-size:12px; }
#DominoDeliveryPanel QLabel#sectionTitle { color:#d8e0eb; font-weight:600; }
#DominoDeliveryPanel QLabel#resultTitle { color:#f3f5fa; font-size:19px; font-weight:600; }
#DominoDeliveryPanel QLabel#resultBadge { color:#c4d4e7; background:#3a4553; border-radius:4px; padding:6px 10px; font-weight:600; }
#DominoDeliveryPanel QFrame#target { background:#2c3038; border:1px solid #3b414d; border-radius:6px; }
#DominoDeliveryPanel QFrame#result { background:#2d333b; border:1px solid #414b59; border-radius:6px; }
#DominoDeliveryPanel QFrame#result[state="fail"] { border-left:4px solid #efaa74; }
#DominoDeliveryPanel QFrame#result[state="pass"] { border-left:4px solid #80c6ad; }
#DominoDeliveryPanel QFrame#result[state="review"] { border-left:4px solid #d9bd7e; }
#DominoDeliveryPanel QFrame#result[state="error"] { border-left:4px solid #ea928b; }
#DominoDeliveryPanel QLabel#notice { background:#453b2b; color:#f0d8a9; border-radius:4px; padding:10px; }
#DominoDeliveryPanel QPushButton,#DominoDeliveryPanel QToolButton { background:#343b46; color:#e1e8f1; border:1px solid #495364; border-radius:4px; padding:7px 12px; min-height:19px; }
#DominoDeliveryPanel QPushButton:hover,#DominoDeliveryPanel QToolButton:hover { background:#424d5d; border-color:#71859f; }
#DominoDeliveryPanel QPushButton:disabled { background:#2c3139; color:#768397; border-color:#3a424f; }
#DominoDeliveryPanel QPushButton#primary { color:#16212d; background:#9dc8ec; border-color:#b2d7f5; font-family:'Segoe UI'; font-size:13px; font-style:normal; font-weight:500; padding:9px 18px; }
#DominoDeliveryPanel QPushButton#primary:hover { background:#b6d9f5; }
#DominoDeliveryPanel QPushButton#primary:disabled { background:#475c70; border-color:#475c70; color:#a5b7c8; }
#DominoDeliveryPanel QToolButton#sourceToggle { border:none; padding-left:0; background:transparent; color:#b7c4d6; text-align:left; }
#DominoDeliveryPanel QFrame#sourceBody { background:#292e36; border:1px solid #3b4350; border-radius:5px; }
#DominoDeliveryPanel QComboBox,#DominoDeliveryPanel QLineEdit { color:#e3e9f2; background:#20252d; border:1px solid #495363; border-radius:4px; padding:7px; min-height:19px; }
#DominoDeliveryPanel QComboBox QAbstractItemView { background:#2d3540; color:#e3e9f2; selection-background-color:#455b74; }
#DominoDeliveryPanel QProgressBar { color:#d8e1ed; background:#20252d; border:none; border-radius:3px; min-height:5px; max-height:5px; }
#DominoDeliveryPanel QProgressBar::chunk { background:#9dc8ec; border-radius:3px; }
#DominoDeliveryPanel QLabel#frameImage { background:#171c24; color:#9eacbf; border:1px solid #3a4351; border-radius:5px; padding:0; }
#DominoDeliveryPanel QListWidget { background:#222730; color:#e5eaf1; border:1px solid #3b4452; border-radius:5px; outline:none; }
#DominoDeliveryPanel QListWidget::item { padding:8px; border-bottom:1px solid #343d4b; }
#DominoDeliveryPanel QListWidget::item:selected { background:#3a4a60; }
#DominoDeliveryPanel QListWidget::item:hover { background:#303b4b; }
#DominoDeliveryPanel QPushButton[frameState="pass"] { background:#2d443e; color:#b5e1d0; border-color:#426259; padding:5px 3px; min-height:20px; font-size:12px; }
#DominoDeliveryPanel QPushButton[frameState="fail"] { background:#4c3931; color:#f3c4a3; border-color:#795442; padding:5px 3px; min-height:20px; font-size:12px; }
#DominoDeliveryPanel QPushButton[frameState="review"] { background:#46412e; color:#e3d4a0; border-color:#726444; padding:5px 3px; min-height:20px; font-size:12px; }
#DominoDeliveryPanel QPushButton[frameSelected="true"] { border:2px solid #c1d9f2; padding:4px 2px; }
#DominoDeliveryPanel QScrollBar:vertical { background:#252b34; width:10px; }
#DominoDeliveryPanel QScrollBar::handle:vertical { background:#536175; min-height:25px; border-radius:4px; }
#DominoDeliveryPanel QSplitter::handle { background:#3d4654; }
#DominoDeliveryPanel QSplitter#houdiniEvidenceSplitter::handle:horizontal { background:#25282e; border-left:1px solid #3d4654; border-right:1px solid #3d4654; width:14px; }
#DominoDeliveryPanel QWidget#frameMap { background:#20252d; border:1px solid #465467; border-radius:4px; }
#DominoDeliveryPanel QToolTip { background:#151b24; color:#e5edf8; border:1px solid #63718a; padding:5px; }
"""


class DeliveryPanel(QtWidgets.QWidget):
    check_requested = QtCore.Signal()
    cancel_requested = QtCore.Signal()
    report_requested = QtCore.Signal()
    refresh_requested = QtCore.Signal()
    requirements_requested = QtCore.Signal()
    defaults_requested = QtCore.Signal()
    settings_requested = QtCore.Signal()
    frame_selected = QtCore.Signal(int)
    product_selected = QtCore.Signal(str)

    def __init__(self, host_label="DCC", parent=None, variant="review"):
        super().__init__(parent)
        self.setObjectName("DominoDeliveryPanel")
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(480)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.variant = variant
        self._houdini_layout = host_label.casefold() == "houdini"
        self.record = None
        self.frames = []
        self.selected_frame = None
        self._buttons = {}
        self._busy = False
        self._result_notice = ""
        self._last_columns = None
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)
        top = QtWidgets.QHBoxLayout()
        title = QtWidgets.QVBoxLayout()
        title.setSpacing(2)
        title.addWidget(_label("DOMINO UPD", "eyebrow"))
        title.addWidget(_label("Delivery review", "panelTitle"))
        top.addLayout(title, 1)
        top.addWidget(_label(host_label.upper(), "hostBadge"), 0, QtCore.Qt.AlignTop)
        layout.addLayout(top)
        self.context_label = _label("Select an output to begin", "context", True)
        layout.addWidget(self.context_label)
        self.target = QtWidgets.QFrame()
        self.target.setObjectName("target")
        target_layout = QtWidgets.QVBoxLayout(self.target)
        target_layout.setContentsMargins(14, 12, 14, 12)
        target_layout.setSpacing(5)
        self.sequence_label = _label("Output sequence", "sequenceName", True)
        self.contract_label = _label("Receiver requirements not selected", "secondary", True)
        target_layout.addWidget(self.sequence_label)
        contract_row = QtWidgets.QHBoxLayout()
        contract_row.addWidget(self.contract_label, 1)
        self.change = QtWidgets.QPushButton("Change…")
        self.change.clicked.connect(self.requirements_requested)
        contract_row.addWidget(self.change)
        target_layout.addLayout(contract_row)
        layout.addWidget(self.target)
        self.product_row = QtWidgets.QWidget()
        product_layout = QtWidgets.QHBoxLayout(self.product_row)
        product_layout.setContentsMargins(0, 0, 0, 0)
        product_layout.addWidget(_label("USD product", "secondary"))
        self.product_combo = QtWidgets.QComboBox()
        self.product_combo.currentIndexChanged.connect(lambda: self.product_selected.emit(self.product_combo.currentData() or ""))
        product_layout.addWidget(self.product_combo, 1)
        layout.addWidget(self.product_row)
        self.product_row.hide()
        self.result_box = QtWidgets.QFrame()
        self.result_box.setObjectName("result")
        result_layout = QtWidgets.QHBoxLayout(self.result_box)
        result_layout.setContentsMargins(14, 13, 14, 13)
        result_text = QtWidgets.QVBoxLayout()
        result_text.setSpacing(4)
        self.result_title = _label("Ready to check", "resultTitle", True)
        self.result_detail = _label("Check existing files against the receiver's requirements.", "secondary", True)
        result_text.addWidget(self.result_title)
        result_text.addWidget(self.result_detail)
        result_layout.addLayout(result_text, 1)
        self.result_badge = _label("NOT CHECKED", "resultBadge")
        result_layout.addWidget(self.result_badge, 0, QtCore.Qt.AlignVCenter)
        layout.addWidget(self.result_box)
        self.notice = _label("", "notice", True)
        self.notice.hide()
        layout.addWidget(self.notice)
        self.progress = QtWidgets.QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.evidence_header = QtWidgets.QWidget()
        frame_header = QtWidgets.QHBoxLayout(self.evidence_header)
        frame_header.setContentsMargins(0, 0, 0, 0)
        frame_header.addWidget(_label("Frame evidence", "sectionTitle"), 1)
        self.range_label = _label("No saved check", "secondary")
        frame_header.addWidget(self.range_label)
        layout.addWidget(self.evidence_header)
        self.frame_buttons_box = QtWidgets.QWidget()
        self.frame_grid = QtWidgets.QGridLayout(self.frame_buttons_box)
        self.frame_grid.setContentsMargins(0, 0, 0, 0)
        self.frame_grid.setSpacing(5)
        layout.addWidget(self.frame_buttons_box)
        self.frame_map_box = QtWidgets.QWidget()
        frame_map_layout = QtWidgets.QHBoxLayout(self.frame_map_box)
        frame_map_layout.setContentsMargins(0, 0, 0, 0)
        frame_map_layout.setSpacing(9)
        self.frame_map = FrameMap()
        self.frame_map.frame_selected.connect(self._select_frame)
        self.frame_map_detail = _label("", "secondary")
        frame_map_layout.addWidget(self.frame_map, 1)
        frame_map_layout.addWidget(self.frame_map_detail)
        self.frame_map_box.hide()
        layout.addWidget(self.frame_map_box)
        self.splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.preview_box = QtWidgets.QWidget()
        preview_layout = QtWidgets.QVBoxLayout(self.preview_box)
        preview_layout.setContentsMargins(0, 0, 7 if self._houdini_layout else 0, 0)
        preview_layout.setSpacing(7)
        self.image = FrameImage()
        preview_layout.addWidget(self.image, 1)
        preview_row = QtWidgets.QHBoxLayout()
        self.frame_caption = _label("No frame selected", "secondary")
        preview_row.addWidget(self.frame_caption, 1)
        self.previous = QtWidgets.QPushButton("‹")
        self.previous.setToolTip("Previous frame")
        self.previous.clicked.connect(lambda: self._move_frame(-1))
        self.following = QtWidgets.QPushButton("›")
        self.following.setToolTip("Next frame")
        self.following.clicked.connect(lambda: self._move_frame(1))
        preview_row.addWidget(self.previous)
        preview_row.addWidget(self.following)
        preview_layout.addLayout(preview_row)
        self.observation_label = _label("Image inspection uses actual files on disk.", "secondary", True)
        preview_layout.addWidget(self.observation_label)
        self.findings_box = QtWidgets.QWidget()
        findings_layout = QtWidgets.QVBoxLayout(self.findings_box)
        findings_layout.setContentsMargins(7 if self._houdini_layout else 0, 0, 0, 0)
        findings_layout.setSpacing(7)
        self.finding_title = _label("Findings", "sectionTitle")
        findings_layout.addWidget(self.finding_title)
        self.findings = QtWidgets.QListWidget()
        self.findings.setMinimumHeight(130)
        self.findings.setWordWrap(True)
        self.findings.itemClicked.connect(self._finding_clicked)
        findings_layout.addWidget(self.findings, 1)
        self.inspection_label = _label("", "secondary", True)
        self.inspection_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        findings_layout.addWidget(self.inspection_label)
        self.details_toggle = QtWidgets.QToolButton()
        self.details_toggle.setText("Inspect file details")
        self.details_toggle.setCheckable(True)
        self.details_toggle.setArrowType(QtCore.Qt.RightArrow)
        self.details_toggle.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.details_toggle.toggled.connect(self._show_file_details)
        findings_layout.addWidget(self.details_toggle, 0, QtCore.Qt.AlignLeft)
        self.file_details = QtWidgets.QPlainTextEdit()
        self.file_details.setReadOnly(True)
        self.file_details.setMinimumHeight(100)
        self.file_details.setMaximumHeight(170)
        self.file_details.setStyleSheet("background:#202630;color:#c1d0e1;border:1px solid #465467;border-radius:4px;font-size:12px;")
        self.file_details.hide()
        findings_layout.addWidget(self.file_details)
        self.copy_digest = QtWidgets.QPushButton("Copy file SHA-256")
        self.copy_digest.setEnabled(False)
        self.copy_digest.clicked.connect(lambda: QtWidgets.QApplication.clipboard().setText(self.copy_digest.property("digest") or ""))
        findings_layout.addWidget(self.copy_digest, 0, QtCore.Qt.AlignLeft)
        findings_layout.addStretch(1)
        self.splitter.addWidget(self.preview_box)
        self.splitter.addWidget(self.findings_box)
        self.splitter.setChildrenCollapsible(False)
        if self._houdini_layout:
            self.splitter.setObjectName("houdiniEvidenceSplitter")
            self.splitter.setHandleWidth(14)
        self.splitter.setSizes([470, 230])
        layout.addWidget(self.splitter, 1)
        self.source_toggle = QtWidgets.QToolButton()
        self.source_toggle.setObjectName("sourceToggle")
        self.source_toggle.setText("Source && receiver")
        self.source_toggle.setArrowType(QtCore.Qt.RightArrow)
        self.source_toggle.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.source_toggle.setCheckable(True)
        self.source_toggle.toggled.connect(self.set_source_open)
        layout.addWidget(self.source_toggle)
        self.source_body = QtWidgets.QFrame()
        self.source_body.setObjectName("sourceBody")
        self.source_layout = QtWidgets.QVBoxLayout(self.source_body)
        self.source_layout.setContentsMargins(12, 12, 12, 12)
        self.source_layout.setSpacing(9)
        self.full_source = _label("", "secondary", True)
        self.full_source.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        self.source_layout.addWidget(self.full_source)
        source_actions = QtWidgets.QHBoxLayout()
        self.refresh = QtWidgets.QPushButton("Refresh selection")
        self.refresh.clicked.connect(self.refresh_requested)
        self.defaults = QtWidgets.QPushButton("Use resolved requirements")
        self.defaults.clicked.connect(self.defaults_requested)
        source_actions.addWidget(self.refresh)
        source_actions.addWidget(self.defaults)
        source_actions.addStretch()
        self.source_layout.addLayout(source_actions)
        self.source_body.hide()
        layout.addWidget(self.source_body)
        self.ready_spacer = QtWidgets.QWidget()
        self.ready_spacer.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Expanding)
        layout.addWidget(self.ready_spacer, 1)
        actions = QtWidgets.QHBoxLayout()
        self.saved_label = _label("No saved run", "secondary")
        actions.addWidget(self.saved_label, 1)
        self.report = QtWidgets.QPushButton("Open report ↗")
        self.report.clicked.connect(self.report_requested)
        self.report.setEnabled(False)
        self.cancel = QtWidgets.QPushButton("Stop preparation")
        self.cancel.clicked.connect(self.cancel_requested)
        self.cancel.hide()
        self.check = QtWidgets.QPushButton("Check delivery")
        self.check.setObjectName("primary")
        primary_font = QtGui.QFont("Segoe UI", 10)
        primary_font.setBold(False)
        primary_font.setStyleStrategy(QtGui.QFont.PreferAntialias)
        self.check.setFont(primary_font)
        self.check.clicked.connect(self.check_requested)
        actions.addWidget(self.report)
        actions.addWidget(self.cancel)
        actions.addWidget(self.check)
        layout.addLayout(actions)
        self._actions = (self.check, self.change, self.refresh, self.defaults, self.product_combo, self.source_toggle)
        self._set_state("ready")
        self.set_result(None)

    def sizeHint(self):
        return QtCore.QSize(760, 760 if self.record else 360)

    def _set_state(self, state):
        self.result_box.setProperty("state", state)
        self.result_box.style().unpolish(self.result_box)
        self.result_box.style().polish(self.result_box)

    def set_context(self, context):
        identity = "  /  ".join(str(context[key]) for key in ("project", "shot", "task") if context.get(key))
        node = context.get("node_name") or context.get("source") or "Selected output"
        self.context_label.setText(identity or str(node))
        output = context.get("output_pattern") or context.get("output") or node
        self.sequence_label.setText(PureWindowsPath(str(output)).name or str(output))
        self.sequence_label.setToolTip(str(output))
        contract = str(context.get("requirements") or "")
        source = str(context.get("requirements_source") or "not supplied").replace("_", " ")
        self.contract_label.setText((PureWindowsPath(contract).name + "  ·  " + source) if contract else "Receiver requirements not selected")
        self.contract_label.setToolTip(contract)
        self.full_source.setText(f"Output: {output}\nReceiver: {contract or 'not selected'}\nSource: {source}")

    def set_products(self, products, selected=""):
        self.product_combo.blockSignals(True)
        self.product_combo.clear()
        values = list(products)
        if len(values) > 1 and not any(not item[1] for item in values):
            self.product_combo.addItem("Choose a render product…", "")
        for label, path in values:
            self.product_combo.addItem(str(label), path or "")
        index = self.product_combo.findData(selected or "")
        self.product_combo.setCurrentIndex(index if index >= 0 else (0 if values else -1))
        self.product_combo.blockSignals(False)
        self.product_row.setVisible(bool(values))

    def set_source_open(self, opened):
        self.source_toggle.blockSignals(True)
        self.source_toggle.setChecked(bool(opened))
        self.source_toggle.blockSignals(False)
        self.source_toggle.setArrowType(QtCore.Qt.DownArrow if opened else QtCore.Qt.RightArrow)
        self.source_body.setVisible(bool(opened))
        if opened:
            self.settings_requested.emit()

    def set_idle(self):
        self._busy = False
        for action in self._actions:
            action.setEnabled(True)
        self.cancel.hide()
        self.progress.hide()

    def set_activity(self, title, detail="", progress=None, can_cancel=False):
        self._busy = True
        for action in self._actions:
            action.setEnabled(False)
        self.result_title.setText(title)
        self.result_detail.setText(detail)
        self.result_badge.setText("IN PROGRESS")
        self._set_state("busy")
        self.progress.show()
        if progress is None:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            value = progress * 100 if isinstance(progress, float) and progress <= 1 else progress
            self.progress.setValue(int(value))
        self.cancel.setVisible(can_cancel)

    def set_error(self, title, detail=""):
        self.set_idle()
        self._set_state("error")
        self.result_title.setText(title)
        self.result_detail.setText(detail)
        self.result_badge.setText("ATTENTION")

    def set_result_notice(self, title, detail=""):
        self._result_notice = title + ("\n" + detail if detail else "")
        self.notice.setText(self._result_notice)
        self.notice.show()

    def set_result(self, record, evidence=None, previous_inputs=False):
        self.set_idle()
        self.record = record
        self._result_notice = ""
        self.notice.hide()
        self.frames = [frame for sequence in (record or {}).get("report", {}).get("sequences", [])
                       for frame in sequence.get("frames", [])]
        self.selected_frame = preferred_frame(record)
        self.findings.clear()
        self.image.show_message("Select a frame to inspect its actual EXR")
        self.inspection_label.clear()
        self.file_details.clear()
        self.details_toggle.setChecked(False)
        self.copy_digest.setEnabled(False)
        self._rebuild_frames()
        self.splitter.setVisible(bool(record))
        self.evidence_header.setVisible(bool(record))
        self.ready_spacer.setVisible(not bool(record))
        self.previous.setEnabled(bool(self.frames))
        self.following.setEnabled(bool(self.frames))
        self.report.setEnabled(bool(record and record.get("id")))
        if not record:
            self._set_state("ready")
            self.result_title.setText("Ready to check")
            self.result_detail.setText("Check existing files against the receiver's requirements.")
            self.result_badge.setText("NOT CHECKED")
            self.range_label.setText("No saved check")
            self.saved_label.setText("No saved run")
            self.frame_caption.setText("No frame selected")
            self.observation_label.setText("Image inspection uses actual files on disk.")
            self.finding_title.setText("Findings")
            self.updateGeometry()
            return
        report = record["report"]
        state = report["status"]
        passed = sum(frame.get("status") == "pass" for frame in self.frames)
        issues = [frame for frame in self.frames if frame.get("status") != "pass"]
        artifacts = [item for item in report.get("artifacts", []) if item.get("status") != "pass"]
        count = len(issues) + len(artifacts)
        self._set_state(state)
        title = {"pass": "Technical checks passed", "fail": "Delivery needs attention", "review": "Review required"}.get(state, state)
        if state == "fail" and len(issues) == 1 and not artifacts:
            problem, _ = frame_problem(issues[0])
            title = f"Frame {issues[0]['frame']} · {problem}"
        self.result_title.setText(title)
        self.result_badge.setText({"pass": "PASSED", "fail": "FAILED", "review": "REVIEW"}.get(state, state.upper()))
        self.result_detail.setText(f"{passed} / {len(self.frames)} frames passed   ·   {count} finding{'s' if count != 1 else ''}")
        if self.frames:
            self.range_label.setText(f"{self.frames[0]['frame']}–{self.frames[-1]['frame']}  ·  {len(self.frames)} frames")
        self.saved_label.setText("Saved " + str(record.get("id", ""))[:8])
        self.saved_label.setToolTip(str(record.get("id", "")))
        for frame in issues:
            problem, detail = frame_problem(frame)
            item = QtWidgets.QListWidgetItem(f"Frame {frame['frame']}  ·  {problem}\n{detail}")
            item.setData(QtCore.Qt.UserRole, frame["frame"])
            item.setToolTip(str(frame.get("expected", {})) + "\nObserved: " + str(frame.get("observed")))
            self.findings.addItem(item)
        for artifact in artifacts:
            self.findings.addItem(f"{PureWindowsPath(artifact['path']).name}\n{artifact['code'].replace('_', ' ')}")
        if not count:
            self.findings.addItem("No conformance findings\nThe listed receiver checks passed.")
        findings_height = min(210, max(64, self.findings.count() * 60))
        self.findings.setMinimumHeight(findings_height)
        self.findings.setMaximumHeight(findings_height)
        self.finding_title.setText(f"Findings  ·  {count}")
        if previous_inputs:
            self.set_result_notice("Result for previous inputs", "The output changed during the check. Recheck the current selection.")
        if evidence is not None:
            self.set_frame_evidence(evidence)
        self.updateGeometry()

    def _rebuild_frames(self):
        while self.frame_grid.count():
            child = self.frame_grid.takeAt(0)
            if child.widget():
                child.widget().hide()
                child.widget().deleteLater()
        self._buttons = {}
        if not self.frames:
            self.frame_buttons_box.hide()
            self.frame_map_box.hide()
            return
        if len(self.frames) > 40:
            self.frame_buttons_box.hide()
            self.frame_map.set_frames(self.frames, self.selected_frame)
            failed = sum(frame.get("status") != "pass" for frame in self.frames)
            self.frame_map_detail.setText(f"{len(self.frames)} frames  ·  {failed} issue{'s' if failed != 1 else ''}")
            self.frame_map_box.show()
            return
        self.frame_map_box.hide()
        self.frame_buttons_box.show()
        columns = max(4, min(16, (max(self.width(), 480) - 44) // 48))
        self._last_columns = columns
        selected_index = next((i for i, frame in enumerate(self.frames) if frame["frame"] == self.selected_frame), 0)
        start = max(0, min(selected_index - 20, len(self.frames) - 40))
        for index, frame in enumerate(self.frames[start:start + 40]):
            button = QtWidgets.QPushButton(str(frame["frame"]))
            button.setProperty("frameState", frame.get("status", "review"))
            button.setProperty("frameSelected", frame["frame"] == self.selected_frame)
            button.setToolTip(f"Frame {frame['frame']}: {frame.get('code', '').replace('_', ' ')}")
            button.setAccessibleName(f"Frame {frame['frame']}, {frame.get('code', '').replace('_', ' ')}")
            button.clicked.connect(lambda checked=False, number=frame["frame"]: self._select_frame(number))
            self._buttons[frame["frame"]] = button
            self.frame_grid.addWidget(button, index // columns, index % columns)
            if self.isVisible():
                button.show()
        self.frame_grid.activate()

    def _show_file_details(self, opened):
        self.file_details.setVisible(opened)
        self.details_toggle.setArrowType(QtCore.Qt.DownArrow if opened else QtCore.Qt.RightArrow)

    def _select_frame(self, frame):
        self.selected_frame = int(frame)
        self._refresh_selected_frame()
        self.frame_selected.emit(self.selected_frame)

    def _refresh_selected_frame(self):
        """Update selection paint only; keep the evidence layout stable while stepping."""
        if len(self.frames) > 40:
            self.frame_map.set_frames(self.frames, self.selected_frame)
            return
        for number, button in self._buttons.items():
            selected = number == self.selected_frame
            if button.property("frameSelected") != selected:
                button.setProperty("frameSelected", selected)
                button.style().unpolish(button)
                button.style().polish(button)
                button.update()

    def _move_frame(self, delta):
        numbers = [frame["frame"] for frame in self.frames]
        if not numbers:
            return
        index = numbers.index(self.selected_frame) if self.selected_frame in numbers else 0
        self._select_frame(numbers[max(0, min(len(numbers) - 1, index + delta))])

    def _finding_clicked(self, item):
        frame = item.data(QtCore.Qt.UserRole)
        if frame is not None:
            self._select_frame(frame)

    def set_frame_evidence(self, evidence):
        number = evidence.get("frame", self.selected_frame)
        if number is not None:
            self.selected_frame = number
        self.frame_caption.setText(f"FRAME {number}" if number is not None else "Frame inspection")
        if evidence.get("loading"):
            self.image.show_message(f"Reading EXR frame {number}…")
            self.inspection_label.clear()
            self.file_details.clear()
            self.observation_label.setText("Reading current frame evidence…")
            self.copy_digest.setEnabled(False)
            return
        if evidence.get("observation") != "current_file":
            self.image.show_message(evidence.get("preview_error") or "Frame evidence unavailable")
            self.inspection_label.clear()
            self.file_details.clear()
            self.observation_label.setText("Frame evidence unavailable")
            self.copy_digest.setEnabled(False)
            return
        if evidence.get("preview_data_url"):
            try:
                self.image.show_image(evidence["preview_data_url"])
            except (ValueError, TypeError) as exc:
                self.image.show_message(str(exc))
        else:
            self.image.show_message(evidence.get("preview_error") or (f"Frame {number} is missing\nNo image exists at the expected path" if not evidence.get("exists", True) else "No image preview available"))
        width, height = evidence.get("width"), evidence.get("height")
        channels = evidence.get("channels", [])
        digest = evidence.get("sha256") or ("No file digest — file missing" if evidence.get("exists") is False else "File digest unavailable")
        self.copy_digest.setProperty("digest", evidence.get("sha256"))
        self.copy_digest.setEnabled(bool(evidence.get("sha256")))
        metadata = evidence.get("metadata") or {}
        color = metadata.get("colorInteropID") or metadata.get("color_interop_id") or "not declared"
        digest_short = digest[:12] + "…" if evidence.get("sha256") else digest
        self.inspection_label.setText(f"ACTUAL FILE\n{width or '—'} × {height or '—'} px  ·  {', '.join(channels) or 'no channels'}\nColor ID: {color}\nSHA-256: {digest_short}")
        self.file_details.setPlainText(f"Path: {evidence.get('path', '')}\nObserved: {evidence.get('observed_at', 'not available')}\nBytes: {evidence.get('file_bytes', 'not available')}\n\nSHA-256\n{digest}\n\nHeader metadata\n{metadata}")
        self.observation_label.setText("Current file on disk  ·  " + str(evidence.get("preview_transform") or "EXR inspection"))
        self.notice.setVisible(bool(self._result_notice))
        self.notice.setText(self._result_notice)
        recorded = evidence.get("recorded") or {}
        observed = recorded.get("observed") or {}
        current = {"width": width, "height": height, "channels": channels or None,
                   "color_interop_id": metadata.get("colorInteropID")}
        changes = [key for key, value in current.items()
                   if value is not None and key in observed and observed[key] != value]
        existence_changed = (recorded.get("code") == "missing" and evidence.get("exists") is True) or (
            bool(observed) and evidence.get("exists") is False)
        if existence_changed or changes:
            self.notice.setText((self._result_notice + "\n" if self._result_notice else "") + "File changed since the saved check. Run Check delivery again to update conformance.")
            self.notice.show()
        self._refresh_selected_frame()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        columns = max(4, min(16, (max(self.width(), 480) - 44) // 48))
        if columns != self._last_columns:
            self._rebuild_frames()


def load_qt():
    return QtCore, QtGui, QtWidgets
