# M09 plan · Choose shot columns from a local export

The production system and authoritative frame fields are open. Extend local CSV import so operators can inspect a representative export and choose the fields that mean shot name, first delivery frame, and last delivery frame.

1. Preview column names and sample rows. Keep direct import for the standard columns.
2. Map three named columns and validate every selected row before saving the import.
3. Retain the selected source columns with the import and any run that uses it.
4. Verify a synthetic file with both cut and delivery ranges. Import it with each mapping and check that the generated contracts and saved source evidence reflect the choice.

The [CSV specification](../../docs/specifications/shot-list-import.md) defines the export format and source retention. See [progress](PROGRESS.md) for the observed results.
