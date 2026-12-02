# ADR-0003: Launcher-agnostic context for Nuke checks

Status: Accepted. The owner selected Write properties and authorized implementation on 2026-11-29.

Date: 2026-11-18; updated 2026-11-29.

## Owner requirements

Revisit the M17 user experience before selecting another milestone. The current
Nuke integration is visually unsatisfactory and requires too many steps.
The intended routine workflow is select a Write node, invoke Check, and see the
result inside Nuke. Detailed reports remain optional.

Requirements overrides belong to individual Write nodes. Normal shot settings
should already be available from launch, with an option to change them and
fallbacks when context is missing. No particular launcher is selected: context
must be launcher agnostic. Studios commonly supply context through environment
variables or node metadata, including custom Read and Write nodes.

## Decision

A context resolver provides one interface to the Nuke check UI. Environment and
node adapters translate their inputs into the same resolved check context.
Studio-specific variable names, metadata layouts, and custom-node behavior stay
inside adapters rather than becoming assumptions in the validator or UI.

Keep shot identity separate from receiver requirements. A project/shot name is
not enough to establish expected frames, handles, channels, or color metadata.
A context source must explicitly supply or resolve the receiver contract.

Identity fields use node metadata before launch environment. Receiver requirements
use an explicit per-Write override, node default contract, requirements provider,
then an explicitly configured environment contract pointer. Missing requirements
are supplied through the per-Write file picker. Invalid context is shown to the
artist rather than silently replaced by a lower source.
The UI shows the effective requirements and their source, supports changing or
clearing the override, and keeps results tied to the inputs actually checked.

The first implementation covers ordinary Write nodes, documented Domino
environment variables and node knobs, and a replaceable adapter interface for
studio conventions. Custom output adapters return a native Write node, with
context and overrides on the outer studio node. Arbitrary custom nodes need an
adapter defining their output.

Use Nuke's native knobs in a Domino UPD tab inside Write properties. Complete
settings permit Check delivery without input or confirmation dialogs. Results
remain in the tab; View full report explicitly opens saved browser evidence.
Expandable context settings contain the per-node override and reset action.
Report links are session-only. Reopening a tab preserves its result; reopening a
script resets it. Changes to known inputs invalidate links, and changes during a
check label its outcome as belonging to previous inputs.

## Constraints and open decisions

Continue with Nuke 17 on Windows, the local validation process, and synthetic
Northline data. No production data or Kitsu/AYON access. No new deadline or
budget has been supplied. Desktop behavior remains subject to owner review.

The owner requires real configured workspaces and receiver contracts to work;
Northline remains synthetic test and demo input, never an implementation default.
The [Nuke specification](../specifications/nuke-check-context.md) defines the
interface. Synthetic automated checks do not establish desktop or studio
deployment acceptance; the owner performs those checks manually.
