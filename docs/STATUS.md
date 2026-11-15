# Project status

Updated 2026-11-15.

**Active milestone:** [M03 Platform Pilot](../milestones/M03-platform-pilot/PLAN.md)

| State | Work |
| --- | --- |
| Established | Charter, roadmap, architecture, implementation-first ADR, source-backed standards matrix, and interoperability scenarios. |
| M01 verified | The delivery lab checks file integrity and synthetic EXR sequences, with JSON and HTML evidence. Both validators agreed across five synthetic scenarios. The owner approved moving on to the BagIt pilot. |
| M02 verified | The CLI validates a local BagIt package and then applies the existing receiver contract to its payload. The demonstration bag passes package validation and fails delivery conformance on frame 1002. The complete and tampered bag controls also behaved as expected. |
| M03 verified | The OpenAssetIO manager resolves `current` to a concrete local version. The existing validator checks that payload. The saved report retains the selected version, catalog fingerprint, and observed digest. Explicit v001 replay still passes after `current` moves to v002. |
| Acceptance | The [M03 demonstration and verification](../milestones/M03-platform-pilot/PROGRESS.md) are ready for owner review. |

Run the [OpenAssetIO version demo](../README.md#run-the-openassetio-version-demo) and compare the three reports. The [handoff specification](specifications/openassetio-handoff-0.1.md) records the pilot's boundaries.
