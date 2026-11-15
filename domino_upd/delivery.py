"""Versioned delivery contracts and local conformance checks."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import stat
from typing import Iterable, Literal

from .exr import EXRInspectionError, inspect_header

CONTRACT_VERSION = "0.1"
REPORT_VERSION = "0.1"
SEQUENCE_VERSION = "0.2"
MAX_FRAMES = 10_000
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
class SequenceRequirement:
    pattern: str
    first_frame: int
    last_frame: int
    padding: int
    width: int
    height: int
    channels: tuple[str, ...]
    color_interop_id: str
    dependencies: tuple[str, ...]

    def frame_path(self, frame: int) -> str:
        return self.pattern.replace("{frame}", f"{frame:0{self.padding}d}")


@dataclass(frozen=True)
class DeliveryContract:
    contract_id: str
    artifacts: tuple[ArtifactRequirement, ...]
    version: str = CONTRACT_VERSION
    sequences: tuple[SequenceRequirement, ...] = ()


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


@dataclass(frozen=True)
class FrameEvidence:
    frame: int
    path: str
    status: Status
    code: str
    expected: dict
    observed: dict | None = None


@dataclass(frozen=True)
class SequenceEvidence:
    pattern: str
    status: Status
    dependencies: tuple[str, ...]
    frames: tuple[FrameEvidence, ...]


@dataclass(frozen=True)
class SequenceReport(ValidationReport):
    sequences: tuple[SequenceEvidence, ...]


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError(f"Duplicate JSON member: {key}")
        result[key] = value
    return result


def is_relative_path(value: object) -> bool:
    return isinstance(value, str) and all(
        IDENTIFIER.fullmatch(part)
        and not part.endswith(".")
        and not RESERVED_DEVICE.fullmatch(part.partition(".")[0])
        for part in value.split("/")
    )


def read_artifacts(entries: object) -> tuple[ArtifactRequirement, ...]:
    if not isinstance(entries, list):
        raise ContractError("artifacts must be an array")
    artifacts = []
    seen_paths = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or entry.keys() != {"path", "sha256"}:
            raise ContractError(f"artifacts[{index}] must contain path and sha256")
        artifact_path = entry["path"]
        digest = entry["sha256"]
        if not is_relative_path(artifact_path):
            raise ContractError(f"artifacts[{index}] has an invalid relative path")
        if artifact_path.lower() in seen_paths:
            raise ContractError(f"artifacts[{index}] duplicates a path")
        if not isinstance(digest, str) or not SHA256.fullmatch(digest):
            raise ContractError(f"artifacts[{index}] must have a lowercase SHA-256 digest")
        seen_paths.add(artifact_path.lower())
        artifacts.append(ArtifactRequirement(artifact_path, digest))
    return tuple(artifacts)


def read_sequences(entries: object, artifact_paths: set[str]) -> tuple[SequenceRequirement, ...]:
    if not isinstance(entries, list) or not entries:
        raise ContractError("sequences must be a non-empty array")
    sequences = []
    seen_patterns = set()
    fields = {
        "pattern", "first_frame", "last_frame", "padding", "width", "height",
        "channels", "color_interop_id", "dependencies",
    }
    for index, entry in enumerate(entries):
        label = f"sequences[{index}]"
        if not isinstance(entry, dict) or entry.keys() != fields:
            raise ContractError(f"{label} must contain the specified sequence fields")

        pattern = entry["pattern"]
        if (
            not isinstance(pattern, str)
            or pattern.count("{frame}") != 1
            or "{frame}" not in pattern.rsplit("/", 1)[-1]
            or not pattern.lower().endswith(".exr")
        ):
            raise ContractError(f"{label} must use one {{frame}} token in an EXR filename")
        if pattern.lower() in seen_patterns:
            raise ContractError(f"{label} duplicates a pattern")

        first, last, padding = (entry[key] for key in ("first_frame", "last_frame", "padding"))
        if (
            any(type(value) is not int for value in (first, last, padding))
            or not 1 <= padding <= 8
            or not 0 <= first <= last < 10**padding
            or last - first >= MAX_FRAMES
        ):
            raise ContractError(f"{label} has an invalid frame range or padding")
        if not is_relative_path(pattern.replace("{frame}", "0" * padding)):
            raise ContractError(f"{label} expands to an invalid relative path")

        if any(type(entry[key]) is not int or entry[key] <= 0 for key in ("width", "height")):
            raise ContractError(f"{label} dimensions must be positive integers")
        channels = entry["channels"]
        if (
            not isinstance(channels, list)
            or not channels
            or any(not isinstance(channel, str) or not channel for channel in channels)
            or len(channels) != len(set(channels))
        ):
            raise ContractError(f"{label} channels must be unique non-empty strings")

        color_id = entry["color_interop_id"]
        if not isinstance(color_id, str) or not IDENTIFIER.fullmatch(color_id):
            raise ContractError(f"{label} has an invalid color_interop_id")
        dependencies = entry["dependencies"]
        if (
            not isinstance(dependencies, list)
            or any(not isinstance(path, str) or path not in artifact_paths for path in dependencies)
            or len(dependencies) != len(set(dependencies))
        ):
            raise ContractError(f"{label} dependencies must reference distinct artifact paths")

        sequences.append(SequenceRequirement(
            pattern, first, last, padding, entry["width"], entry["height"],
            tuple(sorted(channels)), color_id, tuple(dependencies),
        ))
        seen_patterns.add(pattern.lower())
    return tuple(sequences)


def read_contract(path: Path) -> DeliveryContract:
    return parse_contract_text(path.read_text(encoding="utf-8"))


def parse_contract_text(text: str) -> DeliveryContract:
    return parse_contract(json.loads(text, object_pairs_hook=unique_object))


def parse_contract(data: object) -> DeliveryContract:
    if not isinstance(data, dict):
        raise ContractError("Expected a contract object")
    version = data.get("contract_version")
    if version not in (CONTRACT_VERSION, SEQUENCE_VERSION):
        raise ContractError(f"Unsupported contract_version: expected {CONTRACT_VERSION} or {SEQUENCE_VERSION}")
    fields = {"contract_version", "contract_id", "artifacts"}
    if version == SEQUENCE_VERSION:
        fields.add("sequences")
    if data.keys() != fields:
        raise ContractError(f"Expected only these fields: {', '.join(sorted(fields))}")
    contract_id = data["contract_id"]
    if not isinstance(contract_id, str) or not IDENTIFIER.fullmatch(contract_id):
        raise ContractError("Invalid contract_id")
    artifacts = read_artifacts(data["artifacts"])
    if version == CONTRACT_VERSION:
        if not artifacts:
            raise ContractError("artifacts must be a non-empty array")
        return DeliveryContract(contract_id, artifacts)
    sequences = read_sequences(data["sequences"], {artifact.path for artifact in artifacts})
    return DeliveryContract(contract_id, artifacts, version, sequences)


def check_path(root: Path, relative_path: str, *, directory: bool = False) -> str | None:
    candidate = root
    parts = relative_path.split("/")
    try:
        for index, part in enumerate(parts):
            candidate = candidate / part
            metadata = candidate.lstat()
            attributes = getattr(metadata, "st_file_attributes", 0)
            if stat.S_ISLNK(metadata.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return "linked_path"
            expected_type = stat.S_ISDIR if directory or index < len(parts) - 1 else stat.S_ISREG
            if not expected_type(metadata.st_mode):
                return "wrong_path_type"
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "unreadable"
    return None


def check_artifact(requirement: ArtifactRequirement, root: Path) -> ArtifactEvidence:
    code = check_path(root, requirement.path)
    if code:
        status = "review" if code == "unreadable" else "fail"
        return ArtifactEvidence(requirement.path, status, code, requirement.sha256)
    try:
        with (root / requirement.path).open("rb") as content:
            observed = hashlib.file_digest(content, "sha256").hexdigest()
    except OSError:
        return ArtifactEvidence(requirement.path, "review", "unreadable", requirement.sha256)

    status, code = ("pass", "match") if observed == requirement.sha256 else ("fail", "sha256_mismatch")
    return ArtifactEvidence(requirement.path, status, code, requirement.sha256, observed)


def check_frame(
    frame: int, path: str, expected: dict, root: Path
) -> FrameEvidence:
    code = check_path(root, path)
    if code:
        status = "review" if code == "unreadable" else "fail"
        return FrameEvidence(frame, path, status, code, expected)
    try:
        observed = inspect_header(root / path)
    except EXRInspectionError as exc:
        return FrameEvidence(frame, path, "review", str(exc), expected)
    if expected == observed:
        return FrameEvidence(frame, path, "pass", "match", expected, observed)
    return FrameEvidence(frame, path, "fail", "header_mismatch", expected, observed)


def aggregate(statuses: Iterable[Status]) -> Status:
    states = set(statuses)
    if "fail" in states:
        return "fail"
    if "review" in states:
        return "review"
    return "pass"


def check_sequence(
    requirement: SequenceRequirement, root: Path, artifacts: dict[str, Status]
) -> SequenceEvidence:
    expected = {
        "width": requirement.width,
        "height": requirement.height,
        "channels": list(requirement.channels),
        "color_interop_id": requirement.color_interop_id,
    }
    frames = tuple(
        check_frame(frame, requirement.frame_path(frame), expected, root)
        for frame in range(requirement.first_frame, requirement.last_frame + 1)
    )
    states = [frame.status for frame in frames]
    states.extend(artifacts[path] for path in requirement.dependencies)
    return SequenceEvidence(requirement.pattern, aggregate(states), requirement.dependencies, frames)


def validate(contract: DeliveryContract, delivery_root: Path) -> ValidationReport:
    root = delivery_root.resolve(strict=True)
    if not root.is_dir():
        raise ContractError("Delivery root must be a directory")
    evidence = tuple(check_artifact(artifact, root) for artifact in contract.artifacts)
    artifacts = {item.path: item.status for item in evidence}
    if contract.version == CONTRACT_VERSION:
        return ValidationReport(
            REPORT_VERSION, contract.version, contract.contract_id, aggregate(artifacts.values()), evidence
        )
    sequences = tuple(check_sequence(requirement, root, artifacts) for requirement in contract.sequences)
    status = aggregate([*artifacts.values(), *(sequence.status for sequence in sequences)])
    return SequenceReport(SEQUENCE_VERSION, contract.version, contract.contract_id, status, evidence, sequences)
