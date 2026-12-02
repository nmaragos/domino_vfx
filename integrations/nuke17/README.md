# Domino UPD in Nuke 17 on Windows

For day-to-day operation, use the [Nuke user manual](USER_MANUAL.md). For pipeline
setup, adapters and deployment, use the [Nuke technical guide](TECHNICAL_GUIDE.md).

For an extracted runtime bundle, start with [INSTALL.md](INSTALL.md). The
repository-relative links below require the source checkout.

The current interface is a **Domino UPD** tab inside Write properties. The owner
selected this layout after reviewing three prototypes. It replaces the original
dialogs described in the historical section below. Synthetic automated tests pass;
manual verification of the revised native desktop controls remains pending.

For the whole project, see the [technical guide](../../docs/TECHNICAL_GUIDE.md)
and the [artist and producer manual](../../docs/USER_MANUAL.md).

## Start a test session

Follow the [local operator pilot](../../docs/local-pilot.md) to create a clean workspace and start Domino UPD on port 8766. Leave that terminal running. Use the workspace path from that setup in a second PowerShell window. Use the Nuke version installed on your machine if its path differs.

```powershell
$env:DOMINO_UPD_WORKSPACE = 'C:\path\to\domino-upd-pilot-workspace'
$env:DOMINO_UPD_PORT = '8766'
& 'C:\Program Files\Nuke17.1v1\Nuke17.1.exe' --safe
```

In Nuke’s Script Editor, run the following Python once to add the command for this session. Closing Nuke removes the temporary menu. The directory also contains a `menu.py` for a dedicated Nuke test configuration.

```python
import sys
sys.path.insert(0, r"D:\dev\domino_vfx\integrations\nuke17")
from domino_upd_studio import bootstrap
bootstrap()
```

## Use the current properties tab

For dedicated startup installation, studio aliases, exact receiver mappings, and
read-only setup diagnostics, follow [INSTALL.md](INSTALL.md) and the
[versioned onboarding specification](../../docs/specifications/studio-onboarding.md).
Bootstrap reads `DOMINO_UPD_STUDIO_CONFIG` when supplied. Invalid studio settings
are displayed inline and block checks. Plain `domino_upd_nuke.install()` installs
only the base integration without loading that configuration.

After installing the module in the test session above, open any Write node's
**Domino UPD** tab. Existing and new native Writes receive the tab automatically.
For a registered studio output, select it and choose **Domino UPD → Show check tab
on selected output**. Check the active receiver requirements and click **Check
delivery**. The tab displays progress, the outcome, and frame findings. **Open
report** opens its saved evidence only when requested.

Launch configuration can supply `DOMINO_UPD_PROJECT`, `DOMINO_UPD_SHOT`, and
`DOMINO_UPD_TASK`; corresponding node knobs take precedence. Receiver requirements
come from an explicit per-node override, node default, registered resolver, or
`DOMINO_UPD_REQUIREMENTS`. They are independent of the shot's working settings.

If requirements are missing, choose the receiver JSON with **Change…**. Under
**Source & receiver**, **Use resolved requirements**
clears that node's override. Save the script to retain the override. No delivery
folder prompt is needed: the complete contract pattern determines the root from
the Write path. Real configured paths and contracts follow this same workflow;
the integration has no Northline-specific behavior.

## Create the synthetic Nuke demo

Use the [Copperline guide](../../docs/specifications/visual-delivery-review.md) to try the review panel with the animated Beauty sequence. The earlier Northline fixture remains available for a quick check using two preconfigured Writes.

Prepare the [local operator pilot](../../docs/local-pilot.md) first, including its
Northline rehearsal files and the Nuke contract. Start the local service and Nuke
with the same workspace and port, then install the integration as above. In a new,
empty, unsaved Nuke script run:

```python
from domino_upd_demo import create_demo
original, corrected = create_demo()
```

The helper creates two unconnected Write nodes that point at the existing sample
EXRs. It neither renders nor changes those files. Their per-node contracts and
shot labels are already configured. **Check delivery** on `Northline_Original`
should report missing frame 1018. On `Northline_Corrected`, it should pass all
eight frames. Open each exact report, then compare them in the browser.

The helper requires an unsaved script. The startup Viewer can stay. Northline
paths are specific to the demo setup.

## Manual acceptance for the revised tab

- Repeat the original and corrected checks above; confirm frame 1018 and eight
  passing frames, with the exact saved run opening in the browser.
- Reopen the tab and rerun `install()`; the completed report link must remain.
- Save and reopen the test script; the override must remain, and the result must
  reset to an unchecked state for the new session.
- Change the requirements file or output; the old report link must be invalidated.
  Change the output during a delayed check; its completion must say **Previous
  inputs** and open the report for those earlier inputs.
- Try no requirements, a mismatched pattern, proxy mode, and a stopped local
  service. Errors must stay in the tab and the application must remain usable.
- Confirm one node's override and reset do not change another node's requirements.
- With a studio test adapter, edit its underlying Write; the outer output's old
  result must be invalidated. Use synthetic nodes and files for this check.

See the [context specification](../../docs/specifications/nuke-check-context.md)
for provider and custom-node integration. UNC paths, dynamic expressions, and
unsupported EXR layouts need further implementation before deployment.

## Legacy dialog workflow (historical)

The following steps record the original M17 interaction. They no longer describe
the current menu or properties tab.

1. Create a Write node in a blank single-view script with proxy mode off. Set its file field to the full absolute path ending in `fixtures/rehearsal/delivery/images/NTH_010_0020.####.exr` inside the temporary workspace. Leave the frame numbering at its default. The EXRs already exist.
2. Select only that node and choose **Domino UPD → Check selected Write output**. Set the delivery folder to the absolute path ending in `fixtures/rehearsal/delivery`, one level above `images`. Choose `fixtures/rehearsal/nuke-requirements.json` under the workspace and confirm.
3. The result should be **Failed**. Open it in the browser and inspect missing frame 1018.
4. Change the Write path to the same sequence under `fixtures/rehearsal/redelivery/images`. Repeat the check using `fixtures/rehearsal/redelivery` as the delivery folder and the same requirements file. The result should be **Passed** across eight frames. Both runs will be available for comparison in Saved runs.

Use the same absolute local paths in Nuke and Domino UPD. The prototype supports one EXR sequence with `####` or `%04d` padding and no dynamic expressions or frame remapping. It obtains the expected range from the receiver requirements. A validation writes evidence only to the local Domino UPD workspace.

Test a different sequence filename before retrying with the correct one. The action should report a requirements mismatch without creating a run. Selecting several nodes or stopping the local service should also give actionable messages.

For the test session, `--safe` skips user startup scripts and plug-ins. [Foundry command-line options](https://learn.foundry.com/nuke/17.0v2/content/comp_environment/configuring_nuke/command_line_operations.html)
