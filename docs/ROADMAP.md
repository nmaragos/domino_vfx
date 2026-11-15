# Roadmap

| Milestone | Deliverable | Gate | State |
| --- | --- | --- | --- |
| M01 · Delivery Conformance Lab | Local, application-independent delivery validation | Demonstrate synthetic EXR delivery, useful evidence, and a comparison with a conventional Python implementation. | Verified on synthetic deliveries. Owner approved proceeding to M02. |
| M02 · Interoperability pilot | Apply BagIt to a synthetic handoff | Prove one source-to-receiver mapping with fixtures, retained provenance, and documented information loss. | Verified locally. Owner approved proceeding to M03. |
| M03 · Platform pilot | Resolve a managed asset with OpenAssetIO and verify the selected delivery | Demonstrate that a second workflow reuses the validator and preserves the resolved version and observed digest. | Verified locally. Owner chose the browser app as the next milestone. |
| M04 · Browser workspace | Run local delivery checks and reopen results in the browser | An operator can choose inputs, inspect passing and failing evidence, and reopen a saved run after restart. | Verified locally. Owner approved moving to generated requirements. |
| M05 · Generated requirements | Generate contracts from saved show rules and shot details | One profile serves two shots with different ranges, and each run retains its exact generated contract. | Verified locally. Owner asked to move on. |
| M06 · Shot data intake | Import local CSV shot lists and populate expected frame ranges | One imported shot record drives the existing preview and validation workflow, with a traceable source. | Verified locally. Ready for owner use. |
| M07 · Batch delivery review | Validate several selected shots and reopen or export their evidence | An operator can complete a mixed batch, stop after the current shot, filter results, and recover the exact requirements for a saved run. | Verified locally. Ready for owner use. |
| M08 · Package review | Check unpacked BagIt packages in the browser | An operator can distinguish package integrity from receiver conformance and export both outcomes together. | Verified locally. Ready for owner use. |
| M09 · Production shot source | Map a production source to the existing shot-data workflow | Use a representative export to prove the mapping and identify which fields define the expected delivery range. | Source and frame fields to select. |
| Publication decision | Decide whether external specification work is justified | Review interoperability results, adopter demand, and maintenance ownership. | Deferred. |

See [status](STATUS.md) for verified work and the [M01 plan](../milestones/M01-delivery-conformance/PLAN.md) for the current milestone.
