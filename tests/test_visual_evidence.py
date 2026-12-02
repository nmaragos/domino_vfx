from base64 import b64decode
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

from domino_upd import visual_evidence


def _first_preview_pixel(frame):
    png = b64decode(frame['preview_data_url'].split(',', 1)[1])
    assert png.startswith(b'\x89PNG\r\n\x1a\n')
    width, height = struct.unpack_from('>II', png, 16)
    assert png[37:41] == b'IDAT'
    length = struct.unpack_from('>I', png, 33)[0]
    first_pixel = tuple(zlib.decompress(png[41:41 + length])[1:4])
    return (width, height), first_pixel


@unittest.skipUnless(find_spec('OpenEXR') and find_spec('numpy'), 'requires OpenEXR and NumPy')
class VisualEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / 'frame.exr'

    def write(self, channels, *, data=False):
        import numpy as np
        import OpenEXR

        metadata = {'colorInteropID': 'data' if data else 'lin_rec709_scene', 'dominoFrame': 1016}
        if data:
            metadata['dominoPreviewEncoding'] = 'data'
        planes = {name: np.full((8, 12), value, dtype=np.float32) for name, value in channels.items()}
        OpenEXR.File(metadata, planes).write(str(self.path))

    def test_preview_and_digest_come_from_decoded_file(self):
        self.write({'R': 0.25, 'G': 0.5, 'B': 1})
        previous = visual_evidence.inspect_frame(self.path, max_dimension=6)
        self.assertTrue(previous['preview_available'])
        self.assertIsNone(previous['preview_error'])
        self.assertEqual((previous['width'], previous['height']), (12, 8))
        self.assertEqual(previous['channels'], ['B', 'G', 'R'])
        self.assertEqual(previous['metadata']['colorInteropID'], 'lin_rec709_scene')
        self.assertEqual(previous['metadata']['dominoFrame'], 1016)
        self.assertEqual(previous['metadata']['dataWindow'], [[0, 0], [11, 7]])
        payload = self.path.read_bytes()
        self.assertEqual((previous['file_bytes'], previous['sha256']), (len(payload), sha256(payload).hexdigest()))
        self.assertEqual(_first_preview_pixel(previous), ((6, 4), (137, 188, 255)))
        self.assertIn('inspection only', previous['preview_transform'])
        json.dumps(previous, allow_nan=False)

        self.write({'R': 1, 'G': 0, 'B': 0})
        revised = visual_evidence.inspect_frame(self.path, max_dimension=6)
        self.assertNotEqual(previous['sha256'], revised['sha256'])
        self.assertNotEqual(previous['preview_data_url'], revised['preview_data_url'])
        self.assertEqual(_first_preview_pixel(revised), ((6, 4), (255, 0, 0)))

    def test_missing_blue_remains_clear_in_header_and_preview(self):
        self.write({'R': 0.25, 'G': 0.5, 'Z': 4}, data=True)
        frame = visual_evidence.inspect_frame(self.path)
        self.assertEqual(frame['channels'], ['G', 'R', 'Z'])
        self.assertIn('Missing B displayed as zero', frame['preview_transform'])
        self.assertEqual(_first_preview_pixel(frame), ((12, 8), (64, 128, 0)))

    def test_unsupported_channels_keep_the_actual_file_header(self):
        self.write({'Z': 3}, data=True)
        frame = visual_evidence.inspect_frame(self.path)
        self.assertEqual(frame['channels'], ['Z'])
        self.assertIsNotNone(frame['sha256'])
        self.assertIsNone(frame['preview_data_url'])
        self.assertIn('needs an R, G, B, or Y channel', frame['preview_error'])

    def test_decode_budget_is_checked_before_reading_pixels(self):
        import OpenEXR

        self.write({'R': 0.1, 'G': 0.2, 'B': 0.3})
        with patch.object(visual_evidence, '_MAX_DECODE_SAMPLES', 12 * 8 * 3 - 1), \
                patch.object(OpenEXR, 'File', wraps=OpenEXR.File) as read:
            frame = visual_evidence.inspect_frame(self.path)
        read.assert_called_once()
        self.assertTrue(read.call_args.kwargs['header_only'])
        self.assertEqual((frame['width'], frame['height']), (12, 8))
        self.assertIn('preview decode limit', frame['preview_error'])

    def test_deep_exr_returns_header_without_decoding_samples(self):
        import numpy as np
        import OpenEXR

        deep = np.empty((2, 3), dtype=object)
        for pixel in np.ndindex(deep.shape):
            deep[pixel] = np.array([0.5, 1.0], dtype=np.float32)
        OpenEXR.File({'type': OpenEXR.deepscanline, 'compression': OpenEXR.ZIPS_COMPRESSION},
                     {'R': deep}).write(str(self.path))
        frame = visual_evidence.inspect_frame(self.path)
        self.assertEqual((frame['width'], frame['height'], frame['channels']), (3, 2, ['R']))
        self.assertFalse(frame['preview_available'])
        self.assertIn('flat EXR', frame['preview_error'])


class VisualEvidencePathTests(unittest.TestCase):
    def test_missing_file_does_not_claim_header_or_pixels(self):
        path = Path(self.enterContext(TemporaryDirectory())) / 'missing.1015.exr'
        frame = visual_evidence.inspect_frame(path)
        self.assertEqual(frame['path'], str(path))
        self.assertFalse(frame['exists'])
        self.assertFalse(frame['preview_available'])
        self.assertIsNone(frame['sha256'])
        self.assertIsNone(frame['width'])
        self.assertIn('not found', frame['preview_error'])

    def test_requested_dimension_and_file_size_are_bounded(self):
        path = Path(self.enterContext(TemporaryDirectory())) / 'large.exr'
        path.write_bytes(b'0123456789')
        with patch.object(visual_evidence, '_MAX_FILE_BYTES', 9):
            frame = visual_evidence.inspect_frame(path)
        self.assertEqual(frame['file_bytes'], 10)
        self.assertIsNone(frame['sha256'])
        self.assertIn('inspection limit', frame['preview_error'])
        for dimension in (0, 961, 1.0):
            with self.subTest(dimension=dimension), self.assertRaises(ValueError):
                visual_evidence.inspect_frame(path, max_dimension=dimension)
