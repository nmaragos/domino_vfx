"""Verify the files in an exported run evidence ZIP against its manifest."""

import hashlib
from io import BytesIO
import json
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as ZlibError

from .delivery import SHA256, unique_object
from .run_workspace import RUN_ID


MAX_BUNDLE_BYTES = 32 * 1024 * 1024
MAX_EXPANDED_BYTES = 256 * 1024 * 1024
MAX_MANIFEST_BYTES = 1024 * 1024
REQUIRED_REPORTS = {"report.json", "report.html"}
PAYLOAD_NAMES = REQUIRED_REPORTS | {"requirements.json"}
RUN_STATUSES = {"pass", "fail", "review"}
UNREADABLE_ZIP = (BadZipFile, EOFError, OSError, RuntimeError, ZlibError)


def manifest_entries(manifest: object) -> dict:
    if not isinstance(manifest, dict) or manifest.get("evidence_bundle_version") != "0.1":
        raise ValueError("Choose a Domino UPD evidence bundle version 0.1.")

    files = manifest.get("files")
    if not isinstance(files, list) or len(files) > len(PAYLOAD_NAMES):
        raise ValueError("The evidence manifest has an invalid file list.")
    entries = {}
    for entry in files:
        if not isinstance(entry, dict):
            raise ValueError("The evidence manifest has an invalid file entry.")
        name, size, digest = (entry.get(field) for field in ("name", "bytes", "sha256"))
        if (
            not isinstance(name, str) or name not in PAYLOAD_NAMES or name in entries
            or type(size) is not int or not 0 <= size <= MAX_EXPANDED_BYTES
            or not isinstance(digest, str) or SHA256.fullmatch(digest) is None
        ):
            raise ValueError("The evidence manifest has an invalid file entry.")
        entries[name] = entry
    if not REQUIRED_REPORTS.issubset(entries):
        raise ValueError("The evidence manifest must list both report files.")
    return entries


def read_manifest(archive: ZipFile) -> object:
    info = archive.getinfo("manifest.json")
    if info.file_size > MAX_MANIFEST_BYTES:
        raise ValueError("The evidence manifest is too large.")
    try:
        return json.loads(archive.read(info).decode("utf-8"), object_pairs_hook=unique_object)
    except (RecursionError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("The evidence manifest could not be read as JSON.") from exc


def check_entry(archive: ZipFile, entry: dict) -> dict:
    name = entry["name"]
    try:
        info = archive.getinfo(name)
    except KeyError:
        return {"name": name, "status": "fail", "code": "missing"}
    if info.file_size != entry["bytes"]:
        return {"name": name, "status": "fail", "code": "changed"}
    digest = hashlib.sha256()
    size = 0
    try:
        with archive.open(info) as source:
            while chunk := source.read(128 * 1024):
                digest.update(chunk)
                size += len(chunk)
    except UNREADABLE_ZIP:
        return {"name": name, "status": "fail", "code": "unreadable"}
    if size != entry["bytes"] or digest.hexdigest() != entry["sha256"]:
        return {"name": name, "status": "fail", "code": "changed"}
    return {"name": name, "status": "pass", "code": "match"}


def verify_evidence_bundle(content: bytes) -> dict:
    if not 0 < len(content) <= MAX_BUNDLE_BYTES:
        raise ValueError("Choose a non-empty evidence ZIP up to 32 MiB.")
    try:
        with ZipFile(BytesIO(content)) as archive:
            infos = archive.infolist()
            names = {info.filename for info in infos}
            if (
                len(infos) != len(names)
                or "manifest.json" not in names
                or not names <= PAYLOAD_NAMES | {"manifest.json"}
                or any(
                    info.orig_filename != info.filename
                    or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                    or info.flag_bits & 1
                    for info in infos
                )
            ):
                raise ValueError("The ZIP has unsupported entries or no evidence manifest.")
            if sum(info.file_size for info in infos) > MAX_EXPANDED_BYTES:
                raise ValueError("The ZIP expands beyond the 256 MiB evidence limit.")
            manifest = read_manifest(archive)
            entries = manifest_entries(manifest)
            if names - {"manifest.json"} - entries.keys():
                raise ValueError("The ZIP contains a file absent from its manifest.")
            run_id, contract_id, run_status = (manifest.get(field) for field in ("run_id", "contract_id", "status"))
            if (
                not isinstance(run_id, str) or RUN_ID.fullmatch(run_id) is None
                or not isinstance(contract_id, str) or not contract_id
                or not isinstance(run_status, str) or run_status not in RUN_STATUSES
            ):
                raise ValueError("The evidence manifest has invalid run details.")
            files = [check_entry(archive, entry) for entry in entries.values()]
    except UNREADABLE_ZIP as exc:
        raise ValueError("The evidence ZIP could not be read.") from exc

    return {
        "status": "pass" if all(file["status"] == "pass" for file in files) else "fail",
        "run_id": run_id,
        "contract_id": contract_id,
        "run_status": run_status,
        "files": files,
    }
