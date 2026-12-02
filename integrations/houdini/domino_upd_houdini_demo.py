"""Open the synthetic Copperline USD scene in an unsaved Houdini session."""

import json
import os
from pathlib import Path


def _workspace_file(workspace, relative):
    path = (workspace / relative).resolve()
    if not path.is_relative_to(workspace) or not path.is_file():
        raise ValueError(f"The Copperline demo requires {relative} inside the launcher workspace.")
    return path


def _demo_scene():
    if os.environ.get("DOMINO_UPD_LAUNCHER_DEMO") != "1":
        raise ValueError("Open demo scene is available in the launcher’s Synthetic Demo mode.")
    configured = os.environ.get("DOMINO_UPD_WORKSPACE")
    if not configured or not Path(configured).is_absolute():
        raise ValueError("Set DOMINO_UPD_WORKSPACE to the absolute Copperline demo directory.")
    workspace = Path(configured).resolve()
    marker = _workspace_file(workspace, "README.txt")
    with marker.open(encoding="utf-8") as readme:
        if not readme.readline().startswith("Copperline |"):
            raise ValueError("Select a generated Copperline demo workspace in the launcher.")
    for name in ("beauty", "utility"):
        path = _workspace_file(workspace, f"contracts/{name}.json")
        contract = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(contract, dict) or contract.get("contract_id") != f"copperline-cpu-reference-{name}":
            raise ValueError(f"The Copperline demo requires its CPU reference contract for {name}.")
    scene = _workspace_file(workspace, "scene.usda")
    if any(character in scene.as_posix() for character in "$`*?[]"):
        raise ValueError("Choose a Copperline workspace path without Houdini expressions or file patterns.")
    return scene


def _scene_timeline(scene):
    """Read the authored demo timing instead of assuming the desktop defaults."""
    try:
        from pxr import Usd
        stage = Usd.Stage.Open(str(scene), load=Usd.Stage.LoadNone)
    except Exception as exc:
        raise ValueError("Could not read the Copperline USD timing.") from exc
    if stage is None:
        raise ValueError("Could not open the Copperline USD stage.")
    first, last, fps = stage.GetStartTimeCode(), stage.GetEndTimeCode(), stage.GetTimeCodesPerSecond()
    if not (float(first).is_integer() and float(last).is_integer() and 0 < fps and first <= last):
        raise ValueError("Copperline USD has no usable integer frame range and frame rate.")
    return int(first), int(last), float(fps)


def _set_timeline(hou, first, last, fps):
    """Make the demo's authored time range directly playable in Houdini."""
    hou.setFps(fps)
    hou.playbar.setUseIntegerFrames(True)
    hou.playbar.setFrameRange(first, last)
    hou.playbar.setPlaybackRange(first, last)
    hou.playbar.setRestrictRange(True)
    hou.setFrame(first)


def _open_on_ui_thread():
    import hou

    if not hou.isUIAvailable():
        raise RuntimeError("Open demo scene requires a graphical Houdini session.")
    try:
        scene = _demo_scene()
        first, last, fps = _scene_timeline(scene)
        if not hou.hipFile.isNewFile():
            raise ValueError("Start an unsaved Houdini scene before opening the Copperline demo.")
        stage = hou.node("/stage")
        if stage is None:
            raise ValueError("The Solaris /stage network is unavailable.")
        with hou.undos.group("Open Copperline demo scene"):
            node = stage.createNode("sublayer", "Copperline_Native_Scene")
            try:
                # These labels are documented by SideFX. HOM exposes multiparm instances
                # as individual parameters, avoiding a dependency on internal token names.
                parameters = {parm.description(): parm for parm in reversed(node.parms())}
                mode = parameters.get("Sublayer Type")
                if mode is not None:
                    mode.set(mode.menuItems()[mode.menuLabels().index("Sublayer Files")])
                file_count = parameters.get("Number of Files")
                if file_count is not None:
                    file_count.set(1)
                    parameters = {parm.description(): parm for parm in reversed(node.parms())}
                file_parm = parameters.get("File")
                if file_parm is None:
                    raise ValueError("The Sublayer LOP has no File parameter.")
                file_parm.set(scene.as_posix())
                if file_parm.evalAsString() != scene.as_posix():
                    raise ValueError("Houdini expanded the Copperline scene path. Choose a literal workspace path.")
                node.setComment(
                    "Copperline synthetic scene for Solaris/Karma. "
                    "CPU reference EXRs use original.usda and corrected.usda."
                )
                node.moveToGoodPosition()
            except (ValueError, hou.Error):
                node.destroy()
                raise
            node.setDisplayFlag(True)
            node.setCurrent(True)

        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if viewer is not None:
            viewer.setPwd(stage)
            viewer.setIsCurrentTab()
        _set_timeline(hou, first, last, fps)
        hou.ui.setStatusMessage(
            f"Opened {node.path()} at {fps:g} fps, frames {first}–{last}. "
            "In the Scene View camera menu, select /Copperline/Camera."
        )
    except (OSError, ValueError, hou.Error) as exc:
        hou.ui.displayMessage(str(exc), severity=hou.severityType.Error, title="Open demo scene")


def open_demo_scene():
    """Queue scene creation on Houdini's main loop, including from Python Shell."""
    import hdefereval

    hdefereval.executeDeferred(_open_on_ui_thread)
