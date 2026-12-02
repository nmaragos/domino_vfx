import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, call, patch
from urllib.request import urlopen

from domino_upd.dcc_launcher import LaunchContext, Launcher, discover_executable, read_catalog
from domino_upd.local_app import LocalServer
from domino_upd.run_workspace import RunWorkspace
from domino_upd.service_health import health, workspace_fingerprint
from integrations.nuke17.domino_upd_demo import create_demo


class LauncherTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.executable = self.root / "A DCC.exe"
        self.executable.touch()
        self.launcher = Launcher()
        self.addCleanup(self.launcher.close)
        self.enterContext(patch("domino_upd.dcc_launcher.find_spec", return_value=True))
        self.spawn = self.enterContext(patch("domino_upd.dcc_launcher.Popen"))

    def test_catalog_validates_and_deduplicates_launch_context(self):
        catalog = self.root / "catalog.csv"
        catalog.write_text("project,shot,task\nShow,shot_2,Comp\nShow,shot_1,Comp\nShow,shot_1,Comp\n")
        self.assertEqual(read_catalog(catalog), (LaunchContext("Show", "shot_1", "Comp"),
                                                 LaunchContext("Show", "shot_2", "Comp")))
        catalog.write_text('project,shot,task\nShow,shot_1,"Comp\n')
        with self.assertRaisesRegex(ValueError, "CSV formatting"):
            read_catalog(catalog)

    def test_discovery_uses_numeric_versions_in_standard_install_folders(self):
        nuke = self.root / "Nuke17.1v10" / "Nuke17.1.exe"
        older = self.root / "Nuke17.1v2" / "Nuke17.1.exe"
        houdini = self.root / "Side Effects Software" / "Houdini 21.0.700" / "bin" / "houdini.exe"
        for executable in (nuke, older, houdini):
            executable.parent.mkdir(parents=True)
            executable.touch()
        with patch.dict(os.environ, {"ProgramFiles": str(self.root)}, clear=True):
            self.assertEqual(discover_executable("nuke"), nuke)
            self.assertEqual(discover_executable("houdini"), houdini)

    def test_studio_locks_inherited_context_and_passes_each_argument_intact(self):
        with patch.dict(os.environ, {"DOMINO_UPD_PROJECT": "US", "DOMINO_UPD_SHOT": "shot_1",
                                    "DOMINO_UPD_WORKSPACE": str(self.root), "NUKE_PATH": "custom"}, clear=True):
            with self.assertRaisesRegex(ValueError, "calling pipeline"):
                self.launcher.launch("nuke", self.executable, demo=False, context=LaunchContext("Other", "shot_1", ""))
            result = self.launcher.launch("nuke", self.executable, demo=False, arguments=("a b.nk",))
            repeat = self.launcher.launch("nuke", self.executable, demo=False)
        command = self.spawn.call_args_list[0]
        self.assertEqual(command.args[0], [str(self.executable), "a b.nk"])
        env = command.kwargs["env"]
        self.assertEqual(env["DOMINO_UPD_PROJECT"], "US")
        self.assertNotIn("DOMINO_UPD_TASK", env)
        self.assertEqual(env["NUKE_PATH"].split(os.pathsep)[-1], "custom")
        self.assertEqual(result.url, repeat.url)
        self.assertEqual(env["DOMINO_UPD_PORT"], result.url.rsplit(":", 1)[-1])

    def test_owned_service_serves_the_launched_workspace(self):
        with patch.dict(os.environ, {}, clear=True):
            result = self.launcher.launch("nuke", self.executable, demo=False, workspace=self.root)
        with urlopen(f"{result.url}/api/health", timeout=2) as response:
            self.assertEqual(json.load(response)["workspace_fingerprint"], workspace_fingerprint(self.root))

    def test_handoff_checks_supplied_service_identity_before_startup(self):
        another = self.root / "another"
        another.mkdir()
        with patch("domino_upd.dcc_launcher.HTTPConnection") as http, patch.dict(os.environ, {
            "DOMINO_UPD_PORT": "8767",
            "DOMINO_UPD_USD_FILE": "studio-stage.usda", "DOMINO_UPD_USD_PRODUCT": "/Render/Products/Mattes",
            "DOMINO_UPD_REQUIREMENTS": "studio-contract.json",
        }, clear=True):
            response = http.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(health(self.root)).encode()
            with self.assertRaisesRegex(ValueError, "different workspace"):
                self.launcher.launch("houdini", self.executable, demo=False, workspace=another)
            self.spawn.assert_not_called()
            result = self.launcher.launch("houdini", self.executable, demo=False, workspace=self.root)
        self.assertEqual(result.url, "http://127.0.0.1:8767")
        self.assertFalse((another / ".domino-upd").exists())
        env = self.spawn.call_args.kwargs["env"]
        self.assertEqual(env["DOMINO_UPD_USD_FILE"], "studio-stage.usda")
        self.assertEqual(env["DOMINO_UPD_USD_PRODUCT"], "/Render/Products/Mattes")
        self.assertEqual(env["DOMINO_UPD_REQUIREMENTS"], "studio-contract.json")

    def test_handoff_reuses_matching_service_and_rejects_other_workspace(self):
        server = LocalServer(RunWorkspace(self.root), 0)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        another = self.root / "another"
        another.mkdir()
        with patch.dict(os.environ, {"DOMINO_UPD_PORT": str(server.server_port)}, clear=True):
            with self.assertRaisesRegex(ValueError, "different workspace"):
                self.launcher.launch("houdini", self.executable, demo=False, workspace=another)
            result = self.launcher.launch("houdini", self.executable, demo=False, workspace=self.root)
        self.assertEqual(result.url, server.url)
        self.assertFalse((another / ".domino-upd").exists())
        self.launcher.close()
        with urlopen(f"{server.url}/api/health", timeout=2) as response:
            self.assertEqual(response.status, 200)

    def test_demo_workspace_and_environment_are_separate_from_studio(self):
        demo_parent = self.root / "synthetic"
        demo_parent.mkdir()
        build = self.enterContext(patch("tools.generate_visual_demo.build_demo", side_effect=Path.mkdir))
        with patch("domino_upd.dcc_launcher.mkdtemp", return_value=str(demo_parent)), patch.dict(os.environ, {
            "DOMINO_UPD_WORKSPACE": "studio", "DOMINO_UPD_PORT": "wrong", "DOMINO_UPD_PROJECT": "Studio",
            "DOMINO_UPD_REQUIREMENTS": "studio.json", "DOMINO_UPD_STUDIO_CONFIG": "studio-config.json",
            "NUKE_PATH": "studio-plugins", "DOMINO_UPD_USD_FILE": "studio-stage.usda",
            "DOMINO_UPD_USD_PRODUCT": "/Render/Products/Matte",
        }, clear=True):
            result = self.launcher.launch("nuke", self.executable, demo=True, arguments=("studio.nk",))
            self.assertEqual(os.environ["DOMINO_UPD_PROJECT"], "Studio")
        command = self.spawn.call_args
        self.assertEqual(command.args[0], [str(self.executable)])
        self.assertEqual(command.kwargs["cwd"], demo_parent / "demo")
        env = command.kwargs["env"]
        self.assertEqual(env["DOMINO_UPD_PROJECT"], "COPPERLINE")
        self.assertEqual(env["DOMINO_UPD_SHOT"], "CLP_010")
        self.assertEqual(env["DOMINO_UPD_TASK"], "Comp")
        self.assertEqual(env["DOMINO_UPD_LAUNCHER_DEMO"], "1")
        self.assertNotIn("DOMINO_UPD_REQUIREMENTS", env)
        self.assertNotIn("DOMINO_UPD_STUDIO_CONFIG", env)
        self.assertNotIn("DOMINO_UPD_USD_FILE", env)
        self.assertNotIn("DOMINO_UPD_USD_PRODUCT", env)
        self.assertNotIn("studio-plugins", env["NUKE_PATH"])
        build.assert_called_once_with(result.workspace)

    def test_houdini_demo_sets_package_and_initial_copperline_binding(self):
        demo_parent = self.root / "synthetic"
        demo_parent.mkdir()
        build = self.enterContext(patch("tools.generate_visual_demo.build_demo", side_effect=Path.mkdir))
        with patch("domino_upd.dcc_launcher.mkdtemp", return_value=str(demo_parent)), patch.dict(os.environ, {
            "HOUDINI_PACKAGE_DIR": "studio-packages", "HOUDINI_USER_PREF_DIR": "studio-prefs",
            "HFS": "old-install", "HH": "old-scripts", "HHP": "old-python",
            "HOUDINI_UI_PATH": "old-ui", "HOUDINI_UI_APP_PATH": "old-app-ui",
            "SESI_LMHOST": "license-server", "DOMINO_UPD_USD_FILE": "studio.usda",
            "DOMINO_UPD_USD_PRODUCT": "/Render/Products/Studio", "DOMINO_UPD_REQUIREMENTS": "studio.json",
        }, clear=True):
            result = self.launcher.launch("houdini", self.executable, demo=True)
        env = self.spawn.call_args.kwargs["env"]
        self.assertEqual(Path(env["HOUDINI_PACKAGE_DIR"]).parent, Path(env["DOMINO_UPD_HOUDINI"]))
        self.assertEqual(Path(env["HOUDINI_USER_PREF_DIR"]).parents[1], result.workspace)
        self.assertFalse({"HFS", "HH", "HHP", "HOUDINI_UI_PATH", "HOUDINI_UI_APP_PATH"}.intersection(env))
        self.assertEqual(env["SESI_LMHOST"], "license-server")
        self.assertEqual(env["DOMINO_UPD_PROJECT"], "COPPERLINE")
        self.assertEqual(env["DOMINO_UPD_SHOT"], "CLP_010")
        self.assertEqual(env["DOMINO_UPD_TASK"], "Lighting")
        self.assertEqual(Path(env["DOMINO_UPD_USD_FILE"]), result.workspace / "original.usda")
        self.assertEqual(env["DOMINO_UPD_USD_PRODUCT"], "/Render/Products/Beauty")
        self.assertEqual(Path(env["DOMINO_UPD_REQUIREMENTS"]), result.workspace / "contracts" / "beauty.json")
        build.assert_called_once_with(result.workspace)


