"""Versioned delivery contracts and local filesystem integrity checks."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import stat
from typing import Literal

CONTRACT_VERSION = "0.1"
REPORT_VERSION = "0.1"
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
RESERVED_DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", re.IGNORECASE)
SHA256 = re.compile(r"[a-f0-9]{64}")
Status = Literal["pass", "fail", "review"]


class ContractError(ValueError):
    """An input does not satisfy the delivery contract format."""


@dataclass(frozen=True)
class ArtifactRequirement:
    path: str
    sha256: str


@dataclass(frozen=True)
class DeliveryContract:
    contract_id: str
    artifacts: tuple[ArtifactRequirement, ...]


@dataclass(frozen=True)
class ArtifactEvidence:
    path: str
    status: Status
    code: str
    expected_sha256: str
    observed_sha256: str | None = None


@dataclass(frozen=True)
class ValidationReport:
    report_version: str
    contract_version: str
    contract_id: str
    status: Status
    artifacts: tuple[ArtifactEvidence, ...]


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError(f"Duplicate JSON member: {key}")
        result[key] = value
    return result


def read_contract(path: Path) -> DeliveryContract:
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or data.keys() != {"contract_version", "contract_id", "artifacts"}:
        raise ContractError("Expected contract_version, contract_id and artifacts")
    if data["contract_version"] != CONTRACT_VERSION:
        raise ContractError(f"Unsupported contract_version: expected {CONTRACT_VERSION}")
    contract_id = data["contract_id"]
    if not isinstance(contract_id, str) or not IDENTIFIER.fullmatch(contract_id):
        raise ContractError("Invalid contract_id")
    if not isinstance(data["artifacts"], list) or not data["artifacts"]:
        raise ContractError("artifacts must be a non-empty array")

    artifacts = []
    seen_paths = set()
    for index, entry in enumerate(data["artifacts"]):
        if not isinstance(entry, dict) or entry.keys() != {"path", "sha256"}:
            raise ContractError(f"artifacts[{index}] must contain path and sha256")
        artifact_path = entry["path"]
        digest = entry["sha256"]
        if not isinstance(artifact_path, str) or not all(
            IDENTIFIER.fullmatch(part)
            and not part.endswith(".")
            and not RESERVED_DEVICE.fullmatch(part.partition(".")[0])
            for part in artifact_path.split("/")
        ):
            raise ContractError(f"artifacts[{index}] has an invalid relative path")
        if artifact_path.lower() in seen_paths:
            raise ContractError(f"artifacts[{index}] duplicates a path")
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise ContractError(f"artifacts[{index}] must have a lowercase SHA-256 digest")
        seen_paths.add(artifact_path.lower())
        artifacts.append(ArtifactRequirement(artifact_path, digest))
    return DeliveryContract(contract_id, tuple(artifacts))


def check_artifact(requirement: ArtifactRequirement, root: Path) -> ArtifactEvidence:
    candidate = root
    parts = requirement.path.split("/")
    try:
        for index, part in enumerate(parts):
            candidate = candidate / part
            metadata = candidate.lstat()
            attributes = getattr(metadata, "st_file_attributes", 0)
            if stat.S_ISLNK(metadata.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return ArtifactEvidence(requirement.path, "fail", "linked_path", requirement.sha256)
            expected_type = stat.S_ISREG if index == len(parts) - 1 else stat.S_ISDIR
            if not expected_type(metadata.st_mode):
                return ArtifactEvidence(
                    requirement.path, "fail", "wrong_path_type", requirement.sha256
                )
    except FileNotFoundError:
        return ArtifactEvidence(requirement.path, "fail", "missing", requirement.sha256)
    except OSError:
        return ArtifactEvidence(requirement.path, "review", "unreadable", requirement.sha256)

    try:
        with candidate.open("rb") as content:
            observed = hashlib.file_digest(content, "sha256").hexdigest()
    except OSError:
        return ArtifactEvidence(requirement.path, "review", "unreadable", requirement.sha256)

    status, code = ("pass", "match") if observed == requirement.sha256 else ("fail", "sha256_mismatch")
    return ArtifactEvidence(requirement.path, status, code, requirement.sha256, observed)


def validate(contract: DeliveryContract, delivery_root: Path) -> ValidationReport:
    root = delivery_root.resolve(strict=True)
    if not root.is_dir():
        raise ContractError("Delivery root must be a directory")
    evidence = tuple(check_artifact(artifact, root) for artifact in contract.artifacts)
    statuses = {item.status for item in evidence}
    status = "fail" if "fail" in statuses else "review" if "review" in statuses else "pass"
    return ValidationReport(REPORT_VERSION, CONTRACT_VERSION, contract.contract_id, status, evidence)
