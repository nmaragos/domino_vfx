from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools import verify_nuke_bundle


class NukeBundleVerifyTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "bundle.zip"
        self.payload = {"INSTALL.md": b"Synthetic installation guide", "menu.py": b"raise RuntimeError()"}
        self.manifest = {
            "bundle_format": 1,
            "files": [
                {"name": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
                for name, content in self.payload.items()
            ],
        }

    def write_bundle(self, *, payload=None, manifest=None, extra_member=None):
        payload = self.payload if payload is None else payload
        manifest = self.manifest if manifest is None else manifest
        if not isinstance(manifest, bytes):
            manifest = json.dumps(manifest).encode("utf-8")
        with ZipFile(self.path, "w") as archive:
            for name, content in payload.items():
                archive.writestr(name, content)
            archive.writestr("MANIFEST.json", manifest)
            if extra_member is not None:
                archive.writestr(extra_member, b"")

    def test_checks_a_matching_bundle_without_extracting_or_executing_members(self):
        self.write_bundle()
        original = self.path.read_bytes()
        archive_sha256 = hashlib.sha256(original).hexdigest()
        with redirect_stdout(StringIO()) as output:
            status = verify_nuke_bundle.main([str(self.path), "--sha256", archive_sha256.upper()])

        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue()), {
            "ready": True,
            "files": ["INSTALL.md", "menu.py"],
            "error": None,
            "archive_sha256": archive_sha256,
            "publisher_signature_verified": False,
        })
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_reports_failures_as_json(self):
        self.path.write_bytes(b"This is not a ZIP.")
        with redirect_stdout(StringIO()) as output:
            status = verify_nuke_bundle.main([str(self.path)])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 1)
        self.assertFalse(result["ready"])
        self.assertEqual(result["files"], [])
        self.assertIn("zip file", result["error"])
        self.assertFalse(result["publisher_signature_verified"])

    def test_rejects_invalid_or_nonmatching_archive_digest(self):
        self.write_bundle()
        for digest, message in (("bad", "64 hexadecimal"), ("0" * 64, "expected digest")):
            with self.subTest(digest=digest), self.assertRaisesRegex(ValueError, message):
                verify_nuke_bundle.verify_bundle(self.path, digest)

    def test_rejects_unknown_paths_directories_and_nonregular_members(self):
        symlink = ZipInfo("README.md")
        symlink.create_system = 3
        symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
        members = ["other.txt", "../menu.py", "/menu.py", "C:\\menu.py", "studio-config.json", "folder/", symlink]
        for member in members:
            with self.subTest(member=member):
                self.write_bundle(extra_member=member)
                with self.assertRaisesRegex(ValueError, r"Unexpected ZIP member|not a regular file"):
                    verify_nuke_bundle.verify_bundle(self.path)

    def test_rejects_duplicate_zip_member(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            self.write_bundle(extra_member="menu.py")
        with self.assertRaisesRegex(ValueError, "Duplicate ZIP member"):
            verify_nuke_bundle.verify_bundle(self.path)

    def test_requires_launch_file_even_when_manifest_agrees(self):
        manifest = {**self.manifest, "files": self.manifest["files"][:1]}
        self.write_bundle(payload={"INSTALL.md": self.payload["INSTALL.md"]}, manifest=manifest)
        with self.assertRaisesRegex(ValueError, r"Missing required ZIP members: menu\.py"):
            verify_nuke_bundle.verify_bundle(self.path)

    def test_rejects_a_missing_or_unlisted_payload_member(self):
        readme = {"name": "README.md", "bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
        manifest = {**self.manifest, "files": [*self.manifest["files"], readme]}
        self.write_bundle(manifest=manifest)
        with self.assertRaisesRegex(ValueError, "do not match the ZIP payload"):
            verify_nuke_bundle.verify_bundle(self.path)
        self.write_bundle(extra_member="README.md")
        with self.assertRaisesRegex(ValueError, "do not match the ZIP payload"):
            verify_nuke_bundle.verify_bundle(self.path)

    def test_rejects_duplicate_manifest_object_keys_and_file_entries(self):
        for raw in (
            b'{"bundle_format": 1, "bundle_format": 1, "files": []}',
            b'{"bundle_format": 1, "files": [{"name": "menu.py", "name": "menu.py"}]}',
        ):
            with self.subTest(raw=raw):
                self.write_bundle(manifest=raw)
                with self.assertRaisesRegex(ValueError, "Duplicate manifest key"):
                    verify_nuke_bundle.verify_bundle(self.path)
        manifest = {**self.manifest, "files": [*self.manifest["files"], self.manifest["files"][0]]}
        self.write_bundle(manifest=manifest)
        with self.assertRaisesRegex(ValueError, "Duplicate manifest member"):
            verify_nuke_bundle.verify_bundle(self.path)

    def test_rejects_unsupported_manifest_versions(self):
        for version in (True, "1", 1.0, 2):
            with self.subTest(version=version):
                self.write_bundle(manifest={**self.manifest, "bundle_format": version})
                with self.assertRaisesRegex(ValueError, "Unsupported bundle format"):
                    verify_nuke_bundle.verify_bundle(self.path)

    def test_rejects_invalid_manifest_values_and_payload_mismatches(self):
        original = self.manifest["files"][0]
        for field, value, message in (
            ("name", "../INSTALL.md", "Unexpected manifest member"),
            ("bytes", True, "Invalid manifest byte count"),
            ("bytes", -1, "Invalid manifest byte count"),
            ("bytes", original["bytes"] + 1, "Size mismatch"),
            ("sha256", "z" * 64, "Invalid manifest SHA-256"),
            ("sha256", "0" * 64, "SHA-256 mismatch"),
        ):
            with self.subTest(field=field, value=value):
                self.manifest["files"][0] = {**original, field: value}
                self.write_bundle()
                with self.assertRaisesRegex(ValueError, message):
                    verify_nuke_bundle.verify_bundle(self.path)

    def test_rejects_oversized_archive_manifest_and_member_count(self):
        self.write_bundle()
        for name, limit, message in (
            ("MAX_ARCHIVE_BYTES", 100, "archive size limit"),
            ("MAX_MANIFEST_BYTES", 100, "Manifest exceeds the size limit"),
            ("MAX_FILES", 2, "too many members"),
        ):
            with self.subTest(name=name), patch.object(verify_nuke_bundle, name, limit):
                with self.assertRaisesRegex(ValueError, message):
                    verify_nuke_bundle.verify_bundle(self.path)

    def test_rejects_oversized_deflated_member_before_reading_contents(self):
        with ZipFile(self.path, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("menu.py", b"a" * (1024 * 1024))
        with patch.object(verify_nuke_bundle, "MAX_UNCOMPRESSED_BYTES", 512 * 1024):
            with self.assertRaisesRegex(ValueError, "uncompressed size limit"):
                verify_nuke_bundle.verify_bundle(self.path)


if __name__ == "__main__":
    unittest.main()
