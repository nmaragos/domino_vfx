# Domino UPD in Houdini

Artists and producers should use the [Houdini user manual](USER_MANUAL.md).
Pipeline engineers should use the separate [Houdini technical guide](TECHNICAL_GUIDE.md)
for configuration, APIs, source binding, deployment and acceptance.

Use the M21 visual-review bundle or current source. The previous M19 bundle is
superseded for panel launch. Repository-relative references to shared specifications
require a source checkout; the DCC manuals themselves are included in the bundle.

Use **Check delivery** to inspect EXRs that already exist on disk against a
receiver contract. The shelf opens a modeless panel for a selected Solaris/LOP
stage, a USD stage file, a configured USD Render ROP, or an explicit EXR sequence.
It does not start renders or submit farm work.

The runtime bundle contains the host-side client, panel, shelf and package
definition. The local validation service and demo generator come from the source
checkout and are set up separately by the pipeline team.

The implementation targets the documented Houdini 22 interface. Houdini 22.0.508
is installed on the development workstation, but native desktop acceptance is
pending. Synthetic tests exercise real standalone OpenUSD 26.11 and simulated
Houdini APIs. Confirm your studio's exact Houdini build, renderer, presets, and
custom nodes before deployment.

## Pipeline setup

Start the current Domino UPD service with the evaluation workspace and a free
local port. Set the same workspace and port before launching Houdini. In a source
checkout the plug-in root is `integrations/houdini`; in a runtime bundle it is the
extracted directory. Set these process-local launch variables:

```powershell
$env:DOMINO_UPD_HOUDINI = 'D:\tools\domino-upd-houdini'
$updPackages = Join-Path $env:DOMINO_UPD_HOUDINI 'packages'
$env:HOUDINI_PACKAGE_DIR = if ($env:HOUDINI_PACKAGE_DIR) { "$updPackages;$env:HOUDINI_PACKAGE_DIR" } else { $updPackages }
$env:DOMINO_UPD_WORKSPACE = 'D:\show-deliveries'
$env:DOMINO_UPD_PORT = '8767'
```

Then start the installed Houdini executable from that launch environment. The
package appends the module root to `PYTHONPATH` and adds its shelf search path.
Add the **Domino UPD** shelf through Houdini's shelf controls if it is not shown.
These settings do not change the machine environment or user preferences. Remove
this package directory from the launcher to uninstall the integration.

For a temporary source-only session, create a shelf tool with its Script language
set to Python. Put the following bootstrap in that shelf tool and click the tool:

```python
import sys
sys.path.insert(0, r"D:\dev\domino_vfx\integrations\houdini")
import domino_upd_houdini
domino_upd_houdini.show_panel()
```

Replace the path if the checkout is elsewhere. The path addition lasts for that
Houdini session. A bare import works only after this step or when the launch
package has already added the integration directory. The public `show_panel()`
entry point queues construction through `hdefereval.executeDeferred`; it never
constructs Qt widgets in the calling console thread. Do not call the private UI
factory directly from a Python Shell.

SideFX's [Qt cookbook](https://www.sidefx.com/docs/houdini/hom/cb/qt) warns that
creating PySide widgets from a Python shell can fail or crash Houdini. Use the shelf
entry point. An older instruction recommended a direct shell launch; that unsafe
startup path was corrected after the owner's native test.

Source-only imports locate the shared client and Qt widgets in the checkout. The runtime bundle
contains those modules at its root. Houdini supplies its own Qt and
USD bindings; do not install the standalone test bindings into Houdini's Python.

