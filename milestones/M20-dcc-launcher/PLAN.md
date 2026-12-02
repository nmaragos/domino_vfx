# M20 · Windows DCC launcher

## Owner decisions

- The first release serves the owner and portfolio reviewers.
- The owner has no existing studio launcher or project and shot catalog. The first release supports an optional local CSV for direct launches.
- When a calling pipeline supplies project, shot, or task, artists see that context as read-only in Domino.
- The first release covers the steps needed to start an installed DCC with the Domino integration and validation service. Existing Windows host integrations define the initial DCC choices. No additional budget, deadline, or workstation constraints were supplied.

## Deliverable and acceptance

One desktop window for installed Nuke 17 and Houdini. It discovers common install paths, accepts explicit paths and Studio startup arguments, configures the child process, and manages the loopback validation service it starts. Demo launches prepare synthetic workspaces and expose their evidence browser. Studio launches accept inherited context, an optional catalog selection, or workspace-only launch.

For acceptance, the owner uses the [launcher guide](../../docs/specifications/dcc-launcher.md) to start both installed applications and run the demo checks. For each host, confirm the first run reports the expected failure and the corrected run passes. Open saved evidence from the host and confirm it corresponds to that run. Try a synthetic catalog and inherited context in Studio mode, then confirm that closing the launcher stops its service while leaving the DCC running. Use local synthetic workspaces for all checks.

Use installations and licenses provided by the DCC vendors. Live tracker connectors and studio deployment are outside the pilot.
