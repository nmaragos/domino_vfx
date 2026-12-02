# M19 Houdini USD delivery check

Authorized 2026-11-30. The owner requested Houdini implementation in parallel with
other work and explicitly required thorough USD workflow coverage. The first users
are Solaris artists checking existing rendered EXRs and pipeline engineers mapping
studio render entry points to independent receiver contracts.

## First deliverables

1. A shelf/panel check for a selected LOP, explicit USD file, effective supported
   USD Render ROP, or explicitly identified EXR sequence.
2. A composed-USD resolver covering settings, products, same-stage passes,
   frame-dependent output paths and overrides, with ambiguity/errors surfaced.
3. Shared DCC request binding, retained USD provenance, and contract-digest/frame
   coverage guards at the existing service.
4. A synthetic two-product failure/correction demo and runtime bundle.
5. Read-only Nuke release verification developed in parallel.

Success means the synthetic USD workflow produces ordinary saved validation runs
for the exact selected product/contract, preserves evidence through exports, and
does not confuse scene export locations with rendered images. USD edge cases must
be exercised, not silently collapsed to a filename guess.

## Constraints and defaults

The installed Windows Houdini 22.0.508 provides the initial host target; official
Houdini 22 documentation and standalone OpenUSD 26.11 guide the implementation.
The owner authorized routine scope/design decisions. No new budget/deadline was
provided. Use synthetic data for all automated checks and demonstrations. Do not
launch production tracker operations, access production data, or claim native
host acceptance from simulated APIs. The owner performs desktop acceptance.

No automatic rendering, farm submission, custom pass execution, external-pass
composition guessing, or arbitrary render-delegate support is implied. Initial
binding remains one four-digit receiver EXR sequence per saved run. Studios can
register effective source/receiver adapters for their own conventions.

See [specification](../../docs/specifications/houdini-usd-check.md),
[installation and acceptance](../../integrations/houdini/INSTALL.md), and
[progress](PROGRESS.md).
