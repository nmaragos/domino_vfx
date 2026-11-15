# M02 progress

## 2026-11-15 · Local BagIt handoff

Implemented the [BagIt handoff profile](../../docs/specifications/bagit-handoff-0.1.md). The adapter delegates to `bagit` 1.9.0 for package validation and runs the existing UPD validator against the bag's `data/` directory on success. The [tracked package](../../fixtures/bagit/missing-frame/bagit.txt) was built from the M01 synthetic EXR delivery with frame 1002 omitted before manifest creation. Package and delivery outcomes remain visible in the same report.

| Scenario | Package | Delivery | CLI exit |
| --- | --- | --- | --- |
| Tracked missing-frame package | Pass | Fail. `images/shot.1002.exr` is missing. | 1 |
| Restore frame 1002 and regenerate manifests in a temporary copy | Pass | Pass | 0 |
| Edit the sidecar without changing its length | Fail. SHA-256 mismatch. | Unevaluated | 1 |

Ran the full suite on Windows with Python 3.11.9, OpenEXR 3.5.4, and `bagit` 1.9.0. `uv run python -B -W error::DeprecationWarning -m unittest discover -s tests -v` passed all 30 tests. The added cases also cover a missing BagIt reader, invalid contract JSON, a fetch list outside the local profile, and a manifest path pointing at a sibling directory.

Ran the [README demo](../../README.md#run-the-bagit-handoff-demo) twice and observed identical JSON. The reported manifest SHA-256 matched an independent calculation over the manifest bytes.

Rechecked commit `35f1d32` at the owner's request. All 30 tests passed again through `uv`, and the demo reproduced the package pass and delivery failure on frame 1002. The owner then asked to move on to M03.
