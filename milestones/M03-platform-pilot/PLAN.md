# M03 plan · Managed asset handoff

The owner selected a managed asset handoff with OpenAssetIO for the platform pilot. The first deliverable is a local demo for portfolio reviewers and pipeline engineers. It shows how to identify a version and its checked bytes after the manager's `current` reference changes.

1. Resolve the requested reference through the OpenAssetIO host API and a synthetic read-only manager. Use fixed local catalog snapshots for the demo.
2. Pass the resolved local root and an unchanged M01 delivery contract to the existing validator.
3. Retain the requested and concrete references, catalog fingerprint, and the validator's observed digest in one report.
4. Demonstrate `current` resolving to v001 and passing. Move `current` to v002 and demonstrate the same contract failing on byte changes. Resolve v001 explicitly under the new catalog and demonstrate the original digest and pass result.

Use `uv`, local synthetic data, and the existing CLI. A production manager, publishing, remote access, and cross-process context persistence are outside this pilot. The [handoff specification](../../docs/specifications/openassetio-handoff-0.1.md) records the catalog and evidence decisions.
