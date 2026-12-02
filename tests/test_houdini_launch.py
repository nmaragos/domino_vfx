import sys
from threading import Thread, current_thread
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

from integrations.houdini import domino_upd_houdini as core
from integrations.houdini import domino_upd_houdini_ui as ui


class PanelLaunchTests(unittest.TestCase):
    def setUp(self):
        self.callbacks = []
        deferred = ModuleType("hdefereval")
        deferred.executeDeferred = Mock(side_effect=self.callbacks.append)
        self.deferred = deferred
        self.hou = ModuleType("hou")
        self.hou.isUIAvailable = Mock(return_value=True)
        self.enterContext(patch.dict(sys.modules, {"hdefereval": deferred, "hou": self.hou}))
        self.enterContext(patch.object(core, "_panel", None))
        self.enterContext(patch.object(core, "_panel_pending", False, create=True))

    def test_python_shell_caller_never_creates_qt_widgets_in_its_thread(self):
        main_thread = current_thread()
        panel = Mock()
        errors = []

        def create():
            if current_thread() is not main_thread:
                raise RuntimeError("Qt widget construction ran in the Python-shell worker")
            return panel

        def shell_call():
            try:
                core.show_panel()
            except Exception as exc:
                errors.append(str(exc))

        with patch.object(ui, "create_panel", side_effect=create) as factory:
            worker = Thread(target=shell_call)
            worker.start()
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive(), "Panel launch must not wait for the UI event loop")
            self.assertEqual(errors, [])
            factory.assert_not_called()
            self.assertEqual(len(self.callbacks), 1)
            self.callbacks.pop()()
            factory.assert_called_once_with()
            panel.show.assert_called_once_with()

    def test_repeated_calls_coalesce_and_existing_panel_is_reused(self):
        panel = Mock()
        with patch.object(ui, "create_panel", return_value=panel) as factory:
            core.show_panel()
            core.show_panel()
            self.assertEqual(len(self.callbacks), 1)
            self.callbacks.pop()()
            core.show_panel()
            self.callbacks.pop()()
            factory.assert_called_once_with()
            panel.sync_selection.assert_called_once_with()
            self.assertEqual(panel.show.call_count, 2)

    def test_failed_scheduling_or_creation_allows_a_retry(self):
        with patch.object(ui, "create_panel", side_effect=RuntimeError("test creation error")):
            core.show_panel()
            with self.assertRaisesRegex(RuntimeError, "test creation error"):
                self.callbacks.pop()()
        self.assertFalse(core._panel_pending)
        self.deferred.executeDeferred.side_effect = RuntimeError("test scheduling error")
        with self.assertRaisesRegex(RuntimeError, "test scheduling error"):
            core.show_panel()
        self.assertFalse(core._panel_pending)

    def test_headless_session_rejects_panel_without_loading_qt(self):
        self.hou.isUIAvailable.return_value = False
        with patch.object(ui, "create_panel") as factory:
            with self.assertRaisesRegex(RuntimeError, "graphical Houdini"):
                core.show_panel()
        factory.assert_not_called()
        self.deferred.executeDeferred.assert_not_called()
