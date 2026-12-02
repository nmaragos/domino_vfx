import sys
import unittest
from unittest.mock import Mock, patch

from integrations.nuke17 import domino_upd_nuke as upd
from integrations.nuke17 import domino_upd_nuke_ui as ui
from test_nuke_properties import FakeNuke, FakeWrite


class Signal:
    def __init__(self):
        self.callbacks = []

    def connect(self, callback):
        self.callbacks.append(callback)

    def emit(self, *args):
        for callback in self.callbacks:
            callback(*args)


class NukeUiTests(unittest.TestCase):
    def setUp(self):
        self.node = FakeWrite()
        self.nuke = FakeNuke(self.node)
        self.record = {"id": "a" * 32, "report": {"status": "pass"}}
        self.signature = ("payload", 8765, "requirements hash")
        self.enterContext(patch.dict(sys.modules, {"nuke": self.nuke}))
        self.enterContext(patch.dict(upd.os.environ, {
            "DOMINO_UPD_WORKSPACE": "D:/Workspace",
            "DOMINO_UPD_PROJECT": "Northline",
            "DOMINO_UPD_REQUIREMENTS": "D:/Workspace/default.json",
        }, clear=True))
        self.enterContext(patch.multiple(
            upd, _running=False, _checking_node=None, _requirements_provider=None,
            _last_results={}, _attached_nodes={}, _panel_contexts={}, _panel_statuses={},
            _panels={}, _context_adapter=None,
        ))
        self.widget = Mock(selected_frame=1001)
        for signal in ("destroyed", "check_requested", "report_requested", "refresh_requested",
                       "requirements_requested", "defaults_requested", "frame_selected"):
            setattr(self.widget, signal, Signal())
        factory = Mock(return_value=self.widget)
        self.enterContext(patch.object(ui, "_panel_class", return_value=factory))
        self.enterContext(patch.object(ui._PanelBinding, "_add_setup_controls", return_value=Mock()))
        upd.attach_to_node(self.node)
        expression = self.node["domino_upd_panel"].value()
        self.assertIs(eval(expression).makeUI(), self.widget)
        self.controller = upd._panels[id(self.node)][id(self.widget)]
        factory.assert_called_once_with(host_label="Nuke")

    def test_widget_signals_target_the_owning_node(self):
        self.nuke.thisNode.return_value = FakeWrite()
        context = self.widget.set_context.call_args.args[0]
        self.assertEqual(context["project"], "Northline")
        self.assertEqual(context["node_name"], "Write1")
        self.assertEqual(context["output_pattern"], "D:/Workspace/render/shot.####.exr")
        with patch.object(upd, "check_node") as check, patch.object(upd, "open_report") as report:
            self.widget.check_requested.emit()
            self.widget.report_requested.emit()
        check.assert_called_once_with(self.node)
        report.assert_called_once_with(self.node)
        self.nuke.getFilename.return_value = "D:/Workspace/override.json"
        self.widget.requirements_requested.emit()
        self.assertEqual(self.node["domino_upd_requirements"].value(), "D:/Workspace/override.json")
        self.assertEqual(self.widget.set_context.call_args.args[0]["requirements_source"], "node_override")
        self.widget.defaults_requested.emit()
        self.assertEqual(self.widget.set_context.call_args.args[0]["requirements_source"], "environment")

    def test_preview_requests_coalesce_and_only_latest_frame_updates_the_widget(self):
        with patch.object(upd, "_prepare", return_value=(None, None, self.signature)), \
                patch.object(ui, "Thread") as worker, \
                patch.object(upd._client, "fetch_frame_preview") as fetch:
            self.nuke.executeInMainThread.side_effect = None
            upd._finish(self.nuke, self.node, 8765, self.signature, self.record, None)
            self.widget.set_result.assert_called_with(self.record)
            self.assertEqual(worker.call_count, 1)
            self.widget.set_frame_evidence.assert_called_with({"frame": 1001, "loading": True})
            self.widget.frame_selected.emit(1002)
            self.widget.frame_selected.emit(1003)
            self.assertEqual(worker.call_count, 1)

            old = {"frame": 1001, "width": 320, "observation": "current_file"}
            fetch.return_value = old
            self._run_worker(worker)
            fetch.assert_called_with(8765, self.record["id"], 1001)
            self.widget.set_frame_evidence.assert_called_with({"frame": 1003, "loading": True})
            self._deliver_preview()
            self.assertEqual(worker.call_count, 2)
            self.assertNotIn(old, [call.args[0] for call in self.widget.set_frame_evidence.call_args_list])

            new = {"frame": 1003, "width": 320, "observation": "current_file"}
            fetch.return_value = new
            self._run_worker(worker)
            self._deliver_preview()
            fetch.assert_called_with(8765, self.record["id"], 1003)
            self.widget.set_frame_evidence.assert_called_with(new)

    def test_context_edits_clear_pending_evidence_and_previous_result_has_a_notice(self):
        with patch.object(ui, "Thread") as worker, patch.object(upd._client, "fetch_frame_preview") as fetch:
            with patch.object(upd, "_prepare", return_value=(None, None, self.signature)):
                upd._finish(self.nuke, self.node, 8765, self.signature, self.record, None)
            self.node["file"].setValue("D:/Workspace/redelivery/shot.####.exr")
            self.nuke.thisKnob.return_value = self.node["file"]
            upd._knob_changed()
            self.widget.set_result.assert_called_with(None)
            self.widget.set_frame_evidence.reset_mock()
            self._run_worker(worker)
            self.widget.set_frame_evidence.assert_not_called()
            self.assertFalse(self.node["domino_upd_report"].enabled)

            changed = ("edited payload", 8765, "requirements hash")
            with patch.object(upd, "_prepare", return_value=(None, None, changed)):
                upd._finish(self.nuke, self.node, 8765, self.signature, self.record, None)
            self.widget.set_result.assert_called_with(self.record)
            self.widget.set_result_notice.assert_called_once()
            self.assertTrue(self.node["domino_upd_report"].enabled)
            fetch.assert_called_once()
            self.assertEqual(worker.call_count, 1)

    def test_destroyed_widget_is_released_and_ignores_pending_preview(self):
        with patch.object(upd, "_prepare", return_value=(None, None, self.signature)), \
                patch.object(ui, "Thread") as worker, \
                patch.object(upd._client, "fetch_frame_preview"):
            upd._finish(self.nuke, self.node, 8765, self.signature, self.record, None)
            self.widget.destroyed.emit()
            self.assertIsNone(self.controller.widget)
            self.assertFalse(upd._panels)
            self.widget.set_frame_evidence.reset_mock()
            self._run_worker(worker)
            self.widget.set_frame_evidence.assert_not_called()

    @staticmethod
    def _run_worker(worker):
        invocation = worker.call_args.kwargs
        invocation["target"](*invocation["args"])

    def _deliver_preview(self):
        invocation = self.nuke.executeInMainThread.call_args
        invocation.args[0](*invocation.kwargs["args"])
