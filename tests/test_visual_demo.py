from contextlib import redirect_stderr
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import shutil
from unittest.mock import patch

from domino_upd.delivery import read_contract, validate
from domino_upd.visual_evidence import inspect_frame
from tools import generate_visual_demo as demo


class DemoOutputTests(unittest.TestCase):
    def test_rejects_external_and_preexisting_output(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        checkout = root / 'checkout'
        checkout.mkdir()
        existing = checkout / 'existing'
        existing.mkdir()
        old_evidence = existing / 'evidence.txt'
        old_evidence.write_text('earlier handoff', encoding='utf-8')
        with patch.object(demo, 'ROOT', checkout), redirect_stderr(StringIO()) as error:
            with self.assertRaises(SystemExit) as exit_status:
                demo.main(['--output', str(root / 'external')])
        self.assertEqual(exit_status.exception.code, 2)
        self.assertIn('inside this checkout', error.getvalue())
        with self.assertRaises(FileExistsError):
            demo.build_demo(existing)
        self.assertFalse((root / 'external').exists())
        self.assertEqual(old_evidence.read_text(encoding='utf-8'), 'earlier handoff')


@unittest.skipUnless(find_spec('pxr') and find_spec('OpenEXR') and find_spec('numpy'),
                     'requires usd-core, OpenEXR and NumPy')
class VisualDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        checkout = Path(cls.enterClassContext(TemporaryDirectory())).resolve()
        cls.output = checkout / 'demo'
        demo.build_demo(cls.output)

    def test_existing_validator_detects_both_real_defects_and_passes_redelivery(self):
        for product, frame, code in (('beauty', 1015, 'missing'), ('utility', 1016, 'header_mismatch')):
            with self.subTest(product=product):
                receiver = read_contract(self.output / 'contracts' / f'{product}.json')
                initial = validate(receiver, self.output / 'delivery')
                corrected = validate(receiver, self.output / 'redelivery')
                self.assertEqual((initial.status, corrected.status), ('fail', 'pass'))
                original_frames = initial.sequences[0].frames
                self.assertEqual(len(original_frames), 8)
                self.assertEqual([(entry.frame, entry.code) for entry in original_frames if entry.status != 'pass'],
                                 [(frame, code)])
                self.assertTrue(all(entry.status == 'pass' for entry in corrected.sequences[0].frames))

    def test_scene_composes_actual_geometry_lighting_and_per_frame_products(self):
        from pxr import Gf, Usd, UsdGeom, UsdLux, UsdRender

        for file, folder in (('scene.usda', 'karma'), ('original.usda', 'delivery'), ('corrected.usda', 'redelivery')):
            with self.subTest(stage=file):
                stage = Usd.Stage.Open(str(self.output / file))
                self.assertTrue(stage.GetPrimAtPath('/Copperline/Assembly/Rotor').IsA(UsdGeom.Sphere))
                self.assertTrue(stage.GetPrimAtPath('/Copperline/Assembly/CopperRing').IsA(UsdGeom.Mesh))
                self.assertTrue(stage.GetPrimAtPath('/Copperline/Lights/WarmKey').IsA(UsdLux.RectLight))
                settings = UsdRender.Settings.Get(stage, stage.GetMetadata('renderSettingsPrimPath'))
                self.assertEqual(settings.GetResolutionAttr().Get(), Gf.Vec2i(768, 432))
                camera_path, = settings.GetCameraRel().GetTargets()
                camera = UsdGeom.Camera.Get(stage, camera_path)
                transform, = camera.GetOrderedXformOps()
                self.assertEqual(transform.GetTimeSamples(), list(demo.FRAMES))
                self.assertNotEqual(transform.Get(1011), transform.Get(1018))
                for product_path in settings.GetProductsRel().GetTargets():
                    product = UsdRender.Product.Get(stage, product_path)
                    self.assertTrue(product.GetOrderedVarsRel().GetTargets())
                    image = product.GetProductNameAttr()
                    self.assertEqual(image.GetTimeSamples(), list(demo.FRAMES))
                    name = product.GetPrim().GetName().lower()
                    expected = self.output / folder / 'images' / f'{name}.1016.exr'
                    self.assertEqual(Path(image.Get(1016)), expected)

    def test_unplanned_channel_edit_changes_the_ordinary_validator_result(self):
        import OpenEXR

        changed = self.output / 'independent-edit'
        shutil.copytree(self.output / 'redelivery', changed)
        receiver = read_contract(self.output / 'contracts' / 'beauty.json')
        self.assertEqual(validate(receiver, changed).status, 'pass')
        path = changed / 'images' / 'beauty.1013.exr'
        before = inspect_frame(path)
        with OpenEXR.File(str(path), separate_channels=True) as original:
            channels = {name: plane.pixels.copy() for name, plane in original.channels().items() if name != 'R'}
            header = dict(original.header())
        header.pop('channels', None)
        OpenEXR.File(header, channels).write(str(path))
        after = inspect_frame(path)
        report = validate(receiver, changed)
        self.assertEqual(report.status, 'fail')
        self.assertEqual([(frame.frame, frame.code) for frame in report.sequences[0].frames if frame.status != 'pass'],
                         [(1013, 'header_mismatch')])
        self.assertEqual(after['channels'], ['B', 'G'])
        self.assertNotEqual(before['sha256'], after['sha256'])
        self.assertNotEqual(before['preview_data_url'], after['preview_data_url'])

    def test_pixels_show_motion_and_real_utility_channels(self):
        import numpy as np
        import OpenEXR

        images = self.output / 'redelivery' / 'images'
        start = inspect_frame(images / 'beauty.1011.exr')
        end = inspect_frame(images / 'beauty.1018.exr')
        self.assertEqual((start['width'], start['height']), (768, 432))
        self.assertNotEqual(start['preview_data_url'], end['preview_data_url'])
        with OpenEXR.File(str(images / 'beauty.1011.exr'), separate_channels=True) as exr:
            self.assertGreater(float(np.std(exr.channels()['R'].pixels)), 0.06)
        with OpenEXR.File(str(images / 'utility.1016.exr'), separate_channels=True) as exr:
            self.assertGreater(float(np.std(exr.channels()['Z'].pixels)), 1)
        initial = inspect_frame(self.output / 'delivery' / 'images' / 'utility.1016.exr')
        corrected = inspect_frame(images / 'utility.1016.exr')
        self.assertEqual(initial['channels'], ['G', 'R', 'Z'])
        self.assertEqual(corrected['channels'], ['B', 'G', 'R', 'Z'])
        self.assertTrue(initial['preview_available'])
        self.assertTrue(corrected['preview_available'])
        self.assertNotEqual(initial['preview_data_url'], corrected['preview_data_url'])
