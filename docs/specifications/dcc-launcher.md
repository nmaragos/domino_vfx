# Domino UPD desktop launcher

Launch an installed Nuke 17 or Houdini on Windows and prepare its local Domino UPD integration. Install and license the DCC through its vendor before using the launcher.

## Start the launcher

Run from a complete Domino UPD checkout in PowerShell.

```powershell
uv venv --python 3.11
uv pip install -r requirements-exr.txt -r requirements-usd.txt
uv run python -m domino_upd.dcc_launcher_ui
```

The standalone USD requirement prepares the Copperline demo for both hosts. Studio mode does not generate demo data. Paths are suggested from standard Program Files installations. Use **Browse** to select a different installed `.exe`. The launcher saves its executable, startup arguments, catalog, and local workspace settings in `%LOCALAPPDATA%\DominoUPD\launcher.json` on launch or exit.

## Demo mode

Choose **Demo**, select a DCC, and click its launch button. You can also open with a specific demo selected.

```powershell
uv run python -m domino_upd.dcc_launcher_ui --demo --dcc houdini
```

Each click prepares a fresh synthetic workspace under the system temporary directory and starts a loopback validation service on an available port. The **Open workspace** and **Open evidence browser** buttons open the most recent session. Keep the launcher open while checking deliveries. Closing it stops the services it started. DCCs can be closed separately. Demo folders retain their files and saved runs until removed from the temporary directory.

| DCC | Steps after launch | Expected checks |
| --- | --- | --- |
| Nuke 17 | Choose **Domino UPD → Load synthetic demo** in a blank, unsaved script. The default Viewer can stay. Four Reads feed the Viewer; four disconnected Writes check the existing Beauty/Utility deliveries. Open each Write's Domino UPD tab and click **Check delivery**. | Original Beauty is missing frame 1015; original Utility has no B channel on frame 1016. Both corrected products pass all eight frames. |
| Houdini | Add the **Domino UPD** shelf if needed and open **Check delivery**. With no node selected, `original.usda`, Beauty, and its receiver are preset. Expand **Source & receiver**, use **Read USD products**, and select Utility with `contracts/utility.json` for the other check. Repeat with `corrected.usda`. | Original Beauty is missing frame 1015; original Utility has no B channel on frame 1016. Both corrected products pass all eight frames. |

Demo mode uses its own workspace, context, and integration paths, with known studio startup environment variables omitted. It uses the installed DCC and preserves licensing settings. Nuke can still load its standard user startup files, so use a clean Nuke user configuration for a repeatable portfolio rehearsal. Houdini uses demo-local user preferences and resolves factory UI resources from the selected installation. The delivery stages point to existing CPU reference EXRs. The separate `scene.usda` contains animated geometry, camera, materials, and lights, with native render destinations under `karma/images`. The checks read the selected files and record local evidence. [Foundry preference locations](https://learn.foundry.com/nuke/content/getting_started/using_interface/nuke_studio_environments.html) · [SideFX environment variables](https://www.sidefx.com/docs/houdini/ref/env.html#houdini-user-pref-dir)

If Solaris reports a missing `IMGUI_SlapCompOptions.ui`, use **USD stage file** from the Domino UPD shelf in the current desktop layout. To diagnose the Solaris desktop itself, open the same Houdini build directly and switch to Solaris there.

For the visible scene in a Houdini Demo session, start an unsaved scene and use
**Open demo scene** on the Domino UPD shelf. Choose `/Copperline/Camera` from the
Scene View camera menu. Deselect nodes before checking the preset CPU reference
delivery. This optional action loads the generated assembly without rendering or
saving. Native verification of the new shelf action remains pending.

## Studio mode

Choose an existing local workspace for Domino UPD. For a launch opened directly, a local CSV catalog can provide project, shot, and task choices. It accepts additional columns and requires values under each of the three headings below. With the catalog field blank, you can launch without preselecting a context.

```csv
project,shot,task
NORTHLINE,NTH_010_0020,Comp
NORTHLINE,NTH_020_0010,Lighting
```

When a calling pipeline sets any of `DOMINO_UPD_PROJECT`, `DOMINO_UPD_SHOT`, and `DOMINO_UPD_TASK`, its context is read-only in the launcher. `DOMINO_UPD_WORKSPACE`, when supplied, also controls the workspace. The launcher passes those values to the DCC along with the local service port. A supplied `DOMINO_UPD_PORT` allows reuse of a compatible service for the same workspace. If that port is free, the launcher starts the workspace service there. Otherwise, without a supplied port, the launcher chooses an available port automatically.

Studio startup arguments are optional. Enter each argument on its own line, with no extra quotes around paths containing spaces. Relative paths use the selected workspace as the working directory. The launcher adds the Domino Nuke path or Houdini package directory to the child process. Studio launch variables such as `DOMINO_UPD_STUDIO_CONFIG` and `DOMINO_UPD_REQUIREMENTS` can still be supplied by the calling environment. The DCC check resolves the receiver contract through its usual integration rules.
