# M14 progress

## 2026-11-16 · Compare saved delivery runs

Added **Compare with earlier run** to the browser report. The app checks that both saved requirements and the recorded check identities match. The comparison shows resolved, remaining, and new issues, with links to either saved report.

All 60 tests passed through `uv`. The local HTTP checks verified that each repaired Northline shot resolved one issue across eight frame checks. Unit tests covered all three comparison groups, changed requirements, reversed order, and incomplete evidence.

Chrome opened the corrected Northline result and showed frame 1018 as resolved. Selecting a run with different requirements produced an error. The original failed result could be reopened from the comparison, and the dialog fit at 390 pixels wide.
