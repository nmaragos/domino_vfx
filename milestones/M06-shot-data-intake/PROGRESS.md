# M06 progress

## 2026-11-15 · Local shot list import

Added the [CSV import workflow](../../docs/specifications/shot-list-import.md) in **New delivery**. Choosing an imported shot fills its name and both frame endpoints. Preview and validation use that stored row with the selected show profile. Each run retains the CSV import ID, filename, fingerprint, selected row, and the exact contract.

| Check | Observed result |
| --- | --- |
| `uv run --offline python -B -W error::DeprecationWarning -m unittest discover -s tests` | 48 tests passed on Windows. The added tests cover UTF-8 BOM and Windows line endings, duplicate and malformed rows, both imported sample shots, and retention of the original source after a revised import and service restart. |
| Chrome on a temporary workspace | Imported the bundled CSV and both shot selections passed. A revised file with the same name provided a new range. Reopening the earlier result after refresh showed its original range and matching file fingerprint. The manual draft was available again after exiting shot-list mode. The report fit a 390-pixel viewport. |

See the [README walkthrough](../../README.md#pick-a-shot-from-a-csv) for owner review. The source in this increment is a local UTF-8 CSV.

During owner review, selecting `shot_020` with the original **Load sample** folder produced two missing frames. Added the second shot to that default delivery. Both imported shots now pass using the same folder, and the browser API regression checks that exact sequence.

Added **Load run inputs** to restore the inputs from a saved result. In Chrome, reopened a failed imported-shot run after importing a revised CSV, restored the original list and range, selected the correct folder, and saved a passing run with the same contract. Also restored a requirements-file run. All 48 tests passed.

Added expected frame counts and example unavailable paths to **Preview checks**. In Chrome, selecting the nested `images` folder changed the preview from three found frames to zero. Returning to the delivery root restored the count to three. The preview refreshed with each folder selection and created no saved run. The HTTP regression covers zero, partial, and complete frame presence. All 49 tests passed.
