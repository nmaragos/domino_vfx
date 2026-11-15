# Project status

Updated 2026-11-15.

**Active milestone:** [M02 Interoperability Pilot](../milestones/M02-interoperability-pilot/PLAN.md)

| State | Work |
| --- | --- |
| Established | Charter, roadmap, architecture, implementation-first ADR, source-backed standards matrix, and interoperability scenarios. |
| M01 verified | The delivery lab checks file integrity and synthetic EXR sequences, with JSON and HTML evidence. Both validators agreed across five synthetic scenarios. The owner approved moving on to the BagIt pilot. |
| M02 verified | The CLI validates a local BagIt package and then applies the existing receiver contract to its payload. The demonstration bag passes package validation and fails delivery conformance on frame 1002. The complete and tampered bag controls also behaved as expected. |
| Acceptance | M02 is ready for owner review. The [pilot progress log](../milestones/M02-interoperability-pilot/PROGRESS.md) records the tests and demonstrated outcomes. |

Run the BagIt example from the [README](../README.md) and inspect the `package` and `delivery` results. The [handoff specification](specifications/bagit-handoff-0.1.md) defines the supported package profile and how its paths map to UPD evidence.
