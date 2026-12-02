import importlib.util
import unittest

from integrations.houdini.domino_upd_usd import (
    RenderProduct,
    RenderProductSequence,
    UsdResolutionError,
    resolve_pass_settings,
    resolve_products,
    resolve_sequence,
)


SETTINGS = "/Render/Settings"
BEAUTY = "/Render/Products/Beauty"
AOV = "/Render/Products/Aov"
DEEP = "/Render/Products/Deep"
DISPLAY = "/Render/Products/Display"
IMAGE = "D:/delivery/beauty.1001.exr"


class Attribute:
    def __init__(self, value):
        self.value = value

    def Get(self, time_code):
        if callable(self.value):
            return self.value(time_code)
        return self.value


class Relationship:
    def __init__(self, targets):
        self.targets = targets

    def GetForwardedTargets(self):
        return self.targets


class Prim:
    def __init__(self, name, *, attributes=None, products=None, active=True):
        self.name = name
        self.attributes = attributes or {}
        self.products = products
        self.active = active

    def GetTypeName(self):
        return self.name

    def IsActive(self):
        return self.active

    def IsDefined(self):
        return True

    def IsAbstract(self):
        return False

    def GetAttribute(self, name):
        return Attribute(self.attributes.get(name))

    def GetRelationship(self, name):
        if name == "products" and self.products is not None:
            return Relationship(self.products)
        return None


class Stage:
    def __init__(self, prims, default=SETTINGS):
        self.prims = prims
        self.default = default

    def GetMetadata(self, name):
        if name == "renderSettingsPrimPath":
            return self.default
        raise AssertionError(f"Unexpected metadata key {name}")

    def GetPrimAtPath(self, path):
        return self.prims.get(path)


def settings(*paths):
    return Prim("RenderSettings", products=paths)


def product(name, kind="raster"):
    return Prim("RenderProduct", attributes={"productName": name, "productType": kind})


