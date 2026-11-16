# M11 progress

## 2026-11-16 · Download evidence for a saved run

Added **Download evidence ZIP**. The archive contains readable and machine-readable reports, available requirements, and a manifest of the saved inputs and file hashes.

The HTTP tests independently checked the archived bytes and SHA-256 values, including an original requirements file that had been edited after validation. Generated runs retained their CSV source and exact contract. BagIt bundles retained both stage outcomes, and older path-only runs exported their available evidence. All 55 tests passed through `uv`.

Chrome verified the ZIP download from a saved run using a revised CSV. The report fit at 390 pixels wide.
