"""Verify a Domino UPD Nuke release ZIP without extracting or executing it."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Collection
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import stat
from struct import error as StructError
from typing import TypeGuard
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo
from zlib import error as ZlibError

if __package__:
    from .build_nuke_bundle import MANIFEST_NAME, PAYLOAD_NAMES
else:
    from build_nuke_bundle import MANIFEST_NAME, PAYLOAD_NAMES


REQUIRED_PAYLOAD_NAMES = frozenset({"INSTALL.md", "menu.py"})
MAX_ARCHIVE_BYTES = 8 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 32 * 1024 * 1024
MAX_MANIFEST_BYTES = 64 * 1024
MAX_FILES = 32
READ_CHUNK_BYTES = 64 * 1024
SHA256 = re.compile(r"[0-9a-fA-F]{64}")


def valid_sha256(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def archive_members(
    archive: ZipFile, allowed_names: frozenset[str], required_names: frozenset[str]
) -> dict[str, ZipInfo]:
    entries = archive.infolist()
    if len(entries) > MAX_FILES:
        raise ValueError("ZIP contains too many members.")

    members = {}
    total_bytes = 0
    for member in entries:
        name = member.orig_filename
        file_type = stat.S_IFMT(member.external_attr >> 16)
        if member.is_dir() or member.external_attr & 0x10 or file_type not in (0, stat.S_IFREG):
            raise ValueError(f"ZIP member is not a regular file: {name!r}")
        if name not in allowed_names:
            raise ValueError(f"Unexpected ZIP member: {name!r}")
        if name in members:
            raise ValueError(f"Duplicate ZIP member: {name!r}")
        if member.flag_bits & 0x1 or member.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
            raise ValueError(f"Unsupported encryption or compression for ZIP member: {name!r}")
        if member.compress_type == ZIP_STORED and member.file_size != member.compress_size:
            raise ValueError(f"Inconsistent ZIP size for stored member: {name!r}")
        total_bytes += member.file_size
        if total_bytes > MAX_UNCOMPRESSED_BYTES:
            raise ValueError("ZIP exceeds the uncompressed size limit.")
        members[name] = member

    missing = required_names.difference(members)
    if missing:
        raise ValueError(f"Missing required ZIP members: {', '.join(sorted(missing))}")
    if members[MANIFEST_NAME].file_size > MAX_MANIFEST_BYTES:
        raise ValueError("Manifest exceeds the size limit.")
    return members


def unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate manifest key: {key!r}")
        result[key] = value
    return result


def manifest_entries(
    archive: ZipFile, member: ZipInfo, payload_names: frozenset[str]
) -> dict[str, tuple[int, str]]:
    with archive.open(member) as source:
        content = source.read(MAX_MANIFEST_BYTES + 1)
    if len(content) != member.file_size:
        raise ValueError("Manifest size differs from its ZIP entry.")
    manifest = json.loads(content.decode("utf-8"), object_pairs_hook=unique_json_object)
    if not isinstance(manifest, dict) or manifest.keys() != {"bundle_format", "files"}:
        raise ValueError("Manifest must contain bundle_format and files.")
    version = manifest["bundle_format"]
    if type(version) is not int or version != 1:
        raise ValueError("Unsupported bundle format. Expected version 1.")
    files = manifest["files"]
    if not isinstance(files, list) or len(files) > MAX_FILES - 1:
        raise ValueError("Manifest files must be a list within the file count limit.")

    entries = {}
    for entry in files:
        if not isinstance(entry, dict) or entry.keys() != {"name", "bytes", "sha256"}:
            raise ValueError("Each manifest entry must contain name, bytes, and sha256.")
        name, length, digest = entry["name"], entry["bytes"], entry["sha256"]
        if not isinstance(name, str) or name not in payload_names:
            raise ValueError(f"Unexpected manifest member: {name!r}")
        if name in entries:
            raise ValueError(f"Duplicate manifest member: {name!r}")
        if type(length) is not int or not 0 <= length <= MAX_UNCOMPRESSED_BYTES:
            raise ValueError(f"Invalid manifest byte count for {name!r}.")
        if not valid_sha256(digest):
            raise ValueError(f"Invalid manifest SHA-256 for {name!r}.")
        entries[name] = (length, digest.lower())
    return entries


def verify_member(archive: ZipFile, member: ZipInfo, length: int, expected_sha256: str) -> None:
    if member.file_size != length:
        raise ValueError(f"Size mismatch for {member.filename!r}.")
    digest = hashlib.sha256()
    total_bytes = 0
    with archive.open(member) as source:
        for chunk in iter(lambda: source.read(READ_CHUNK_BYTES), b""):
            total_bytes += len(chunk)
            digest.update(chunk)
    if total_bytes != length:
        raise ValueError(f"Size mismatch for {member.filename!r}.")
    if digest.hexdigest() != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {member.filename!r}.")


def verify_bundle(
    path: Path,
    expected_sha256: str | None = None,
    *,
    payload_names: Collection[str] = PAYLOAD_NAMES,
    required_payload_names: Collection[str] = REQUIRED_PAYLOAD_NAMES,
) -> tuple[str, list[str]]:
    if expected_sha256 is not None and not valid_sha256(expected_sha256):
        raise ValueError("Expected ZIP SHA-256 must contain 64 hexadecimal digits.")
    if not path.is_file():
        raise ValueError(f"Expected a readable ZIP file: {path}")

    with path.open("rb") as source:
        content = source.read(MAX_ARCHIVE_BYTES + 1)
    if len(content) > MAX_ARCHIVE_BYTES:
        raise ValueError("ZIP exceeds the archive size limit.")
    archive_sha256 = hashlib.sha256(content).hexdigest()
    if expected_sha256 is not None and archive_sha256 != expected_sha256.lower():
        raise ValueError("ZIP SHA-256 does not match the expected digest.")

    allowed_payload = frozenset(payload_names)
    with ZipFile(BytesIO(content)) as archive:
        members = archive_members(
            archive,
            allowed_payload | {MANIFEST_NAME},
            frozenset(required_payload_names) | {MANIFEST_NAME},
        )
        manifest = manifest_entries(archive, members.pop(MANIFEST_NAME), allowed_payload)
        if members.keys() != manifest.keys():
            raise ValueError("Manifest entries do not match the ZIP payload members.")
        for name, (length, digest) in manifest.items():
            verify_member(archive, members[name], length, digest)
    return archive_sha256, sorted(manifest)


def verification_cli(
    argv: list[str] | None,
    *,
    description: str | None,
    integration: str,
    verify: Callable[[Path, str | None], tuple[str, list[str]]],
) -> int:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("path", type=Path, help=f"{integration} release ZIP to inspect")
    parser.add_argument("--sha256", help="expected SHA-256 of the complete ZIP")
    args = parser.parse_args(argv)

    result = {
        "ready": False,
        "files": [],
        "error": None,
        "archive_sha256": None,
        "publisher_signature_verified": False,
    }
    try:
        result["archive_sha256"], result["files"] = verify(args.path, args.sha256)
        result["ready"] = True
    except (BadZipFile, EOFError, OSError, RuntimeError, StructError, ValueError, ZlibError) as exc:
        result["error"] = str(exc) or type(exc).__name__
    print(json.dumps(result, indent=2))
    return 0 if result["ready"] else 1


def main(argv: list[str] | None = None) -> int:
    return verification_cli(argv, description=__doc__, integration="Nuke", verify=verify_bundle)


if __name__ == "__main__":
    raise SystemExit(main())
