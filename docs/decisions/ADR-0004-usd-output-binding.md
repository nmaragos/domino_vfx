# ADR-0004: Bind DCC checks to evaluated USD image products

Status: Accepted for implementation under the owner's autonomous-work authorization.

Date: 2026-11-30.

## Context

Houdini may obtain its output from a composed USD RenderSettings/Product graph,
an effective render-pass selection, and ROP/husk overrides. A scene export path or
one parameter value is insufficient to establish a rendered delivery sequence.
The owner requested thorough USD coverage and continued launcher independence.

## Decision

Extract a host-independent client for shared Nuke/Houdini request binding. Resolve
one explicitly selected raster product across the receiver's whole inclusive
frame range, consuming each cooked stage before the next. Track complete product
membership and settings/pass identity. Bind every effective filename to the same
receiver sequence and derived workspace-contained delivery root.

Keep context, output resolution, receiver acceptance, and local validation
separate. Studio callbacks may supply effective stage/receiver mappings, but do
not manufacture receiver criteria from working settings. Reject ambiguous raw
multi-product overrides, external/custom pass execution, and unknown source/time
mapping rather than treating a likely filename as authoritative.

Submit a receiver digest and evaluated source context. The service verifies the
exact receiver bytes and expected frame coverage before saving results. Retain
client-supplied settings/product/pass identity and output-path fingerprint in
saved records and portable evidence, clearly distinct from independently observed
delivery findings. A source fingerprint is not a render-origin attestation.

## Consequences

This costs more preparation than reading one file parameter, especially for LOP
cooks, but prevents silent checks of another product or receiver range. Preparation
can stop between frames and network validation runs off the host UI thread.
Multiple products require distinct saved checks and contracts. Renderer/studio
features outside the built-in scope require an explicit adapter and acceptance.
Native Houdini/renderer verification remains pending even when real OpenUSD tests
pass. Nuke requests and prior release artifacts remain compatible.
