# M18 Studio onboarding pilot

The owner authorized multiple implementation increments and research into Houdini
on 2026-11-29. The first users are pipeline engineers configuring a local Nuke
evaluation, followed by artists checking rendered deliveries. The purpose is to
make the integration deployable without tying it to a particular launcher or
studio node convention.

## Deliverables and acceptance

| Increment | Deliverable | Acceptance |
| --- | --- | --- |
| Studio adapters | Versioned JSON for environment/node aliases, exact receiver mappings, and internal Write mappings | Synthetic fixtures prove precedence, separate receiver lookup, independent output resolvers, and invalid configuration blocking checks. |
| Deployment | Deterministic runtime ZIP with an installation guide and checksum manifest | Same source bytes produce identical ZIPs; existing output is preserved; private configuration and render data are excluded. |
| Diagnostics | Offline native/CLI setup checks and optional local identity probe | Offline checks make no network requests. The probe detects a wrong workspace without listing files or creating a saved run. |
| Houdini research | Primary-source comparison of host entry points and existing tools | Distinguish ROP and Solaris outputs, comparable publish/validation tools, and a proposed first adapter without claiming desktop support. |

## Constraints

Continue with Nuke 17 on Windows, one trusted local operator, workspace-bound
receiver contracts, and the existing EXR limits. Use synthetic data only for
automated checks and demonstrations. Do not test against Kitsu/AYON or production
data. The owner performs native desktop and studio acceptance. No additional
budget, deadline, hardware, launcher, or target Houdini renderer was specified.

Keep installation in a dedicated directory; do not change user startup folders
or machine-wide environment settings. Studio configuration is trusted local JSON;
receiver criteria are not derived from launch context or Write settings. Routine
decisions are authorized; remote services, production tracker adapters, render
automation, and an unverified Houdini implementation remain out of this slice.

See [progress](PROGRESS.md), [installation](../../integrations/nuke17/INSTALL.md),
and [Houdini findings](../../docs/research/houdini-integration-options.md).
