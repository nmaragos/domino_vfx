# Domino UPD Houdini technical guide

The M21 shelf includes an optional `domino_upd_houdini_demo.open_demo_scene()`
entry point. It defers HOM work through `hdefereval.executeDeferred`, requires a
launcher Demo session and an unsaved hip, and verifies the Copperline marker and
receiver IDs before creating a new Sublayer. It discovers documented controls
by labels, never renders or saves, and rolls back its new node if setup fails.
It reads `startTimeCode`, `endTimeCode`, and `timeCodesPerSecond` from the
generated USD, then applies the authored FPS, integer-frame global and playback
ranges, restricted playback, and first frame through HOM. It is not a Studio
mode behavior.
It is excluded from the ordinary Studio checking path. Native acceptance is
still required for the installed Sublayer controls and Scene View behavior.

For pipeline engineers installing, configuring and extending the integration.

The Houdini integration binds one rendered sequence to one receiver contract
and sends the check to the Domino UPD service on the same machine. It targets
Houdini 22.0.508 on Windows. The synthetic suite passed, including standalone
OpenUSD 26.11. Native package discovery, Qt behavior, LOP cooking, and studio
renderer settings await acceptance. See the [M19 progress log](../../milestones/M19-houdini-usd/PROGRESS.md).

For the artist workflow, use the [Houdini user manual](USER_MANUAL.md). For launch
and package setup, use the [installation guide](INSTALL.md).

## Components and execution

The owner's initial native test hung on direct Python-Shell launch. The corrected
entry point defers all Qt work to Houdini's main event loop; four synthetic tests
cover dispatch, coalescing, retries and headless rejection. The fix still requires
native retest. Do not use the superseded direct-construction entry point.

| Component | Responsibility |
| --- | --- |
| `packages/domino_upd.json` and `toolbar/domino_upd.shelf` | Make modules and **Check delivery** available in the Houdini session. |
| `domino_upd_houdini_ui.py` | Bind the shared review panel to the modeless Houdini window, selection, product discovery, preparation progress, and exact saved-run link. |
| `domino_upd_houdini.py` | Resolve context and requirements. Adapt LOP, USD stage files, supported USD Render ROPs, and explicit EXR paths. Prepare a bound request. |
| `domino_upd_usd.py` | Resolve concrete USD settings, passes, related products, and raster filenames. |
| `integrations/shared/domino_upd_client.py` | Share host-independent path binding, service probing, submission, and result summaries with Nuke. The release bundle places this module at its root. |
| `integrations/shared/domino_upd_widgets.py` | Display saved results, frame findings, and current file observations in the shared Qt delivery panel. |
| `domino_upd/local_app.py` and `run_workspace.py` | Check the received input, validate existing files, and save the run in the service workspace. |

The shelf calls `show_panel()`, which queues a callback without importing Qt or
constructing widgets in the caller. The main-loop callback creates the panel with
Houdini's Qt bindings and reuses it as the selection changes. Product discovery reads at the
current timeline frame. `iter_prepare()` then reads every receiver frame on the
Qt thread, yielding progress to a timer. A live LOP stage is consumed before the
next cook. **Stop preparation** is honored between frames. The HTTP health probe
and submission run in a worker and return results through a queue. After
submission, the service completes the run independently of the panel. The panel
fetches current file observations by saved run and selected frame. Rendering and
farm submission are separate studio operations. [Visual delivery review](../../docs/specifications/visual-delivery-review.md)

## Launch and package

Use an installed Windows Houdini and a current Domino UPD source checkout for
the service. In its ordinary Python environment, install the EXR dependency and
start the service against a local workspace:

```powershell
uv venv --python 3.11
uv pip install -r requirements-exr.txt
uv run python -m domino_upd serve --workspace D:\show-deliveries --port 8767
```

