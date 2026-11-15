# M07 plan · Batch delivery review

Extend the existing local workflow so an operator can select several shots from one import, check them with one show profile and shared delivery folder, and find their results afterwards.

1. Select shots, validate them sequentially, and preserve individual results. Allow stopping after the current shot.
2. Make saved runs searchable by shot and delivery and filterable by outcome.
3. Let operators download saved validation evidence as HTML and recover the exact input contract for new requirements-file runs.
4. Verify a mixed batch, an individual request error, stop behavior, evidence downloads, and recovery after the source file changes.

Use synthetic files and the existing `uv` environment. The [browser workflow specification](../../docs/specifications/local-browser-app.md) describes batch and history behavior.
