from contextlib import contextmanager, redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

from tools import build_houdini_bundle, verify_houdini_bundle


class HoudiniBundleTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = self.root / "integrations" / "houdini"
        self.shared_source = self.source.parent / "shared" / "domino_upd_client.py"
        self.output = self.root / "artifacts" / "houdini.zip"
        self.paths = {
            "INSTALL.md": self.source / "INSTALL.md",
            "USER_MANUAL.md": self.source / "USER_MANUAL.md",
            "TECHNICAL_GUIDE.md": self.source / "TECHNICAL_GUIDE.md",
            "domino_upd_client.py": self.shared_source,
            "domino_upd_houdini.py": self.source / "domino_upd_houdini.py",
            "domino_upd_houdini_demo.py": self.source / "domino_upd_houdini_demo.py",
            "domino_upd_houdini_ui.py": self.source / "domino_upd_houdini_ui.py",
            "domino_upd_usd.py": self.source / "domino_upd_usd.py",
            "domino_upd_widgets.py": self.shared_source.parent / "domino_upd_widgets.py",
            "packages/domino_upd.json": self.source / "packages" / "domino_upd.json",
            "toolbar/domino_upd.shelf": self.source / "toolbar" / "domino_upd.shelf",
        }
        self.payload = {name: f"Synthetic {name}\n".encode("utf-8") for name in self.paths}
        for name, path in self.paths.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.payload[name])

    def test_build_is_reproducible_and_contains_only_runtime_files(self):
        (self.source / "studio-config.json").write_bytes(b"synthetic private input")
        (self.source / "toolbar" / "other.shelf").write_bytes(b"synthetic unrelated shelf")
        build_houdini_bundle.build_bundle(self.source, self.output)
        original = self.output.read_bytes()
        for path in self.paths.values():
            os.utime(path, (1_700_000_000, 1_700_000_000))
        duplicate = self.output.with_name("second.zip")
        build_houdini_bundle.build_bundle(self.source, duplicate, shared_source=self.shared_source)
        self.assertEqual(duplicate.read_bytes(), original)

        with ZipFile(self.output) as archive:
            self.assertEqual(archive.namelist(), sorted([*self.payload, "MANIFEST.json"]))
            for entry in archive.infolist():
                self.assertEqual(entry.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(entry.compress_type, ZIP_STORED)
                self.assertEqual(entry.external_attr >> 16, stat.S_IFREG | 0o644)
            self.assertEqual(json.loads(archive.read("MANIFEST.json")), {
                "bundle_format": 1,
                "files": [
                    {"name": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
                    for name, content in sorted(self.payload.items())
                ],
            })
            for name, content in self.payload.items():
                self.assertEqual(archive.read(name), content)

        digest = hashlib.sha256(original).hexdigest()
        with redirect_stdout(StringIO()) as output:
            status = verify_houdini_bundle.main([str(self.output), "--sha256", digest])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue()), {
            "ready": True,
            "files": sorted(self.payload),
            "error": None,
            "archive_sha256": digest,
            "publisher_signature_verified": False,
        })
        self.assertEqual(self.output.read_bytes(), original)
        self.assertEqual(sorted(path.name for path in self.output.parent.iterdir()), ["houdini.zip", "second.zip"])

    def test_missing_shared_files_stop_before_creating_output_directory(self):
        for name in ("domino_upd_client.py", "domino_upd_widgets.py"):
            with self.subTest(name=name):
                path = self.paths[name]
                path.unlink()
                with self.assertRaises(FileNotFoundError):
                    build_houdini_bundle.build_bundle(self.source, self.output)
                self.assertFalse(self.output.parent.exists())
                path.write_bytes(self.payload[name])

    def test_nested_directory_and_shared_client_reject_links(self):
        original_lstat = Path.lstat
        for path, metadata in (
            (self.source / "packages", SimpleNamespace(
                st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
            )),
            (self.shared_source, SimpleNamespace(st_mode=stat.S_IFLNK)),
        ):
            with self.subTest(path=path):
                def lstat(candidate):
                    return metadata if candidate == path else original_lstat(candidate)

                with patch.object(Path, "lstat", lstat), self.assertRaisesRegex(ValueError, "reparse points"):
                    build_houdini_bundle.build_bundle(self.source, self.output)
        self.assertFalse(self.output.parent.exists())

    def test_output_cannot_be_inside_either_source_directory(self):
        for output in (self.source / "bundle.zip", self.shared_source.parent / "bundle.zip"):
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, "outside the source directories"):
                build_houdini_bundle.build_bundle(self.source, output)
            self.assertFalse(output.exists())

    def test_existing_output_is_never_overwritten(self):
        self.output.parent.mkdir(parents=True)
        self.output.write_bytes(b"existing archive")
        with self.assertRaises(FileExistsError):
            build_houdini_bundle.build_bundle(self.source, self.output)
        self.assertEqual(self.output.read_bytes(), b"existing archive")

    def test_output_created_while_staging_is_never_overwritten(self):
        @contextmanager
        def archive_with_competing_writer(path, mode):
            with ZipFile(path, mode) as archive:
                yield archive
            self.output.write_bytes(b"competing writer")

        with patch.object(build_houdini_bundle, "ZipFile", archive_with_competing_writer):
            with self.assertRaises(FileExistsError):
                build_houdini_bundle.build_bundle(self.source, self.output)
        self.assertEqual(self.output.read_bytes(), b"competing writer")
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])

    def test_cli_confines_archive_to_checkout(self):
        with patch.object(build_houdini_bundle, "ROOT", self.root):
            with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit) as failure:
                build_houdini_bundle.main(["--output", str(self.root / ".." / "houdini.zip")])
            self.assertEqual(failure.exception.code, 2)
            self.assertIn("inside this checkout", errors.getvalue())
            with redirect_stdout(StringIO()) as messages:
                build_houdini_bundle.main(["--output", str(self.output)])
        self.assertEqual(messages.getvalue().strip(), str(self.output))
        self.assertTrue(self.output.is_file())

    def test_verifier_checks_nested_paths_and_shared_client(self):
        build_houdini_bundle.build_bundle(self.source, self.output)
        with ZipFile(self.output) as archive:
            members = {name: archive.read(name) for name in archive.namelist()}

        removed = "toolbar/domino_upd.shelf"
        without_shelf = {name: content for name, content in members.items() if name != removed}
        manifest = json.loads(members["MANIFEST.json"])
        manifest["files"] = [row for row in manifest["files"] if row["name"] != removed]
        without_shelf["MANIFEST.json"] = json.dumps(manifest).encode("utf-8")
        for contents, message in (
            (without_shelf, "Missing required ZIP members: toolbar/domino_upd.shelf"),
            ({**members, "packages/../menu.py": b""}, "Unexpected ZIP member"),
            ({**members, "domino_upd_client.py": b"x" * len(self.payload["domino_upd_client.py"])}, "SHA-256 mismatch"),
        ):
            with self.subTest(message=message):
                with ZipFile(self.output, "w") as archive:
                    for name, content in contents.items():
                        archive.writestr(name, content)
                with self.assertRaisesRegex(ValueError, message):
                    verify_houdini_bundle.verify_bundle(self.output)


if __name__ == "__main__":
    unittest.main()
