# M12 plan · Verify received evidence

Add a browser action that checks a saved evidence ZIP. Show the archive verification and recorded validation outcome separately.

1. Read the ZIP and validate its manifest without extracting files.
2. Compare each listed file's byte length and SHA-256. Show matches and identify changed, missing, or unreadable files.
3. Verify intact bundles from passing and failing runs, a ZIP with changed and missing files, and malformed archives.

See the [evidence bundle specification](../../docs/specifications/evidence-bundle-0.1.md) for scope and [progress](PROGRESS.md) for observed results.