Start Houdini with matching `DOMINO_UPD_WORKSPACE` and `DOMINO_UPD_PORT`. The
client defaults to port `8765` if the variable is unset. Set `DOMINO_UPD_HOUDINI`
to the extracted bundle or the checkout's `integrations/houdini` directory, then
add its `packages` subdirectory to `HOUDINI_PACKAGE_DIR` for the launch session.
The package appends its root to `PYTHONPATH` and adds the shelf search path.
Houdini uses its bundled Qt and USD bindings. [Launcher example](INSTALL.md#pipeline-setup)

For an existing Houdini session, create a temporary shelf tool, select Python as
its Script language, and use this bootstrap with the actual checkout path:

```python
import sys
sys.path.insert(0, r"D:\dev\domino_vfx\integrations\houdini")
import domino_upd_houdini
domino_upd_houdini.show_panel()
```

This adds the module directory for the current session. Use the launcher/package
configuration for persistent startup. The public `show_panel()` call schedules
creation on the main event loop through `hdefereval.executeDeferred` and returns
without waiting. The private factory must not be invoked from the Python Shell.
See [SideFX's Qt threading restriction](https://www.sidefx.com/docs/houdini/hom/cb/qt).

Use absolute paths on a local drive. The workspace and delivery root must exist,
and the contract and delivery must physically resolve under the configured root.
The client contacts `127.0.0.1`. UNC paths and remote service deployment are
outside this pilot.

## Shot identity and receiver lookup

Project, shot, and task values use the corresponding `domino_upd_project`,
`domino_upd_shot`, and `domino_upd_task` node user data or string parameters,
then the corresponding `DOMINO_UPD_PROJECT`, `DOMINO_UPD_SHOT`, and
`DOMINO_UPD_TASK` launch values. Node user data takes precedence over the
same-name parameter. Supply the studio's canonical identifiers so a provider
can resolve the intended shot and product.

Receiver requirements resolve in this order:

1. The panel's explicit selection.
2. The selected product's entry in the node's `domino_upd_product_requirements`
   user data, a JSON map from product prim path to receiver JSON path.
3. `domino_upd_requirements`, the node-wide override.
4. `domino_upd_default_requirements`, the node default.
5. The registered requirements provider.
6. The `DOMINO_UPD_REQUIREMENTS` launch value.

`register_requirements_provider(provider)` installs a callback in trusted
Houdini startup code. It receives a copy of the context with `project`, `shot`,
`task`, `workspace`, `port`, and `usd_product`. Return an absolute receiver JSON
path inside the workspace, or `None` to defer to the launch default. Registering
`None` clears the provider. A callback error or invalid supplied path blocks
preparation.

Preset fields use `domino_upd_usd_settings`, `domino_upd_usd_pass`, and
`domino_upd_usd_product` node metadata. **Change…** stores the receiver path as
user data for the current product, or as the node-wide override if no product is
selected. **Use resolved requirements** clears that choice and resumes receiver
resolution. Save the `.hip` file to persist node user data. With no selected
node, the panel remembers the selection only in the current session.

## Effective USD output resolution

| Input | Built-in behavior |
| --- | --- |
| Live LOP | Evaluate `stage(frame=…, apply_viewport_overrides=False, ignore_errors=False)` per frame. USD `timeCodesPerSecond` must match `hou.fps()`. |
| Explicit USD stage file | Open an absolute `.usd`, `.usda`, or `.usdc` with `Usd.Stage.LoadNone`. Evaluate receiver frame numbers as USD time codes. For an existing-USD ROP, select its effective USD file explicitly. |
| USD Render ROP | Match unique labels such as `LOP Path`, `Render Existing File`, `Render Settings`, `Render Pass`, and `Override Output Image`. Evaluate effective settings, pass, and image overrides across the receiver range. Check the LOP source stays stable. |
| Explicit EXR sequence | Expand the specified image sequence for every receiver frame without resolving a USD stage. |

Use one active, defined, concrete `RenderSettings` prim. With no effective
settings selection, a same-stage `RenderPass` can supply the settings through
its forwarded `renderSource`. Explicit effective settings take precedence.
Otherwise use the stage's `renderSettingsPrimPath` metadata. The resolver follows
forwarded `products` relationships and checks stable settings, pass, and complete
product membership across the range, including non-file siblings. Select one
raster EXR product per run. Discovery presents a choice when several products
are listed.

The built-in resolver expands filenames with `hou.text.expandHuskFilePath`.
Render-ordinal tokens need actual render-job context. Unresolved expressions and
unevaluated HScript require an effective adapter mapping. A raw scalar ROP
override with multiple related products is ambiguous even when a product is
selected in the panel. USD export filenames and display destinations are outside
image binding. The resolver supports simple same-stage passes. Studio adapters
are needed for external/custom passes and farm overrides. Pass dependencies are
outside this check's execution scope. [USD resolution specification](../../docs/specifications/houdini-usd-check.md)

Register a trusted studio source with `register_stage_adapter(node_type,
resolver)`, keyed by the Houdini node type name. The callback takes `(node,
hou)` and returns a `UsdSource` with `stage_at_frame` and the source identity,
settings and pass selection, effective override, and filename expander as needed.
Settings, pass, and override values can be callbacks evaluated per frame. The
adapter is responsible for matching the actual render entry point, including
product mapping, external command overrides, and a studio-specific time mapping.
Use it for custom or localized controls, ambiguous labels, or unsupported built-in
source setups.

## Receiver contract, binding, and evidence

Houdini accepts one EXR sequence in a version `0.2` receiver contract, with
nonnegative integer frames through `9999` and four-digit padding. The relative
pattern has one `{frame}` in the filename. The first resolved frame must match
the entire receiver suffix, including subfolders, to derive the delivery root.
Every resolved frame path must then equal the path generated by the contract
under that root. Changes in filename, folder, padding, or stage output identity
block binding. The validator checks actual single-part scanline EXR headers
and any contract-defined artifacts. Receiver criteria come from the contract.
USD render variables and renderer AOV naming inform the render setup.
[Delivery conformance 0.2](../../docs/specifications/delivery-conformance-0.2.md)

Before submission, `GET /api/health` must identify Domino UPD API version 1,
match the canonical workspace fingerprint, and advertise
`usd-product-provenance`. Current services also advertise
`houdini-output-binding` and `receiver-digest-binding`. A workspace fingerprint
is a configuration check.

`POST /api/runs` receives `workspace_path`, workspace-relative `delivery_path`
and `contract_path`, the delivery-relative `output_pattern`,
`requirements_sha256`, and `integration_context`. The service compares the
receiver digest with the exact bytes it parses and checks that declared frame
coverage matches the contract. Then it runs ordinary file and EXR validation.
A changed contract or invalid integration context fails before a run is saved.

The client supplies `host: houdini`, the source kind (`explicit`, `usd_lop`,
`usd_file`, `usd_rop`, or `studio_adapter`), the selected node and stage source,
the settings and product prim paths, an optional pass path, evaluated frame
count, override flag, and SHA-256 of the ordered absolute paths encoded as JSON.
Saved runs, HTML, and evidence ZIP manifests retain this prepared source context.
Treat it as the client's record of its output resolution. Proof of the actual
render invocation or full scene contents requires separate evidence.
[Evidence bundle specification](../../docs/specifications/evidence-bundle-0.1.md)

## Build and verify the runtime ZIP

From the checkout, choose a new archive path:

```powershell
uv run python tools/build_houdini_bundle.py --output artifacts/domino-upd-houdini.zip
uv run python tools/verify_houdini_bundle.py artifacts/domino-upd-houdini.zip
```

The verifier checks exact membership, lengths and SHA-256 values without
extracting or executing the payload. Supply `--sha256` with a trusted expected
archive digest to check the whole ZIP as well. The project checkout supplies
the validation service and demo tools. The M21 bundle includes this technical
guide and the separate user manual; links to shared specifications require a
source checkout.
Manifest integrity does not establish publisher identity. The verifier explicitly
reports that no publisher signature was verified.

## Synthetic rehearsal and native acceptance

In the ordinary Python environment used for the service, install the optional
OpenUSD dependency for tests and demo tooling, then produce a new synthetic
workspace. Houdini's embedded Python uses its existing bindings.

```powershell
uv pip install -r requirements-usd.txt
uv run python tools/generate_usd_demo.py --output artifacts/houdini-usd-demo
uv run python tools/run_usd_demo.py --workspace artifacts/houdini-usd-demo
```

The generator creates EXRs, contracts, and USD files for two products. The run
helper records four checks and exports HTML, evidence ZIPs, a Beauty comparison,
and a summary. Original Beauty fails on frame 1002. Original Utility and both
corrected outputs pass. The helper exercises the resolver and saved-run pipeline
outside Houdini. For the panel rehearsal, start the service and Houdini against
the generated workspace. [Demo walkthrough](INSTALL.md#synthetic-two-product-demonstration)

| Native acceptance area | Owner check using synthetic data |
| --- | --- |
| Launch and panel | Confirm shelf discovery, modeless behavior, node refresh, and both file pickers. |
| Inputs and timing | Check an actual LOP, supported ROP, USD stage file, and explicit EXR sequence. Exercise animated overrides and a rejected FPS mismatch. |
| Products and requirements | Check default and explicit settings, same-stage pass, multiple products, independent contract persistence and reset, and rejected ambiguous overrides. |
| Progress and evidence | Stop between cooks, finish a check, and open the matching saved run. Check both demo versions and export the Beauty comparison. |
| Studio renderer setup | Confirm the effective output names and pass/product mappings for the renderer build and presets intended for use. |

The recorded 191-test run covers synthetic output binding, real OpenUSD schemas,
simulated HOM, saved evidence, and bundle integrity. The owner performs native
acceptance manually. [Acceptance status](../../docs/STATUS.md) · [M19 commands and outcomes](../../milestones/M19-houdini-usd/PROGRESS.md)
