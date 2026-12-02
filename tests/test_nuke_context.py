from pathlib import PureWindowsPath
import unittest

from integrations.nuke17.domino_upd_context import resolve_context


class FakeKnob:
    def __init__(self, text):
        self.text = text

    def value(self):
        return self.text


class FakeGetValueKnob:
    def __init__(self, text):
        self.text = text

    def getValue(self):
        return self.text


class FakeNode:
    def __init__(self, **knobs):
        self.knobs = knobs

    def knob(self, name):
        return self.knobs.get(name)


class NukeContextTests(unittest.TestCase):
    def setUp(self):
        self.environ = {"DOMINO_UPD_WORKSPACE": "D:/Workspace"}

    def test_defaults_to_local_port_with_unresolved_optional_fields(self):
        node = FakeNode(file=FakeKnob("D:/Workspace/shot.####.exr"))
        self.assertEqual(resolve_context(node, self.environ), {
            "workspace": r"D:\Workspace",
            "port": 8765,
            "project": None,
            "shot": None,
            "task": None,
            "context_source": None,
            "requirements": None,
            "requirements_source": None,
        })

    def test_uses_launch_environment_without_a_node(self):
        self.environ.update({
            "DOMINO_UPD_PROJECT": "Northline",
            "DOMINO_UPD_SHOT": "nl_010",
            "DOMINO_UPD_TASK": "Comp",
            "DOMINO_UPD_REQUIREMENTS": "d:/workspace/contracts/receiver.JSON",
            "DOMINO_UPD_PORT": "65535",
        })
        self.assertEqual(resolve_context(None, self.environ), {
            "workspace": r"D:\Workspace",
            "port": 65535,
            "project": "Northline",
            "shot": "nl_010",
            "task": "Comp",
            "context_source": "environment",
            "requirements": r"d:\workspace\contracts\receiver.JSON",
            "requirements_source": "environment",
        })

    def test_node_identity_takes_precedence_per_field(self):
        self.environ.update({
            "DOMINO_UPD_PROJECT": "Northline",
            "DOMINO_UPD_SHOT": "nl_010",
            "DOMINO_UPD_TASK": "Comp",
        })
        node = FakeNode(
            domino_upd_shot=FakeGetValueKnob("nl_020"),
            domino_upd_task=FakeKnob("  "),
        )
        context = resolve_context(node, self.environ)
        self.assertEqual(context["project"], "Northline")
        self.assertEqual(context["shot"], "nl_020")
        self.assertEqual(context["task"], "Comp")
        self.assertEqual(context["context_source"], "mixed")
        self.assertIsNone(context["requirements"])

    def test_write_nodes_keep_distinct_overrides(self):
        self.environ["DOMINO_UPD_REQUIREMENTS"] = "D:/Workspace/launched.json"

        def unused_provider(_):
            self.fail("A node contract is available")

        for name in ("first", "second"):
            with self.subTest(name=name):
                node = FakeNode(
                    domino_upd_requirements=FakeKnob(f"D:/Workspace/{name}.json"),
                    domino_upd_default_requirements=FakeKnob("D:/Workspace/default.json"),
                )
                context = resolve_context(node, self.environ, unused_provider)
                self.assertEqual(context["requirements"], rf"D:\Workspace\{name}.json")
                self.assertEqual(context["requirements_source"], "node_override")

    def test_cleared_override_uses_node_default(self):
        self.environ["DOMINO_UPD_REQUIREMENTS"] = "D:/Workspace/launched.json"
        node = FakeNode(
            domino_upd_requirements=FakeKnob(""),
            domino_upd_default_requirements=FakeKnob("D:/Workspace/default.json"),
        )
        context = resolve_context(node, self.environ, lambda _: "D:/Workspace/provider.json")
        self.assertEqual(context["requirements"], r"D:\Workspace\default.json")
        self.assertEqual(context["requirements_source"], "node_default")

    def test_provider_receives_shot_identity_and_resolves_contract(self):
        self.environ["DOMINO_UPD_REQUIREMENTS"] = "D:/Workspace/launched.json"
        node = FakeNode(domino_upd_shot=FakeKnob("nl_020"))
        inputs = []

        def provider(context):
            inputs.append(dict(context))
            context["shot"] = "changed"
            return PureWindowsPath("D:/Workspace/provider.json")

        context = resolve_context(node, self.environ, provider)
        self.assertEqual(inputs, [{
            "workspace": r"D:\Workspace",
            "port": 8765,
            "project": None,
            "shot": "nl_020",
            "task": None,
            "context_source": "node",
            "requirements": None,
            "requirements_source": None,
        }])
        self.assertEqual(context["shot"], "nl_020")
        self.assertEqual(context["requirements"], r"D:\Workspace\provider.json")
        self.assertEqual(context["requirements_source"], "provider")

    def test_provider_can_defer_to_launch_contract(self):
        self.environ["DOMINO_UPD_REQUIREMENTS"] = "D:/Workspace/launched.json"
        context = resolve_context(None, self.environ, lambda _: None)
        self.assertEqual(context["requirements"], r"D:\Workspace\launched.json")
        self.assertEqual(context["requirements_source"], "environment")

    def test_invalid_higher_sources_fail_without_falling_back(self):
        self.environ.update({
            "DOMINO_UPD_SHOT": "nl_010",
            "DOMINO_UPD_REQUIREMENTS": "D:/Workspace/launched.json",
        })
        for name, value in (
            ("domino_upd_shot", 100),
            ("domino_upd_requirements", "D:/WorkspaceElse/receiver.json"),
            ("domino_upd_default_requirements", "D:/Workspace/default.txt"),
        ):
            node = FakeNode(**{name: FakeKnob(value)})
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                resolve_context(node, self.environ)

        for value in ("", "relative.json", "D:/Other/contract.json", 100):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "provider"):
                resolve_context(None, self.environ, lambda _: value)

        def broken_provider(_):
            raise OSError("Contract catalog is unavailable")

        with self.assertRaisesRegex(ValueError, "Contract catalog is unavailable"):
            resolve_context(None, self.environ, broken_provider)

    def test_requires_an_absolute_local_workspace(self):
        for value in (
            None, "", "workspace", "D:workspace", "1:/Workspace",
            "//server/share", "//?/D:/Workspace", "D:/data/../workspace",
        ):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "DOMINO_UPD_WORKSPACE"):
                resolve_context(None, {"DOMINO_UPD_WORKSPACE": value})

    def test_rejects_invalid_launch_contract_paths(self):
        for path in (
            "contract.json",
            "D:contract.json",
            "//server/share/Workspace/contract.json",
            "E:/Workspace/contract.json",
            "D:/WorkspaceElse/contract.json",
            "D:/Workspace/contracts/../contract.json",
            "D:/Workspace/contracts/.. /contract.json",
            "D:/Workspace/contract.json ",
            "D:/Workspace/contract.json:stream.json",
            "D:/Workspace/NUL.json",
            "D:/Workspace",
            "D:/Workspace/contract.txt",
        ):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "DOMINO_UPD_REQUIREMENTS"):
                resolve_context(None, dict(self.environ, DOMINO_UPD_REQUIREMENTS=path))

    def test_port_must_be_a_positive_ascii_decimal_within_range(self):
        for value in ("", "0", "65536", "-1", "+1", " 80", "١", "http", 80):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "DOMINO_UPD_PORT"):
                resolve_context(None, dict(self.environ, DOMINO_UPD_PORT=value))
        self.assertEqual(resolve_context(None, dict(self.environ, DOMINO_UPD_PORT="0001"))["port"], 1)


if __name__ == "__main__":
    unittest.main()