class RenderProductsTests(unittest.TestCase):
    def test_uses_stage_metadata_or_explicit_settings(self):
        alternate = "/Render/Alternate"
        alt_image = "D:/delivery/aov.1001.exr"
        stage = Stage({
            SETTINGS: settings(BEAUTY), BEAUTY: product(IMAGE),
            alternate: settings(AOV), AOV: product(alt_image),
        })
        self.assertEqual(resolve_products(stage, frame=1001), (
            RenderProduct(SETTINGS, BEAUTY, "raster", IMAGE),
        ))
        self.assertEqual(resolve_products(stage, settings_path=alternate, frame=1001), (
            RenderProduct(alternate, AOV, "raster", alt_image),
        ))

    def test_requires_concrete_settings_when_stage_has_no_default(self):
        stage = Stage({SETTINGS: settings(BEAUTY), BEAUTY: product(IMAGE)}, default=None)
        with self.assertRaisesRegex(UsdResolutionError, "no default renderSettingsPrimPath"):
            resolve_products(stage, frame=1001)
        with self.assertRaisesRegex(UsdResolutionError, "one absolute USD prim path"):
            resolve_products(stage, settings_path="/Render/*", frame=1001)
        self.assertEqual(resolve_products(stage, settings_path=SETTINGS, frame=1001)[0].output_path, IMAGE)

    def test_invalid_settings_and_relationships_have_actionable_errors(self):
        for prims, message in (
            ({}, "active, defined RenderSettings"),
            ({SETTINGS: settings()}, "no explicitly related render products"),
            ({SETTINGS: settings(BEAUTY)}, "active, defined RenderProduct"),
            ({SETTINGS: settings(BEAUTY), BEAUTY: Prim("RenderVar")}, "active, defined RenderProduct"),
            ({SETTINGS: settings(BEAUTY), BEAUTY: Prim("RenderProduct", active=False)},
             "active, defined RenderProduct"),
            ({SETTINGS: settings(f"{BEAUTY}.productName")}, "one absolute USD prim path"),
        ):
            with self.subTest(prims=prims), self.assertRaisesRegex(UsdResolutionError, message):
                resolve_products(Stage(prims), frame=1001)

    def test_lists_raster_exrs_and_preserves_relationship_order(self):
        stage = Stage({
            SETTINGS: settings(AOV, DISPLAY, DEEP, BEAUTY),
            BEAUTY: product(IMAGE), AOV: product("D:/delivery/aov.1001.EXR"),
            DEEP: product("D:/delivery/deep.1001.exr", "karma:deep"), DISPLAY: product("ip"),
        })
        self.assertEqual([item.product_path for item in resolve_products(stage, frame=1001)], [AOV, BEAUTY])
        self.assertEqual(resolve_products(stage, frame=1001, product_path=BEAUTY)[0].output_path, IMAGE)
        with self.assertRaisesRegex(UsdResolutionError, "outside the products relationship"):
            resolve_products(stage, frame=1001, product_path="/Render/Unrelated")
        with self.assertRaisesRegex(UsdResolutionError, "unsupported productType 'karma:deep'"):
            resolve_products(stage, frame=1001, product_path=DEEP)

    def test_rejects_render_display_and_non_exr_destinations(self):
        for name in ("ip", "husk:null_raster", "D:/delivery/beauty.png", ""):
            stage = Stage({SETTINGS: settings(BEAUTY), BEAUTY: product(name)})
            with self.subTest(name=name):
                with self.assertRaisesRegex(UsdResolutionError, "does not name an EXR file"):
                    resolve_products(stage, frame=1001, product_path=BEAUTY)
                with self.assertRaisesRegex(UsdResolutionError, "no raster products with an EXR filename"):
                    resolve_products(stage, frame=1001)

    def test_expands_filenames_with_the_injected_husk_evaluator(self):
        raw = "D:/delivery/beauty.<F4>.exr"
        stage = Stage({SETTINGS: settings(BEAUTY), BEAUTY: product(raw)})
        with self.assertRaisesRegex(UsdResolutionError, "unresolved filename expression"):
            resolve_products(stage, frame=1001)

        calls = []

        def expand(name, frame):
            calls.append((name, frame))
            return name.replace("<F4>", f"{frame:04d}")

        self.assertEqual(resolve_products(stage, frame=1001, expand=expand)[0].output_path, IMAGE)
        self.assertEqual(calls, [(raw, 1001)])
        with self.assertRaisesRegex(UsdResolutionError, "unresolved filename expression"):
            resolve_products(stage, frame=1001, expand=lambda name, frame: name)

    def test_rejects_ordinals_and_hscript_backticks_before_expansion(self):
        for name, message in (("$N", "render ordinal"), ("<N>", "render ordinal"),
                              ("`ch('frame')`", "HScript expression")):
            with self.subTest(name=name):
                stage = Stage({SETTINGS: settings(BEAUTY), BEAUTY: product(f"D:/render/{name}.exr")})
                calls = []
                with self.assertRaisesRegex(UsdResolutionError, message):
                    resolve_products(stage, frame=1001, expand=lambda raw, frame: calls.append((raw, frame)))
                self.assertEqual(calls, [])

    def test_override_takes_precedence_for_one_identified_raster_product(self):
        stage = Stage({SETTINGS: settings(BEAUTY, AOV), BEAUTY: product("ip"), AOV: product(IMAGE)})
        with self.assertRaisesRegex(UsdResolutionError, "receives the output override"):
            resolve_products(stage, frame=1001, override=IMAGE)
        with self.assertRaisesRegex(UsdResolutionError, "one product at a time"):
            resolve_products(stage, frame=1001, override=f"{IMAGE},{IMAGE}", product_path=BEAUTY)
        self.assertEqual(resolve_products(stage, frame=1001, override=IMAGE, product_path=BEAUTY), (
            RenderProduct(SETTINGS, BEAUTY, "raster", IMAGE),
        ))
        sole = Stage({SETTINGS: settings(BEAUTY), BEAUTY: product("ip")})
        self.assertEqual(resolve_products(sole, frame=1001, override=IMAGE)[0].output_path, IMAGE)


