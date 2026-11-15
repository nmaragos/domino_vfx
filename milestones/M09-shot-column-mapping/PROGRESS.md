# M09 progress

## 2026-11-15 · Select delivery columns from CSV

Implemented import preview and source-column selection. A CSV containing only UPD's three standard headings imports directly. A file with extra columns or different headings opens a mapping dialog. Each successful import fingerprints the file bytes and saves the chosen columns with the normalized rows. Runs retain the chosen mapping, row, and generated contract.

| Verification | Observed result |
| --- | --- |
| `uv run --offline python -B -W error::DeprecationWarning -m unittest discover -s tests` | 54 tests passed. The same sample export produced different saved ranges when mapped to the cut and delivery columns. The raw file fingerprint matched across the imports and the saved mappings differed. |
| Chrome on a temporary synthetic workspace | The plain sample imported directly. A file with standard and extra columns showed a changeable mapping. The production-style sample showed cut and delivery columns and passed after choosing the delivery range. Cancel preserved the previously selected list. Duplicate column selections disabled import. The dialog fit at 390 pixels wide and the saved report showed the selected columns. |

Use [the sample export](../../fixtures/shots-export.csv) with the [browser walkthrough](../../README.md#pick-a-shot-from-a-csv).
