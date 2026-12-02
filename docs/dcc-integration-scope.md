# First DCC integration scope

**2026-11-29 revision:** the owner selected native Write properties for the check
interface and authorized launcher-agnostic context, per-node receiver overrides,
and studio adapters. The [current specification](specifications/nuke-check-context.md)
supersedes the dialog interaction below. The original output-format and local
deployment constraints remain. Use real configured paths and receiver contracts;
synthetic Northline data is only for tests and demos.

**Target selected:** Nuke 17 on Windows. See [M17](../milestones/M17-nuke-write-check/PLAN.md) for the prototype and acceptance checks.

## Host choice

Start with Nuke if the operator who prepares the first EXR handoff works in Nuke and has a suitable desktop installation. A compositing artist can select one Write node after rendering and run the same delivery check the receiver uses. Nuke supports custom menu commands and uses a Write node to specify the output sequence, including frame padding. [Foundry menu guide](https://learn.foundry.com/nuke/developers/latest/pythondevguide/custom_ui.html) · [Write node reference](https://learn.foundry.com/nuke/content/reference_guide/image_nodes/write.html)

If the first operator works in Houdini, use a shelf action and choose one specific image output workflow. Houdini has several output contexts. A Solaris/Karma workflow, for example, can get its image filename from a USD Render Product. Confirm that output context before estimating the adapter. [SideFX shelf documentation](https://www.sidefx.com/docs/houdini/shelf/index.html) · [Render Product reference](https://www.sidefx.com/docs/houdini/nodes/lop/renderproduct.html)

## Proposed first deliverable

Add **Domino UPD → Check selected Write output** to Nuke. The artist selects one Write node, confirms the delivery folder and a receiver requirements file, then runs a check against the sequence already on disk. The action displays the source node, resolved sequence and saved result. The artist can open that result in the Domino UPD browser workspace to inspect frames or download evidence.

Support one local workspace, one single-view, single-part scanline EXR sequence, and a Write path with literal four-digit padding (`####` or `%04d`). Compare the selected output's path and padding with the sequence declared by the contract. Report a mismatch before validation so a check cannot silently target a different sequence. The receiver contract supplies the expected frame range, including handles, and required image properties. Declared color metadata is checked on disk by UPD.

## Integration boundary

The existing Domino UPD service runs on the workstation in its `uv` environment. The adapter sends the workspace-relative requirements and delivery paths through the existing saved-run endpoint. Keep the request off the host UI thread and report connection and input errors in the host. Reuse the same saved-run viewer and introduce only the browser navigation needed to open the resulting run by ID. The service retains responsibility for validation, workspace path restrictions, and evidence storage.

The initial action runs on demand against synthetic files. Render callbacks, automatic rendering, dynamic path expressions, frame remapping, proxy and multi-view output, shared services, Kitsu and AYON, and packaging for multiple host versions are outside this slice. The action leaves the script and rendered files untouched.

## Acceptance

- A comp artist can install and remove the menu action in a test configuration on one agreed host version and operating system.
- On the synthetic delivery, the in-host action reports the same outcome and frame findings as the browser. Verify the missing frame 1018 and its passing redelivery.
- The result opens in the browser as an ordinary saved run, with its requirements and evidence available.
- Missing selection, unsupported path, path/contract mismatch, and a stopped local service each give an actionable message. The host UI remains usable during a check.

Use Northline as the acceptance dataset. Verify interactive behavior on the installed Nuke edition before claiming support for that edition.