class RenderSequenceTests(unittest.TestCase):
    def test_resolves_composed_product_name_at_every_receiver_frame(self):
        calls = []

        def sampled_name(time_code):
            calls.append(("read", time_code))
            return f"D:/delivery/beauty.{time_code:04d}.exr"

        stage = Stage({SETTINGS: settings(BEAUTY), BEAUTY: product(sampled_name)})

        def stage_at_frame(frame):
            calls.append(("cook", frame))
            return stage

        self.assertEqual(resolve_sequence(stage_at_frame, frames=range(1001, 1004)), (
            RenderProductSequence(SETTINGS, BEAUTY, "raster", (1001, 1002, 1003), (
                IMAGE, "D:/delivery/beauty.1002.exr", "D:/delivery/beauty.1003.exr",
            )),
        ))
        self.assertEqual(calls, [
            ("cook", 1001), ("read", 1001), ("cook", 1002), ("read", 1002), ("cook", 1003), ("read", 1003),
        ])

    def test_reads_frame_varying_override(self):
        stage = Stage({SETTINGS: settings(BEAUTY), BEAUTY: product("ip")})
        outputs = resolve_sequence(
            lambda frame: stage, frames=(1001, 1002), override=lambda frame: f"D:/render/alt.{frame}.exr",
        )[0].output_paths
        self.assertEqual(outputs, ("D:/render/alt.1001.exr", "D:/render/alt.1002.exr"))

    def test_selected_product_is_rejected_if_settings_or_sibling_membership_changes(self):
        alternate = "/Render/Alternate"
        sampled = product(lambda frame: f"D:/delivery/beauty.{frame}.exr")
        original = Stage({SETTINGS: settings(BEAUTY), BEAUTY: sampled})
        for changed in (
            Stage({alternate: settings(BEAUTY), BEAUTY: sampled}, default=alternate),
            Stage({SETTINGS: settings(BEAUTY, DEEP), BEAUTY: sampled, DEEP: product("deep.exr", "deepRaster")}),
        ):
            with self.subTest(changed=changed), self.assertRaisesRegex(UsdResolutionError, "1002.+membership changed"):
                resolve_sequence(lambda f: original if f == 1001 else changed, frames=(1001, 1002), product_path=BEAUTY)

    def test_rejects_repeated_outputs_and_invalid_frame_lists(self):
        stage = Stage({SETTINGS: settings(BEAUTY), BEAUTY: product(IMAGE)})
        with self.assertRaisesRegex(UsdResolutionError, "multiple frames to the same filename"):
            resolve_sequence(lambda frame: stage, frames=(1001, 1002))
        for frames in ((), (1001, 1001), (1001, 1002.5)):
            with self.subTest(frames=frames), self.assertRaisesRegex(UsdResolutionError, "distinct integer receiver"):
                resolve_sequence(lambda frame: stage, frames=frames)

    def test_errors_reference_the_frame_where_stage_access_failed(self):
        def stage_at_frame(frame):
            raise RuntimeError("synthetic cook failure")

        with self.assertRaisesRegex(UsdResolutionError, "1001.+synthetic cook failure"):
            resolve_sequence(stage_at_frame, frames=(1001,))


@unittest.skipUnless(importlib.util.find_spec("pxr"), "OpenUSD Python bindings are optional")
class RenderSchemaTests(unittest.TestCase):
    def test_authored_time_samples_and_forwarded_relationships(self):
        from pxr import Sdf, Usd, UsdRender

        stage = Usd.Stage.CreateInMemory()
        stage.SetMetadata("renderSettingsPrimPath", SETTINGS)
        render_settings = UsdRender.Settings.Define(stage, SETTINGS)
        render_product = UsdRender.Product.Define(stage, BEAUTY)
        names = render_product.CreateProductNameAttr()
        names.Set(IMAGE, 1001)
        names.Set("D:/delivery/beauty.1002.exr", 1002)
        holder = stage.DefinePrim("/Render/ProductList")
        forwarded = holder.CreateRelationship("includedProducts")
        forwarded.SetTargets([Sdf.Path(BEAUTY)])
        render_settings.CreateProductsRel().SetTargets([forwarded.GetPath()])

        self.assertEqual(resolve_sequence(lambda frame: stage, frames=(1001, 1002)), (
            RenderProductSequence(SETTINGS, BEAUTY, "raster", (1001, 1002), (
                IMAGE, "D:/delivery/beauty.1002.exr",
            )),
        ))


