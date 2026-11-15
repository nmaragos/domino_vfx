# M04 plan · Local browser workspace

The owner chose a standalone local browser UI and identified Nuke and Houdini as later targets. The first operator is the project owner. The first deliverable is a complete manual check with a saved result the operator can reopen.

1. Start the browser application with `uv` on the existing local workstation. Give the operator a sample that runs with the bundled synthetic delivery.
2. Browse the local workspace for a requirements file and delivery folder. Run their existing validation checks and present the result and its evidence in the browser.
3. Reopen saved passing and failing runs after a reload and a service restart. Download the JSON evidence without rerunning the checks.
4. Verify the operator workflow with a passing delivery and a temporary copy missing a frame. Keep future DCC integrations on the same validator boundary.

The [workflow specification](../../docs/specifications/local-browser-app.md) records the single-user deployment and local history decisions. Shared deployment, authoring requirements in the app, external managers, and DCC panels are outside the first browser workflow. See [progress](PROGRESS.md) for the observed results.
