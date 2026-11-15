# ADR-0001 · Implementation first

**Status:** Accepted for the project baseline on 2026-11-15

## Context

UPD is a portfolio project first, a modular platform second, and a possible public standard third. Existing technologies already cover parts of transfer, workflow semantics, entity resolution, and color management. We need evidence about the handoff before deciding which interfaces are worth generalizing.

## Decision

Implement one complete receiver-side validation path with synthetic fixtures. Document the contract and evidence it actually produces. Add requirements in working increments and compare the contract-driven approach with a conventional Python implementation on the same fixture set. Use the comparison to decide which rules and integration points merit a shared interface.

The first increment uses standard-library Python and local JSON files. It pairs a required relative path with SHA-256 supplied by the receiver. The evidence report has its own version so readers can distinguish changes to expectations from changes to reporting.

## Consequences

A reviewer can run the first slice without a DCC, tracker, service, or third-party package. Future increments will stress the provisional interfaces with richer artifacts, filesystem variation, and requirement changes. Public compatibility commitments depend on results from those increments.
