# M19 progress

## 2026-11-30 — Correct unsafe Qt startup after a native hang

The owner reported that Houdini became unresponsive immediately after calling
`show_panel()` from the Python Shell. The prior instructions were unsafe: SideFX's
[Qt cookbook](https://www.sidefx.com/docs/houdini/hom/cb/qt) requires widget work
on Houdini's main thread and warns against creating PySide UI from a Python shell.
The installed Houdini 22 `hdefereval` source explicitly supports non-blocking
`executeDeferred` from any thread.

Added a synthetic regression at the real public entry point. Before the fix, a
simulated Python-shell worker invoked the widget factory directly; the test
failed with `Qt widget construction ran in the Python-shell worker`. The corrected
entry point imports no Qt and creates no widgets in the caller. It queues the
private factory with `hdefereval.executeDeferred`, coalesces pending calls, clears
pending state on errors, and rejects headless sessions. The callback also performs
selection refresh on the main loop. It does not wait for a UI result.

Four startup regressions pass. The final full synthetic command, using scoped
workspace TEMP/TMP and approved localhost escalation as above, passed **195 tests**
in 6.653 seconds. This proves dispatcher use with simulated host interfaces, not
recovery of the owner's hung process or native correctness after restart. No
Houdini process was launched, terminated, or modified by the agent. Native retest
remains pending.

Corrected the source-only instructions to use a Python shelf tool and documented
the incident in the technical/user guides and status. Built the new
[M19.1 startup-fix bundle](../../artifacts/domino-upd-houdini-m19.1-startup.zip),
including both separate DCC guides. Its manifest verified successfully with
`uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/verify_houdini_bundle.py artifacts/domino-upd-houdini-m19.1-startup.zip`.
Original release archives remain unchanged. During packaging, one manifest-order
test exposed a documentation allowlist ordering mismatch; canonical ordering was
restored and all eight bundle tests passed before the final build.

## 2026-11-30 — Correct the source-session import instructions

The owner reported `ModuleNotFoundError: No module named 'domino_upd_houdini'`
from Houdini's console. The module exists in the checkout; the source-only guide
had instructed adding its directory without providing the `sys.path.insert`
command. Added the complete current-session bootstrap to INSTALL and the Houdini
technical guide. Persistent startup still uses the documented package route.

An isolated ordinary Python stdin check reproduced the bare-import failure and
then successfully imported after inserting the checkout's integration directory:
`uv --offline --no-cache run --python .venv/Scripts/python.exe python -I -B -`.
Observed module location: `D:\dev\domino_vfx\integrations\houdini\domino_upd_houdini.py`.
No Houdini UI, scene, rendering, service, or production verification was run.
The owner must retry the bootstrap in the actual Houdini session.

## 2026-11-30 — Separate documentation by DCC and audience

The owner requested an independent technical guide and nontechnical user manual
for each DCC. Added the four documents under their respective integration folders,
with a [DCC documentation index](../../docs/DCC_GUIDES.md). Source installation
guides and Nuke README point to the relevant pair. Shared guides now focus on the
browser workspace and common validation/evidence features and link to the DCC
documents instead of duplicating host workflows.

The manuals distinguish normal configured studio use from optional synthetic
demonstrations and keep native-acceptance limits explicit. Existing release ZIPs
are unchanged; the separated documents are delivered in the source tree. No
runtime code or behavior changed. Verification is documentation review and local
file/anchor checks; the application test suite is not rerun for this writing-only
revision.

Observed documentation QA: all relative file links, Markdown heading anchors,
and section structure passed for the four DCC guides and shared indexes. The
local Windows checker ran through
`uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -`;
`git diff --check` passed with the existing line-ending normalization notices.

## 2026-11-30 — Implement the Houdini USD workflow

The owner authorized Houdini work in parallel and required thorough USD coverage.
Read-only installation inventory found Houdini 22.0.508 on Windows. No native
Houdini session was launched. The implementation follows the documented Houdini
22 APIs and keeps host calls on the UI thread.

Added a shelf, package definition, modeless Qt panel, context/receiver hooks, and
stage adapters. Supported sources are live LOP stages, explicit USD files,
effective supported USD Render ROP controls, and explicit rendered EXR paths.
The panel resolves frames incrementally, supports stopping between cooks, and
submits service checks in a worker. Multiple products require explicit selection;
receiver choices are independent per product. Reopening the shelf tracks the
selection while retaining the current check for unchanged selection.

## 2026-11-30 — USD resolution and tests

Implemented active concrete RenderSettings/Product selection, stage-default
metadata, forwarded product relationships, stable complete product membership,
per-frame filenames, effective output overrides, and same-stage RenderPass
resolution through forwarded renderSource relationships. Explicit effective
settings precedence follows husk behavior. External/custom pass execution and
ambiguous raw multi-product overrides require a studio adapter.

Tests exercise real in-memory OpenUSD schemas and simulated HOM controls, including
overrides/passes blank at the current time but active later, animated ROP settings,
changing membership/defaults, static filenames, receiver changes, frame-rate
mismatch, and pass provenance. Review corrected a LOP-parameter/node variable
shadowing issue and ensured dynamic controls are evaluated at every receiver frame.

Standalone `usd-core==26.11` was installed only into the ordinary `.venv` using
`uv --no-cache pip install usd-core`. The initial sandbox request failed on DNS;
approved escalation completed the install. Houdini's embedded Python was unchanged.
`requirements-usd.txt` records the optional test/demo dependency.

## 2026-11-30 — Shared client and evidence

Extracted common DCC request/path binding into `integrations/shared`, preserving
Nuke source and standalone imports. Both current host clients submit the prepared
receiver SHA-256. The service rejects receiver changes before saving; Houdini also
requires declared frame coverage to match the receiver range.

Houdini records retain source kind/node/stage, settings/product/pass identity,
evaluated frame count, override use, and an ordered-output-path fingerprint.
Evidence ZIP manifests and escaped standalone HTML retain those source details.
They are client-supplied context, not independent render-origin proof. Existing
four-field Nuke requests and prior M18 archives remain compatible.

Parallel release work added read-only Nuke/Houdini archive verifiers, a Houdini
bundle builder, and limits/exact-membership checks. Verification never extracts
or executes payloads and explicitly makes no publisher-signature claim.

## 2026-11-30 — Synthetic verification

Environment: Windows, Python 3.11.9 in the existing `.venv`, OpenUSD 26.11,
OpenEXR dependencies, uv offline/no-cache. The final combined command was:

```powershell
$env:TEMP = (Get-Location).Path
$env:TMP = $env:TEMP
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests
```

Observed: **191 tests passed** in 7.008 seconds. Temporary workspaces and localhost
servers were synthetic; approved escalation allowed loopback connections. TEMP/TMP
were scoped to the test process because sandbox temporary names contain characters
that the output-path expression restrictions intentionally reject. Native data/path
restrictions were not relaxed. No Kitsu/AYON or production data was accessed.

The suite includes 20 pure USD tests and 17 host-adapter tests, real schema/pass
relationships, full saved-evidence checks, Nuke regressions, bundle tampering,
source preservation, and two-product demo outcomes. The BagIt tamper control
printed its expected digest mismatch. An early HTML-escaping test arrangement
passed dataclass tuples instead of stored JSON lists; the test input was corrected.

## 2026-11-30 — Build and exercise the demo

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/generate_usd_demo.py --output artifacts/houdini-usd-demo
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/run_usd_demo.py --workspace artifacts/houdini-usd-demo
```

Observed: two authored USD stage files describe the existing synthetic EXRs.
Original Beauty fails on frame 1002, original Utility passes, and both corrected
products pass with their original contracts. Four ordinary saved runs and portable
HTML/evidence ZIPs were created only inside this generated demonstration workspace.
These stages contain no render-ready geometry/camera and no render was started.

| Check | Saved run |
| --- | --- |
| Original Beauty failed | `7b7d17dbc2b04a3ebd542ca8131ef25b` |
| Original Utility passed | `6a0d02f8a5664f929ee0d6b1f79676dc` |
| Corrected Beauty passed | `14bdf6e14b6745238d1d7b4f0b4cb582` |
| Corrected Utility passed | `9c9a475ac360429d8b73b83a8577fded` |

[Beauty comparison HTML](../../artifacts/houdini-usd-demo/demo-evidence-8ae28cdf7491/beauty-comparison.html)
shows the failure and repair. The same export directory contains individual HTML,
evidence ZIPs, and a machine-readable summary.

## 2026-11-30 — Release artifacts

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/build_houdini_bundle.py --output artifacts/domino-upd-houdini-m19.zip
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/verify_houdini_bundle.py artifacts/domino-upd-houdini-m19.zip
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/build_nuke_bundle.py --output artifacts/domino-upd-nuke-m19.zip
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/verify_nuke_bundle.py artifacts/domino-upd-nuke-m19.zip
```

Both new archives verified exact membership, lengths, and hashes. Nuke publication
used approved escalation for its exclusive hard-link operation. Existing M18 output
was not replaced.

| Artifact | Archive SHA-256 |
| --- | --- |
| [Houdini M19](../../artifacts/domino-upd-houdini-m19.zip) | `6282d2589166275c75f3e1837d49e921f828adfab3aa4c2b9472d5f48e01055d` |
| [Nuke M19](../../artifacts/domino-upd-nuke-m19.zip) | `65dfe93279134675762a6291ad2d63fef7cc23d309c23ee9bf247114fea5b150` |

## Acceptance state

Additional release QA under the same offline Python environment: AST parsing of
integration/tool Python, compilation of the shelf script, package JSON checks,
source-byte comparison of every bundled payload, four evidence ZIP integrity
checks, local documentation-link/section checks, and `git diff --check` passed.
Python stdin checks used `uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -`.
The first ad-hoc evidence assertion used the wrong response key (`integrity`
instead of the verifier's `status`); the checker was corrected and all four ZIPs
passed. Original Beauty's archive integrity passed while its recorded delivery
outcome correctly remained failed. Git emitted line-ending normalization notices.

Implementation and synthetic verification are complete for this slice. Native
Houdini package/shelf discovery, Qt behavior, actual LOP cooking, renderer presets,
and studio deployment remain pending owner acceptance. The revised Nuke desktop
workflow remains pending as previously recorded. Refer to the detailed supported
USD matrix and exclusions in the [specification](../../docs/specifications/houdini-usd-check.md).
