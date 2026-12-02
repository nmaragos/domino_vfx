# M17 progress

## 2026-11-16 · Validate from the installed Nuke runtime

Added the Nuke 17 menu action, workspace-bound request checks, and a browser link to the saved result. The owner selected Nuke 17 on Windows. The prototype uses the Northline fixtures and an explicit receiver contract for shot `NTH_010_0020`.

All 65 tests passed on Windows with `uv run --offline --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests`. Tests covered both padding tokens, rejection of unsupported Write paths, and workspace or pattern mismatches that produce no saved run.

An unsaved Write node in Nuke 17.1v1 terminal safe mode submitted both checks to a fresh localhost workspace. The original failed on frame 1018 and the corrected delivery passed all eight frames. Isolated Chrome opened the failed run directly by ID and displayed the missing frame and evidence download. The interactive menu, dialogs, and main-thread completion prompt remain to be verified in the desktop session.

## 2026-11-18 · Verify the desktop workflow

Ran Nuke 17.1v1 on Windows with `Nuke17.1.exe --safe`. Installed the menu in the Script Editor for the test session and checked a synthetic Northline workspace served at `127.0.0.1:8766` by `uv run --offline --python .venv/Scripts/python.exe python -B -m domino_upd serve --workspace $m17Workspace --port 8766`.

| Desktop check | Observed outcome |
| --- | --- |
| Original `NTH_010_0020` with `####` | Nuke displayed **Failed**. Its browser action opened run `07a43612fc734de6a06025af51827f88` in Edge. The report showed missing frame 1018, seven passing frames, and an evidence download. |
| Corrected `NTH_010_0020` with `%04d` | Nuke displayed **Passed**. The browser fetched run `8ee9927fc8b548d59b1cc5d4c8a752fb` by ID. The saved report had eight passing frames. |
| Missing selection, unsupported path, wrong sequence, and stopped service | Nuke prompted for one Write node, literal four-digit padding, a matching output pattern, or a running service on the configured port, respectively. Only the two expected runs were saved. |
| Delayed request | With an 18-second delay injected in the test session, Nuke switched from Script Editor to Node Graph while validation was pending. A second invocation reported that a check was already running. The original check then displayed its contract mismatch. |

All 65 tests passed with Python 3.11.9 on Windows using `uv run --offline --no-sync --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests`. The loopback tests required permission to connect to localhost.

## 2026-11-29 — Prototype a simpler Nuke interface

The owner requested a visual prototype before implementing the redesigned check
workflow. The target user is a compositing artist. The first deliverable is an
interactive layout review of ready, missing-input, and result states. Success is
choosing a layout that supports select Write, Check, and an in-Nuke result, with
setup and detailed browser evidence available when needed. Continue with Nuke 17
on Windows and synthetic Northline data; no new budget or deadline was supplied.

The throwaway [panel prototype](../../integrations/nuke17/prototype/nuke-check-panel.html)
compares a dock, a floating inspector, and a Write properties tab. It includes a
missing receiver contract, passing redelivery, and unavailable-service state.
The sample launch context identifies the shot; receiver acceptance criteria come
from a separately resolved contract or explicit per-Write selection. Controls
simulate selection and checks in memory. They do not contact a service, inspect
files, change Nuke nodes, or validate a delivery. Layout choice and actual Qt
implementation remain pending owner review.

Local check: Windows PowerShell extracted the fragment's inline script and piped
it to `node --check`:

```powershell
$prototypeMarkup = Get-Content -Raw integrations/nuke17/prototype/nuke-check-panel.html
$prototypeScript = [regex]::Match($prototypeMarkup, '(?s)<script>(.*?)</script>').Groups[1].Value
$prototypeScript | node --check
```

Observed: JavaScript syntax check exited successfully. The fragment contains the
three named layouts and no escaped markup quotes. No Nuke desktop verification
or end-to-end interaction check was performed for this prototype.

## 2026-11-29 — Implement the chosen Write properties layout

The owner selected **Write** and authorized implementation and autonomous routine
decisions. Added native controls in a Domino UPD tab, expandable per-node receiver
requirements selection/reset, background checks, inline status and findings, and
explicit navigation to the exact saved report. The old input/confirmation/result
dialogs are superseded. No render operations or delivery edits are performed.

Added a launcher-agnostic context resolver with identity knobs/environment,
separate receiver-contract selection, and registered studio requirements/output
adapters. Delivery root inference matches the entire contract pattern instead of
requesting another folder. Contract files and delivery roots are workspace-bound.
The implementation accepts configured real paths and contracts; Northline-specific
assumptions are isolated in the explicit synthetic demo helper.

Integration review found and corrected stale-result cases: tab reopen/reinstall
now preserves results, script load resets session evidence, changed inputs and
inner Writes invalidate links, and results completed for different inputs are
labeled accordingly. Commands use the module instance that installed the tab so
studio hook registration works with either documented import style. Existing
hidden overrides migrate without duplicate knobs. Invalid context clears active
labels. A missing custom-node adapter cannot leave an apparently valid old result.

The [technical guide](../../docs/TECHNICAL_GUIDE.md),
[artist and producer manual](../../docs/USER_MANUAL.md), and
[Nuke interface specification](../../docs/specifications/nuke-check-context.md)
describe the implementation and its local single-user deployment limits. The
[Nuke guide](../../integrations/nuke17/README.md) includes an explicit synthetic
demo and manual acceptance cases. The demo has been syntax-checked but not run in
Nuke for this revision.

Verification environment: Windows, Python 3.11.9 in the existing `.venv`, uv in
offline/no-cache mode. The configured shared uv cache denied access; `--no-cache`
avoided needing that cache. Initial browser tests hit sandbox error WinError 10013
on temporary localhost connections. Approved escalation allowed only the same
synthetic suite to complete. No Kitsu/AYON or production data was accessed.

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests
```

Final observed outcome: **94 tests passed** in 5.282 seconds. Coverage includes
real temporary contract files, arbitrary shot/output names, contract digest
changes, fake native Nuke controls, background errors, report association, context
precedence, and the existing synthetic browser/package/evidence regressions.
The BagIt tampering control printed its expected digest mismatch.

Additional local checks: Python AST parsing passed for the integration modules;
relative links in both guides, the Nuke specification, and integration README
resolved; `git diff --check` reported no whitespace errors (Git emitted its
existing LF-to-CRLF notices). Native desktop and studio deployment acceptance
remain pending owner verification. Original M17 desktop results do not establish
acceptance of the revised controls.
