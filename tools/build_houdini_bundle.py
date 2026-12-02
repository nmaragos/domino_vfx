"""Build a reproducible ZIP of the Domino UPD Houdini integration."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

if __package__:
    from .build_nuke_bundle import (
        CLIENT_NAME, MANIFEST_NAME, ROOT, WIDGETS_NAME, ZIP_TIMESTAMP,
        publish_bundle, require_directory_path, unlinked_metadata,
    )
else:
    from build_nuke_bundle import (
        CLIENT_NAME, MANIFEST_NAME, ROOT, WIDGETS_NAME, ZIP_TIMESTAMP,
        publish_bundle, require_directory_path, unlinked_metadata,
    )


PAYLOAD_NAMES = (
    "INSTALL.md",
    "TECHNICAL_GUIDE.md",
    "USER_MANUAL.md",
    CLIENT_NAME,
    "domino_upd_houdini.py",
    "domino_upd_houdini_demo.py",
    "domino_upd_houdini_ui.py",
    "domino_upd_usd.py",
    WIDGETS_NAME,
    "packages/domino_upd.json",
    "toolbar/domino_upd.shelf",
)


def build_bundle(source: Path, output: Path, *, shared_source: Path | None = None) -> None:
    source = Path(os.path.abspath(source))
    shared = source.parent / "shared"
    output = Path(os.path.abspath(output))
    if shared_source is None:
        shared_source = shared / CLIENT_NAME
    else:
        shared_source = Path(os.path.abspath(shared_source))

    if any(output.is_relative_to(directory) for directory in (source, shared, shared_source.parent)):
        raise ValueError("Bundle output must be outside the source directories.")
    require_directory_path(output.parent, allow_missing=True)
    if os.path.lexists(output):
        raise FileExistsError(f"Bundle output already exists: {output}")

    paths = {name: source / name for name in PAYLOAD_NAMES}
    paths[CLIENT_NAME] = shared_source
    paths[WIDGETS_NAME] = shared / WIDGETS_NAME
    for directory in sorted({path.parent for path in paths.values()}):
        require_directory_path(directory)

    files = {}
    for name, path in paths.items():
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
    with TemporaryDirectory(prefix=".houdini-bundle-", dir=output.parent) as temporary:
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
        build_bundle(ROOT / "integrations" / "houdini", output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Could not build Houdini bundle: {exc}\n")
    print(output)


if __name__ == "__main__":
    main()
