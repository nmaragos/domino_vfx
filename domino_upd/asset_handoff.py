"""Resolve a local synthetic asset reference, then validate the selected delivery."""

from dataclasses import dataclass
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re

from .delivery import (
    DeliveryContract,
    Status,
    ValidationReport,
    check_path,
    is_relative_path,
    unique_object,
    validate,
)

VERSION_ID = re.compile(r"v[0-9]{3}")


@dataclass(frozen=True)
class Catalog:
    current: str
    versions: dict[str, str]
    sha256: str


@dataclass(frozen=True)
class ResolutionEvidence:
    status: Status
    code: str
    requested_reference: str
    catalog_sha256: str
    openassetio_version: str | None = None
    manager_identifier: str | None = None
    resolved_reference: str | None = None
    delivery_root: str | None = None


@dataclass(frozen=True)
class AssetHandoffReport:
    asset_handoff_report_version: str
    contract_id: str
    status: Status
    resolution: ResolutionEvidence
    delivery: ValidationReport | None


def read_catalog(path: Path) -> Catalog:
    content = path.read_bytes()
    data = json.loads(content.decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or data.keys() != {"catalog_version", "current", "versions"}:
        raise ValueError("Expected catalog_version, current, and versions")
    if data["catalog_version"] != "0.1":
        raise ValueError("Unsupported catalog_version: expected 0.1")
    current = data["current"]
    versions = data["versions"]
    if not isinstance(versions, dict) or not versions:
        raise ValueError("Catalog versions must be a non-empty object")
    if not isinstance(current, str) or current not in versions:
        raise ValueError("Catalog current must name a declared version")
    for identifier, root in versions.items():
        if not VERSION_ID.fullmatch(identifier) or not is_relative_path(root):
            raise ValueError(f"Invalid version or relative delivery root for {identifier!r}")
    return Catalog(current, versions, hashlib.sha256(content).hexdigest())


def validate_asset_handoff(
    contract: DeliveryContract, catalog_path: Path, requested: str
) -> AssetHandoffReport:
    catalog_path = catalog_path.resolve(strict=True)
    catalog = read_catalog(catalog_path)
    resolution = resolve_delivery(catalog, requested, catalog_path.parent)
    delivery = None
    if resolution.delivery_root is not None and resolution.status == "pass":
        delivery = validate(contract, catalog_path.parent / resolution.delivery_root)
    status = delivery.status if delivery is not None else resolution.status
    return AssetHandoffReport("0.1", contract.contract_id, status, resolution, delivery)


def resolve_delivery(catalog: Catalog, requested: str, base: Path) -> ResolutionEvidence:
    try:
        from .openassetio_bridge import resolve_reference
    except ImportError:
        return ResolutionEvidence("review", "openassetio_unavailable", requested, catalog.sha256)

    library_version = version("openassetio")
    try:
        resolved, relative_root, manager = resolve_reference(requested, catalog.current, catalog.versions)
    except LookupError:
        return ResolutionEvidence(
            "fail", "entity_not_found", requested, catalog.sha256, library_version,
        )
    if not is_relative_path(relative_root):
        raise ValueError("Manager returned an invalid relative delivery root")

    code = check_path(base, relative_root, directory=True)
    if code is not None:
        status = "review" if code == "unreadable" else "fail"
        return ResolutionEvidence(
            status, code, requested, catalog.sha256, library_version, manager, resolved, relative_root,
        )
    return ResolutionEvidence(
        "pass", "resolved", requested, catalog.sha256, library_version, manager, resolved, relative_root,
    )
