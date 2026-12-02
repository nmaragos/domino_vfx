# M17 · Check a selected Nuke Write output

The owner selected **Nuke 17 on Windows** and authorized the first prototype. The first user is a compositing artist checking an existing EXR render against the receiver’s contract. The prototype uses the synthetic Northline rehearsal and one desktop host. The full workflow and exclusions are in the [integration scope](../../docs/dcc-integration-scope.md).

From a Windows test session, select one Write node with a literal four-digit EXR path and choose the Domino UPD check. Confirm the delivery folder and receiver requirements file. Keep the app responsive during validation. Open the saved run in the browser for detailed evidence.

Acceptance covers the missing frame 1018, its passing redelivery, ordinary saved history, selection and path errors, a contract mismatch, and a stopped local service. See the [test instructions](../../integrations/nuke17/README.md).

See [progress](PROGRESS.md) for verification results.

## Native properties revision approved 2026-11-29

The owner chose the Write properties layout after reviewing the visual prototype.
Deliver a native Domino UPD tab with one Check delivery action, inline findings,
optional saved-report navigation, and expandable context/requirements settings.
Use per-Write overrides, node metadata, and launcher environment through the
documented resolver interface; receiver contracts remain independent of working
settings. Provide hooks for studio contract resolution and custom output nodes.

The implementation must accept real configured workspaces and contracts. Use
synthetic data for automated tests and the demo. Do not connect to production or
Kitsu/AYON. Nuke 17 on Windows and the existing output-format restrictions remain;
no new budget or deadline was supplied. The owner authorized routine design
decisions and continuing implementation autonomously.

Acceptance now follows the [revised Nuke guide](../../integrations/nuke17/README.md#manual-acceptance-for-the-revised-tab).
The [technical guide](../../docs/TECHNICAL_GUIDE.md) and
[user manual](../../docs/USER_MANUAL.md) are required deliverables. Original desktop
verification does not establish acceptance of the revised tab.
