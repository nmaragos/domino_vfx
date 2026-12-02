# Project status

Updated 2026-11-30.

Documentation is separated by application and audience: use the
[DCC guide index](DCC_GUIDES.md) for Nuke and Houdini technical guides and artist/
producer manuals. Shared browser and validation instructions remain in the common
guides.

**Latest milestone:** [M21 Visual delivery review](../milestones/M21-visual-delivery-review/PLAN.md)

**M21 implemented and synthetically verified, native acceptance pending.** The shared Qt review panel is available in Nuke Write properties and Houdini's shelf window. All 249 synthetic tests pass. The Copperline review includes actual image observations, playback, expected Beauty/Utility failures, and both corrected passes. Opening its USD scene sets Houdini to its authored 24 fps and 1011–1018 playback range. Frame stepping preserves the evidence viewport and controls rather than rebuilding the panel. A separate test edits an unplanned frame/channel and confirms the ordinary validator changes its result. Deliveries longer than 40 frames use a clickable per-frame map and a scrollable finding list. Current-file observations remain separate from saved validation. New M21 runtime ZIPs match source and pass manifest/syntax checks. The Qt captures are offscreen and the reference EXRs use the CPU renderer; native desktop, the new demo shelf action, and Solaris/Karma acceptance remain pending. See the [review specification](specifications/visual-delivery-review.md) and [M21 progress](../milestones/M21-visual-delivery-review/PROGRESS.md).

**M20 implemented, native acceptance pending.** The optional Windows launcher
starts installed Nuke 17 and Houdini with a local validation service and supports
synthetic demo workspaces, a local Studio catalog, and read-only pipeline launch
context. The first native feedback led to fixes for Nuke's default Viewer and
the Houdini shelf definition. Both passed focused checks. Loopback HTTP is covered
by the passing M21 synthetic suite; native desktop acceptance remains pending for
the current launcher. See the [launcher guide](specifications/dcc-launcher.md)
and [M20 progress](../milestones/M20-dcc-launcher/PROGRESS.md).

**Native startup incident:** the owner's first Python-Shell panel launch hung
Houdini. That entry point constructed Qt widgets directly in the caller, contrary
to SideFX's documented threading requirement. Current source/M19.1 defer all panel
construction through `hdefereval.executeDeferred`. Four regression tests cover
dispatch/coalescing/retry/headless behavior. The owner subsequently reported that
the panel showed correctly; native acceptance of the M21 redesign remains pending.

**M19 implemented, native acceptance pending:** a shelf/modeless panel, live LOP
and explicit stage-file sources, effective USD Render controls, settings/products,
same-stage passes, per-frame output binding, product receiver overrides, and
retained source evidence. All 195 synthetic tests pass, including real OpenUSD
schemas and full saved-evidence checks. See the
[Houdini installation/demo guide](../integrations/houdini/INSTALL.md). No native
Houdini cooking, Qt desktop behavior, renderer preset, or production deployment
has been marked verified.

**M18 implemented, acceptance pending:** reference studio-name adapters and exact
receiver lookup, reproducible runtime packaging, offline setup checks, and an
optional read-only local-service identity probe. All 122 synthetic tests pass. See the
[installation guide](../integrations/nuke17/INSTALL.md) and
[Houdini research](research/houdini-integration-options.md). The research led to
the M19 implementation above; native host acceptance remains separate.

**M17 interface revision implemented, desktop acceptance pending:** the owner chose
a native Domino UPD tab in Write properties. It supports launcher-agnostic context,
receiver-contract providers, per-node overrides, inline findings, and explicit
saved-report links. All 94 synthetic automated tests pass. It replaces
the previous dialogs; the desktop verification below applies to that original
workflow. Use the [Nuke guide](../integrations/nuke17/README.md) for the new demo.
The [technical guide](TECHNICAL_GUIDE.md) and [user manual](USER_MANUAL.md) describe
the project's workflows and supported deployment scope.

