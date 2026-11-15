# Project status

Updated 2026-11-15.

**Active milestone:** [M05 Generated Requirements](../milestones/M05-generated-requirements/PLAN.md)

| State | Work |
| --- | --- |
| Established | Charter, roadmap, architecture, implementation-first ADR, source-backed standards matrix, and interoperability scenarios. |
| M01 verified | The delivery lab checks file integrity and synthetic EXR sequences, with JSON and HTML evidence. Both validators agreed across five synthetic scenarios. The owner approved moving on to the BagIt pilot. |
| M02 verified | The CLI validates a local BagIt package and then applies the existing receiver contract to its payload. The demonstration bag passes package validation and fails delivery conformance on frame 1002. The complete and tampered bag controls also behaved as expected. |
| M03 verified | The OpenAssetIO manager resolves `current` to a concrete local version. The existing validator checks that payload. The saved report retains the selected version, catalog fingerprint, and observed digest. Explicit v001 replay still passes after `current` moves to v002. |
| M04 verified | The browser app lets an operator select requirements and a delivery folder, run validation, inspect evidence, and reopen saved runs. The live browser check covered a passing EXR sequence and a missing-frame failure. |
| M05 verified | New delivery creates a 0.2 contract from a saved show profile and entered shot details. One profile passed two synthetic shots with different frame ranges. Both generated contracts were available after reopening the saved runs. |
| Acceptance | The [M05 progress log](../milestones/M05-generated-requirements/PROGRESS.md) records the automated and browser checks. Owner use of the profile workflow is next. |

Start [Domino UPD in the browser](../README.md#open-domino-upd), then [reuse the sample profile for a second shot](../README.md#reuse-the-sample-profile-for-a-second-shot). The [generation specification](specifications/show-profile-requirements.md) describes how the show rules and shot fields become a contract.
