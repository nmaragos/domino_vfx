# M16 progress

## 2026-11-16 · Download complete and stopped batches

Added **Download batch summary** to the settled batch dialog. The HTML records the inputs, selected shots, frame ranges, outcomes, and saved run IDs or error details.

All 62 tests passed on Windows with `uv run --offline --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests`. The local HTTP tests confirmed the browser can load the summary module.

Isolated Chrome downloaded and opened two summaries offline at 390 pixels wide. The Northline batch showed one pass and two failures with the three saved run IDs. The stopped batch recorded a simulated request error and a selected shot that never started. The unselected shot was absent and markup in the simulated error was displayed as text.

In a fresh workspace with only the Northline fixtures, Chrome reran the corrected delivery, downloaded its comparison, and verified the failed original's evidence ZIP. The ZIP passed integrity verification and retained the original failed outcome. Both HTML downloads opened with the local service stopped. After a restart against the same workspace, the original report reopened from history. See the [pilot checklist](../../docs/local-pilot.md).
