from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from domino_upd.delivery import ContractError, read_contract, validate
from domino_upd.exr import EXRInspectionError


REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "fixtures/exr"
EXR_INSTALLED = importlib.util.find_spec("OpenEXR") is not None


class EXRDeliveryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)
        self.contract = self.workspace / "contract.json"
        self.root = self.workspace / "delivery"
        shutil.copyfile(FIXTURE / "contract.json", self.contract)
        shutil.copytree(FIXTURE / "delivery", self.root)
        self.frame = self.root / "images/shot.1002.exr"
        self.dependency = self.root / "metadata/color.json"

    def validate(self):
        return validate(read_contract(self.contract), self.root)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-m", "domino_upd", *args],
            cwd=REPO,
            capture_output=True,
            check=False,
        )

    def test_rejects_invalid_sequence_fields(self):
        data = json.loads(self.contract.read_text(encoding="utf-8"))
        changes = [
            {"pattern": "../shot.{frame}.exr"},
            {"pattern": "images/{frame}/shot.exr"},
            {"pattern": "images/shot.{frame}.{frame}.exr"},
            {"pattern": "images/shot.{frame}.png"},
            {"first_frame": 1004},
            {"last_frame": 10_000},
            {"last_frame": 99_999, "padding": 5},
            {"padding": 0},
            {"width": True},
            {"height": 0},
            {"channels": ["R", "R"]},
            {"channels": [1]},
            {"color_interop_id": ""},
            {"dependencies": ["metadata/absent.json"]},
            {"dependencies": ["metadata/color.json"] * 2},
        ]
        for change in changes:
            with self.subTest(change=change):
                modified = deepcopy(data)
                modified["sequences"][0].update(change)
                self.contract.write_text(json.dumps(modified), encoding="utf-8")
                with self.assertRaises(ContractError):
                    read_contract(self.contract)
        data["sequences"].append({**data["sequences"][0], "pattern": "IMAGES/shot.{frame}.exr"})
        self.contract.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ContractError, "duplicates a pattern"):
            read_contract(self.contract)

    def test_missing_frame_takes_precedence_over_unavailable_reader(self):
        self.frame.unlink()
        with patch.dict(sys.modules, {"OpenEXR": None}):
            report = self.validate()
        self.assertEqual((report.status, report.sequences[0].status), ("fail", "fail"))
        frames = report.sequences[0].frames
        self.assertEqual([frame.frame for frame in frames], [1001, 1002, 1003])
        self.assertEqual(
            [(frame.status, frame.code) for frame in frames],
            [("review", "exr_reader_unavailable"), ("fail", "missing"), ("review", "exr_reader_unavailable")],
        )

    def test_html_cli_rejects_malformed_input_before_writing(self):
        report = self.workspace / "bad.json"
        html = self.workspace / "report.html"
        report.write_text('{"report_version":"9.0"}', encoding="utf-8")
        result = self.cli("render-html", report, html)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"unsupported report_version", result.stderr)
        self.assertFalse(html.exists())
        self.assertEqual(self.cli("render-html", report, report).returncode, 2)
        self.assertEqual(report.read_text(encoding="utf-8"), '{"report_version":"9.0"}')

    @unittest.skipUnless(EXR_INSTALLED, "install requirements-exr.txt for EXR integration tests")
    def test_cli_validates_fixture_and_renders_the_report(self):
        result = self.cli("validate", self.contract, self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, self.cli("validate", self.contract, self.root).stdout)
        report = json.loads(result.stdout)
        self.assertEqual((report["report_version"], report["status"]), ("0.2", "pass"))
        self.assertEqual(report["artifacts"][0]["code"], "match")
        sequence = report["sequences"][0]
        self.assertEqual(sequence["dependencies"], ["metadata/color.json"])
        self.assertEqual([frame["code"] for frame in sequence["frames"]], ["match"] * 3)
        frame = sequence["frames"][1]
        self.assertEqual(frame["observed"], {
            "width": 4, "height": 3, "channels": ["B", "G", "R"], "color_interop_id": "lin_rec709_scene",
        })
        saved = self.workspace / "report.json"
        saved.write_bytes(result.stdout)
        output = self.workspace / "report.html"
        rendered = self.cli("render-html", saved, output)
        self.assertEqual(rendered.returncode, 0, rendered.stderr)
        html = output.read_text(encoding="utf-8")
        self.assertIn("images/shot.1002.exr", html)
        self.assertIn("metadata/color.json", html)
        self.assertIn("lin_rec709_scene", html)

    @unittest.skipUnless(EXR_INSTALLED, "install requirements-exr.txt for EXR integration tests")
    def test_wrong_dimensions_channels_and_color_header(self):
        import numpy as np
        import OpenEXR

        cases = (
            ("width", 5, ("R", "G", "B"), "lin_rec709_scene", 5),
            ("channels", 4, ("R", "G"), "lin_rec709_scene", ["G", "R"]),
            ("color_interop_id", 4, ("R", "G", "B"), "acescg", "acescg"),
            ("color_interop_id", 4, ("R", "G", "B"), None, None),
        )
        for field, width, names, color, value in cases:
            with self.subTest(field=field, observed=value):
                header = {"type": OpenEXR.scanlineimage}
                if color is not None:
                    header["colorInteropID"] = color
                channels = {name: np.zeros((3, width), dtype=np.float32) for name in names}
                with OpenEXR.File(header, channels) as image:
                    image.write(str(self.frame))
                report = self.validate()
                frame = report.sequences[0].frames[1]
                self.assertEqual(report.status, "fail")
                self.assertEqual(frame.code, "header_mismatch")
                self.assertNotEqual(frame.expected[field], frame.observed[field])
                self.assertEqual(frame.observed[field], value)

    @unittest.skipUnless(EXR_INSTALLED, "install requirements-exr.txt for EXR integration tests")
    def test_corrupt_header_needs_review(self):
        self.frame.write_bytes(b"invalid EXR")
        result = self.cli("validate", self.contract, self.root)
        self.assertEqual(result.returncode, 3, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "review")
        frame = report["sequences"][0]["frames"][1]
        self.assertEqual(frame["code"], "exr_unreadable")
        self.assertIsNone(frame["observed"])

    @unittest.skipUnless(EXR_INSTALLED, "install requirements-exr.txt for EXR integration tests")
    def test_multipart_file_needs_review(self):
        import numpy as np
        import OpenEXR

        parts = [
            OpenEXR.Part(
                {"type": OpenEXR.scanlineimage},
                {"R": np.zeros((3, 4), dtype=np.float32)},
                name,
            )
            for name in ("first", "second")
        ]
        with OpenEXR.File(parts) as image:
            image.write(str(self.frame))
        frame = self.validate().sequences[0].frames[1]
        self.assertEqual((frame.status, frame.code), ("review", "unsupported_exr"))
        self.assertIsNone(frame.observed)

    @unittest.skipUnless(EXR_INSTALLED, "install requirements-exr.txt for EXR integration tests")
    def test_dependency_failure_applies_to_an_otherwise_passing_sequence(self):
        self.dependency.write_bytes(b"changed")
        report = self.validate()
        self.assertEqual(report.status, "fail")
        self.assertEqual(report.artifacts[0].code, "sha256_mismatch")
        sequence = report.sequences[0]
        self.assertEqual(sequence.status, "fail")
        self.assertTrue(all(frame.status == "pass" for frame in sequence.frames))
