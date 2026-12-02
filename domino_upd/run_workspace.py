"""Workspace selection and durable validation history for the browser app."""

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from threading import Lock
from uuid import uuid4

from .bag_handoff import HandoffReport, validate_bag_handoff
from .delivery import DeliveryContract, ValidationReport, check_path, parse_contract_text, validate
from .shot_lists import parse_shot_list
from .show_requirements import SAMPLE_PROFILE, build_contract, build_profile


RUN_ID = re.compile(r"[0-9a-f]{32}")
HISTORY_DIRECTORY = ".domino-upd"
PROFILE_DIRECTORY = "profiles"
SHOT_LIST_DIRECTORY = "shot-lists"
REHEARSAL_DELIVERY = "fixtures/rehearsal/delivery"
REHEARSAL_EXPORT = "fixtures/rehearsal/shot-export.csv"
REHEARSAL_COLUMNS = {"shot": "Shot Name", "first_frame": "Delivery In", "last_frame": "Delivery Out"}
REHEARSAL_PROFILE = {
    **{key: value for key, value in SAMPLE_PROFILE.items() if key != "id"},
    "name": "Northline · Receiver EXR",
    "width": 1920,
    "height": 1080,
}


def state_directory(parent: Path, name: str) -> Path:
    directory = parent / name
    directory.mkdir(exist_ok=True)
    if check_path(parent, name, directory=True) is not None:
        raise ValueError("Workspace state must use local directories.")
    return directory


def created_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def save_record(directory: Path, identifier: str, record: dict) -> None:
    temporary = directory / f"{identifier}.tmp"
    try:
        with temporary.open("x", encoding="utf-8") as output:
            json.dump(record, output, indent=2)
            output.write("\n")
        temporary.replace(directory / f"{identifier}.json")
    finally:
        temporary.unlink(missing_ok=True)


def load_record(directory: Path, identifier: str, label: str) -> dict:
    filename = f"{identifier}.json"
    if not RUN_ID.fullmatch(identifier) or check_path(directory, filename) is not None:
        raise FileNotFoundError(f"{label} not found.")
    try:
        return json.loads((directory / filename).read_text(encoding="utf-8"))
    except ValueError as exc:
        raise OSError(f"Unable to read {label.lower()} data.") from exc


