# Project status

Updated 2026-11-15.

**Active milestone:** [M01 Delivery Conformance Lab](../milestones/M01-delivery-conformance/PLAN.md)

| State | Work |
| --- | --- |
| Established | Charter, roadmap, architecture, implementation-first ADR, source-backed standards matrix, and interoperability scenarios. |
| Implemented and verified | Contract 0.1 checks required files and SHA-256. Contract 0.2 adds synthetic OpenEXR frame coverage, header checks, declared dependencies, and HTML rendering from JSON evidence. All 23 tests passed on Windows with Python 3.11.9 and the EXR dependencies installed. Both validators agreed across five synthetic scenarios. |
| Acceptance | R01–R07 have local evidence. Owner review is pending. |
| Planned | The M02 interoperability pilot remains gated on M01 owner review and selection of a source format to exercise. |

Review the sample HTML report and the missing-frame and digest failures using the [README](../README.md). The [M01 progress log](../milestones/M01-delivery-conformance/PROGRESS.md) records the comparison results and scope limits.

See the [0.2 specification](specifications/delivery-conformance-0.2.md) for the current EXR delivery profile.
