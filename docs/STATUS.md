# Project status

Updated 2026-11-15.

**Active milestone:** [M06 Shot Data Intake](../milestones/M06-shot-data-intake/PLAN.md)

| State | Work |
| --- | --- |
| Established | Charter, roadmap, architecture, implementation-first ADR, source-backed standards matrix, and interoperability scenarios. |
| M01 verified | The delivery lab checks file integrity and synthetic EXR sequences, with JSON and HTML evidence. Both validators agreed across five synthetic scenarios. The owner approved moving on to the BagIt pilot. |
| M02 verified | The CLI validates a local BagIt package and then applies the existing receiver contract to its payload. The demonstration bag passes package validation and fails delivery conformance on frame 1002. The complete and tampered bag controls also behaved as expected. |
| M03 verified | The OpenAssetIO manager resolves `current` to a concrete local version. The existing validator checks that payload. The saved report retains the selected version, catalog fingerprint, and observed digest. Explicit v001 replay still passes after `current` moves to v002. |
| M04 verified | The browser app lets an operator select requirements and a delivery folder, run validation, inspect evidence, and reopen saved runs. The live browser check covered a passing EXR sequence and a missing-frame failure. |
| M05 verified | New delivery creates a 0.2 contract from a saved show profile and entered shot details. One profile passed two synthetic shots with different frame ranges. Both generated contracts were available after reopening the saved runs. |
| M06 verified | A local CSV provides shot names and ranges. Both sample shots passed using imported rows. Reimporting a revised file left the earlier run's selected row, fingerprint, and generated contract available. |
| Acceptance | The [M06 progress log](../milestones/M06-shot-data-intake/PROGRESS.md) records local tests and Chrome checks. Owner use of the import workflow is next. |

Run [Domino UPD in the browser](../README.md#open-domino-upd) and [pick a shot from the sample CSV](../README.md#pick-a-shot-from-a-csv). The [CSV specification](specifications/shot-list-import.md) records the file format and source evidence.