class RunWorkspace:
    def __init__(self, root: Path):
        self.root = root.resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Choose a workspace directory.")
        self.history = state_directory(self.root, HISTORY_DIRECTORY)
        self.profiles = state_directory(self.history, PROFILE_DIRECTORY)
        self.shot_lists = state_directory(self.history, SHOT_LIST_DIRECTORY)
        self.rehearsal_lock = Lock()

    def select(self, relative: object, *, directory: bool) -> Path:
        if not isinstance(relative, str):
            raise ValueError("Choose a path inside the workspace.")
        if directory and relative in ("", "."):
            return self.root

        parts = relative.split("/")
        if (
            any(not part or part.startswith(".") or part != part.rstrip(" .") for part in parts)
            or any(char in relative for char in ("\\", ":", "\x00"))
        ):
            raise ValueError("Choose a visible path inside the workspace.")
        if not directory and not relative.lower().endswith(".json"):
            raise ValueError("Choose a JSON requirements file.")

        issue = check_path(self.root, relative, directory=directory)
        if issue is not None:
            label = "folder" if directory else "requirements file"
            raise ValueError(f"The selected {label} is unavailable in this workspace.")
        return self.root.joinpath(*parts)

    def browse(self, relative: str) -> dict:
        directory = self.select(relative, directory=True)
        entries = []
        for path in directory.iterdir():
            if path.name.startswith("."):
                continue
            name = path.relative_to(self.root).as_posix()
            is_directory = check_path(self.root, name, directory=True) is None
            if not is_directory and (
                path.suffix.lower() != ".json" or check_path(self.root, name) is not None
            ):
                continue
            entries.append({
                "name": path.name,
                "path": name,
                "kind": "directory" if is_directory else "file",
            })
        entries.sort(key=lambda entry: (entry["kind"], entry["name"].casefold(), entry["name"]))
        path = "" if directory == self.root else directory.relative_to(self.root).as_posix()
        return {"path": path, "entries": entries}

    def run(
        self, contract_path: object, delivery_path: object, *,
        bagit: bool = False, output_pattern: str | None = None,
        integration_context: dict | None = None, expected_requirements_sha256: str | None = None,
    ) -> dict:
        contract_file = self.select(contract_path, directory=False)
        delivery_root = self.select(delivery_path, directory=True)
        raw = contract_file.read_bytes()
        if expected_requirements_sha256 is not None and hashlib.sha256(raw).hexdigest() != expected_requirements_sha256:
            raise ValueError("Receiver requirements changed after output preparation. Refresh and check again.")
        requirements = raw.decode("utf-8")
        contract = parse_contract_text(requirements)
        if integration_context is not None:
            expected_frames = sum(sequence.last_frame - sequence.first_frame + 1 for sequence in contract.sequences)
            if integration_context["evaluated_frames"] != expected_frames:
                raise ValueError("Houdini evaluated frame coverage does not match the receiver contract.")
        if output_pattern is not None:
            if contract.version != "0.2" or len(contract.sequences) != 1 or contract.sequences[0].padding != 4:
                raise ValueError("DCC runs require one 0.2 sequence with four-digit frame padding.")
            if Path(output_pattern) != Path(contract.sequences[0].pattern):
                raise ValueError("The DCC output pattern must match the selected requirements.")
        validator = validate_bag_handoff if bagit else validate
        report = validator(contract, delivery_root)
        return self.record_run(report, delivery_root, {
            "contract_path": contract_file.relative_to(self.root).as_posix(),
            "requirements_text": requirements,
            "requirements_sha256": hashlib.sha256(raw).hexdigest(),
            **({"integration_context": integration_context} if integration_context is not None else {}),
        })

    def run_nuke(
        self, contract_path: object, delivery_path: object, output_pattern: object, workspace_path: object,
        requirements_sha256: object = None,
    ) -> dict:
        if not isinstance(workspace_path, str) or Path(workspace_path) != self.root:
            raise ValueError("The Nuke workspace does not match this service workspace.")
        if not isinstance(output_pattern, str) or not output_pattern:
            raise ValueError("Choose a relative output pattern.")
        if requirements_sha256 is not None and (not isinstance(requirements_sha256, str)
                or not re.fullmatch(r"[a-f0-9]{64}", requirements_sha256)):
            raise ValueError("Supply a SHA-256 fingerprint for receiver requirements.")
        return self.run(contract_path, delivery_path, output_pattern=output_pattern,
                        expected_requirements_sha256=requirements_sha256)

    def run_houdini(self, contract_path, delivery_path, output_pattern, workspace_path,
                    integration_context, requirements_sha256):
        if not isinstance(workspace_path, str) or Path(workspace_path) != self.root:
            raise ValueError("The Houdini workspace does not match this service workspace.")
        fields = {"host", "source_kind", "node_path", "stage_source", "settings_path", "product_path",
                  "evaluated_frames", "output_paths_sha256", "output_override"}
        if not isinstance(integration_context, dict) or set(integration_context) not in (fields, fields | {"render_pass_path"}):
            raise ValueError("Supply the evaluated Houdini output context.")
        for key in set(integration_context) - {"evaluated_frames", "output_override"}:
            value = integration_context[key]
            if not isinstance(value, str) or len(value) > 4096 or any(ord(char) < 32 for char in value):
                raise ValueError("Invalid Houdini context text.")
        if integration_context["host"] != "houdini" or integration_context["source_kind"] not in {
                "explicit", "usd_lop", "usd_file", "usd_rop", "studio_adapter"}:
            raise ValueError("Unsupported Houdini output source.")
        for key in ("settings_path", "product_path"):
            value = integration_context[key]
            if integration_context["source_kind"] != "explicit" and (
                    not value.startswith("/") or not all(part.isidentifier() for part in value[1:].split("/"))):
                raise ValueError("USD source evidence needs concrete settings and product prim paths.")
        render_pass = integration_context.get("render_pass_path", "")
        if render_pass and (not render_pass.startswith("/") or not all(part.isidentifier() for part in render_pass[1:].split("/"))):
            raise ValueError("USD source evidence needs a concrete RenderPass prim path.")
        if (type(integration_context["evaluated_frames"]) is not int
                or not 1 <= integration_context["evaluated_frames"] <= 10_000
                or type(integration_context["output_override"]) is not bool):
            raise ValueError("Invalid Houdini frame evaluation details.")
        if any(not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value)
               for value in (requirements_sha256, integration_context["output_paths_sha256"])):
            raise ValueError("Supply SHA-256 fingerprints for receiver requirements and output paths.")
        if not isinstance(output_pattern, str) or not output_pattern:
            raise ValueError("Choose a relative output pattern.")
        return self.run(contract_path, delivery_path, output_pattern=output_pattern,
                        integration_context=dict(integration_context),
                        expected_requirements_sha256=requirements_sha256)

    def create_profile(self, fields: object) -> dict:
        identifier = uuid4().hex
        profile = build_profile(identifier, fields)
        save_record(self.profiles, identifier, profile)
        return profile

    def list_profiles(self) -> list[dict]:
        profiles = [
            load_record(self.profiles, path.stem, "Show profile")
            for path in self.profiles.glob("*.json")
            if RUN_ID.fullmatch(path.stem)
        ]
        return [SAMPLE_PROFILE, *sorted(profiles, key=lambda item: item["name"].casefold())]

    def import_shot_list(self, filename: str, content: bytes, columns: dict[str, str] | None = None) -> dict:
        return self.save_shot_list(parse_shot_list(filename, content, columns))

    def save_shot_list(self, shot_list: dict) -> dict:
        identifier = uuid4().hex
        record = {"id": identifier, "imported_at": created_now(), **shot_list}
        save_record(self.shot_lists, identifier, record)
        return record

    def load_shot_list(self, identifier: str) -> dict:
        return load_record(self.shot_lists, identifier, "Shot list")

    def load_rehearsal(self) -> dict:
        if (
            check_path(self.root, REHEARSAL_EXPORT) is not None
            or check_path(self.root, REHEARSAL_DELIVERY, directory=True) is not None
        ):
            raise ValueError("Open the Domino UPD project workspace to use the studio rehearsal.")
        source = self.root / REHEARSAL_EXPORT
        content = source.read_bytes()
        imported = parse_shot_list(source.name, content, REHEARSAL_COLUMNS)
        with self.rehearsal_lock:
            profile = next((
                item for item in self.list_profiles()
                if all(item.get(key) == value for key, value in REHEARSAL_PROFILE.items())
            ), None)
            if profile is None:
                profile = self.create_profile(REHEARSAL_PROFILE)
            existing = next((
                item for item in self.list_shot_lists()
                if all(item.get(key) == imported[key] for key in ("filename", "sha256", "columns"))
            ), None)
            shot_list = (
                self.load_shot_list(existing["id"]) if existing
                else self.save_shot_list(imported)
            )
        return {"profile": profile, "shot_list": shot_list, "delivery_path": REHEARSAL_DELIVERY}

    def list_shot_lists(self) -> list[dict]:
        summaries = []
        for path in self.shot_lists.glob("*.json"):
            if not RUN_ID.fullmatch(path.stem):
                continue
            record = self.load_shot_list(path.stem)
            summary = {
                "id": record["id"],
                "filename": record["filename"],
                "sha256": record["sha256"],
                "imported_at": record["imported_at"],
                "shot_count": len(record["shots"]),
            }
            if "columns" in record:
                summary["columns"] = record["columns"]
            summaries.append(summary)
        return sorted(summaries, key=lambda item: (item["imported_at"], item["id"]), reverse=True)

    def shot_source(self, identifier: object, shot: object) -> dict:
        if not isinstance(identifier, str) or not isinstance(shot, str):
            raise ValueError("Choose an imported shot list and a shot.")
        shot_list = self.load_shot_list(identifier)
        row = next((item for item in shot_list["shots"] if item["shot"] == shot), None)
        if row is None:
            raise ValueError("Choose a shot from the imported list.")
        source = {
            "type": "csv",
            "shot_list_id": identifier,
            "filename": shot_list["filename"],
            "sha256": shot_list["sha256"],
            **row,
        }
        if "columns" in shot_list:
            source["columns"] = shot_list["columns"]
        return source

    def prepare_requirements(self, inputs: dict) -> tuple[dict, dict, DeliveryContract, dict | None]:
        identifier = inputs["profile_id"]
        if not isinstance(identifier, str):
            raise ValueError("Choose a saved show profile.")
        if identifier == SAMPLE_PROFILE["id"]:
            profile = SAMPLE_PROFILE
        else:
            profile = load_record(self.profiles, identifier, "Show profile")
        source = self.shot_source(inputs["shot_list_id"], inputs["shot"]) if "shot_list_id" in inputs else None
        details = inputs if source is None else source
        requirements, contract = build_contract(
            profile, details["shot"], details["first_frame"], details["last_frame"],
        )
        return profile, requirements, contract, source

    def preview_frames(self, contract: DeliveryContract, delivery_path: object) -> dict:
        root = self.select(delivery_path, directory=True)
        expected = 0
        found = 0
        examples = []
        for sequence in contract.sequences:
            for frame in range(sequence.first_frame, sequence.last_frame + 1):
                expected += 1
                path = sequence.frame_path(frame)
                code = check_path(root, path)
                if code is None:
                    found += 1
                elif len(examples) < 3:
                    examples.append({"path": path, "code": code})
        return {"expected": expected, "found": found, "examples": examples}

    def run_generated(self, inputs: dict) -> dict:
        profile, requirements, contract, source = self.prepare_requirements(inputs)
        delivery_root = self.select(inputs["delivery_path"], directory=True)
        metadata = {
            "contract_path": None,
            "contract": requirements,
            "profile_id": profile["id"],
            "profile_name": profile["name"],
            "shot": inputs["shot"],
        }
        if source is not None:
            metadata["shot_source"] = source
        return self.record_run(validate(contract, delivery_root), delivery_root, metadata)

    def record_run(self, report: ValidationReport | HandoffReport, delivery_root: Path, inputs: dict) -> dict:
        run_id = uuid4().hex
        delivery_relative = delivery_root.relative_to(self.root).as_posix()
        record = {
            "id": run_id,
            "created_at": created_now(),
            "delivery_path": "" if delivery_relative == "." else delivery_relative,
            "report": asdict(report),
            **inputs,
        }
        save_record(self.history, run_id, record)
        return record

    def load(self, run_id: str) -> dict:
        return load_record(self.history, run_id, "Saved run")

    def frame_preview(self, run_id: str, frame: int) -> dict:
        """Inspect a declared frame's current file; do not alter saved findings."""
        from .visual_evidence import inspect_frame
        if type(frame) is not int or not 0 <= frame < 10000:
            raise ValueError("Choose one integer receiver frame.")
        record = self.load(run_id)
        report = record["report"]
        matches = [item for sequence in report.get("sequences", []) for item in sequence.get("frames", [])
                   if item.get("frame") == frame]
        if len(matches) != 1:
            raise ValueError("Choose a frame declared by one sequence in this saved run.")
        item = matches[0]
        relative = item.get("path")
        if (not isinstance(relative, str) or not relative.lower().endswith(".exr")
                or any(char in relative for char in ("\\", ":", "\x00"))
                or any(not part or part.startswith(".") or part != part.rstrip(" .") for part in relative.split("/"))):
            raise ValueError("The saved frame path is not a safe relative EXR path.")
        delivery = self.select(record["delivery_path"], directory=True)
        issue = check_path(delivery, relative)
        if issue not in (None, "missing"):
            raise ValueError("This frame is unavailable for safe local inspection.")
        path = delivery.joinpath(*relative.split("/"))
        if not path.resolve(strict=False).is_relative_to(self.root):
            raise ValueError("The inspected frame resolves outside the workspace.")
        evidence = inspect_frame(path, max_dimension=640)
        evidence.update(frame=frame, run_id=run_id, observation="current_file", observed_at=created_now(),
                        path=path.relative_to(self.root).as_posix(), expected=item.get("expected"), recorded=item)
        return evidence

    def list_runs(self) -> list[dict]:
        summaries = []
        for path in self.history.glob("*.json"):
            if not RUN_ID.fullmatch(path.stem):
                continue
            record = self.load(path.stem)
            report = record["report"]
            summary = {
                "id": record["id"],
                "created_at": record["created_at"],
                "contract_path": record["contract_path"],
                "delivery_path": record["delivery_path"],
                "contract_id": report["contract_id"],
                "status": report["status"],
            }
            if "contract" in record:
                summary.update(profile_name=record["profile_name"], shot=record["shot"])
            if "handoff_report_version" in report:
                summary["package_kind"] = "bagit"
            summaries.append(summary)
        return sorted(summaries, key=lambda run: (run["created_at"], run["id"]), reverse=True)
