import hashlib
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import build_nuke_bundle, verify_nuke_bundle


class NukeBundleTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = self.root / "integrations" / "nuke17"
        self.source.mkdir(parents=True)
        self.shared = self.source.with_name("shared")
        self.shared.mkdir()
        self.output = self.root / "packages" / "nuke.zip"
        names = (
            "domino_upd_client.py", "domino_upd_nuke.py", "domino_upd_context.py", "domino_upd_studio.py",
            "domino_upd_demo.py", "domino_upd_diagnostics.py", "menu.py",
            "domino_upd_nuke_ui.py", "domino_upd_widgets.py",
            "studio-config.example.json", "README.md", "INSTALL.md", "TECHNICAL_GUIDE.md", "USER_MANUAL.md",
        )
        self.payload = {name: f"Synthetic contents of {name}\n".encode("utf-8") for name in names}
        self.payload_paths = {name: self.source / name for name in names}
        for name in ("domino_upd_client.py", "domino_upd_widgets.py"):
            self.payload_paths[name] = self.shared / name
        for name, path in self.payload_paths.items():
            path.write_bytes(self.payload[name])

    def test_zip_has_stable_bytes_and_manifest_for_each_payload(self):
        (self.source / "studio-config.json").write_text("synthetic private input", encoding="utf-8")
        build_nuke_bundle.build_bundle(self.source, self.output)
        digest = hashlib.sha256(self.output.read_bytes()).hexdigest()
        self.assertEqual(
            verify_nuke_bundle.verify_bundle(self.output, digest),
            (digest, sorted(self.payload)),
        )
        for path in self.payload_paths.values():
            os.utime(path, (1_700_000_000, 1_700_000_000))
        duplicate = self.output.with_name("second.zip")
        build_nuke_bundle.build_bundle(self.source, duplicate)

        self.assertEqual(self.output.read_bytes(), duplicate.read_bytes())
        with ZipFile(self.output) as archive:
            self.assertEqual(archive.namelist(), sorted([*self.payload, "MANIFEST.json"]))
            for entry in archive.infolist():
                self.assertEqual(entry.date_time, (1980, 1, 1, 0, 0, 0))
            manifest = json.loads(archive.read("MANIFEST.json"))
            self.assertEqual(manifest, {
                "bundle_format": 1,
                "files": [
                    {"name": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
                    for name, content in sorted(self.payload.items())
                ],
            })
            for name, content in self.payload.items():
                self.assertEqual(archive.read(name), content)

    def test_missing_source_fails_before_creating_output_parent(self):
        for name in ("menu.py", "domino_upd_client.py"):
            with self.subTest(name=name):
                path = self.payload_paths[name]
                path.unlink()
                with self.assertRaises(FileNotFoundError):
                    build_nuke_bundle.build_bundle(self.source, self.output)
                self.assertFalse(self.output.parent.exists())
                path.write_bytes(self.payload[name])

    def test_links_and_reparse_points_are_rejected(self):
        original_lstat = Path.lstat
        for affected, metadata in (
            (self.source / "menu.py", SimpleNamespace(st_mode=stat.S_IFLNK)),
            (self.shared / "domino_upd_client.py", SimpleNamespace(st_mode=stat.S_IFLNK)),
            (self.source, SimpleNamespace(
                st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
            )),
            (self.shared, SimpleNamespace(
                st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
            )),
            (self.output.parent, SimpleNamespace(
                st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
            )),
        ):
            with self.subTest(path=affected):
                def lstat(path):
                    return metadata if path == affected else original_lstat(path)

                with patch.object(Path, "lstat", lstat), self.assertRaisesRegex(ValueError, "reparse"):
                    build_nuke_bundle.build_bundle(self.source, self.output)
                self.assertFalse(self.output.parent.exists())

    def test_output_cannot_be_inside_source(self):
        for source in (self.source, self.shared):
            with self.subTest(source=source):
                parent = source / "packages"
                with self.assertRaisesRegex(ValueError, "outside the source"):
                    build_nuke_bundle.build_bundle(self.source, parent / "nuke.zip")
                self.assertFalse(parent.exists())

    def test_existing_output_keeps_original_bytes(self):
        self.output.parent.mkdir()
        self.output.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            build_nuke_bundle.build_bundle(self.source, self.output)
        self.assertEqual(self.output.read_bytes(), b"existing")

    def test_cli_confines_archive_to_checkout(self):
        with patch.object(build_nuke_bundle, "ROOT", self.root):
            with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit) as failure:
                build_nuke_bundle.main(["--output", str(self.root / ".." / "nuke.zip")])
            self.assertEqual(failure.exception.code, 2)
            self.assertIn("inside this checkout", errors.getvalue())
            with redirect_stdout(StringIO()) as messages:
                build_nuke_bundle.main(["--output", str(self.output)])
        self.assertEqual(messages.getvalue().strip(), str(self.output))
        self.assertTrue(self.output.is_file())
