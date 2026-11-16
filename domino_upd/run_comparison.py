"""Compare saved delivery checks with the same recorded requirements."""

from datetime import datetime

from .run_evidence import saved_requirements


def checks(report: dict) -> dict:
    items = {("file", item["path"]): item for item in report["artifacts"]}
    for sequence in report.get("sequences", []):
        for frame in sequence["frames"]:
            items[("frame", sequence["pattern"], frame["frame"])] = frame
    return items


def summary(record: dict) -> dict:
    return {
        "id": record["id"],
        "delivery_path": record["delivery_path"],
        "status": record["report"]["status"],
    }


def compare_saved_runs(previous: dict, current: dict) -> dict:
    if datetime.fromisoformat(previous["created_at"]) >= datetime.fromisoformat(current["created_at"]):
        raise ValueError("Choose an earlier saved run.")
    if any("handoff_report_version" in run["report"] for run in (previous, current)):
        raise ValueError("Choose two delivery runs for this comparison.")
    requirements = saved_requirements(current)
    if requirements is None or saved_requirements(previous) != requirements:
        raise ValueError("Choose an earlier run with the same saved requirements.")

    earlier = checks(previous["report"])
    later = checks(current["report"])
    if earlier.keys() != later.keys() or any(earlier[key]["path"] != later[key]["path"] for key in later):
        raise ValueError("These runs contain different sets of saved checks.")

    resolved = []
    remaining = []
    new_issues = []
    for key, after in later.items():
        before = earlier[key]
        if before["status"] == after["status"] == "pass":
            continue
        issue = {"path": after["path"], "previous_code": before["code"], "current_code": after["code"]}
        if after["status"] == "pass":
            resolved.append(issue)
        elif before["status"] == "pass":
            new_issues.append(issue)
        else:
            remaining.append(issue)
    return {
        "previous": summary(previous),
        "current": summary(current),
        "resolved": resolved,
        "remaining": remaining,
        "new_issues": new_issues,
        "checked": len(later),
    }
