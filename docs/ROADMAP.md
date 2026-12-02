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
| M09 · Shot column mapping | Map a local production-style export to the existing shot-data workflow | An operator can choose the expected frame range columns and trace that choice in saved runs. | Verified locally. Ready for owner use. |
| M10 · Mapping reuse | Reuse compatible CSV column choices across revisions | The operator can review an earlier mapping on a revised file and save a separately traceable import. | Verified locally. Ready for owner use. |
| M11 · Evidence bundle | Download portable evidence from a saved run | The ZIP preserves saved reports, available requirements, source details, and verifiable file hashes. | Verified locally. Ready for owner use. |
| M12 · Evidence verification | Check a received evidence ZIP in the browser | The reader can distinguish archive integrity from the recorded delivery outcome and identify changed or missing files. | Verified locally. Ready for owner use. |
| M13 · Studio rehearsal | Exercise a production-style handoff and corrected redelivery using synthetic files | Start from a shot export, distinguish missing frames from channel mismatches, and confirm both repairs with the original requirements. | Verified locally. Ready for owner use. |
| M14 · Redelivery comparison | Compare two saved delivery runs with the same requirements | Show resolved, remaining, and new issues while preserving both reports. | Verified locally. Ready for owner use. |
| M15 · Comparison export | Download a standalone HTML comparison | Open the summary offline and trace each issue to the two saved runs. | Verified locally. Ready for owner use. |
| M16 · Batch summary | Download one offline summary for the selected shots | Review a completed and stopped batch, including request errors, unstarted shots, and saved run IDs. | Verified locally. Ready for owner use. |
| Local operator pilot | Run the delivery, repair, and evidence workflow in a fresh workspace | Verify that exports open offline and saved results can be reopened after a restart. | Verified with Northline. Owner trial pending. |
| M17 · Nuke Write check | Validate one selected Nuke Write sequence against a receiver contract | Check the Northline failure and repair, then open the exact saved result in the browser. | Original desktop workflow verified. Native Write properties revision implemented with synthetic checks; revised desktop acceptance pending. |
| Publication decision | Decide whether external specification work is justified | Review interoperability results, adopter demand, and maintenance ownership. | Deferred. |

See [status](STATUS.md) for the latest milestone and its verification results.

M20 [Windows DCC launcher](../milestones/M20-dcc-launcher/PLAN.md) provides a
desktop launcher with synthetic demos, local catalog selection, and read-only
context from a calling pipeline. Native acceptance is pending.

M19 [Houdini USD delivery check](../milestones/M19-houdini-usd/PLAN.md) implements
the shelf/panel workflow, composed USD settings/products/passes, exact per-frame
binding and saved source evidence. Standalone OpenUSD and synthetic regression
checks pass; native Houdini and renderer acceptance remain pending.

M18 [Studio onboarding pilot](../milestones/M18-studio-onboarding/PLAN.md) implements
dedicated Nuke configuration, reference studio aliases and receiver mappings,
runtime packaging, and read-only setup diagnostics. Local synthetic verification
and native desktop acceptance are recorded separately. The accompanying Houdini
investigation informed the bounded M19 implementation; native acceptance remains pending.
