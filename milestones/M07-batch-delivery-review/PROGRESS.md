# M07 progress

## 2026-11-15 · Batch validation and evidence recovery

Added **Validate multiple shots**, saved-run search and outcome filtering, and **Download HTML**. New requirements-file runs save their exact UTF-8 source and fingerprint. Generated runs continue to save their generated contract.

| Verification | Observed result |
| --- | --- |
| `uv run --offline python -B -W error::DeprecationWarning -m unittest discover -s tests` | All 49 tests passed. The HTTP checks recovered the original contract bytes after the source changed and exported HTML for a saved pass and failure. |
| Chrome batch in a temporary synthetic workspace | A mixed sequence produced one failed delivery, one request error, and one passing delivery in order. The third shot ran after the error. Opening the failed result showed its original evidence. |
| Chrome stop and evidence checks | Stopping after the active shot saved one result and left two shots unstarted. Search and outcome filters found the failed shot. The HTML download included its missing frame. The manual requirements download matched its original bytes. The dialog fit at 390 pixels wide. |
