import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
try:
    from PySide6 import QtCore, QtTest, QtWidgets
    from integrations.shared.domino_upd_widgets import DeliveryPanel
except ImportError as exc:
    raise unittest.SkipTest("Install requirements-ui-dev.txt for Qt presentation tests") from exc


class DeliveryWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self.panel = DeliveryPanel("Synthetic review")
        self.addCleanup(self.panel.close)
        self.record = {"id": "a"*32, "report": {"status": "fail", "artifacts": [], "sequences": [{"frames": [
            {"frame": 1011, "path": "images/shot.1011.exr", "status": "pass", "code": "match", "observed": {"channels": ["B", "G", "R"]}},
            {"frame": 1012, "path": "images/shot.1012.exr", "status": "fail", "code": "missing"},
        ]}]}}

    def test_ready_state_is_compact_without_fake_evidence_or_a_pass(self):
        self.assertEqual(self.panel.result_badge.text(), "NOT CHECKED")
        self.assertTrue(self.panel.splitter.isHidden())
        self.assertFalse(self.panel.report.isEnabled())
        self.assertLess(self.panel.sizeHint().height(), 500)

    def test_real_findings_drive_frame_selection_and_clearing(self):
        self.panel.set_result(self.record)
        self.assertEqual(self.panel.selected_frame, 1011)
        self.assertEqual(self.panel.findings.count(), 1)
        selected = []
        self.panel.frame_selected.connect(selected.append)
        self.panel._buttons[1012].click()
        self.assertEqual(selected, [1012])
        self.panel.set_result(None)
        self.assertEqual(self.panel.finding_title.text(), "Findings")
        self.assertFalse(self.panel.report.isEnabled())

    def test_rebuilt_frame_buttons_are_hidden_before_deferred_qt_deletion(self):
        self.panel.set_result(self.record)
        old = self.panel._buttons[1011]
        old.show()
        self.panel._rebuild_frames()
        self.assertTrue(old.isHidden())

    def test_loading_and_transport_failure_never_reuse_another_frame_header(self):
        self.panel.set_result(self.record)
        self.panel.set_frame_evidence({"frame": 1011, "observation": "current_file", "exists": True,
                                       "width": 768, "height": 432, "channels": ["B", "G", "R"], "sha256": "b"*64})
        self.assertIn("768", self.panel.inspection_label.text())
        self.panel.set_frame_evidence({"frame": 1012, "loading": True})
        self.assertEqual(self.panel.inspection_label.text(), "")
        self.panel.set_frame_evidence({"frame": 1012, "preview_error": "Service unavailable"})
        self.assertNotIn("Current file on disk", self.panel.observation_label.text())
        self.assertNotIn("file missing", self.panel.inspection_label.text())

    def test_source_paths_are_not_clipped_into_primary_labels(self):
        path = "D:/studio/" + "long-directory/"*20 + "receiver.json"
        self.panel.set_context({"project": "Show", "shot": "SH010", "node_name": "Write_final", "requirements": path})
        self.assertEqual(self.panel.sequence_label.text(), "Write_final")
        self.assertNotIn("long-directory", self.panel.contract_label.text())
        self.assertEqual(self.panel.contract_label.toolTip(), path)
        self.assertIn(path, self.panel.full_source.text())

    def test_changed_header_warning_does_not_turn_saved_pass_into_current_claim(self):
        self.panel.set_result(self.record)
        self.panel.set_frame_evidence({"frame": 1011, "observation": "current_file", "exists": True,
            "channels": ["G", "R"], "recorded": self.record["report"]["sequences"][0]["frames"][0]})
        self.assertIn("File changed", self.panel.notice.text())
        self.assertEqual(self.panel.record, self.record)

    def test_unknown_header_is_not_reported_as_a_change_but_color_change_is(self):
        self.record["report"]["sequences"][0]["frames"][0]["observed"]["color_interop_id"] = "lin_rec709_scene"
        self.panel.set_result(self.record)
        recorded = self.record["report"]["sequences"][0]["frames"][0]
        self.panel.set_frame_evidence({"frame": 1011, "observation": "current_file", "exists": True,
            "preview_error": "File exceeds preview budget", "recorded": recorded})
        self.assertTrue(self.panel.notice.isHidden())
        self.panel.set_frame_evidence({"frame": 1011, "observation": "current_file", "exists": True,
            "metadata": {"colorInteropID": "data"}, "recorded": recorded})
        self.assertIn("File changed", self.panel.notice.text())

    def test_long_sequence_uses_clickable_frame_map_without_hundreds_of_buttons(self):
        frames = []
        for frame in range(1001, 1301):
            missing = frame in (1042, 1107, 1299)
            frames.append({"frame": frame, "path": f"images/shot.{frame}.exr",
                           "status": "fail" if missing else "pass",
                           "code": "missing" if missing else "match"})
        record = {"id": "b" * 32, "report": {"status": "fail", "artifacts": [], "sequences": [{"frames": frames}]}}
        self.panel.resize(620, 840)
        self.panel.show()
        self.app.processEvents()
        selected = []
        self.panel.frame_selected.connect(selected.append)
        self.panel.set_result(record)
        self.assertTrue(self.panel.frame_map_box.isVisible())
        self.assertFalse(self.panel.frame_buttons_box.isVisible())
        self.assertEqual(len(self.panel._buttons), 0)
        self.assertEqual(self.panel.findings.count(), 3)
        self.assertIn("300 frames", self.panel.frame_map_detail.text())
        self.panel.frame_map.frame_selected.emit(1107)
        self.assertEqual(selected, [1107])
        self.assertEqual(self.panel.selected_frame, 1107)
        self.panel.findings.item(2).setSelected(True)
        self.panel._finding_clicked(self.panel.findings.item(2))
        self.assertEqual(self.panel.selected_frame, 1299)

    def test_houdini_keeps_side_by_side_panels_with_a_clear_gutter(self):
        houdini = DeliveryPanel("Houdini")
        self.addCleanup(houdini.close)
        houdini.set_result(self.record)
        houdini.resize(940, 620)
        houdini.show()
        self.app.processEvents()
        self.assertEqual(houdini.splitter.orientation(), QtCore.Qt.Horizontal)
        self.assertEqual(houdini.splitter.handleWidth(), 14)
        self.assertEqual(houdini.preview_box.layout().contentsMargins().right(), 7)
        self.assertEqual(houdini.findings_box.layout().contentsMargins().left(), 7)

    def test_primary_font_is_regular_and_does_not_change_panel_arrangement(self):
        self.panel.set_result(self.record)
        self.panel.resize(435, 900)
        self.panel.show()
        self.app.processEvents()
        self.assertEqual(self.panel.splitter.orientation(), QtCore.Qt.Horizontal)
        self.assertFalse(self.panel.check.font().bold())
        self.assertEqual(self.panel.check.font().family(), "Segoe UI")

    def test_frame_selection_keeps_the_same_image_viewport_and_buttons(self):
        self.panel.set_result(self.record)
        self.panel.resize(900, 720)
        self.panel.show()
        self.app.processEvents()
        previous = self.panel._buttons[1011]
        following = self.panel._buttons[1012]
        viewport = self.panel.image.sizeHint()
        self.panel._select_frame(1012)
        self.assertIs(self.panel._buttons[1011], previous)
        self.assertIs(self.panel._buttons[1012], following)
        self.assertEqual(self.panel.image.sizeHint(), viewport)
        self.assertFalse(previous.property("frameSelected"))
        self.assertTrue(following.property("frameSelected"))
