# M01 progress

## 2026-11-15 · File-integrity prototype

- Established the project baseline in the local `domino_vfx` repository.
- Specified and implemented the 0.1 receiver contract, artifact requirement and evidence interfaces. The first increment uses JSON and standard-library Python. It checks required path types and raw-byte SHA-256, and reports ordered evidence.
- Added a tracked synthetic handoff plus regression cases for changed bytes, missing files, wrong path types, malformed contracts, unsupported versions, and invalid roots. Simulated read errors and link metadata to cover review and link rejection.
- Reviewed primary sources for VES Transfer Specifications, MovieLabs OMC, OpenAssetIO, OCIO, ACES AMF, and BagIt. The resulting [matrix](../../docs/research/standards-matrix.md) and [scenarios](../../docs/research/interoperability-gaps.md) inform later work.

| Executed command | Environment | Observed result |
| --- | --- | --- |
| `python -B -W error::DeprecationWarning -m unittest discover -s tests -v` | Windows, CPython 3.11.9 | 11 passed, exit 0. |
| `python -B -W error::DeprecationWarning -m unittest discover -s tests -v` | Windows, CPython 3.14.7 | 11 passed, exit 0. |
| `python -B -m domino_upd validate fixtures/contract.json fixtures/delivery` | Windows, CPython 3.11.9 | Exit 0, JSON report 0.1, overall `pass`, one `match`, expected and observed hashes equal. |

Checked local links across all 14 Markdown files. Git was initialized on `main`, but workspace permissions denied creation of `.git/index.lock` during staging. The verified files remain in the working directory, pending a local commit with Git write access.

R01–R04 are verified within the synthetic file-integrity scope. OS read failures and link handling were tested with simulated conditions. R05–R07 and owner acceptance remain open. See [requirements](REQUIREMENTS.md) and [test plan](TEST_PLAN.md).
