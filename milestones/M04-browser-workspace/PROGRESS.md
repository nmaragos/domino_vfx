# M04 progress

## 2026-11-15 · First local browser workflow

Implemented the workspace picker, validation form, evidence view, saved runs, and JSON download. The browser app runs on the existing Python environment, uses the same file and EXR validator as the CLI, and saves results under the selected workspace.

| Verification | Observed result |
| --- | --- |
| `uv run --offline python -B -W error::DeprecationWarning -m unittest discover -s tests` | All 41 tests passed on Windows. Five new HTTP tests cover workspace browsing, the application files, cross-origin requests, pass and fail outcomes, downloads, and reloading history after a service restart. |
| Chrome on a temporary synthetic workspace | Selected both inputs through the browser, ran the bundled EXR delivery, and downloaded its JSON. Removing frame 1002 in the temporary copy produced a visible failure. Reloading the page kept both saved runs, and opening the earlier run still showed a pass. The layout stayed within the viewport at 390 pixels wide. |

The [README](../../README.md#open-domino-upd) has the launch command and sample instructions. The [workflow specification](../../docs/specifications/local-browser-app.md) describes local storage and the input scope. After reviewing the browser app, the owner approved M05 to generate requirements from saved show profiles.
