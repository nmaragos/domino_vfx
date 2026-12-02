# Houdini USD delivery checking

## Scope and host interface

The first Houdini slice targets the installed Windows Houdini 22.0.508 interface.
It offers a shelf entry point and modeless Qt panel. The core and USD resolver
import without `hou` or Qt; only native UI/source selection loads host modules.
Standalone OpenUSD is an optional development dependency, not a replacement for
Houdini's bindings. Native desktop and renderer acceptance remain pending.

The panel uses the shared Qt review component with a folded source form,
product selection, frame findings, and current-file image evidence. The optional
demo shelf action opens the synthetic USD assembly without rendering. See
[visual delivery review](visual-delivery-review.md) for display limits,
observation semantics, and the Copperline walkthrough.

`UsdSource` describes a stage-at-frame callback, optional settings selection,
effective output override, filename expander, source kind/label, strict raw-ROP
override behavior, and optional pass selection. Settings, passes and output
overrides can be frame-dependent callbacks. A stage is consumed immediately
before cooking the next frame; mutable LOP stages are not retained as snapshots.

The public `show_panel()` entry point always defers Qt import, widget construction,
selection refresh and display through Houdini's `hdefereval.executeDeferred`.
It does not wait for the UI callback or return a widget to the caller. Repeated
pending requests coalesce; scheduling/construction failures release the pending
state for a retry. Headless sessions are rejected before UI dispatch. Private
widget factories must not be called from the Python Shell.

`register_stage_adapter(node_type, resolver)` supplies an effective source for a
studio render entry point. The adapter owns external command overrides and time
mapping. Built-ins support selected LOP nodes, explicit USD stage files opened
without payload loading, and USD Render controls identified by documented unique
labels. Blank/ambiguous effective sources require explicit selection or an adapter.
The adapter does not invoke renders, pass dependency jobs, publishers, or farms.

## Context and receiver selection

Project/shot/task user data or string parameters precede matching `DOMINO_UPD_*`
environment values. Requirements precedence is panel selection, selected product's
stored override, node override, node default, registered receiver provider, then
`DOMINO_UPD_REQUIREMENTS`. A provider receives a copied context including the USD
product path and returns an absolute receiver JSON path or `None`. Invalid supplied
values and provider failures do not silently fall back.

Overrides saved on a selected node use Houdini user data, not render parameters.
Product overrides are independent entries in a JSON map. File-mode selections
without a selected node are session-only. Resetting a selection resumes resolution.
Optional node metadata presets concrete settings, pass and product choices.

## USD resolution matrix

| Case | Behavior |
| --- | --- |
| Explicit/default settings | Require an active, defined, non-abstract RenderSettings prim, or a valid `renderSettingsPrimPath`. No default is guessed by traversing the stage. |
| Product relationships | Follow forwarded targets; validate every related prim and preserve full membership/type identity, including non-file siblings. |
| Multiple products | Require one explicit product choice per receiver contract. UI discovery has a placeholder rather than silently selecting the first. |
| Raster versus display | Select active raster EXR products; reject chosen non-raster/display/non-EXR or unresolved destinations. |
| Per-frame data | Read product names and effective ROP controls at every inclusive receiver frame; reject changing settings/pass/product membership. |
| Same-stage RenderPass | Resolve forwarded `renderSource` to one Settings prim; explicit effective settings take precedence. External files, custom commands/options and unsupported applied behavior require a studio adapter. |
| Pass dependencies | Do not schedule or traverse input-pass jobs. They may matter to production orchestration; this check describes existing outputs of the selected pass only. |
| Output overrides | Resolve the effective override per frame, including controls blank at the current frame but active later. A raw scalar ROP override is ambiguous with multiple related products. |
| Stage sources | Live LOP uses the frame-specific stage with viewport overrides disabled. Existing USD files require an explicit source path; never interpret USD export paths as image filenames. |
| Timing | Live stage TCPS must equal host FPS. File mode uses receiver integers as USD time codes. Subframes and alternate numbering need explicit studio mapping. |
| Expressions | Use the host husk expander. Reject unresolved syntax, unevaluated HScript, and ordinal-based names lacking render-job context. |

Every effective image path must be absolute and literal. Match the entire receiver
sequence suffix at the first frame to derive the delivery root, then compare every
resolved path to that same root and the contract-generated frame path. Static names,
changed stems, padding, folders, or workspace escapes block submission. The current
DCC binding supports one version 0.2 four-digit sequence per run; a multi-product
delivery produces separate saved runs with their individual receiver contracts.

Preparation is an iterator yielding progress once per frame and a prepared request.
The Qt timer evaluates it on the UI thread. Stop is honored between cooks. HTTP
identity probing and validation execute in a worker, with results returned through
a queue. Rendering is never started. Results identify prepared inputs; scene or
file changes require another check.

## Service contract and evidence

RenderVar/AOV declarations may influence actual EXR channel naming in a renderer-
specific way. This integration does not derive receiver acceptance from
`orderedVars`, nor does it certify the whole USD scene. It resolves effective
image outputs; the validator checks actual EXR channels and metadata against the
independent receiver contract. Source context is deliberately smaller than a
complete render-scene snapshot.

The shared client supports Nuke compatibility functions and generic native-path
binding. Houdini first probes `GET /api/health` for a matching workspace and
`usd-product-provenance`, then submits existing workspace/delivery/contract/pattern
fields plus `requirements_sha256` and `integration_context` to `POST /api/runs`.

Integration context includes `host: houdini`, source kind, node and stage source,
settings and product prim paths, evaluated frame count, SHA-256 of the JSON-encoded
ordered absolute output paths, and whether an override was used. A nonempty pass
path is retained when applicable. Source kinds are `explicit`, `usd_lop`,
`usd_file`, `usd_rop`, and `studio_adapter`.

The service validates metadata shape, concrete USD paths, fingerprints, and frame
coverage, then compares the supplied contract digest with the bytes it actually
parses. A receiver change after preparation fails before a run is saved. The
ordinary validator checks actual delivery files. Source metadata is supplied by
the client; it is not independent proof of the render invocation or stage contents.

Saved records and evidence ZIP manifests retain the source context. Saved-run HTML
and bundled HTML display it with escaped values. Existing report JSON remains the
delivery conformance report. Original Nuke four-field requests remain compatible.
The service exposes `houdini-output-binding` and `usd-product-provenance` health
capabilities; fingerprints compare configuration and do not authenticate a sender.

## Verification and remaining acceptance

Synthetic tests cover real in-memory OpenUSD schemas, time samples, forwarded
products/pass relations, changing membership, ROP controls, exact output binding,
receiver changes, saved evidence, and regression behavior for Nuke. The two-product
USD demo covers failure, independent passing output and corrected redelivery.
Package discovery, native Qt behavior, actual LOP cooking and renderer presets
require owner acceptance. See the [installation guide](../../integrations/houdini/INSTALL.md)
and [primary-source resolution notes](../research/houdini-usd-resolution.md).
