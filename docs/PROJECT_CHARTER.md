# Project charter

Domino Universal Pipeline Descriptor (UPD) investigates how a VFX pipeline can describe a delivery, check it independently of the producing application, and leave evidence a recipient can inspect.

| Priority | Goal | Success condition |
| --- | --- | --- |
| 1. Portfolio | Show a credible, reproducible pipeline engineering result | A reviewer can run a documented synthetic handoff, inspect a failure and its evidence, and understand the implementation boundaries. |
| 2. Platform | Grow reusable validation and integration components | A second use case can reuse the contract and reporting boundaries with independently tested integrations. |
| 3. Public standard | Evaluate whether a descriptor merits wider adoption | Real interoperability experience and evidence of external demand support a publication decision. |

Initial users are the project owner, portfolio reviewers, and VFX pipeline engineers evaluating delivery tooling. The first deliverable is the M01 Delivery Conformance Lab, beginning with a versioned contract, artifact representation, evidence format, and reproducible CLI.

Work locally with synthetic data. Favor existing primary standards and record where UPD would need mappings or project-specific policy. Keep validators independent of DCC applications. Defer production assets, tracker integrations, services, databases, and publication until the scope and need are established. Budget, deadline, and target studio or hardware beyond the local development environment remain open.

The [roadmap](ROADMAP.md) defines the milestone order. [ADR-0001](decisions/ADR-0001-implementation-first.md) records how implementation informs the specification.
