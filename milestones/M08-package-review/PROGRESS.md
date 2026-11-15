# M08 progress

## 2026-11-15 · Browser review of local BagIt packages

Added **BagIt package** to the browser, using the existing M02 validator. The report shows package integrity and delivery conformance as separate stages. The saved run retains the full handoff outcome and exact requirements. The JSON export preserves the existing handoff format. The HTML export displays both stages.

| Verification | Observed result |
| --- | --- |
| Bundled sample in Chrome | Package integrity passed. Delivery conformance failed on missing frame `images/shot.1002.exr`. The HTML download included both stages and the missing filename. |
| Tampered payload in a temporary copy | Package integrity failed. Delivery conformance displayed as skipped. The earlier sample result remained available after refreshing. |
| Saved inputs and narrow layout | Loading a saved bag run restored its requirements and BagIt folder. Both runs appeared in a search for BagIt. The report fit a 390-pixel viewport. |
| `uv run --offline python -B -W error::DeprecationWarning -m unittest discover -s tests` | All 51 tests passed. The new tests cover both stage outcomes, saved JSON and HTML, exact requirements downloads, and safe rendering of diagnostic text. |

Use the [browser walkthrough](../../README.md#check-a-bagit-package-in-the-browser) for owner review.
