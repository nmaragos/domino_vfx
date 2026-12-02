# Nuke check context and properties tab

Implemented for Nuke 17 on Windows with synthetic automated coverage. Revised
native desktop acceptance remains pending. The original M17 dialog workflow was
verified separately and is superseded by this interface.

## Operator workflow

`install()` adds a Domino UPD tab to existing and newly created native Write nodes.
**Show check tab on selected output** attaches or reveals it for one Write or
registered studio output. **Check delivery** validates the sequence already on
disk in a worker thread. Complete settings require no folder, contract,
confirmation, or browser prompts.

The tab embeds the shared Qt delivery panel through a `PyCustom_Knob`. It displays
shot identity, the active output and receiver, a result, frame navigation, and
frame or supporting-file findings. Selecting a frame reads actual image evidence
through the local service. **Open report** opens the exact saved run.
**Change…** sets the per-node receiver override. **Source & receiver** contains
the resolved paths, refresh/default controls, and setup diagnostics. Compatibility
knobs remain hidden so saved overrides and scripts retain their state. Request
errors appear inline. See [visual delivery review](visual-delivery-review.md).

## Context interface

The [studio onboarding interface](studio-onboarding.md) adds context-name
translation, watched alias knobs, versioned receiver registries, runtime
packaging, and setup diagnostics without changing receiver acceptance semantics.

`domino_upd_context.resolve_context(node, environ, provider=None)` returns
`workspace`, `port`, `project`, `shot`, `task`, `context_source`, `requirements`,
and `requirements_source`. Optional shot identity does not establish acceptance
criteria.

| Input | Node knob | Environment variable |
| --- | --- | --- |
| Workspace | None | `DOMINO_UPD_WORKSPACE`, required |
| Local port | None | `DOMINO_UPD_PORT`, default `8765` |
| Project | `domino_upd_project` | `DOMINO_UPD_PROJECT` |
| Shot | `domino_upd_shot` | `DOMINO_UPD_SHOT` |
| Task | `domino_upd_task` | `DOMINO_UPD_TASK` |
| Explicit receiver override | `domino_upd_requirements` | None |
| Default receiver contract | `domino_upd_default_requirements` | `DOMINO_UPD_REQUIREMENTS` |

For each identity field, a nonempty node value wins over its environment value.
Receiver precedence is override, node default, provider, environment pointer.
Empty defaults are skipped. Invalid supplied values or provider errors block the
check rather than silently falling through. Requirements source values are
`node_override`, `node_default`, `provider`, `environment`, or `None`.

`register_requirements_provider(callable)` installs one resolver receiving a copy
of normalized context and returning an absolute contract JSON path inside the
workspace, or `None` to defer. Registering `None` clears it. Providers must perform
fast local lookups because resolution runs on Nuke's UI thread. Contracts do not
load executable code. No tracker connection or remote discovery is built in.

`register_output_adapter(node_class, resolver)` maps a studio node class to a
callable returning exactly one underlying native Write. Path and frame settings
come from that Write; context and override belong to the outer node. Attach the
tab with the menu or the studio's own node creation integration. Changes to
the inner Write invalidate results on attached outer nodes.

## Validation and lifecycle

Workspace and requirements are absolute local Windows drive paths. Relative
paths, UNC paths, traversal, and contracts outside the workspace are rejected.
The adapter checks physical containment before reading requirements, and the
local service independently enforces its workspace restrictions.

Normalize one literal `####` or `%04d` token to `{frame}` and match the full
receiver-relative pattern against the Write path. Remove only that matched suffix
to derive the delivery root. Mismatches block submission. The receiver must have
one version 0.2 sequence with padding 4. Expected range and image properties come
from that contract. The service verifies pattern binding against the same parsed
contract used for validation.

Submit through `POST /api/runs` with workspace identity, relative delivery and
contract paths, and output pattern. Only one check is active per Nuke session.
Current clients include `requirements_sha256`; the service compares it to the
exact receiver bytes it parses and rejects changes before saving. Legacy
four-field Nuke requests remain accepted. Matching current deployments advertise
`receiver-digest-binding` in service health.
The adapter does not render or rewrite delivery files. Completed pass, fail, and
review outcomes are ordinary saved runs.

Result association includes request inputs, service port, and contract digest.
If inputs change before completion, label the result **Previous inputs** while
retaining its exact report link. Editing known inputs invalidates prior links.
Reopening a tab preserves its result; reopening a script resets session results.
Recheck changed delivery files: evidence describes the earlier check.

Current output support remains literal local four-digit EXRs, one view, proxy
off, and no frame remapping. Dynamic expressions, automatic rendering,
multi-view, deep/multipart EXRs, other platforms, shared remote services, and
Kitsu/AYON connections are outside this implementation. Studio deployment and
custom adapters need owner verification with the intended setup.
