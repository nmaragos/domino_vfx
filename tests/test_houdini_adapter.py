from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integrations.houdini import domino_upd_houdini as houdini


SETTINGS = "/Render/FinalScene"
ALTERNATE = "/Render/PreviewScene"
PRODUCT = "/Render/Output/Rover"
SIBLING = "/Render/Output/Secondary"
FRAMES = (17, 18, 19)
PATTERN = "plates/hero/rover.{frame}.exr"


class FakeParm:
    def __init__(self, label, value):
        self.label = label
        self.value = value
        self.evaluated_frames = []

    def parmTemplate(self):
        return SimpleNamespace(label=lambda: self.label)

    def eval(self):
        return self.value

    def evalAsString(self):
        return self.value(FRAMES[0]) if callable(self.value) else self.value

    def evalAsStringAtFrame(self, frame):
        self.evaluated_frames.append(frame)
        return self.value(frame) if callable(self.value) else self.value


class FakeNode:
    def __init__(self, name="test_node", parameters=()):
        self.name = name
        self.parameters = parameters
        self.metadata = {}

    def type(self):
        return SimpleNamespace(name=lambda: self.name)

    def parm(self, name):
        return None

    def parms(self):
        return self.parameters

    def userData(self, name):
        return self.metadata.get(name)

    def setUserData(self, name, value):
        self.metadata[name] = value


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(houdini, "_provider", None))
        self.workspace = Path.cwd().resolve()
        self.configured = str(self.workspace / "configured.json")
        self.environment = {
            "DOMINO_UPD_WORKSPACE": str(self.workspace),
            "DOMINO_UPD_PORT": "9012",
            "DOMINO_UPD_PROJECT": "ReferenceShow",
            "DOMINO_UPD_SHOT": "rover",
            "DOMINO_UPD_TASK": "lighting",
            "DOMINO_UPD_REQUIREMENTS": self.configured,
        }

    def test_product_contracts_persist_independently_and_keep_the_node_default(self):
        node = FakeNode()
        default = str(self.workspace / "node.json")
        primary = str(self.workspace / "primary.json")
        secondary = str(self.workspace / "secondary.json")
        houdini.remember_requirements(node, default)
        houdini.remember_requirements(node, primary, PRODUCT)
        houdini.remember_requirements(node, secondary, SIBLING)

        primary_context = houdini.resolve_context(node, self.environment, product_path=PRODUCT)
        secondary_context = houdini.resolve_context(node, self.environment, product_path=SIBLING)
        self.assertEqual((primary_context["requirements"], primary_context["requirements_source"]),
                         (primary, "product override"))
        self.assertEqual(secondary_context["requirements"], secondary)

        houdini.remember_requirements(node, None, PRODUCT)
        primary_context = houdini.resolve_context(node, self.environment, product_path=PRODUCT)
        self.assertEqual((primary_context["requirements"], primary_context["requirements_source"]),
                         (default, "node override"))
        self.assertEqual(houdini.resolve_context(node, self.environment, product_path=SIBLING)["requirements"],
                         secondary)

    def test_context_passes_exact_handoff_identity_to_the_receiver_provider(self):
        node = FakeNode()
        node.setUserData("domino_upd_shot", " rover_v002 ")
        seen = []

        def provider(context):
            seen.append(context)
            return str(self.workspace / "resolved.json")

        houdini.register_requirements_provider(provider)
        resolved = houdini.resolve_context(node, self.environment, product_path=PRODUCT)
        self.assertEqual(seen, [{
            "workspace": str(self.workspace), "port": 9012, "project": "ReferenceShow", "shot": "rover_v002",
            "task": "lighting", "usd_product": PRODUCT,
        }])
        self.assertEqual(resolved["requirements_source"], "receiver resolver")

    def test_invalid_context_and_provider_fail_without_configured_fallback(self):
        with self.assertRaisesRegex(ValueError, "absolute workspace"):
            houdini.resolve_context(environment={**self.environment, "DOMINO_UPD_WORKSPACE": "relative"})
        with self.assertRaisesRegex(ValueError, "local port"):
            houdini.resolve_context(environment={**self.environment, "DOMINO_UPD_PORT": "65536"})

        def unavailable(context):
            raise ValueError("Ambiguous studio receiver")

        houdini.register_requirements_provider(unavailable)
        with self.assertRaisesRegex(ValueError, "Ambiguous studio receiver"):
            houdini.resolve_context(environment=self.environment)

        for invalid in (False, "", [], {"contract": self.configured}):
            with self.subTest(result=invalid):
                houdini.register_requirements_provider(lambda context: invalid)
                with self.assertRaisesRegex(ValueError, "receiver resolver.*invalid contract path"):
                    houdini.resolve_context(environment=self.environment)


