# Local operator pilot

Use this checklist to rehearse a receiver’s workflow with Northline, the fictional three-shot delivery included with Domino UPD. The pilot is for a delivery operator and a reviewer opening the exported files.

## Start with a clean workspace

Follow the [uv setup and EXR installation](../README.md#open-domino-upd). Run the following in PowerShell from the repository root. It copies the Northline fixtures to a new temporary workspace and uses port 8766 so an app already using the default port can stay open.

```powershell
$pilotWorkspace = Join-Path ([IO.Path]::GetTempPath()) ("domino-upd-pilot-" + [guid]::NewGuid())
$pilotFixtures = Join-Path $pilotWorkspace "fixtures"
New-Item -ItemType Directory -Path $pilotFixtures | Out-Null
Copy-Item -LiteralPath ".\fixtures\rehearsal" -Destination $pilotFixtures -Recurse
uv run python -m domino_upd serve --workspace $pilotWorkspace --port 8766
```

Open [the local pilot app](http://127.0.0.1:8766). Saved runs and imported inputs go into `.domino-upd` in the temporary workspace.

## Run the handoff

| Step | What the operator or reviewer should see |
| --- | --- |
| Load the studio rehearsal and validate all three shots. Download the batch summary while the dialog is open. | The downloaded HTML shows one pass, two failures, and a saved run ID for each shot. |
| Open the saved results for `NTH_010_0020` and `NTH_020_0010`. | Frame 1018 is missing in the first report. Frame 1025 is missing its blue channel in the second. |
| On either failure, load its run inputs and browse to `fixtures/rehearsal/redelivery`. Preview and validate. | The corrected shot passes with the same requirements. |
| Compare the passing result with its earlier failure and download the comparison. | The original issue appears under **Resolved**, with zero remaining or new issues. Both run IDs appear in the download. |
| Download an evidence ZIP from the earlier failed run. Verify it from the app header. | ZIP integrity passes and the recorded delivery outcome is still **Fail**. |
| Stop the app with Ctrl+C and open the downloaded HTML files. Restart against the same temporary workspace and open the saved results. | Both HTML files open offline, and the saved results are available after restart. |

Use the [Northline fixture notes](../milestones/M13-studio-rehearsal/PLAN.md) for the exact shot and delivery ranges. Record the step, shot, expected outcome, and observed outcome for any discrepancy.
