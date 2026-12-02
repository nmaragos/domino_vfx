import sys
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import shutil
from threading import Thread as ServiceThread
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

from integrations.nuke17 import domino_upd_nuke as upd


class FakeKnob:
    def __init__(self, name, label="", value=""):
        self._name = name
        self.label = label
        self._value = value
        self.enabled = True
        self.visible = True
        self.flags = set()

    def name(self):
        return self._name

    def value(self):
        return self._value

    def getText(self):
        return self._value

    def setValue(self, value):
        self._value = value

    def setEnabled(self, enabled):
        self.enabled = enabled

    def setVisible(self, visible):
        self.visible = visible

    def setCommand(self, command):
        self.setValue(command)

    def setFlag(self, flag):
        self.flags.add(flag)

    def setTooltip(self, tooltip):
        self.tooltip = tooltip


class FakeWrite:
    def __init__(self):
        self.knobs = {"file": FakeKnob("file", value="D:/Workspace/render/shot.####.exr")}
        self.knobs["frame_mode"] = FakeKnob("frame_mode", value="expression")
        self.knobs["frame"] = FakeKnob("frame", value="frame")

    def __getitem__(self, name):
        return self.knobs[name]

    def Class(self):
        return "Write"

    def name(self):
        return "Write1"

    def knob(self, name):
        return self.knobs.get(name)

    def addKnob(self, knob):
        name = knob.name()
        if name in self.knobs:
            raise ValueError(f"Knob already exists: {name}")
        self.knobs[name] = knob

    def removeKnob(self, knob):
        del self.knobs[knob.name()]


class FakeNuke(ModuleType):
    TABBEGINCLOSEDGROUP = 1
    TABENDGROUP = -1
    DO_NOT_WRITE = 2
    STARTLINE = 4
    Tab_Knob = FakeKnob
    Text_Knob = FakeKnob
    PyScript_Knob = FakeKnob
    File_Knob = FakeKnob
    PyCustom_Knob = FakeKnob

    def __init__(self, node):
        super().__init__("nuke")
        self.thisNode = Mock(return_value=node)
        self.thisKnob = Mock()
        self.allNodes = Mock(return_value=[node])
        self.menu = Mock()
        self.addOnUserCreate = Mock()
        self.addOnScriptLoad = Mock()
        self.addOnDestroy = Mock()
        self.addKnobChanged = Mock()
        self.message = Mock()
        self.getFilename = Mock(return_value=None)
        self.root = Mock()
        self.root.return_value.proxy.return_value = False
        self.views = Mock(return_value=["main"])
        self.executeInMainThread = Mock(side_effect=self.run_callback)

    @staticmethod
    def run_callback(callback, args):
        callback(*args)


