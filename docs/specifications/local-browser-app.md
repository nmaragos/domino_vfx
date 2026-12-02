# Local browser workflow

An operator chooses a delivery folder inside one workspace. They can generate requirements from a [saved show profile](show-profile-requirements.md) and shot details or select an existing requirements JSON file. Shot details can come from manual entry or an [imported shot list](shot-list-import.md). The app uses the [0.1](delivery-conformance-0.1.md) or [0.2](delivery-conformance-0.2.md) validator and shows the outcome with file and EXR frame evidence.

## Workspace

Run `uv run python -m domino_upd serve --workspace .` from the repository root. The app binds to `127.0.0.1` on port 8765 by default. Use `--port` if that port is in use. Browse from the selected workspace, which defaults to the launch directory. The picker lists visible folders and JSON files. Path checks restrict selections to that workspace and exclude nested links and reparse points. Each validation assumes a trusted, stable local delivery tree.

The service is for one local operator. The browser communicates with the loopback address, and the validator reads files directly from disk. Shared access, production integrations, and DCC panels require a separate deployment and workflow decision.

## Saved runs

Each completed check, including a fail or review result, saves a JSON record in `.domino-upd` within the workspace. The record captures a run ID, creation time, selected paths, and the versioned validation report. An invalid request or a malformed requirements file returns an error before a run is saved. Opening a saved result displays its recorded evidence. Check changed files with a new run.

Runs with generated requirements also retain the profile identifier and name, shot, and exact contract. Runs using an imported shot retain its CSV source and row. New requirements-file runs save the original UTF-8 file bytes and their SHA-256 fingerprint with the selected path. Open **View saved requirements** to inspect or download the saved copy. Earlier requirements-file runs retain the recorded path.

**Load run inputs** restores the selected folder and requirements inputs to the form. For an imported shot this includes the original list version, even when a revised CSV is available. For requirements-file runs it selects the recorded file path. The next validation reads the chosen folder and saves a separate run.

**Compare with earlier run** compares saved delivery checks for the same recorded requirements. Open the later result and select an earlier run. UPD matches files by path and frames by sequence and frame number, then shows resolved, remaining, and new issues. A review status counts as an open issue. The comparison uses saved results and confirms the saved requirements bytes and check identities match before reporting changes.

After a successful comparison, **Download comparison HTML** saves a standalone summary with both run IDs, delivery folders, outcomes, and the earlier and current check codes for each issue. The download uses the same compatibility checks as the browser comparison. The summary opens offline in a browser.

The application writes each report to a temporary file and renames it into history after the write completes. Search and status filters narrow the runs displayed in the browser. The JSON and standalone HTML downloads use saved evidence. File paths in the history and reports are relative to the workspace or delivery root.

A saved run can also be downloaded as an [evidence ZIP](evidence-bundle-0.1.md) that keeps its reports, any stored requirements, and the source details together.

**Verify evidence ZIP** checks the files in a received bundle against its manifest and displays the prior validation outcome. This is a separate read-only action from running validation against a delivery.

## Batch validation

Select one imported shot list, show profile, and shared delivery folder. **Validate multiple shots** opens the shot selection dialog. The browser starts one validation at a time. Each completed validation saves an individual run with its imported source and generated contract. A request error appears on its row, and the browser continues to the next selected shot.

**Stop after current shot** waits for the active request, then ends the queue. The dialog shows outcomes while open. If the tab closes, reopen **Saved runs** to find validations that already saved a result.

**Download batch summary** becomes available in the dialog when the batch completes or stops. It downloads standalone HTML with the show profile, shot list, shared delivery folder, and one row per selected shot. Rows include the recorded outcome and saved run ID, the request error, or **Not started**. The summary describes that batch session. Download it before closing the dialog.

## BagIt package validation

Choose **BagIt package** for an unpacked local package and select an existing requirements file. The [BagIt handoff validator](bagit-handoff-0.1.md) checks the package first and runs delivery validation on its payload when package validation passes. The saved run retains both stage outcomes and the source requirements bytes. **Load run inputs** restores the package form and its selections. The JSON and HTML downloads include package evidence and any delivery evidence produced by the run.

## Interface boundary

`GET /api/runs/{run_id}/frame-preview?frame=N` observes one frame already declared
in a saved run. It accepts no file-path override. The workspace confines inspection
to unlinked local EXRs and returns current header details, SHA-256, observation time,
and a bounded PNG derived from the pixels when supported. Missing or unsupported
images retain an explicit inspection status. This endpoint never changes the saved
validation or its evidence ZIP. See [visual delivery review](visual-delivery-review.md).

Houdini checks use the shared DCC binding plus a receiver digest and evaluated
USD source context. The service rejects a changed receiver or incomplete frame
coverage before saving. Source selection is retained in saved records, standalone
HTML, and evidence manifests. See [Houdini USD checking](houdini-usd-check.md).

`GET /api/health` provides read-only service identity, protocol capability, and a
workspace fingerprint for deployment diagnostics. It does not list deliveries or
create a saved run. See [studio onboarding](studio-onboarding.md) for the response
and opt-in probe behavior.

The Nuke properties tab resolves launcher or node context separately from receiver
requirements, then submits the same saved-run request. See the [Nuke context and
properties specification](nuke-check-context.md) for source precedence, per-node
overrides, custom outputs, and result invalidation.

The browser calls a local API to browse inputs, start a run, and load history. The application delegates to the existing contract reader and validator. The [Nuke prototype](../../integrations/nuke17/README.md) uses the same saved-run endpoint. When the request includes a Write output pattern, the service checks the workspace identity and matches the pattern against the same parsed receiver contract used for validation. The browser can open an existing result directly from a local URL containing its run ID.
