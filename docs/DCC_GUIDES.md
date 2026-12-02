# DCC documentation

Each application has a separate manual for artists and producers and a technical
guide for pipeline engineers. Use the manual for daily checks, outcomes, and
troubleshooting. Use the technical guide for installation, studio configuration,
adapter interfaces, deployment, and acceptance.

| Application | User manual | Technical guide |
| --- | --- | --- |
| Nuke | [Nuke user manual](../integrations/nuke17/USER_MANUAL.md) | [Nuke technical guide](../integrations/nuke17/TECHNICAL_GUIDE.md) |
| Houdini | [Houdini user manual](../integrations/houdini/USER_MANUAL.md) | [Houdini technical guide](../integrations/houdini/TECHNICAL_GUIDE.md) |

The [shared user manual](USER_MANUAL.md) covers the browser workspace, batch
review, corrected deliveries, and portable evidence. The [shared technical
guide](TECHNICAL_GUIDE.md) describes the validator, contracts, local service,
saved runs, and evidence formats.

The source documentation describes the current implementation. Previously built
M18/M19 runtime archives keep their original installation documents; these newly
separated guides are provided in the source tree and do not rewrite those archives.

Synthetic data appears only in optional tests and demonstrations. Normal DCC
operation uses configured studio paths, context, and receiver contracts. Native
acceptance of the revised Nuke controls and the Houdini desktop workflow remains
pending; consult [status](STATUS.md) before treating a host or renderer as verified.
