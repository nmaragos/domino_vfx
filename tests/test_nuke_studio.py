import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from integrations.nuke17 import domino_upd_nuke as upd
from integrations.nuke17 import domino_upd_studio as studio
from integrations.nuke17.domino_upd_context import resolve_context


class StudioNode:
    def __init__(self, **knobs):
        self.knobs = {name: Mock(value=Mock(return_value=value)) for name, value in knobs.items()}

    def knob(self, name):
        return self.knobs.get(name)


class NukeStudioTests(unittest.TestCase):
    def test_windows_environment_alias_lookup_is_case_insensitive(self):
        adapter = studio.make_context_adapter({"version": 1, "environment_aliases": {"DOMINO_UPD_SHOT": "studio_shot"}})
        with patch.object(studio.os, "name", "nt"):
            _, environment = adapter(None, {"STUDIO_SHOT": "SH010"})
        self.assertEqual(environment["DOMINO_UPD_SHOT"], "SH010")

    def test_mapping_identities_are_normalized_like_resolved_context(self):
        config = {"version": 1, "requirements": [{"project": " SHOW ", "shot": " shot ", "task": " Comp ", "contract": "receiver.json"}]}
        provider = studio.make_requirements_provider(config)
        self.assertEqual(provider({"workspace": "D:/Workspace", "project": "SHOW", "shot": "shot", "task": "Comp"}), r"D:\Workspace\receiver.json")

    def test_original_knob_with_getvalue_remains_supported(self):
        class Knob:
            def getValue(self):
                return "shot"
        class Node:
            def knob(self, name):
                return Knob() if name == "domino_upd_shot" else None
        proxy = studio.NodeContext(Node(), {})
        self.assertEqual(proxy.knob("domino_upd_shot").getValue(), "shot")

    def setUp(self):
        self.receiver = {
            "project": "Skyline S2",
            "shot": "sq034_sh0180",
            "task": "comp-final_v2",
            "contract": "delivery/receiver/skyline-comp.json",
        }
        self.configuration = {
            "version": 1,
            "environment_aliases": {
                "DOMINO_UPD_WORKSPACE": "STUDIO_WORKSPACE",
                "DOMINO_UPD_PROJECT": "STUDIO_PROJECT",
            },
            "node_aliases": {"domino_upd_shot": "studio_shot", "domino_upd_task": "studio_task"},
            "requirements": [self.receiver],
            "output_nodes": {"StudioRender": "Output.WriteEXR", "StudioPlate": "WritePlate"},
        }
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "studio.json"

    def test_rejects_duplicate_json_keys_inside_configuration(self):
        self.path.write_text(
            '{"version": 1, "node_aliases": {"domino_upd_shot": "one", "domino_upd_shot": "two"}}',
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "Duplicate studio configuration key: domino_upd_shot"):
            studio.load_configuration(self.path)

    def test_rejects_boolean_version_and_unknown_configuration_keys(self):
        for config in (
            {"version": True},
            {"version": 1, "unexpected": {}},
        ):
            with self.subTest(config=config), self.assertRaisesRegex(ValueError, "version 1 with documented fields"):
                studio.validate_configuration(config)
        with self.assertRaisesRegex(ValueError, "node_aliases must map documented Domino names"):
            studio.validate_configuration({"version": 1, "node_aliases": {"unexpected": "studio_shot"}})

    def test_rejects_receiver_paths_outside_the_workspace(self):
        for path in ("../receiver.json", "contracts/../receiver.json", "D:/receiver.json", "/receiver.json"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "workspace-relative JSON paths"):
                studio.validate_configuration({"version": 1, "requirements": [dict(self.receiver, contract=path)]})

    def test_rejects_duplicate_receiver_identity_with_a_different_contract(self):
        duplicate = dict(self.receiver, contract="delivery/receiver/other.json")
        with self.assertRaisesRegex(ValueError, "Duplicate project/shot/task receiver mapping"):
            studio.validate_configuration({"version": 1, "requirements": [self.receiver, duplicate]})

    def test_aliases_fill_empty_values_without_overwriting_canonical_inputs(self):
        node = StudioNode(
            domino_upd_shot="sq034_sh0180",
            studio_shot="other_shot",
            domino_upd_task="  ",
            studio_task="comp-final_v2",
        )
        original_environment = {
            "DOMINO_UPD_WORKSPACE": " ",
            "STUDIO_WORKSPACE": "D:/Workspace",
            "DOMINO_UPD_PROJECT": "Skyline S2",
            "STUDIO_PROJECT": "Other Project",
        }
        original_knobs = dict(node.knobs)
        environment_before = dict(original_environment)

        adapt = studio.make_context_adapter(self.configuration)
        adapted_node, adapted_environment = adapt(node, original_environment)
        context = resolve_context(adapted_node, adapted_environment)

        self.assertEqual(context["workspace"], r"D:\Workspace")
        self.assertEqual(context["project"], "Skyline S2")
        self.assertEqual(context["shot"], "sq034_sh0180")
        self.assertEqual(context["task"], "comp-final_v2")
        self.assertIs(adapted_node.knob("domino_upd_shot"), node.knob("domino_upd_shot"))
        self.assertIs(adapted_node.knob("domino_upd_task"), node.knob("studio_task"))
        self.assertEqual(original_environment, environment_before)
        self.assertEqual(node.knobs, original_knobs)
        self.assertEqual(node.knob("domino_upd_task").value(), "  ")

    def test_provider_only_resolves_an_exact_receiver_mapping(self):
        provider = studio.make_requirements_provider(self.configuration)
        context = {
            "workspace": "D:/Workspace",
            "project": self.receiver["project"],
            "shot": self.receiver["shot"],
            "task": self.receiver["task"],
        }

        self.assertEqual(provider(context), r"D:\Workspace\delivery\receiver\skyline-comp.json")
        for field, value in (("project", "Another show"), ("shot", "sq034_sh0190"), ("task", None)):
            with self.subTest(field=field):
                self.assertIsNone(provider(dict(context, **{field: value})))

    def test_configure_registers_adapters_before_installing_and_refreshing(self):
        self.path.write_text(json.dumps(self.configuration), encoding="utf-8")
        integration = Mock()

        studio.configure(self.path, integration)

        self.assertEqual([call[0] for call in integration.method_calls], [
            "register_context_adapter", "register_requirements_provider", "register_output_adapter",
            "register_output_adapter", "install", "refresh_all_contexts",
        ])
        ctx_registration = integration.register_context_adapter.call_args
        self.assertEqual(set(ctx_registration.kwargs["watched_knobs"]), {"studio_shot", "studio_task"})
        adapted_node, adapted_environment = ctx_registration.args[0](
            StudioNode(studio_shot=self.receiver["shot"]),
            {"STUDIO_WORKSPACE": "D:/Workspace", "STUDIO_PROJECT": self.receiver["project"]},
        )
        self.assertEqual(adapted_node.knob("domino_upd_shot").value(), self.receiver["shot"])
        self.assertEqual(adapted_environment["DOMINO_UPD_WORKSPACE"], "D:/Workspace")
        provider = integration.register_requirements_provider.call_args.args[0]
        self.assertEqual(
            provider(dict(self.receiver, workspace=adapted_environment["DOMINO_UPD_WORKSPACE"])),
            r"D:\Workspace\delivery\receiver\skyline-comp.json",
        )
        output_adapters = dict(call.args for call in integration.register_output_adapter.call_args_list)
        for node_class, internal in self.configuration["output_nodes"].items():
            with self.subTest(node_class=node_class):
                write = Mock()
                group = Mock(node=Mock(return_value=write))
                self.assertIs(output_adapters[node_class](group), write)
                group.node.assert_called_once_with(internal)

    def test_invalid_bootstrap_blocks_context_despite_valid_launcher_defaults(self):
        self.path.write_text('{"version": true}', encoding="utf-8")
        with patch.dict(studio.os.environ, {
            "DOMINO_UPD_STUDIO_CONFIG": str(self.path),
            "DOMINO_UPD_WORKSPACE": "D:/Workspace",
            "DOMINO_UPD_REQUIREMENTS": "D:/Workspace/default.json",
        }, clear=True), patch.multiple(upd, _context_adapter=None, _context_knobs=set()):
            with patch.object(upd, "install") as install:
                studio.bootstrap()
            install.assert_called_once_with()
            with self.assertRaisesRegex(ValueError, "Studio configuration could not load:.*version 1"):
                upd._context(None)
