# M03 progress

## 2026-11-15 · OpenAssetIO managed asset handoff

Implemented the [handoff profile](../../docs/specifications/openassetio-handoff-0.1.md) with OpenAssetIO 1.0.2. The synthetic read-only manager resolves local versioned payload roots. The host delegates to the M01 delivery validator and records the requested reference, concrete reference, catalog fingerprint, and observed payload digest in the same report.

Ran all three [documented demo commands](../../README.md#run-the-openassetio-version-demo) from the repository root. The receiver contract stayed fixed across the runs.

| Request | Current version in catalog | Resolved version | Observed SHA-256 prefix | Delivery | Exit |
| --- | --- | --- | --- | --- | --- |
| `domino://shot/current` | v001 | v001 | `ae936238` | Pass | 0 |
| `domino://shot/current` | v002 | v002 | `39b94a7e` | Fail, digest mismatch | 1 |
| `domino://shot/v001` | v002 | v001 | `ae936238` | Pass | 0 |

Independently recalculated the SHA-256 digests for both catalog snapshots and the selected payloads. They matched the report. A regression test saves the original report, switches the same catalog file to v002, and verifies that the saved evidence and the explicit v001 replay retain the original observed digest.

On Windows with Python 3.11.9, `uv run --offline python -B -W error::DeprecationWarning -m unittest discover -s tests` passed all 36 tests. Six added cases exercise the moving reference, explicit replay, invalid catalogs and references, unknown versions, invalid selected roots, and the optional dependency fallback.

The pilot demonstrates reuse of the local validator and evidence for version selection and checked bytes. The catalog and trait are specific to the synthetic manager. Owner review remains open.
