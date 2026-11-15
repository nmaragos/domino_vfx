# Project status

Updated 2026-11-15.

**Active milestone:** [M01 Delivery Conformance Lab](../milestones/M01-delivery-conformance/PLAN.md)

| State | Work |
| --- | --- |
| Established | Charter, roadmap, architecture, implementation-first ADR, source-backed standards matrix, and interoperability scenarios. |
| Implemented and verified | The 0.1 local Python CLI reads a versioned JSON contract, checks required file paths and SHA-256 digests, and returns structured pass, fail, or review evidence. All 11 synthetic tests passed on Windows with Python 3.11.9 and 3.14.7. The checked-in sample returned pass with exit 0. |
| Planned | Synthetic OpenEXR sequences, frame and header checks, color metadata and dependencies, HTML evidence, and a conventional Python comparison. |
| Acceptance | The first increment meets R01–R04 in local tests. Full M01 acceptance remains pending R05–R07 and owner review. |

Resume with a tiny synthetic EXR sequence and a single frame-coverage check. Demonstrate a missing-frame failure before adding metadata checks. The EXR inspection library and fixture-generation approach remain open design decisions.

See the [0.1 specification](specifications/delivery-conformance-0.1.md) for current behavior and [M01 progress](../milestones/M01-delivery-conformance/PROGRESS.md) for executed commands and results.
