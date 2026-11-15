# Project status

Updated 2026-11-15.

**Active milestone:** [M04 Browser Workspace](../milestones/M04-browser-workspace/PLAN.md)

| State | Work |
| --- | --- |
| Established | Charter, roadmap, architecture, implementation-first ADR, source-backed standards matrix, and interoperability scenarios. |
| M01 verified | The delivery lab checks file integrity and synthetic EXR sequences, with JSON and HTML evidence. Both validators agreed across five synthetic scenarios. The owner approved moving on to the BagIt pilot. |
| M02 verified | The CLI validates a local BagIt package and then applies the existing receiver contract to its payload. The demonstration bag passes package validation and fails delivery conformance on frame 1002. The complete and tampered bag controls also behaved as expected. |
| M03 verified | The OpenAssetIO manager resolves `current` to a concrete local version. The existing validator checks that payload. The saved report retains the selected version, catalog fingerprint, and observed digest. Explicit v001 replay still passes after `current` moves to v002. |
| M04 verified | The browser app lets an operator select requirements and a delivery folder, run validation, inspect evidence, and reopen saved runs. The live browser check covered a passing EXR sequence and a missing-frame failure. |
| Acceptance | The [M04 progress log](../milestones/M04-browser-workspace/PROGRESS.md) records automated verification. Owner use of the browser workflow is next. |

Start [Domino UPD in the browser](../README.md#open-domino-upd) and run the bundled sample. The [local workflow specification](specifications/local-browser-app.md) documents the initial boundaries. The owner identified Nuke and Houdini as later targets.
