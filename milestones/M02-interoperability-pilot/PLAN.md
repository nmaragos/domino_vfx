# M02 plan · BagIt interoperability pilot

The project owner approved a BagIt handoff as the first interoperability pilot. The portfolio demo uses the existing synthetic M01 EXR contract and a BagIt package whose manifest covers its complete payload, with frame 1002 omitted from the package.

1. Verify package structure and byte integrity with the Library of Congress validator. Use its BagIt 1.0 support with one SHA-256 payload manifest for the pilot.
2. Apply the existing UPD contract to `data/` and preserve package and delivery outcomes in one JSON report.
3. Verify three cases on synthetic files. The demo must pass BagIt validation and fail UPD on frame 1002. A complete control must pass both. A same-size payload edit must fail BagIt and leave delivery validation unevaluated.
4. Document the mapping and the provenance retained in the report. Review the reproducible demo with the owner before choosing a second workflow.

The [specification](../../docs/specifications/bagit-handoff-0.1.md) records the scope decision and report shape. [Progress](PROGRESS.md) records observed results. Additional packaging profiles, fetched payloads, upstream certification, and production integrations are outside this pilot.