class NukeDemoTest(unittest.TestCase):
    def setUp(self):
        self.nuke = MagicMock()
        self.root = self.nuke.root.return_value
        self.root.name.return_value = "Root"
        self.upd = MagicMock()
        modules = {"nuke": self.nuke, "domino_upd_nuke": self.upd}
        self.enterContext(patch.dict(sys.modules, modules))
        self.enterContext(patch.dict(os.environ, {"DOMINO_UPD_WORKSPACE": str(Path(__file__).resolve().parents[1])}))

    def set_nodes(self, *classes):
        nodes = [SimpleNamespace(Class=lambda name=name: name) for name in classes]
        self.root.nodes.return_value = nodes

    def test_new_scene_with_default_viewer_gets_both_demo_writes(self):
        self.set_nodes("Viewer")
        original, corrected = MagicMock(), MagicMock()
        self.nuke.nodes.Write.side_effect = (original, corrected)
        self.assertEqual(create_demo(), [original, corrected])
        self.assertEqual([call.kwargs["name"] for call in self.nuke.nodes.Write.call_args_list],
                         ["Northline_Original", "Northline_Corrected"])

    def test_copperline_connects_four_real_file_reads_and_separate_check_writes(self):
        workspace = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        contracts = workspace / "contracts"
        contracts.mkdir()
        for product in ("beauty", "utility"):
            (contracts / f"{product}.json").write_text(json.dumps({
                "contract_id": f"copperline-cpu-reference-{product}",
            }), encoding="utf-8")
        for folder in ("delivery", "redelivery"):
            (workspace / folder / "images").mkdir(parents=True)
        viewer = MagicMock()
        viewer.Class.return_value = "Viewer"
        self.root.nodes.return_value = [viewer]
        self.nuke.activeViewer.return_value.node.return_value = viewer
        reads = [MagicMock() for _ in range(4)]
        writes = [MagicMock() for _ in range(4)]
        self.nuke.nodes.Read.side_effect = reads
        self.nuke.nodes.Write.side_effect = writes
        with patch.dict(os.environ, {"DOMINO_UPD_WORKSPACE": str(workspace)}):
            self.assertEqual(create_demo(), writes)

        self.nuke.nodes.Viewer.assert_not_called()
        self.assertEqual(viewer.setInput.call_args_list, [call(index, reader) for index, reader in enumerate(reads)])
        self.nuke.activeViewer.return_value.activateInput.assert_called_once_with(0)
        self.nuke.frame.assert_called_once_with(1014)
        cases = (("Beauty", "Original", "delivery"), ("Beauty", "Corrected", "redelivery"),
                 ("Utility", "Original", "delivery"), ("Utility", "Corrected", "redelivery"))
        for index, (product, version, folder) in enumerate(cases):
            with self.subTest(product=product, version=version):
                label = f"{product}_{version}"
                file = (workspace / folder / "images" / f"{product.lower()}.####.exr").as_posix()
                self.assertEqual(self.nuke.nodes.Read.call_args_list[index], call(
                    name=f"Read_{label}", file=file, first=1011, last=1018, origfirst=1011, origlast=1018,
                ))
                self.assertEqual(self.nuke.nodes.Write.call_args_list[index], call(name=f"Copperline_{label}", file=file))
                writes[index].setInput.assert_called_once_with(0, None)
                writes[index]["domino_upd_requirements"].setValue.assert_any_call(
                    (contracts / f"{product.lower()}.json").as_posix(),
                )
        self.nuke.show.assert_called_once_with(writes[0])

    def test_saved_scene_or_existing_comp_nodes_block_demo_creation(self):
        for name, classes in (("D:/test/saved.nk", ("Viewer",)), ("Root", ("Viewer", "Read"))):
            with self.subTest(name=name, classes=classes):
                self.root.name.return_value = name
                self.set_nodes(*classes)
                with self.assertRaises(ValueError):
                    create_demo()
                self.nuke.nodes.Write.assert_not_called()