Package behavior follows the [SideFX package documentation](https://www.sidefx.com/docs/houdini/ref/plugins.html).

## Artist workflow

For the animated Copperline scene and image-based review, use the [M21 demo guide](../../docs/specifications/visual-delivery-review.md).

1. Select the final LOP stage or supported USD Render ROP and press **Check
   delivery** on the Domino UPD shelf. Expand **Source & receiver**. For a file, choose **USD stage file** and
   use **Browse…**. For existing images without a stage, choose **Explicit EXR
   sequence** and enter the absolute sequence path.
2. Leave **Render settings** blank to follow the stage or ROP default. Supply one
   concrete settings prim when needed. **Render pass** is optional and refers to
   one same-stage pass. Wildcard selections require a studio adapter.
3. Choose **Read USD products**. A render product is a named output such as Beauty
   or an AOV. If several exist, explicitly choose one; unsupported products are
   marked. A single product can also be checked directly without this discovery
   step. The selected output is checked against one receiver contract at a time.
4. Choose the receiver's JSON, or use the resolved contract supplied at launch or
   by the studio. A file selected with **Change…** is remembered per product on
   the selected node. For standalone USD files it is remembered in the panel's
   current session. **Use resolved requirements** clears that selection.
5. Press **Check delivery**. Preparation resolves every receiver frame and can be
   stopped between frames. File validation then runs through the local service.
   Read the outcome and findings in the panel. **Open report** opens the
   exact saved run for evidence export or comparison.

Preparation may cook the selected LOP stage; use trusted test or studio stages.
One expensive stage cook can take time. Stopping preparation does not interrupt a
cook already in progress. Once validation is submitted, its saved result arrives
normally. Results describe the prepared output; recheck after scene or file edits.

## USD output rules

- Resolve settings from a concrete selection, the USD Render ROP controls, a
  same-stage RenderPass, or stage `renderSettingsPrimPath` metadata. Explicit
  effective settings take precedence over a pass's `renderSource`.
- Follow forwarded product relationships and inspect active, concrete raster EXR
  products. Non-raster files, display destinations such as MPlay, and missing
  product names are not image deliveries.
- Resolve authored product names and ROP output overrides at every receiver frame.
  Use Houdini's `hou.text.expandHuskFilePath` for filename expansion. Unresolved
  expressions and render-ordinal tokens require a studio adapter.
- Check the full filename, directory, padding, settings identity, pass identity,
  and complete product membership across the range. A changing stem, static
  filename reused for multiple frames, or ambiguous scalar override is rejected.
- A raw ROP override with multiple products requires an adapter proving which
  output belongs to the selected product. Choosing a product in the panel alone
  does not prove how the render invocation assigned that override.
- External/custom RenderPass execution, multiple settings patterns, changing LOP
  sources, render-farm command overrides, deep/multipart EXRs, and subframe or
  non-four-digit receiver sequences are outside the built-in path resolver.
  These cases stop with an explanation rather than choosing an output silently.

Live LOP reading requires USD timeCodesPerSecond to match Houdini FPS. File mode
interprets receiver frame numbers as USD time codes. Studios needing another time
mapping must provide an explicit stage adapter. Existing-USD ROP jobs require the
effective stage file to be selected explicitly; a USD export filename is not an
image output. The current client supports local native paths; UNC delivery paths
and remote/shared service deployment are outside this pilot.

See [USD Render ROP](https://www.sidefx.com/docs/houdini/nodes/out/usdrender.html)
and [husk](https://www.sidefx.com/docs/houdini/ref/utils/husk.html) for the render
controls whose effective values an adapter must respect.

## Studio context and adapters

`DOMINO_UPD_PROJECT`, `DOMINO_UPD_SHOT`, and `DOMINO_UPD_TASK` supply optional shot
identity. Corresponding `domino_upd_project`, `domino_upd_shot`, and
`domino_upd_task` node user data or string parameters take precedence.
`DOMINO_UPD_REQUIREMENTS` can name a default receiver contract. Per-product/node
overrides and the receiver resolver take precedence. Launch context does not
define acceptance criteria.

Studio metadata can declare `domino_upd_usd_settings`, `domino_upd_usd_pass`, and
`domino_upd_usd_product` to preset the panel's selections. Product receiver
overrides are stored in `domino_upd_product_requirements` as a JSON mapping from
prim path to contract path; ordinary node overrides use `domino_upd_requirements`.
Contracts must be absolute JSON paths physically inside the service workspace.

Trusted startup code can register:

```python
import domino_upd_houdini as upd

# Resolver receives project/shot/task, workspace, port, and usd_product.
# Return an absolute receiver JSON path or None to leave selection unresolved.
upd.register_requirements_provider(studio_receiver_lookup)

# Resolver receives (selected_node, hou), returning upd.UsdSource.
# It must account for the effective render entry point and external overrides.
upd.register_stage_adapter('your_studio_node_type', studio_usd_source)
```

Provider errors block checks. No acceptance rules or output parameter names are
guessed for unknown studio nodes. The built-in USD Render bridge finds unique
documented parameter labels rather than assuming internal parameter names; use a
studio adapter for different/localized controls.

## Synthetic two-product demonstration

From the repository's ordinary Python environment:

```powershell
uv pip install -r requirements-usd.txt
uv run python tools/generate_usd_demo.py --output artifacts/houdini-usd-demo
uv run python -m domino_upd serve --workspace artifacts/houdini-usd-demo --port 8767
```

Use that generated directory as `DOMINO_UPD_WORKSPACE` in the Houdini launcher.
In the panel choose **USD stage file**, then `original.usda` in the demo workspace.
Read its products. Beauty with `contracts/beauty.json` fails on frame 1002; Utility
with `contracts/utility.json` passes. Open `corrected.usda` and check the same
products with the same contracts: both pass. Compare Beauty's saved checks in the
browser. The sample stages describe existing synthetic EXRs; they contain no
camera or render-ready scene and should not be rendered.

## Manual desktop acceptance

M21 also supplies **Open demo scene** for launcher Demo mode. In an unsaved scene,
the tool creates a new `/stage` Sublayer from the generated `scene.usda`. Select
`/Copperline/Camera` in the Scene View. Deselect the node before returning to the
preset CPU reference check. The scene action is deferred to Houdini's main loop;
native Sublayer parameter discovery and viewport behavior remain pending.

Confirm shelf/package discovery, product selection, per-product contract memory,
file browsing, preparation progress/stop, and exact saved-report navigation.
Exercise one real test LOP and one supported ROP, stage-default and explicit
settings, same-stage passes, animated overrides, incompatible frame rates, and
unsupported product/override cases. Use synthetic data throughout acceptance.
No Houdini desktop behavior or renderer-specific preset is yet marked verified.
