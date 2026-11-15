# M08 plan · Review BagIt packages in the browser

Expose the existing local BagIt handoff validator in the browser. The operator chooses a receiver requirements file and an unpacked package folder. The report shows package integrity and delivery results separately.

1. Reuse the package adapter and contract parser from M02. Add a browser mode with the existing synthetic missing-frame package as its sample.
2. Preserve both stage outcomes, the package fingerprint, and the source requirements file in saved history. Support loading the same inputs and downloading saved JSON or HTML.
3. Verify a valid package with a missing required frame and a package whose file bytes changed. Check the different stage outcomes, history, and exports.

Use local synthetic data. The [handoff specification](../../docs/specifications/bagit-handoff-0.1.md) defines the supported BagIt profile. [Progress](PROGRESS.md) records the observed results.
