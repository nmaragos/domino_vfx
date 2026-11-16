# M13 progress

## 2026-11-16 · Northline studio handoff and redelivery

Added a fictional show export, reusable receiver profile, and two deliveries. The original has 23 compressed full-HD EXRs across three shots. The redelivery corrects only the two affected shots. The browser's **Load studio rehearsal** action selects the profile, mapped delivery ranges, and initial delivery folder. Repeating the action reuses the same inputs.

All 58 tests passed through `uv`. The local API checked one initial pass, one missing tail handle, and one image with a channel mismatch. Both corrected shots passed under the original contracts and source records. Earlier failures remained available as distinct saved results.

Chrome completed the initial batch, opened both failures, verified the evidence ZIP from the missing frame run, and loaded that run's inputs for a passing redelivery. The rehearsal inputs were reused on repeat load, and the interface fit a 390-pixel viewport.
