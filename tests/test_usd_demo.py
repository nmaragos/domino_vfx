from contextlib import redirect_stderr
from hashlib import sha256
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from domino_upd.run_workspace import RunWorkspace
from integrations.houdini import domino_upd_houdini as houdini
from tools import generate_usd_demo


class UsdDemoTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.output = self.root / "demo"

    def test_existing_output_is_preserved(self):
        self.output.write_bytes(b"previous output")
        with self.assertRaises(FileExistsError):
            generate_usd_demo.build_demo(self.output)
        self.assertEqual(self.output.read_bytes(), b"previous output")

        empty = self.root / "empty"
        empty.mkdir()
        with self.assertRaises(FileExistsError):
            generate_usd_demo.build_demo(empty)
        self.assertEqual(list(empty.iterdir()), [])

    def test_invalid_source_fails_before_creating_the_output_parent(self):
        source = self.root / "fixture"
        shutil.copytree(generate_usd_demo.FIXTURE, source)
        (source / "delivery" / generate_usd_demo.COLOR_METADATA).write_bytes(b"changed color metadata")
        output = self.root / "new" / "demo"
        with patch.object(generate_usd_demo, "FIXTURE", source):
            with self.assertRaisesRegex(ValueError, "checksum"):
                generate_usd_demo.build_demo(output)
        self.assertFalse(output.parent.exists())

    def test_cli_requires_a_new_output_inside_the_checkout(self):
        with patch.object(generate_usd_demo, "ROOT", self.root), patch.object(generate_usd_demo, "build_demo") as build:
            with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit) as result:
                generate_usd_demo.main(["--output", str(self.root.parent / "outside")])
            self.assertEqual(result.exception.code, 2)
            self.assertIn("inside this checkout", error.getvalue())
            build.assert_not_called()

    @unittest.skipUnless(find_spec("pxr") and find_spec("OpenEXR"), "requires usd-core and OpenEXR")
    def test_actual_usd_products_bind_to_the_intended_delivery_and_saved_evidence(self):
        from pxr import Usd

        fixture = generate_usd_demo.FIXTURE
        before = {path: sha256(path.read_bytes()).hexdigest() for path in fixture.rglob("*") if path.is_file()}
        generate_usd_demo.build_demo(self.output)
        workspace = RunWorkspace(self.output)
        environment = {"DOMINO_UPD_WORKSPACE": str(self.output)}
        fake_hou = SimpleNamespace(text=SimpleNamespace(expandHuskFilePath=lambda path, **_: path))
        products = ("/Render/Products/Beauty", "/Render/Products/Utility")
        for stage_name, delivery in (("original.usda", "delivery"), ("corrected.usda", "redelivery")):
            with self.subTest(stage=stage_name):
                stage = Usd.Stage.Open(str(self.output / stage_name))
                self.assertEqual(stage.GetMetadata("renderSettingsPrimPath"), "/Render/Settings")
                actual_products = stage.GetPrimAtPath("/Render/Settings").GetRelationship("products").GetTargets()
                self.assertEqual(tuple(map(str, actual_products)), products)
                for product in products:
                    name = product.rsplit("/", 1)[-1].lower()
                    attribute = stage.GetPrimAtPath(product).GetAttribute("productName")
                    self.assertEqual(attribute.GetTimeSamples(), [1001, 1002, 1003])
                    for frame in range(1001, 1004):
                        self.assertEqual(Path(attribute.Get(frame)), self.output / delivery / "images" / f"{name}.{frame}.exr")

        cases = (
            ("original.usda", "delivery", products[0], "beauty", "fail"),
            ("original.usda", "delivery", products[1], "utility", "pass"),
            ("corrected.usda", "redelivery", products[0], "beauty", "pass"),
            ("corrected.usda", "redelivery", products[1], "utility", "pass"),
        )
        records = []
        for stage_name, delivery, product, name, status in cases:
            with self.subTest(stage=stage_name, product=product):
                stage_path = self.output / stage_name
                source = houdini.usd_source(None, fake_hou, usd_file=str(stage_path))
                context = houdini.resolve_context(
                    environment=environment, product_path=product,
                    requirements=str(self.output / "contracts" / f"{name}.json"),
                )
                prepared = houdini.prepare_request(context, source=source, product_path=product)
                self.assertEqual(prepared["payload"]["delivery_path"], delivery)
                record = workspace.run_houdini(**prepared["payload"])
                records.append(record)
                self.assertEqual(record["report"]["status"], status)
                self.assertEqual(record["integration_context"]["product_path"], product)
                self.assertEqual(record["integration_context"]["evaluated_frames"], 3)
                frames = record["report"]["sequences"][0]["frames"]
                self.assertEqual([frame["frame"] for frame in frames if frame["code"] == "missing"],
                                 [1002] if status == "fail" else [])
        self.assertEqual(records[0]["requirements_sha256"], records[2]["requirements_sha256"])
        self.assertNotEqual(records[0]["requirements_sha256"], records[1]["requirements_sha256"])
        self.assertEqual(before, {path: sha256(path.read_bytes()).hexdigest()
                                  for path in fixture.rglob("*") if path.is_file()})
