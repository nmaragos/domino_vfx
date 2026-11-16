# Project status

Updated 2026-11-16.

**Latest milestone:** [M16 Batch Summary](../milestones/M16-batch-summary/PLAN.md)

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

Use the [batch walkthrough](../README.md#check-multiple-shots-together) or [BagIt sample](../README.md#check-a-bagit-package-in-the-browser) for owner review. The [M07 progress log](../milestones/M07-batch-delivery-review/PROGRESS.md) and [M08 progress log](../milestones/M08-package-review/PROGRESS.md) record the verified cases.

Use [the Northline rehearsal guide](../milestones/M13-studio-rehearsal/PLAN.md) to run the initial batch and compare it with a corrected redelivery. [M14 progress](../milestones/M14-redelivery-comparison/PROGRESS.md) records the comparison checks.

Use **Download comparison HTML** in the comparison dialog to share those results. [M15 progress](../milestones/M15-comparison-export/PROGRESS.md) records the download and offline checks.

The [local operator pilot](local-pilot.md) walks through Northline in a separate workspace. [M16 progress](../milestones/M16-batch-summary/PROGRESS.md) records the batch summary checks.

The synthetic pilot is verified. The owner’s workflow trial is pending. The next decision is whether to pilot the browser workflow with an owner-approved sample handoff or scope an initial Nuke or Houdini integration.