@unittest.skipUnless(importlib.util.find_spec("pxr"), "OpenUSD Python bindings are optional")
class RenderPassSchemaTests(unittest.TestCase):
    pass_path = "/Render/Passes/Final"
    alternate = "/Render/Alternate"

    def setUp(self):
        from pxr import Usd, UsdRender

        self.stage = Usd.Stage.CreateInMemory()
        self.render_pass = UsdRender.Pass.Define(self.stage, self.pass_path)
        UsdRender.Settings.Define(self.stage, SETTINGS)
        UsdRender.Settings.Define(self.stage, self.alternate)
        self.stage.SetMetadata("renderSettingsPrimPath", self.alternate)

    def test_follows_render_source_relationship_and_explicit_settings_win(self):
        holder = self.stage.DefinePrim("/Render/SettingsHolder")
        relation = holder.CreateRelationship("settings")
        relation.SetTargets([SETTINGS])
        self.render_pass.CreateRenderSourceRel().SetTargets([relation.GetPath()])

        self.assertEqual(resolve_pass_settings(self.stage, pass_path=self.pass_path, frame=1001), SETTINGS)
        self.assertEqual(resolve_pass_settings(
            self.stage, pass_path=self.pass_path, settings_path=self.alternate, frame=1001,
        ), self.alternate)

    def test_requires_one_source_unless_explicit_settings_are_given(self):
        with self.assertRaisesRegex(UsdResolutionError, "exactly one RenderSettings prim through renderSource"):
            resolve_pass_settings(self.stage, pass_path=self.pass_path, frame=1001)
        self.assertEqual(resolve_pass_settings(
            self.stage, pass_path=self.pass_path, settings_path=SETTINGS, frame=1001,
        ), SETTINGS)

        self.render_pass.CreateRenderSourceRel().SetTargets([SETTINGS, self.alternate])
        with self.assertRaisesRegex(UsdResolutionError, "exactly one RenderSettings prim through renderSource"):
            resolve_pass_settings(self.stage, pass_path=self.pass_path, frame=1001)

    def test_rejects_nonconcrete_inactive_and_wrong_type_prims(self):
        with self.assertRaisesRegex(UsdResolutionError, "one absolute USD prim path"):
            resolve_pass_settings(self.stage, pass_path="/Render/Passes/*", frame=1001)
        with self.assertRaisesRegex(UsdResolutionError, "active, defined RenderPass"):
            resolve_pass_settings(self.stage, pass_path=SETTINGS, frame=1001)

        self.stage.DefinePrim(BEAUTY, "RenderProduct")
        self.render_pass.CreateRenderSourceRel().SetTargets([BEAUTY])
        with self.assertRaisesRegex(UsdResolutionError, "active, defined RenderSettings"):
            resolve_pass_settings(self.stage, pass_path=self.pass_path, frame=1001)

        self.render_pass.GetPrim().SetActive(False)
        with self.assertRaisesRegex(UsdResolutionError, "active, defined RenderPass"):
            resolve_pass_settings(self.stage, pass_path=self.pass_path, settings_path=SETTINGS, frame=1001)

    def test_rejects_external_file_even_with_explicit_settings(self):
        from pxr import Sdf

        file_name = self.render_pass.CreateFileNameAttr(Sdf.AssetPath("external.usd"))
        file_name.Set(Sdf.AssetPath(""), 1001)
        with self.assertRaisesRegex(UsdResolutionError, "external fileName.+studio stage adapter"):
            resolve_pass_settings(self.stage, pass_path=self.pass_path, settings_path=SETTINGS, frame=1001)

    def test_rejects_custom_render_commands_and_pass_properties(self):
        from pxr import Sdf

        self.render_pass.CreateRenderSourceRel().SetTargets([SETTINGS])
        self.render_pass.CreateCommandAttr(["renderer", "{fileName}"])
        with self.assertRaisesRegex(UsdResolutionError, "custom render command.+studio stage adapter"):
            resolve_pass_settings(self.stage, pass_path=self.pass_path, frame=1001)

        prim = self.render_pass.GetPrim()
        prim.RemoveProperty("command")
        prim.CreateAttribute("husk:preframeScript", Sdf.ValueTypeNames.String).Set("studio.py")
        with self.assertRaisesRegex(UsdResolutionError, "custom render pass options.+husk:preframeScript"):
            resolve_pass_settings(self.stage, pass_path=self.pass_path, frame=1001)

    def test_accepts_standard_pass_metadata_and_visibility_collections(self):
        from pxr import Sdf

        self.render_pass.CreateRenderSourceRel().SetTargets([SETTINGS])
        self.render_pass.CreateFileNameAttr(Sdf.AssetPath(""))
        self.render_pass.CreatePassTypeAttr("beauty")
        self.render_pass.GetRenderVisibilityCollectionAPI().CreateIncludeRootAttr(True)
        self.assertEqual(resolve_pass_settings(self.stage, pass_path=self.pass_path, frame=1001), SETTINGS)


if __name__ == "__main__":
    unittest.main()
