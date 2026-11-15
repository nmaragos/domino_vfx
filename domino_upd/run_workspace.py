"""Workspace selection and durable validation history for the browser app."""

from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from uuid import uuid4

from .delivery import DeliveryContract, check_path, read_contract, validate
from .show_requirements import SAMPLE_PROFILE, build_contract, build_profile


RUN_ID = re.compile(r"[0-9a-f]{32}")
HISTORY_DIRECTORY = ".domino-upd"
PROFILE_DIRECTORY = "profiles"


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
        self.history = self.root / HISTORY_DIRECTORY
        self.history.mkdir(exist_ok=True)
        if check_path(self.root, HISTORY_DIRECTORY, directory=True) is not None:
            raise ValueError("The workspace history must be a local directory.")
        self.profiles = self.history / PROFILE_DIRECTORY
        self.profiles.mkdir(exist_ok=True)
        if check_path(self.history, PROFILE_DIRECTORY, directory=True) is not None:
            raise ValueError("The show profile store must be a local directory.")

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

    def run(self, contract_path: object, delivery_path: object) -> dict:
        contract_file = self.select(contract_path, directory=False)
        delivery_root = self.select(delivery_path, directory=True)
        return self.record_run(read_contract(contract_file), delivery_root, {
            "contract_path": contract_file.relative_to(self.root).as_posix(),
        })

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

    def prepare_requirements(self, inputs: dict) -> tuple[dict, dict, DeliveryContract]:
        identifier = inputs["profile_id"]
        if not isinstance(identifier, str):
            raise ValueError("Choose a saved show profile.")
        if identifier == SAMPLE_PROFILE["id"]:
            profile = SAMPLE_PROFILE
        else:
            profile = load_record(self.profiles, identifier, "Show profile")
        requirements, contract = build_contract(
            profile, inputs["shot"], inputs["first_frame"], inputs["last_frame"],
        )
        return profile, requirements, contract

    def run_generated(self, inputs: dict) -> dict:
        profile, requirements, contract = self.prepare_requirements(inputs)
        delivery_root = self.select(inputs["delivery_path"], directory=True)
        return self.record_run(contract, delivery_root, {
            "contract_path": None,
            "contract": requirements,
            "profile_id": profile["id"],
            "profile_name": profile["name"],
            "shot": inputs["shot"],
        })

    def record_run(self, contract: DeliveryContract, delivery_root: Path, inputs: dict) -> dict:
        report = validate(contract, delivery_root)
        run_id = uuid4().hex
        delivery_relative = delivery_root.relative_to(self.root).as_posix()
        record = {
            "id": run_id,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "delivery_path": "" if delivery_relative == "." else delivery_relative,
            "report": asdict(report),
            **inputs,
        }
        save_record(self.history, run_id, record)
        return record

    def load(self, run_id: str) -> dict:
        return load_record(self.history, run_id, "Saved run")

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
            summaries.append(summary)
        return sorted(summaries, key=lambda run: (run["created_at"], run["id"]), reverse=True)
