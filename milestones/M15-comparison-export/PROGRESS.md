# M15 progress

## 2026-11-16 · Download and review a comparison

The comparison dialog offers a standalone HTML download after a successful comparison. The export uses the same compatibility checks and includes both source run IDs and all three issue groups.

All 62 tests passed on Windows with `uv run --offline --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests`. The HTTP test downloaded an export after deleting the temporary synthetic delivery files and rejected a comparison using different saved requirements. The renderer test confirmed that saved paths containing markup are escaped.

An isolated Chrome session downloaded the Northline comparison and opened the HTML as a local file with no dependent resources. It showed both run IDs, one resolved issue for frame 1018, and zero remaining or new issues. The download control fit at 390 pixels wide and disappeared when the earlier run selection was cleared.
