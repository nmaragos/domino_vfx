"""Validate a local BagIt package before applying a UPD delivery contract."""

from dataclasses import dataclass
import hashlib
from importlib.metadata import version
from pathlib import Path
import stat

from .delivery import ContractError, DeliveryContract, Status, ValidationReport, validate


@dataclass(frozen=True)
class PackageEvidence:
    status: Status
    code: str
    validator_version: str | None = None
    bagit_version: str | None = None
    payload_manifests: tuple[str, ...] = ()
    diagnostic: str | None = None
    payload_manifest_sha256: str | None = None


@dataclass(frozen=True)
class HandoffReport:
    handoff_report_version: str
    contract_id: str
    status: Status
    package: PackageEvidence
    delivery: ValidationReport | None


def unsafe_entry(root: Path) -> str | None:
    """Find a link, reparse point, or special file before handing paths to the reader."""
    pending = [root]
    while pending:
        for entry in sorted(pending.pop().iterdir()):
            metadata = entry.lstat()
            attributes = getattr(metadata, "st_file_attributes", 0)
            if stat.S_ISLNK(metadata.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return entry.relative_to(root).as_posix()
            if stat.S_ISDIR(metadata.st_mode):
                pending.append(entry)
            elif not stat.S_ISREG(metadata.st_mode):
                return entry.relative_to(root).as_posix()
    return None


def check_package(root: Path) -> PackageEvidence:
    try:
        import bagit
    except ImportError:
        return PackageEvidence("review", "bagit_reader_unavailable")

    validator_version = version("bagit")
    bagit_version = None
    manifests = ()
    try:
        unsafe = unsafe_entry(root)
        if unsafe:
            return PackageEvidence("fail", "unsafe_bag_path", validator_version, diagnostic=unsafe)
        if (root / "fetch.txt").exists():
            return PackageEvidence("review", "unsupported_bag_profile", validator_version,
                                   diagnostic="fetch.txt is outside the local profile")

        bag = bagit.Bag(str(root))
        bagit_version = ".".join(str(part) for part in bag.version_info)
        manifests = tuple(sorted(Path(path).name for path in bag.manifest_files()))
        if bagit_version != "1.0" or (manifests and manifests != ("manifest-sha256.txt",)):
            return PackageEvidence(
                "review", "unsupported_bag_profile", validator_version, bagit_version, manifests,
                "Expected BagIt 1.0 with a single SHA-256 payload manifest",
            )
        for name in bag.entries:
            relative = Path(name)
            if relative.anchor or ".." in relative.parts:
                return PackageEvidence(
                    "fail", "unsafe_bag_path", validator_version, bagit_version, manifests, name,
                )
        bag.validate()
        with (root / manifests[0]).open("rb") as manifest:
            fingerprint = hashlib.file_digest(manifest, "sha256").hexdigest()
    except (bagit.BagError, ValueError, LookupError) as exc:
        return PackageEvidence(
            "fail", "invalid_bag", validator_version, bagit_version, manifests, str(exc),
        )
    except OSError as exc:
        return PackageEvidence(
            "review", "bag_unreadable", validator_version, bagit_version, manifests, str(exc),
        )
    return PackageEvidence(
        "pass", "valid_bag", validator_version, bagit_version, manifests,
        payload_manifest_sha256=fingerprint,
    )


def validate_bag_handoff(contract: DeliveryContract, bag_root: Path) -> HandoffReport:
    root = bag_root.resolve(strict=True)
    if not root.is_dir():
        raise ContractError("Bag root must be a directory")
    package = check_package(root)
    delivery = validate(contract, root / "data") if package.status == "pass" else None
    status = delivery.status if delivery is not None else package.status
    return HandoffReport("0.1", contract.contract_id, status, package, delivery)
