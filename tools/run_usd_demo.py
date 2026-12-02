"""Record the four synthetic USD product checks and export their evidence."""

import argparse
import json
from pathlib import Path
from uuid import uuid4
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def run_demo(workspace):
    from pxr import Usd
    from domino_upd.run_workspace import RunWorkspace
    from domino_upd.run_comparison import compare_saved_runs
    from domino_upd.html_report import render_comparison_html
    from domino_upd.run_evidence import render_run_html, build_evidence_bundle
    from integrations.houdini.domino_upd_houdini import UsdSource, prepare_request

    workspace = Path(workspace).resolve(strict=True)
    if not (workspace / "README.txt").read_text(encoding="utf-8").startswith("Domino UPD Houdini USD demo"):
        raise ValueError("Use a workspace created by tools/generate_usd_demo.py.")
    for product in ("beauty", "utility"):
        contract = json.loads((workspace / f"contracts/{product}.json").read_text(encoding="utf-8"))
        if contract.get("contract_id") != f"houdini-usd-demo-{product}":
            raise ValueError("The demo receiver identifiers do not match the synthetic fixture.")
    history = RunWorkspace(workspace)
    records = {}
    for version in ("original", "corrected"):
        stage_file = workspace / f"{version}.usda"
        stage = Usd.Stage.Open(str(stage_file), load=Usd.Stage.LoadNone)
        source = UsdSource(lambda frame, current=stage: current, kind="usd_file", label=str(stage_file))
        for product in ("Beauty", "Utility"):
            context = {"workspace": str(workspace), "requirements": str(workspace / f"contracts/{product.lower()}.json"),
                       "port": 8767}
            prepared = prepare_request(context, source=source, product_path=f"/Render/Products/{product}")
            record = history.run_houdini(**prepared["payload"])
            records[f"{version}_{product.lower()}"] = history.load(record["id"])
    expected = {"original_beauty": "fail", "original_utility": "pass", "corrected_beauty": "pass", "corrected_utility": "pass"}
    if any(records[name]["report"]["status"] != status for name, status in expected.items()):
        raise ValueError("The synthetic demo did not produce its expected outcomes. Inspect the saved runs.")
    exports = workspace / ("demo-evidence-" + uuid4().hex[:12])
    exports.mkdir()
    summary = {"synthetic": True, "native_houdini_verified": False, "runs": {}}
    for name, record in records.items():
        (exports / f"{name}.html").write_text(render_run_html(record), encoding="utf-8")
        (exports / f"{name}.zip").write_bytes(build_evidence_bundle(record))
        summary["runs"][name] = {"id": record["id"], "status": record["report"]["status"]}
    comparison = compare_saved_runs(records["original_beauty"], records["corrected_beauty"])
    (exports / "beauty-comparison.html").write_text(render_comparison_html(comparison), encoding="utf-8")
    (exports / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return exports, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    args = parser.parse_args()
    selected = args.workspace.resolve(strict=True)
    if not selected.is_relative_to(ROOT / "artifacts"):
        parser.error("Use a generated synthetic workspace under this checkout's artifacts directory.")
    exports, summary = run_demo(selected)
    print(json.dumps({"exports": str(exports), **summary}, indent=2))


if __name__ == "__main__":
    main()
