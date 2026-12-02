"""Build a reproducible ZIP of the Domino UPD Nuke integration."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
CLIENT_NAME = "domino_upd_client.py"
WIDGETS_NAME = "domino_upd_widgets.py"
PAYLOAD_NAMES = (
    "INSTALL.md",
    "README.md",
    "TECHNICAL_GUIDE.md",
    "USER_MANUAL.md",
    CLIENT_NAME,
    "domino_upd_context.py",
    "domino_upd_demo.py",
    "domino_upd_diagnostics.py",
    "domino_upd_nuke.py",
    "domino_upd_nuke_ui.py",
    "domino_upd_studio.py",
    WIDGETS_NAME,
    "menu.py",
    "studio-config.example.json",
)
MANIFEST_NAME = "MANIFEST.json"
ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)


def unlinked_metadata(path: Path) -> os.stat_result:
    metadata = path.lstat()
    attributes = getattr(metadata, "st_file_attributes", 0)
    if stat.S_ISLNK(metadata.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Symbolic links and reparse points are unsupported: {path}")
    return metadata


def require_directory_path(path: Path, *, allow_missing: bool = False) -> None:
    for directory in (*reversed(path.parents), path):
        try:
            metadata = unlinked_metadata(directory)
        except FileNotFoundError:
            if allow_missing:
                return
            raise
        if not stat.S_ISDIR(metadata.st_mode):
            raise NotADirectoryError(f"Expected a directory: {directory}")


def publish_bundle(staged: Path, output: Path) -> None:
    # Publish the complete file and keep any output created by another writer.
    if os.name == "nt":
        os.rename(staged, output)
    else:
        os.link(staged, output)


def build_bundle(source: Path, output: Path) -> None:
    source = Path(os.path.abspath(source))
    shared = source.parent / "shared"
    output = Path(os.path.abspath(output))
    require_directory_path(source)
    require_directory_path(shared)
    if output.is_relative_to(source) or output.is_relative_to(shared):
        raise ValueError("Bundle output must be outside the source directory.")
    require_directory_path(output.parent, allow_missing=True)
    if os.path.lexists(output):
        raise FileExistsError(f"Bundle output already exists: {output}")

    files = {}
    for name in PAYLOAD_NAMES:
        path = (shared if name in (CLIENT_NAME, WIDGETS_NAME) else source) / name
        if not stat.S_ISREG(unlinked_metadata(path).st_mode):
            raise ValueError(f"Expected a regular source file: {path}")
        files[name] = path.read_bytes()

    manifest = {
        "bundle_format": 1,
        "files": [
            {"name": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
            for name, content in files.items()
        ],
    }
    files[MANIFEST_NAME] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".nuke-bundle-", dir=output.parent) as temporary:
        staged = Path(temporary) / "bundle.zip"
        with ZipFile(staged, "w") as archive:
            for name in sorted(files):
                entry = ZipInfo(name, ZIP_TIMESTAMP)
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(entry, files[name])
        publish_bundle(staged, output)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new ZIP path inside this checkout")
    args = parser.parse_args(argv)
    output = Path(os.path.abspath(args.output))
    if output == ROOT or not output.is_relative_to(ROOT):
        parser.error("--output must be inside this checkout")
    try:
        build_bundle(ROOT / "integrations" / "nuke17", output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Could not build Nuke bundle: {exc}\n")
    print(output)


if __name__ == "__main__":
    main()
