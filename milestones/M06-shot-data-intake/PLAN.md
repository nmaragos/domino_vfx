# M06 plan · Import a shot list

The owner chose a local shot list as the first external source of shot details. The first deliverable is a browser workflow that takes a CSV from disk and accepts a shot selection in place of typing the frame range.

1. Import a UTF-8 CSV with a shot name and expected first and last frames for each row.
2. Choose a shot and use its imported range with a saved show profile in the existing preview and validation workflow.
3. Save the source filename, imported list identifier, file fingerprint, and selected row alongside the exact generated contract and report.
4. Verify both sample shots and reopen an earlier run after importing a revised list. Continue to support manual shot entry and selecting an existing requirements file.

Use local files and synthetic deliveries on the existing `uv` setup. A production-system connector is a later source of the same shot fields.

See the [CSV specification](../../docs/specifications/shot-list-import.md) for the import format and source retention and [progress](PROGRESS.md) for verification.
