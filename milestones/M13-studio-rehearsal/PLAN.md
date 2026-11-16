# M13 · Northline studio rehearsal

Northline is a fictional VFX delivery. The receiver expects 1920 × 1080 single-part scanline EXRs with R, G, and B channels and the declared `lin_rec709_scene` color ID. Two handle frames are required at either end of each cut range. Use **Delivery In** and **Delivery Out** from the [synthetic export](../../fixtures/rehearsal/shot-export.csv) to construct the expected range.

| Shot | Cut | Delivery | Expected result |
| --- | --- | --- | --- |
| `NTH_010_0010` | 1003–1006 | 1001–1008 | Pass |
| `NTH_010_0020` | 1013–1016 | 1011–1018 | Frame 1018 missing |
| `NTH_020_0010` | 1023–1026 | 1021–1028 | Frame 1025 missing channel B |

In the project workspace, choose **Load studio rehearsal**, **Validate multiple shots**, **Select all**, and **Start validation**. Open each result to inspect the shot source and frame evidence. Download an evidence ZIP and verify it from the app header. Reopening the rehearsal reuses the existing profile and matching import.

Reopen either failed run and choose **Load run inputs**. Set the folder to `fixtures/rehearsal/redelivery`, preview the checks, and run. The redelivery contains corrected sequences for the two affected shots. Their new results should pass using the same requirements and CSV rows.

On the corrected result, choose **Compare with earlier run** to see the original issue move to **Resolved**.

The fixtures are synthetic. Run `uv run python tools/generate_rehearsal.py` to rebuild the local EXRs with the pinned EXR dependencies. See [progress](PROGRESS.md) for observed results.
