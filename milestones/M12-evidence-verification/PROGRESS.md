# M12 progress

## 2026-11-16 · Check a received evidence ZIP

Added **Verify evidence ZIP** to the browser header. The dialog compares the archive's evidence files with the byte lengths and digests in its manifest and shows the recorded validation status independently.

All 57 tests passed through `uv`. The automated checks cover intact bundles, archive verification for a recorded pass and failure, changed bytes and missing files, and unsupported archive entries.

Chrome verified that an intact failed-run bundle showed passed ZIP verification and failed recorded validation. An altered copy reported one changed and one missing file. A malformed ZIP showed an error. Verification created no saved runs, and the dialog fit a 390-pixel viewport.