@unittest.skipUnless(importlib.util.find_spec("pxr"), "OpenUSD Python bindings are optional")
class HoudiniAdapterTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(TemporaryDirectory())
        self.root = Path(temporary).resolve()
        self.workspace = self.root / "workspace"
        self.delivery = self.workspace / "handoff"
        (self.delivery / "plates/hero").mkdir(parents=True)
        self.contract = self.workspace / "receiver.json"
        self.contract.write_text(json.dumps({
            "contract_version": "0.2",
            "contract_id": "rover.lighting.17-19",
            "artifacts": [],
            "sequences": [{
                "pattern": PATTERN, "first_frame": FRAMES[0], "last_frame": FRAMES[-1], "padding": 4,
                "width": 1280, "height": 720, "channels": ["R", "G", "B"],
                "color_interop_id": "lin_rec709_scene", "dependencies": [],
            }],
        }), encoding="utf-8")
        self.context = {
            "workspace": str(self.workspace), "requirements": str(self.contract), "port": 9123,
        }

    def output(self, frame, delivery=None):
        root = self.delivery if delivery is None else delivery
        return root / PATTERN.replace("{frame}", f"{frame:04d}")

    def stage(self, *, outputs=None, settings_path=SETTINGS, sibling=None):
        from pxr import Usd, UsdRender

        stage = Usd.Stage.CreateInMemory()
        stage.SetMetadata("renderSettingsPrimPath", settings_path)
        settings = UsdRender.Settings.Define(stage, settings_path)
        product = UsdRender.Product.Define(stage, PRODUCT)
        attribute = product.CreateProductNameAttr()
        if outputs is None:
            outputs = [self.output(frame) for frame in FRAMES]
        for frame, path in zip(FRAMES, outputs, strict=True):
            attribute.Set(Path(path).as_posix(), frame)
        targets = [product.GetPath()]
        if sibling is not None:
            extra = UsdRender.Product.Define(stage, SIBLING)
            extra.CreateProductNameAttr(sibling)
            targets.append(extra.GetPath())
        settings.CreateProductsRel().SetTargets(targets)
        return stage

    def test_iter_prepare_reports_each_frame_and_binds_request_to_receiver_and_outputs(self):
        stage = self.stage()
        cooked = []

        def stage_at_frame(frame):
            cooked.append(frame)
            return stage

        source = houdini.UsdSource(stage_at_frame, label="/stage/rover")
        steps = list(houdini.iter_prepare(self.context, source=source, node_path="/stage/submit"))
        self.assertEqual(steps[:-1], [
            ("progress", {"frame": frame, "index": index, "total": len(FRAMES)})
            for index, frame in enumerate(FRAMES, start=1)
        ])
        self.assertEqual(cooked, list(FRAMES))
        kind, prepared = steps[-1]
        self.assertEqual(kind, "ready")
        digest = sha256(self.contract.read_bytes()).hexdigest()
        path_hash = sha256(json.dumps([str(self.output(frame)) for frame in FRAMES],
                                      separators=(",", ":")).encode()).hexdigest()
        expected_request = {
            "workspace_path": str(self.workspace), "contract_path": "receiver.json", "delivery_path": "handoff",
            "output_pattern": PATTERN,
        }
        self.assertEqual(prepared["payload"], {
            **expected_request,
            "requirements_sha256": digest,
            "integration_context": {
                "host": "houdini", "source_kind": "usd_lop", "node_path": "/stage/submit", "stage_source": "/stage/rover",
                "settings_path": SETTINGS, "product_path": PRODUCT, "evaluated_frames": len(FRAMES),
                "output_paths_sha256": path_hash, "output_override": False,
            },
        })
        signature, port = prepared["signature"]
        self.assertEqual(port, self.context["port"])
        self.assertEqual(signature[1], digest)

    def test_rejects_different_directories_stems_or_padding_even_when_first_frame_matches(self):
        first = self.output(FRAMES[0])
        second = self.output(FRAMES[1])
        third = self.output(FRAMES[2])
        cases = (
            second.with_name("finch.0018.exr"),
            second.with_name("rover.18.exr"),
            self.delivery / "plates/alternate" / second.name,
            first,
        )
        for mismatching in cases:
            with self.subTest(path=mismatching):
                stage = self.stage(outputs=(first, mismatching, third))
                with self.assertRaisesRegex(ValueError, "Frame 18 changes filename, padding or folder"):
                    houdini.prepare_request(self.context, source=houdini.UsdSource(lambda frame: stage))

    def test_rejects_wrong_first_frame_suffix_and_output_outside_workspace(self):
        stage = self.stage(outputs=[self.output(frame).with_name(f"finch.{frame:04d}.exr") for frame in FRAMES])
        with self.assertRaisesRegex(ValueError, "does not match the full receiver"):
            houdini.prepare_request(self.context, source=houdini.UsdSource(lambda frame: stage))

        outside = self.root / "outside"
        outside.mkdir()
        stage = self.stage(outputs=[self.output(frame, delivery=outside) for frame in FRAMES])
        with self.assertRaisesRegex(ValueError, "outside the configured workspace"):
            houdini.prepare_request(self.context, source=houdini.UsdSource(lambda frame: stage))

    def test_multiple_raster_products_require_an_explicit_choice(self):
        stage = self.stage(sibling="ip")
        source = houdini.UsdSource(lambda frame: stage)
        with self.assertRaisesRegex(ValueError, "Select exactly one USD raster product"):
            houdini.prepare_request(self.context, source=source)
        prepared = houdini.prepare_request(self.context, source=source, product_path=PRODUCT)
        self.assertEqual(prepared["payload"]["integration_context"]["product_path"], PRODUCT)
        with self.assertRaisesRegex(ValueError, "does not name an EXR file"):
            houdini.prepare_request(self.context, source=source, product_path=SIBLING)

    def test_renders_reject_changed_default_or_sibling_relationship_even_with_product_selected(self):
        original = self.stage()
        for changed in (self.stage(settings_path=ALTERNATE), self.stage(sibling="ip")):
            with self.subTest(changed=changed):
                source = houdini.UsdSource(lambda frame: original if frame == FRAMES[0] else changed)
                with self.assertRaisesRegex(ValueError, "settings/products changed"):
                    houdini.prepare_request(self.context, source=source, product_path=PRODUCT)

    def test_builtin_rop_override_with_nonfile_sibling_is_ambiguous_even_with_selected_product(self):
        stage = self.stage(sibling="ip")
        override = lambda frame: self.output(frame).as_posix()
        source = houdini.UsdSource(lambda frame: stage, output_override=override, strict_override=True, kind="usd_rop")
        with self.assertRaisesRegex(ValueError, "override has multiple products"):
            houdini.prepare_request(self.context, source=source, product_path=PRODUCT)

        mapped = houdini.UsdSource(lambda frame: stage, output_override=override, kind="studio_rop")
        prepared = houdini.prepare_request(self.context, source=mapped, product_path=PRODUCT)
        self.assertTrue(prepared["payload"]["integration_context"]["output_override"])

    def test_rejects_receiver_changes_during_stage_cooking(self):
        stage = self.stage()

        def stage_at_frame(frame):
            if frame == FRAMES[1]:
                self.contract.write_bytes(self.contract.read_bytes() + b"\n")
            return stage

        with self.assertRaisesRegex(ValueError, "requirements changed during USD preparation"):
            houdini.prepare_request(self.context, source=houdini.UsdSource(stage_at_frame))

    def test_rejects_duplicate_and_malformed_receiver_keys_before_cooking(self):
        source = houdini.UsdSource(lambda frame: self.fail("The receiver must be checked before cooking."))
        self.contract.write_text('{"contract_version":"0.2","sequences":[{"padding":5,"padding":4}]}',
                                encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate receiver field: padding"):
            houdini.prepare_request(self.context, source=source)

        self.contract.write_text('{"contract_version":"0.2","sequences":[null]}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Receiver sequence must be an object"):
            houdini.prepare_request(self.context, source=source)

    def test_resolves_rop_source_and_override_from_parameter_labels(self):
        stage = self.stage(outputs=["ip"] * len(FRAMES))
        lop_path = "/stage/lighting"
        stage_calls = []

        def get_stage(**kwargs):
            stage_calls.append(kwargs)
            return stage

        lop = SimpleNamespace(path=lambda: lop_path, stage=get_stage)
        fake_hou = SimpleNamespace(
            node=lambda path: lop if path == lop_path else None,
            fps=lambda: 24.0,
            text=SimpleNamespace(expandHuskFilePath=lambda raw, **options: raw),
        )
        override = FakeParm("Override Output Image", lambda frame: self.output(frame).as_posix())
        rop = FakeNode("usdrender", (FakeParm("LOP Path", lop_path), FakeParm("Render Settings", SETTINGS), override))
        source = houdini.usd_source(rop, fake_hou)
        prepared = houdini.prepare_request(self.context, source=source)

        self.assertEqual(source.kind, "usd_rop")
        self.assertEqual(source.label, lop_path)
        self.assertEqual(override.evaluated_frames, list(FRAMES))
        self.assertEqual(stage_calls, [
            {"frame": frame, "apply_viewport_overrides": False, "ignore_errors": False} for frame in FRAMES
        ])
        self.assertTrue(prepared["payload"]["integration_context"]["output_override"])

    def rop_source(self, stage, *parameters):
        lop_path = "/stage/lighting"
        lop = SimpleNamespace(path=lambda: lop_path, stage=lambda **kwargs: stage)
        fake_hou = SimpleNamespace(
            node=lambda path: lop if path == lop_path else None,
            fps=lambda: 24.0,
            text=SimpleNamespace(expandHuskFilePath=lambda raw, **options: raw),
        )
        return houdini.usd_source(
            FakeNode("usdrender", (FakeParm("LOP Path", lop_path), *parameters)), fake_hou,
        )

    def test_rop_pass_resolves_forwarded_settings_and_records_provenance(self):
        from pxr import UsdRender

        stage = self.stage()
        UsdRender.Settings.Define(stage, ALTERNATE)
        stage.SetMetadata("renderSettingsPrimPath", ALTERNATE)
        holder = stage.DefinePrim("/Render/SettingsList")
        relationship = holder.CreateRelationship("finalSettings")
        relationship.SetTargets([SETTINGS])
        pass_path = "/Render/Passes/Delivery"
        render_pass = UsdRender.Pass.Define(stage, pass_path)
        render_pass.CreateRenderSourceRel().SetTargets([relationship.GetPath()])
        pass_parameter = FakeParm("Render Pass", pass_path)

        source = self.rop_source(stage, pass_parameter)
        prepared = houdini.prepare_request(self.context, source=source, product_path=PRODUCT)
        provenance = prepared["payload"]["integration_context"]
        self.assertEqual(provenance["render_pass_path"], pass_path)
        self.assertEqual(provenance["settings_path"], SETTINGS)
        self.assertEqual(provenance["product_path"], PRODUCT)
        self.assertEqual(pass_parameter.evaluated_frames, list(FRAMES))

    def test_rop_render_settings_parameter_is_evaluated_at_each_receiver_frame(self):
        from pxr import UsdRender

        stage = self.stage()
        alternate = UsdRender.Settings.Define(stage, ALTERNATE)
        alternate.CreateProductsRel().SetTargets([PRODUCT])
        setting_parameter = FakeParm(
            "Render Settings", lambda frame: SETTINGS if frame == FRAMES[0] else ALTERNATE,
        )
        source = self.rop_source(stage, setting_parameter)

        with self.assertRaisesRegex(ValueError, "settings/products changed"):
            houdini.prepare_request(self.context, source=source, product_path=PRODUCT)
        self.assertEqual(setting_parameter.evaluated_frames, list(FRAMES[:2]))

    def test_rop_detects_pass_that_becomes_active_during_the_receiver_range(self):
        from pxr import UsdRender

        stage = self.stage()
        pass_path = "/Render/Passes/Delivery"
        render_pass = UsdRender.Pass.Define(stage, pass_path)
        render_pass.CreateRenderSourceRel().SetTargets([SETTINGS])
        pass_parameter = FakeParm("Render Pass", lambda frame: "" if frame == FRAMES[0] else pass_path)
        source = self.rop_source(stage, pass_parameter)

        with self.assertRaisesRegex(ValueError, "settings/products changed"):
            houdini.prepare_request(self.context, source=source, product_path=PRODUCT)
        self.assertEqual(pass_parameter.evaluated_frames, list(FRAMES[:2]))

    def test_rop_detects_output_override_that_becomes_active_during_the_receiver_range(self):
        def output(frame):
            return "" if frame == FRAMES[0] else self.output(frame).as_posix()

        override = FakeParm("Override Output Image", output)
        source = self.rop_source(self.stage(), override)
        prepared = houdini.prepare_request(self.context, source=source, product_path=PRODUCT)
        self.assertTrue(prepared["payload"]["integration_context"]["output_override"])
        self.assertEqual(override.evaluated_frames, list(FRAMES))

        ambiguous_override = FakeParm("Override Output Image", output)
        source = self.rop_source(self.stage(sibling="ip"), ambiguous_override)
        with self.assertRaisesRegex(ValueError, "override has multiple products"):
            houdini.prepare_request(self.context, source=source, product_path=PRODUCT)
        self.assertEqual(ambiguous_override.evaluated_frames, list(FRAMES[:2]))

    def test_rop_requires_explicit_existing_file_concrete_paths_and_stage_time_mapping(self):
        fake_hou = SimpleNamespace(fps=lambda: 24.0)
        existing_file = FakeParm("Render Existing File", True)
        with self.assertRaisesRegex(ValueError, "existing USD file"):
            houdini.usd_source(FakeNode("usdrender", (existing_file,)), fake_hou)

        stage = self.stage()
        for label, pattern in (("Render Pass", "/Render/Passes/*"), ("Render Settings", "/Render/*")):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "one concrete Render"):
                source = self.rop_source(stage, FakeParm(label, pattern))
                houdini.source_selection(source, stage, FRAMES[0])

        stage.SetTimeCodesPerSecond(25)
        lop = SimpleNamespace(type=lambda: SimpleNamespace(name=lambda: "test_lop"), path=lambda: "/stage/lighting",
                              stage=lambda **kwargs: stage)
        with self.assertRaisesRegex(ValueError, "timeCodesPerSecond differs from Houdini FPS"):
            houdini.usd_source(lop, fake_hou).stage_at_frame(FRAMES[0])


if __name__ == "__main__":
    unittest.main()
