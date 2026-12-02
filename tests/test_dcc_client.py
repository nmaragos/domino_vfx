import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from integrations.shared.domino_upd_client import normalize_pattern, prepare_request


class DccClientTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(TemporaryDirectory())
        self.root = Path(temporary).resolve()
        self.workspace = self.root / "workspace"
        self.delivery = self.workspace / "delivery"
        self.output = self.delivery / "renders/final/shot.{frame}.exr"
        self.output.parent.mkdir(parents=True)
        self.requirements = self.workspace / "receiver.json"
        self.requirements.write_text(json.dumps({
            "contract_version": "0.2",
            "sequences": [{"pattern": "renders/final/shot.{frame}.exr", "padding": 4}],
        }), encoding="utf-8")

    def test_normalizes_one_explicit_frame_token_in_a_literal_native_path(self):
        for token in ("{frame}", "$F4", "####", "%04d"):
            with self.subTest(token=token):
                candidate = self.output.with_name(f"shot.{token}.exr")
                self.assertEqual(normalize_pattern(candidate, frame_token=token), self.output)

        for candidate in (
            "renders/shot.{frame}.exr",
            self.workspace / "$JOB/shot.{frame}.exr",
            self.workspace / "shot.{frame}.{frame}.exr",
            self.workspace / "shot.%04d.{frame}.exr",
            self.workspace / "shot.1001.exr",
            self.workspace / "shot.{frame}.png",
        ):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                normalize_pattern(candidate, frame_token="{frame}")

    def test_prepare_binds_full_relative_receiver_pattern_and_fingerprints_contract_bytes(self):
        payload, signature = prepare_request(self.workspace, self.requirements, self.output)
        self.assertEqual(payload, {
            "workspace_path": str(self.workspace),
            "delivery_path": "delivery",
            "contract_path": "receiver.json",
            "output_pattern": "renders/final/shot.{frame}.exr",
        })
        self.assertEqual(len(signature[1]), 64)
        self.requirements.write_bytes(self.requirements.read_bytes() + b"\n")
        self.assertNotEqual(signature, prepare_request(self.workspace, self.requirements, self.output)[1])
        wrong_suffix = self.delivery / "other/final/shot.{frame}.exr"
        with self.assertRaisesRegex(ValueError, "does not match"):
            prepare_request(self.workspace, self.requirements, wrong_suffix)

    def test_prepare_rejects_duplicate_keys_even_inside_a_sequence(self):
        self.requirements.write_text(
            '{"contract_version":"0.2","sequences":['
            '{"pattern":"renders/final/shot.{frame}.exr","padding":5,"padding":4}]}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "Duplicate requirements key: padding"):
            prepare_request(self.workspace, self.requirements, self.output)

    def test_prepare_checks_requirements_type_and_containment_before_reading(self):
        outside = self.root / "receiver.json"
        outside.touch()
        wrong_extension = self.workspace / "receiver.txt"
        wrong_extension.touch()
        with patch.object(Path, "read_bytes") as read:
            with self.assertRaisesRegex(ValueError, "inside the configured workspace"):
                prepare_request(self.workspace, outside, self.output)
            with self.assertRaisesRegex(ValueError, "requirements JSON file"):
                prepare_request(self.workspace, wrong_extension, self.output)
        read.assert_not_called()
