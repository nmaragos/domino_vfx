"""Populate a blank Nuke script with the selected synthetic delivery demo."""

import json
import os
from pathlib import Path


def _require_contract(path, identifier):
    contract = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(contract, dict) or contract.get("contract_id") != identifier:
        raise ValueError(f"The demo requires its synthetic receiver contract for {path.name}.")


def _demo_bindings(workspace):
    contracts = workspace / "contracts"
    if (contracts / "beauty.json").is_file() or (contracts / "utility.json").is_file():
        cases = []
        for product in ("Beauty", "Utility"):
            name = product.lower()
            requirements = contracts / f"{name}.json"
            _require_contract(requirements, f"copperline-cpu-reference-{name}")
            for label, folder in (("Original", "delivery"), ("Corrected", "redelivery")):
                output = workspace / folder / "images" / f"{name}.####.exr"
                cases.append((f"{product}_{label}", output, requirements))
        return "Copperline", ("COPPERLINE", "CLP_010", "Comp"), cases

    rehearsal = workspace / "fixtures" / "rehearsal"
    requirements = rehearsal / "nuke-requirements.json"
    _require_contract(requirements, "NTH_010_0020.1011-1018")
    cases = [(label, rehearsal / folder / "images" / "NTH_010_0020.####.exr", requirements)
             for label, folder in (("Original", "delivery"), ("Corrected", "redelivery"))]
    return "Northline", ("NORTHLINE", "NTH_010_0020", "Comp"), cases


def _populate_viewer(nuke, root, startup_viewers, cases):
    first, last = 1011, 1018
    root["last_frame"].setValue(last)
    root["first_frame"].setValue(first)
    nuke.frame(1014)
    viewer = startup_viewers[0] if startup_viewers else nuke.nodes.Viewer(name="Copperline_Viewer")
    viewer.setXYpos(560, 25)
    for index, (label, output, _) in enumerate(cases):
        reader = nuke.nodes.Read(name=f"Read_{label}", file=output.as_posix(), first=first, last=last,
                                 origfirst=first, origlast=last)
        reader.setXYpos(index % 2 * 235, index // 2 * 190)
        reader["label"].setValue("Copperline CPU reference")
        if label.startswith("Utility"):
            reader["raw"].setValue(True)
        viewer.setInput(index, reader)
    window = nuke.activeViewer()
    if window is not None and window.node() == viewer:
        window.activateInput(0)


def create_demo():
    """Create check-only Write nodes and Copperline playback in an unsaved script."""
    import nuke
    import domino_upd_nuke as upd

    root = nuke.root()
    if root.name() not in ("", "Root"):
        raise ValueError("Start an unsaved Nuke script before loading the synthetic demo.")
    startup_nodes = root.nodes()
    if any(node.Class() != "Viewer" for node in startup_nodes):
        raise ValueError("Use a blank Nuke script. The startup Viewer can stay.")
    configured = os.environ.get("DOMINO_UPD_WORKSPACE")
    if not configured:
        raise ValueError("Set DOMINO_UPD_WORKSPACE to a prepared synthetic demo workspace.")
    workspace = Path(configured).resolve(strict=True)
    demo, context, cases = _demo_bindings(workspace)
    if not all(output.parent.is_dir() for _, output, _ in cases):
        raise ValueError(f"Prepare the synthetic {demo} delivery and redelivery folders first.")

    upd.install()
    if demo == "Copperline":
        _populate_viewer(nuke, root, startup_nodes, cases)
    nodes = []
    for index, (label, output, requirements) in enumerate(cases):
        node = nuke.nodes.Write(name=f"{demo}_{label}", file=output.as_posix())
        node.setInput(0, None)
        upd.attach_to_node(node)
        node["domino_upd_requirements"].setValue(requirements.as_posix())
        for field, value in zip(("project", "shot", "task"), context):
            knob = nuke.String_Knob(f"domino_upd_{field}", field)
            knob.setVisible(False)
            node.addKnob(knob)
            knob.setValue(value)
        if demo == "Copperline":
            node.setXYpos(index % 2 * 235, index // 2 * 190 + 89)
            node["label"].setValue("CPU reference · check existing EXRs")
        else:
            node.setXYpos(index * 220, 0)
            node["label"].setValue("SYNTHETIC DEMO — check existing EXRs; do not render")
        upd.refresh_node(node)
        nodes.append(node)
    nuke.show(nodes[0])
    return nodes
