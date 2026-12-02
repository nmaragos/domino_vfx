from contextlib import nullcontext
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from integrations.houdini import domino_upd_houdini_demo as demo


class DemoSceneTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.workspace = directory / "Copperline"
        self.scene = self.workspace / "scene.usda"
        self.contracts = self.workspace / "contracts"
        self.contracts.mkdir(parents=True)
        (self.workspace / "README.txt").write_text("Copperline | Orbital Pump Assembly\n", encoding="utf-8")
        self.scene.write_text("#usda 1.0\n", encoding="utf-8")
        for product in ("beauty", "utility"):
            (self.contracts / f"{product}.json").write_text(
                json.dumps({"contract_id": f"copperline-cpu-reference-{product}"}), encoding="utf-8"
            )
        self.enterContext(patch.dict(os.environ, {
            "DOMINO_UPD_LAUNCHER_DEMO": "1", "DOMINO_UPD_WORKSPACE": str(self.workspace),
        }))

        self.file_parm = Mock(**{"description.return_value": "File", "evalAsString.return_value": self.scene.as_posix()})
        self.file_count = Mock(**{"description.return_value": "Number of Files"})
        self.mode = Mock(**{
            "description.return_value": "Sublayer Type",
            "menuLabels.return_value": ("Sublayer Inputs", "Sublayer Files"),
            "menuItems.return_value": ("inputs", "files"),
        })
        self.node = Mock()
        self.node.parms.side_effect = [(self.mode, self.file_count), (self.mode, self.file_count, self.file_parm)]
        self.node.path.return_value = "/stage/Copperline_Native_Scene1"
        self.stage = Mock(**{"createNode.return_value": self.node})
        self.viewer = Mock(spec_set=["setPwd", "setIsCurrentTab"])

        self.hou = ModuleType("hou")
        self.hou.Error = type("HouError", (Exception,), {})
        self.hou.isUIAvailable = Mock(return_value=True)
        self.hou.hipFile = Mock(**{"isNewFile.return_value": True})
        self.hou.setFps = Mock()
        self.hou.setFrame = Mock()
        self.hou.playbar = Mock()
        self.hou.node = Mock(return_value=self.stage)
        self.hou.undos = SimpleNamespace(group=Mock(side_effect=lambda _: nullcontext()))
        self.hou.ui = Mock(**{"paneTabOfType.return_value": self.viewer})
        self.hou.paneTabType = SimpleNamespace(SceneViewer="SceneViewer")
        self.hou.severityType = SimpleNamespace(Error="Error")
        self.callbacks = []
        deferred = ModuleType("hdefereval")
        deferred.executeDeferred = self.callbacks.append
        self.enterContext(patch.object(demo, "_scene_timeline", return_value=(1011, 1018, 24.0)))
        self.enterContext(patch.dict(sys.modules, {"hou": self.hou, "hdefereval": deferred}))

    def test_python_shell_call_defers_every_houdini_operation_and_displays_new_sublayer(self):
        worker = Thread(target=demo.open_demo_scene)
        worker.start()
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive())
        self.hou.isUIAvailable.assert_not_called()
        self.stage.createNode.assert_not_called()
        self.assertEqual(len(self.callbacks), 1)
        self.callbacks.pop()()

        self.hou.node.assert_called_once_with("/stage")
        self.stage.createNode.assert_called_once_with("sublayer", "Copperline_Native_Scene")
        self.mode.set.assert_called_once_with("files")
        self.file_count.set.assert_called_once_with(1)
        self.file_parm.set.assert_called_once_with(self.scene.as_posix())
        self.node.setDisplayFlag.assert_called_once_with(True)
        self.node.destroy.assert_not_called()
        self.viewer.setPwd.assert_called_once_with(self.stage)
        self.viewer.setIsCurrentTab.assert_called_once_with()
        self.hou.setFps.assert_called_once_with(24.0)
        self.hou.playbar.setUseIntegerFrames.assert_called_once_with(True)
        self.hou.playbar.setFrameRange.assert_called_once_with(1011, 1018)
        self.hou.playbar.setPlaybackRange.assert_called_once_with(1011, 1018)
        self.hou.playbar.setRestrictRange.assert_called_once_with(True)
        self.hou.setFrame.assert_called_once_with(1011)
        self.hou.ui.displayMessage.assert_not_called()
        self.assertIn("24 fps", self.hou.ui.setStatusMessage.call_args.args[0])
        self.assertIn("/Copperline/Camera", self.hou.ui.setStatusMessage.call_args.args[0])

    def test_non_demo_invocation_never_creates_nodes(self):
        del os.environ["DOMINO_UPD_LAUNCHER_DEMO"]
        demo.open_demo_scene()
        self.callbacks.pop()()
        self.stage.createNode.assert_not_called()
        self.assertIn("Synthetic Demo", self.hou.ui.displayMessage.call_args.args[0])

    def test_marker_and_both_contracts_are_required(self):
        marker = self.workspace / "README.txt"
        marker.write_text("Studio workspace\n", encoding="utf-8")
        demo.open_demo_scene()
        self.callbacks.pop()()
        self.assertIn("generated Copperline", self.hou.ui.displayMessage.call_args.args[0])

        marker.write_text("Copperline | Orbital Pump Assembly\n", encoding="utf-8")
        for product in ("beauty", "utility"):
            with self.subTest(product=product):
                contract = self.contracts / f"{product}.json"
                original = contract.read_text(encoding="utf-8")
                contract.write_text('{"contract_id": "production"}', encoding="utf-8")
                demo.open_demo_scene()
                self.callbacks.pop()()
                self.assertIn(f"CPU reference contract for {product}", self.hou.ui.displayMessage.call_args.args[0])
                contract.write_text(original, encoding="utf-8")
        self.stage.createNode.assert_not_called()

    def test_scene_resolving_outside_workspace_is_rejected(self):
        outside = self.workspace.parent / "outside.usda"
        outside.write_text("#usda 1.0\n", encoding="utf-8")
        resolve = Path.resolve

        def resolve_path(path, *args, **kwargs):
            return outside if path == self.scene else resolve(path, *args, **kwargs)

        with patch.object(Path, "resolve", resolve_path):
            demo.open_demo_scene()
            self.callbacks.pop()()
        self.stage.createNode.assert_not_called()
        self.assertIn("scene.usda inside", self.hou.ui.displayMessage.call_args.args[0])

    def test_saved_hip_session_is_rejected(self):
        self.hou.hipFile.isNewFile.return_value = False
        demo.open_demo_scene()
        self.callbacks.pop()()
        self.stage.createNode.assert_not_called()
        self.assertIn("unsaved Houdini scene", self.hou.ui.displayMessage.call_args.args[0])

    def test_unusable_file_parameter_rolls_back_new_node_before_display(self):
        self.file_parm.evalAsString.return_value = "expanded.usda"
        demo.open_demo_scene()
        self.callbacks.pop()()
        self.node.destroy.assert_called_once_with()
        self.node.setDisplayFlag.assert_not_called()
        self.viewer.setPwd.assert_not_called()
        self.assertIn("expanded", self.hou.ui.displayMessage.call_args.args[0])

    @unittest.skipUnless(find_spec("pxr"), "requires standalone OpenUSD")
    def test_scene_timeline_uses_authored_usd_metadata(self):
        from pxr import Usd

        stage = Usd.Stage.CreateNew(str(self.scene))
        stage.SetStartTimeCode(1011)
        stage.SetEndTimeCode(1018)
        stage.SetTimeCodesPerSecond(24)
        stage.GetRootLayer().Save()
        self.assertEqual(demo._scene_timeline(self.scene), (1011, 1018, 24.0))