| State | Work |
| --- | --- |
| Established | Charter, roadmap, architecture, implementation-first ADR, source-backed standards matrix, and interoperability scenarios. |
| M01 verified | The delivery lab checks file integrity and synthetic EXR sequences, with JSON and HTML evidence. Both validators agreed across five synthetic scenarios. The owner approved moving on to the BagIt pilot. |
| M02 verified | The CLI validates a local BagIt package and then applies the existing receiver contract to its payload. The demonstration bag passes package validation and fails delivery conformance on frame 1002. The complete and tampered bag controls also behaved as expected. |
| M03 verified | The OpenAssetIO manager resolves `current` to a concrete local version. The existing validator checks that payload. The saved report retains the selected version, catalog fingerprint, and observed digest. Explicit v001 replay still passes after `current` moves to v002. |
| M04 verified | The browser app lets an operator select requirements and a delivery folder, run validation, inspect evidence, and reopen saved runs. The live browser check covered a passing EXR sequence and a missing-frame failure. |
| M05 verified | New delivery creates a 0.2 contract from a saved show profile and entered shot details. One profile passed two synthetic shots with different frame ranges. Both generated contracts were available after reopening the saved runs. |
| M06 verified | A local CSV provides shot names and ranges. Both sample shots passed using imported rows. Reimporting a revised file left the earlier run's selected row, fingerprint, and generated contract available. |
| M07 verified | The browser checks selected imported shots as a batch, filters saved runs, and downloads standalone HTML. New requirements-file runs store an exact copy of their source contract. |
| M08 verified | The browser checks BagIt package integrity and delivery conformance separately. Both stages stay visible in saved runs and in JSON and HTML downloads. |
| M09 verified | CSV import previews its headings and sample rows. The operator can choose which columns define the shot and delivery range. Saved runs retain those column names with the imported values. |
| M10 verified | A revised CSV can reuse a compatible mapping. The operator confirms the columns while UPD saves the new file as its own import. |
| M11 verified | An evidence ZIP contains saved reports, available requirements, and an input and checksum manifest. |
| M12 verified | Browser verification checks the ZIP against its manifest and shows the recorded validation outcome separately. Altered and missing files are identified. |
| M13 verified | The fictional Northline handoff produced one pass, a missing tail handle, and a channel mismatch. Both corrected shots passed with the original contracts. |
| M14 verified | A corrected delivery can be compared with an earlier saved run that used the same requirements. The comparison groups resolved, remaining, and new issues. |
| M15 verified | A successful comparison can be downloaded as standalone HTML. It includes both run outcomes and the issues in each group. |
| M16 verified | Completed and stopped batches can be downloaded as standalone HTML, with one row for each selected shot. |
| M17 verified | The Nuke 17.1v1 desktop menu on Windows caught missing frame 1018 and passed all eight frames on redelivery. Both results opened by saved run ID. The UI remained responsive during a delayed check, and invalid inputs and an offline service produced actionable messages. |

Use the [batch walkthrough](../README.md#check-multiple-shots-together) or [BagIt sample](../README.md#check-a-bagit-package-in-the-browser) for owner review. The [M07 progress log](../milestones/M07-batch-delivery-review/PROGRESS.md) and [M08 progress log](../milestones/M08-package-review/PROGRESS.md) record the verified cases.

Use [the Northline rehearsal guide](../milestones/M13-studio-rehearsal/PLAN.md) to run the initial batch and compare it with a corrected redelivery. [M14 progress](../milestones/M14-redelivery-comparison/PROGRESS.md) records the comparison checks.

Use **Download comparison HTML** in the comparison dialog to share those results. [M15 progress](../milestones/M15-comparison-export/PROGRESS.md) records the download and offline checks.

The [local operator pilot](local-pilot.md) walks through Northline in a separate workspace. [M16 progress](../milestones/M16-batch-summary/PROGRESS.md) records the batch summary checks.

The owner selected Nuke 17 on Windows as the first integration. Use the [Nuke test-session instructions](../integrations/nuke17/README.md) to repeat the interactive check. The [M17 progress log](../milestones/M17-nuke-write-check/PROGRESS.md) records the desktop results.
