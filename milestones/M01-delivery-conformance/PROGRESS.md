# M01 progress

## 2026-11-15 · OpenEXR and HTML prototype

The foundation was committed on `main` as `fa39c90` after Git write access was granted for the commit. Implemented [profile 0.2](../../docs/specifications/delivery-conformance-0.2.md) using OpenEXR 3.5.4 and NumPy 2.4.6. The fixture contains three synthetic 4 × 3 RGB frames and a SHA-256 checked sidecar. The EXR reader checks headers, and the HTML renderer uses saved JSON evidence.

| Executed check | Environment | Observed result |
| --- | --- | --- |
| `python -B -W error::DeprecationWarning -m unittest discover -s tests -v` | Windows, CPython 3.11.9, EXR dependencies installed | 23 passed, exit 0. |
| Same suite without OpenEXR | Windows, CPython 3.14.7 | 18 passed, 5 native EXR tests skipped, exit 0. |
| Validate the 0.2 fixture and render the saved report | Windows, CPython 3.11.9 | Both commands exited 0. Three frame matches, one digest match, and a 4,033-byte HTML report. |
| `python -B tools/compare_delivery.py` | Windows, CPython 3.11.9 | Both implementations matched every expected per-path code, status, and exit code in five scenarios. |
| `python -B tools/generate_exr_fixture.py` | Windows, CPython 3.11.9 | Regenerated all five fixture files byte for byte. |

### Conventional Python comparison

| Scenario | Both implementations | Evidence checks in each |
| --- | --- | --- |
| Intact | Pass, exit 0 | 4 |
| Missing frame 1002 | Fail, exit 1, `missing` | 4 |
| Frame 1002 width changed from 4 to 5 | Fail, exit 1, `header_mismatch` | 4 |
| Sidecar bytes changed | Fail, exit 1, `sha256_mismatch` | 4 |
| Require frame 1004 as well | Fail, exit 1, `missing` | 5 |

Each implementation needed one value edit. UPD changed `sequences[0].last_frame` in a JSON contract copy. The conventional receiver changed its `LAST_FRAME` constant in a Python source copy. Both used the same OpenEXR binding and provided expected and observed values for width and checksum mismatches. The UPD report retained the expected header for missing frames and included the contract version, sequence membership, and dependency relationship. The conventional script reported the missing path and code. The comparison covers one receiver policy and one requirement edit. It establishes no timing or cross-application reuse result.

R01–R07 have synthetic evidence. Owner review remains open.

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