class NukePropertiesTests(unittest.TestCase):
    def test_studio_aliases_drive_a_saved_run_against_synthetic_exrs(self):
        from domino_upd.local_app import LocalHandler, LocalServer
        from domino_upd.run_workspace import RunWorkspace
        from integrations.nuke17 import domino_upd_studio as studio

        class InlineWorker:
            def __init__(self, target, args, daemon):
                self.target, self.args = target, args

            def start(self):
                self.target(*self.args)

        with tempfile.TemporaryDirectory() as folder:
            workspace = Path(folder)
            fixtures = Path(__file__).resolve().parents[1] / "fixtures/exr"
            shutil.copyfile(fixtures / "contract.json", workspace / "receiver.json")
            shutil.copytree(fixtures / "delivery", workspace / "delivery")
            (workspace / "delivery/images/shot.1002.exr").unlink()
            config = workspace / "studio.json"
            config.write_text(json.dumps({"version": 1,
                "environment_aliases": {"DOMINO_UPD_WORKSPACE": "PIPE_ROOT", "DOMINO_UPD_PROJECT": "PIPE_SHOW", "DOMINO_UPD_SHOT": "PIPE_SHOT", "DOMINO_UPD_TASK": "PIPE_TASK"},
                "requirements": [{"project": "External_Show", "shot": "SEQ020_SH0030", "task": "Comp", "contract": "receiver.json"}]}), encoding="utf-8")
            self.node["file"].setValue(str(workspace / "delivery/images/shot.####.exr"))
            with LocalServer(RunWorkspace(workspace), 0) as server:
                thread = ServiceThread(target=server.serve_forever, kwargs={"poll_interval": .01})
                thread.start()
                try:
                    environment = {"PIPE_ROOT": str(workspace), "PIPE_SHOW": "External_Show", "PIPE_SHOT": "SEQ020_SH0030", "PIPE_TASK": "Comp", "DOMINO_UPD_PORT": str(server.server_port)}
                    with patch.dict(upd.os.environ, environment, clear=True), patch.object(LocalHandler, "log_message"), patch.object(upd, "Thread", InlineWorker):
                        studio.configure(config, upd)
                        upd.check_node(self.node)
                    self.assertIn("Missing frame 1002", self.node["domino_upd_result"].value())
                    self.assertTrue(self.node["domino_upd_report"].enabled)
                    self.assertEqual(len(server.workspace.list_runs()), 1)
                    self.assertIn("External_Show", self.node["domino_upd_context"].value())
                finally:
                    server.shutdown()
                    thread.join()

    def setUp(self):
        self.node = FakeWrite()
        self.nuke = FakeNuke(self.node)
        self.record = {"id": "1234567890abcdef" * 2, "report": {"status": "pass"}}
        self.signature = ("payload", 8765, "requirements hash")
        self.enterContext(patch.dict(sys.modules, {"nuke": self.nuke}))
        self.enterContext(patch.dict(upd.os.environ, {
            "DOMINO_UPD_WORKSPACE": "D:/Workspace",
            "DOMINO_UPD_PROJECT": "Northline",
            "DOMINO_UPD_SHOT": "nl_010",
            "DOMINO_UPD_TASK": "Comp",
            "DOMINO_UPD_REQUIREMENTS": "D:/Workspace/default.json",
        }, clear=True))
        self.enterContext(patch.multiple(
            upd, _installed=False, _running=False, _requirements_provider=None, _last_results={},
            _attached_nodes={}, _output_adapters={},
            _context_adapter=None, _context_knobs=set(),
            _panel_contexts={}, _panel_statuses={}, _panels={}, _checking_node=None,
        ))

    def test_attaches_native_tab_once(self):
        upd.attach_to_node()
        tab = self.node["domino_upd_tab"]
        knob_count = len(self.node.knobs)

        upd.attach_to_node(self.node)

        self.assertIs(self.node["domino_upd_tab"], tab)
        self.assertEqual(len(self.node.knobs), knob_count)
        self.assertEqual(tab.label, "Domino UPD")
        self.assertEqual(self.node["domino_upd_context"].value(), "Northline / nl_010 / Comp")
        self.assertFalse(self.node["domino_upd_report"].enabled)
        self.assertEqual(
            [name for name, knob in self.node.knobs.items() if name.startswith("domino_upd_") and knob.visible],
            ["domino_upd_tab", "domino_upd_panel"],
        )

    def test_migration_removes_legacy_layout_and_preserves_override_and_studio_knobs(self):
        names = ("domino_upd_tab", "domino_upd_settings", "domino_upd_settings_end", "domino_upd_help")
        for name in names:
            self.node.addKnob(FakeKnob(name))
        studio_knob = FakeKnob("studio_destination", value="unchanged")
        override = FakeKnob("domino_upd_requirements", value="D:/Workspace/studio.json")
        self.node.addKnob(studio_knob)
        self.node.addKnob(override)

        upd.attach_to_node(self.node)

        self.assertIs(self.node["domino_upd_requirements"], override)
        self.assertEqual(override.value(), "D:/Workspace/studio.json")
        self.assertFalse(override.visible)
        self.assertIs(self.node["studio_destination"], studio_knob)
        self.assertEqual(studio_knob.value(), "unchanged")
        self.assertTrue(studio_knob.visible)
        self.assertTrue(all(self.node.knob(name) is None for name in names[1:]))
        self.assertEqual(list(self.node.knobs)[-2:], ["domino_upd_tab", "domino_upd_panel"])

    def test_reopening_or_reinstalling_preserves_completed_report(self):
        upd.install()
        with patch.object(upd, "_prepare", return_value=(None, None, self.signature)):
            upd._finish(self.nuke, self.node, 8765, self.signature, self.record, None)
        upd.attach_to_node(self.node)
        upd.install()
        self.assertIn("Passed", self.node["domino_upd_result"].value())
        self.assertTrue(self.node["domino_upd_report"].enabled)
        self.node["domino_upd_check"].setEnabled(False)
        upd._refresh_existing()
        self.assertFalse(self.node["domino_upd_report"].enabled)
        self.assertTrue(self.node["domino_upd_check"].enabled)

    def test_prepare_reads_a_real_local_contract_and_derives_the_request(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Path(folder)
            contract = workspace / "receiver.json"
            contract.write_text(json.dumps({"contract_version": "0.2", "sequences": [
                {"pattern": "images/different_shot.{frame}.exr", "padding": 4}]}), encoding="utf-8")
            delivery = workspace / "corrected"
            (delivery / "images").mkdir(parents=True)
            self.node["file"].setValue(str(delivery / "images/different_shot.####.exr"))
            with patch.dict(upd.os.environ, {"DOMINO_UPD_WORKSPACE": str(workspace),
                                            "DOMINO_UPD_REQUIREMENTS": str(contract)}):
                upd.attach_to_node(self.node)
                context, payload, signature = upd._prepare(self.nuke, self.node)
                self.assertEqual(payload["delivery_path"], "corrected")
                self.assertEqual(payload["output_pattern"], "images/different_shot.{frame}.exr")
                self.assertEqual(context["requirements_source"], "environment")
                self.assertEqual(payload["requirements_sha256"], sha256(contract.read_bytes()).hexdigest())
                self.assertEqual(signature[2], payload["requirements_sha256"])
                contract.write_text(contract.read_text(encoding="utf-8") + "\n", encoding="utf-8")
                _, revised_payload, revised_signature = upd._prepare(self.nuke, self.node)
                self.assertNotEqual(signature, revised_signature)
                self.assertNotEqual(payload["requirements_sha256"], revised_payload["requirements_sha256"])
                self.assertEqual(revised_payload["requirements_sha256"], sha256(contract.read_bytes()).hexdigest())
                self.node["file"].setValue(str(delivery / "images/unrelated.####.exr"))
                with self.assertRaisesRegex(ValueError, "does not match"):
                    upd._prepare(self.nuke, self.node)

    def test_legacy_hidden_override_is_preserved_without_a_duplicate(self):
        self.node.addKnob(FakeKnob("domino_upd_requirements", value="D:/Workspace/legacy.json"))
        upd.attach_to_node(self.node)
        self.assertEqual(self.node["domino_upd_requirements"].value(), "D:/Workspace/legacy.json")

    def test_property_commands_use_the_installed_module_instance(self):
        upd.attach_to_node(self.node)
        command = self.node["domino_upd_refresh"].value()
        with patch.object(upd, "refresh_node") as refresh:
            exec(command, {})
        refresh.assert_called_once_with(self.node)

    def test_alias_knob_edits_invalidate_the_previous_result(self):
        upd.attach_to_node(self.node)
        self.node.addKnob(FakeKnob("studio_shot", value="other_shot"))
        upd.register_context_adapter(lambda node, environment: (node, environment), watched_knobs=["studio_shot"])
        with patch.object(upd, "_prepare", return_value=(None, None, self.signature)):
            upd._finish(self.nuke, self.node, 8765, self.signature, self.record, None)
        self.nuke.thisKnob.return_value = self.node["studio_shot"]
        upd._knob_changed()
        self.assertFalse(self.node["domino_upd_report"].enabled)

    def test_existing_properties_receive_the_setup_controls_once(self):
        upd.attach_to_node(self.node)
        for name in ("domino_upd_diagnose", "domino_upd_setup"):
            self.node.removeKnob(self.node[name])
        upd.attach_to_node(self.node)
        count = len(self.node.knobs)
        upd.attach_to_node(self.node)
        self.assertEqual(count, len(self.node.knobs))
        self.assertIsNotNone(self.node.knob("domino_upd_diagnose"))

    def test_inner_write_edits_invalidate_the_custom_output_result(self):
        outer = FakeWrite()
        outer.Class = lambda: "StudioWrite"
        upd.register_output_adapter("StudioWrite", lambda node: self.node)
        upd.attach_to_node(outer)
        with patch.object(upd, "_prepare", return_value=(None, None, self.signature)):
            upd._finish(self.nuke, outer, 8765, self.signature, self.record, None)
        self.nuke.thisKnob.return_value = self.node["file"]
        upd._knob_changed()
        self.assertFalse(outer["domino_upd_report"].enabled)
        self.assertIn("No check has been run", outer["domino_upd_result"].value())

    def test_loaded_custom_node_without_adapter_cannot_show_a_valid_old_result(self):
        outer = FakeWrite()
        outer.Class = lambda: "StudioWrite"
        upd.register_output_adapter("StudioWrite", lambda node: self.node)
        upd.attach_to_node(outer)
        with patch.object(upd, "_prepare", return_value=(None, None, self.signature)):
            upd._finish(self.nuke, outer, 8765, self.signature, self.record, None)
        upd._output_adapters.clear()
        self.nuke.allNodes.return_value = [outer]
        upd._refresh_existing()
        self.assertFalse(outer["domino_upd_report"].enabled)
        self.assertIn("Setup needed", outer["domino_upd_result"].value())

    def test_reset_changes_only_one_nodes_requirements_override(self):
        other_node = FakeWrite()
        for node, name in ((self.node, "first"), (other_node, "second")):
            upd.attach_to_node(node)
            node["domino_upd_requirements"].setValue(f"D:/Workspace/{name}.json")
            upd.refresh_node(node)
            self.assertIn(rf"D:\Workspace\{name}.json", node["domino_upd_active_requirements"].value())

        upd.use_resolved_requirements(self.node)

        self.assertEqual(self.node["domino_upd_requirements"].value(), "")
        self.assertIn(r"D:\Workspace\default.json", self.node["domino_upd_active_requirements"].value())
        self.assertEqual(other_node["domino_upd_requirements"].value(), "D:/Workspace/second.json")
        self.assertIn(r"D:\Workspace\second.json", other_node["domino_upd_active_requirements"].value())

    def test_refresh_shows_invalid_context_inline(self):
        upd.attach_to_node(self.node)
        with patch.dict(upd.os.environ, {"DOMINO_UPD_PORT": "invalid"}):
            upd.refresh_node(self.node)

        status = self.node["domino_upd_result"].value()
        self.assertIn("Setup needed", status)
        self.assertIn("DOMINO_UPD_PORT", status)
        self.assertNotIn("default.json", self.node["domino_upd_active_requirements"].value())
        self.assertFalse(self.node["domino_upd_report"].enabled)
        self.nuke.message.assert_not_called()

    def test_previous_inputs_keep_the_exact_completed_report(self):
        upd.attach_to_node(self.node)
        changed_signature = ("edited payload", 8766, "requirements hash")
        with patch.object(upd, "_prepare", return_value=(None, None, changed_signature)):
            upd._finish(self.nuke, self.node, 8765, self.signature, self.record, None)

        self.assertIn("Previous inputs: Passed", self.node["domino_upd_result"].value())
        self.assertTrue(self.node["domino_upd_report"].enabled)
        with patch.object(upd.webbrowser, "open") as open_url:
            upd.open_report(self.node)
        open_url.assert_called_once_with(f"http://127.0.0.1:8765/?run={self.record['id']}")

    def test_background_error_reaches_inline_status_on_main_thread(self):
        upd.attach_to_node(self.node)
        self.node["domino_upd_check"].setEnabled(False)
        upd._running = True
        error = "Could not reach Domino UPD. Start the local app and check its port."

        with patch.object(upd, "submit_check", side_effect=ValueError(error)):
            upd._check_in_background(self.nuke, self.node, 8765, {}, self.signature)

        self.nuke.executeInMainThread.assert_called_once()
        status = self.node["domino_upd_result"].value()
        self.assertIn("Check could not complete", status)
        self.assertIn(error, status)
        self.assertTrue(self.node["domino_upd_check"].enabled)
        self.assertFalse(self.node["domino_upd_report"].enabled)
        self.assertFalse(upd._running)
        self.nuke.message.assert_not_called()

    def test_invalid_check_does_not_start_a_worker_or_http_request(self):
        upd.attach_to_node(self.node)
        with patch.dict(upd.os.environ, {"DOMINO_UPD_REQUIREMENTS": ""}):
            with patch.object(upd, "Thread") as worker, patch.object(upd, "HTTPConnection") as http:
                upd.check_node(self.node)

        worker.assert_not_called()
        http.assert_not_called()
        self.assertIn("Check needs attention", self.node["domino_upd_result"].value())
        self.assertIn("Choose receiver requirements", self.node["domino_upd_result"].value())
        self.assertTrue(self.node["domino_upd_check"].enabled)
        self.assertFalse(self.node["domino_upd_report"].enabled)
        self.nuke.message.assert_not_called()

    def test_install_registers_each_callback_once_and_attaches_existing_write(self):
        upd.install()
        upd.install()

        self.nuke.menu.assert_called_once_with("Nuke")
        self.nuke.menu.return_value.addCommand.assert_called_once_with(
            "Domino UPD/Show check tab on selected output", upd.check_selected_write,
        )
        self.nuke.addOnUserCreate.assert_called_once_with(upd.attach_to_node, nodeClass="Write")
        self.nuke.addOnScriptLoad.assert_called_once_with(upd._refresh_existing)
        self.nuke.addKnobChanged.assert_called_once_with(upd._knob_changed)
        self.nuke.addOnDestroy.assert_called_once_with(upd._remove_node)
        self.assertIsNotNone(self.node.knob("domino_upd_tab"))

    def test_file_and_requirements_edits_invalidate_the_previous_result(self):
        upd.attach_to_node(self.node)
        edits = {
            "file": "D:/Workspace/redelivery/shot.####.exr",
            "domino_upd_requirements": "D:/Workspace/override.json",
        }
        for name, value in edits.items():
            with self.subTest(knob=name):
                with patch.object(upd, "_prepare", return_value=(None, None, self.signature)):
                    upd._finish(self.nuke, self.node, 8765, self.signature, self.record, None)
                self.assertTrue(self.node["domino_upd_report"].enabled)

                knob = self.node[name]
                knob.setValue(value)
                self.nuke.thisKnob.return_value = knob
                upd._knob_changed()

                self.assertIn("No check has been run", self.node["domino_upd_result"].value())
                self.assertFalse(self.node["domino_upd_report"].enabled)
                with patch.object(upd.webbrowser, "open") as open_url:
                    upd.open_report(self.node)
                open_url.assert_not_called()
