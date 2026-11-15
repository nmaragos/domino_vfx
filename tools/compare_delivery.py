"""Run a hard-coded Python receiver and compare it with the UPD validator."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import OpenEXR


FIXTURE = Path("fixtures/exr")
DEPENDENCY = "metadata/color.json"
COLOR = "lin_rec709_scene"
EXPECTED_DEPENDENCY = b'{"colorInteropID":"lin_rec709_scene"}\n'
LAST_FRAME = 1003
EXPECTED_HEADER = {
    "parts": 1,
    "type": "scanlineimage",
    "width": 4,
    "height": 3,
    "channels": ["B", "G", "R"],
    "colorInteropID": COLOR,
}


def check_dependency(root):
    expected = hashlib.sha256(EXPECTED_DEPENDENCY).hexdigest()
    try:
        observed = hashlib.sha256((root / DEPENDENCY).read_bytes()).hexdigest()
    except FileNotFoundError:
        return dict(path=DEPENDENCY, code="missing", expected=expected)
    code = "match" if observed == expected else "sha256_mismatch"
    return dict(path=DEPENDENCY, code=code, expected=expected, observed=observed)


def check_frame(root, frame):
    path = f"images/shot.{frame:04d}.exr"
    if not (root / path).exists():
        return dict(path=path, code="missing")
    with OpenEXR.File(str(root / path), header_only=True) as exr:
        header = exr.header()
        low, high = header["dataWindow"]
        observed = {
            "parts": len(exr.parts),
            "type": header["type"].name,
            "width": int(high[0] - low[0] + 1),
            "height": int(high[1] - low[1] + 1),
            "channels": sorted(channel.name for channel in header["channels"]),
            "colorInteropID": header.get("colorInteropID"),
        }
    code = "match" if observed == EXPECTED_HEADER else "header_mismatch"
    return dict(path=path, code=code, expected=EXPECTED_HEADER, observed=observed)


def receive(root):
    evidence = [check_dependency(root)]
    evidence.extend(check_frame(root, frame) for frame in range(1001, LAST_FRAME + 1))
    status = "pass" if all(item["code"] == "match" for item in evidence) else "fail"
    print(json.dumps({"status": status, "evidence": evidence}, indent=2))
    return 0 if status == "pass" else 1


def change_dimensions(path):
    pixels = np.zeros((3, 5), dtype=np.float32)
    header = {"type": OpenEXR.scanlineimage, "colorInteropID": COLOR}
    channels = {channel: pixels for channel in ("R", "G", "B")}
    with OpenEXR.File(header, channels) as exr:
        exr.write(str(path))


def run_validation(command, repo):
    result = subprocess.run([sys.executable, *command], cwd=repo, capture_output=True, text=True)
    if result.returncode not in (0, 1):
        raise RuntimeError(f"{command} exited {result.returncode}: {result.stderr.strip()}")
    return result.returncode, json.loads(result.stdout)


def compare_scenario(name, repo, receiver, contract, delivery, expected_failures):
    conventional_exit, conventional = run_validation([str(receiver), str(delivery)], repo)
    upd_exit, upd = run_validation(
        ["-m", "domino_upd", "validate", str(contract), str(delivery)], repo
    )
    upd_evidence = list(upd["artifacts"])
    for sequence in upd["sequences"]:
        upd_evidence.extend(sequence["frames"])
    conventional_evidence = conventional["evidence"]
    upd_codes = sorted((item["path"], item["code"]) for item in upd_evidence)
    conventional_codes = sorted((item["path"], item["code"]) for item in conventional_evidence)
    failures = {path: code for path, code in upd_codes if code != "match"}
    expected_status = "fail" if expected_failures else "pass"
    expected_exit = int(bool(expected_failures))
    if (
        upd_codes != conventional_codes
        or failures != expected_failures
        or upd["status"] != expected_status
        or conventional["status"] != expected_status
        or upd_exit != expected_exit
        or conventional_exit != expected_exit
    ):
        raise RuntimeError(
            f"{name}: expected {expected_status} with {expected_failures}; "
            f"UPD exit {upd_exit}, status {upd['status']}, evidence {upd_codes}; "
            f"Python exit {conventional_exit}, status {conventional['status']}, "
            f"evidence {conventional_codes}"
        )
    return {
        "scenario": name,
        "status": expected_status,
        "exit": expected_exit,
        "checks": len(upd_codes),
        "upd_diagnostics": [item for item in upd_evidence if item["code"] != "match"],
        "python_diagnostics": [
            item for item in conventional_evidence if item["code"] != "match"
        ],
    }


def compare():
    receiver = Path(__file__).resolve()
    repo = receiver.parents[1]
    fixture = repo / FIXTURE
    contract = fixture / "contract.json"
    samples = fixture / "delivery"
    frame = "images/shot.1002.exr"
    results = []
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for name, failures in (
            ("intact", {}),
            ("missing_frame", {frame: "missing"}),
            ("changed_dimensions", {frame: "header_mismatch"}),
            ("tampered_dependency", {DEPENDENCY: "sha256_mismatch"}),
        ):
            delivery = shutil.copytree(samples, root / name)
            if name == "missing_frame":
                (delivery / frame).unlink()
            elif name == "changed_dimensions":
                change_dimensions(delivery / frame)
            elif name == "tampered_dependency":
                (delivery / DEPENDENCY).write_bytes(b"{}\n")
            results.append(compare_scenario(name, repo, receiver, contract, delivery, failures))

        next_frame = LAST_FRAME + 1
        changed_contract = root / "contract.json"
        rules = json.loads(contract.read_text(encoding="utf-8"))
        rules["sequences"][0]["last_frame"] = next_frame
        changed_contract.write_text(json.dumps(rules), encoding="utf-8")
        changed_receiver = root / receiver.name
        source = receiver.read_text(encoding="utf-8")
        assignment = f"LAST_FRAME = {LAST_FRAME}"
        if source.count(assignment) != 1:
            raise RuntimeError(f"Expected one receiver assignment: {assignment}")
        changed_receiver.write_text(
            source.replace(assignment, f"LAST_FRAME = {next_frame}"), encoding="utf-8"
        )
        results.append(
            compare_scenario(
                "require_one_more_frame", repo, changed_receiver, changed_contract,
                root / "intact", {f"images/shot.{next_frame:04d}.exr": "missing"},
            )
        )
    print(json.dumps({
        "requirement_change": {
            "last_frame_before": LAST_FRAME,
            "last_frame_after": next_frame,
            "upd_edit": "fixtures/exr/contract.json sequences[0].last_frame",
            "python_edit": "tools/compare_delivery.py LAST_FRAME",
        },
        "results": results,
    }, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "delivery", nargs="?", type=Path, help="Run only the hard-coded receiver on this delivery."
    )
    args = parser.parse_args()
    return compare() if args.delivery is None else receive(args.delivery)


if __name__ == "__main__":
    sys.exit(main())
