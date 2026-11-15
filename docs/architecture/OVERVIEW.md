# Architecture overview

The producer supplies a delivery directory. The receiver supplies a versioned contract expressing expectations for that handoff. A validator evaluates local artifacts and returns evidence the receiver can archive or consume in another tool. Identical data and expectations should produce identical evidence on the same filesystem while the inputs are stable.

```mermaid
flowchart LR
    C[Receiver contract JSON] --> P[Contract reader]
    P --> V[Local validator]
    D[Delivery directory] --> V
    V --> R[Versioned JSON report]
```

The contract reader constructs ordered artifact and sequence requirements. The validator checks relative paths and hashes declared file artifacts. For EXR frames, it calls a header inspector that uses the OpenEXR Python bindings. The validator aggregates frame results and the results of declared dependency files. The command line owns argument parsing, exit codes, and JSON serialization. The HTML renderer reads saved JSON evidence and needs no delivery access. The data model and validator are callable from Python without a command-line process.

The [BagIt handoff adapter](../specifications/bagit-handoff-0.1.md) validates package structure and checksums with the upstream library before delegating to the same delivery validator. It uses the bag's `data/` directory as the delivery root and keeps the package outcome alongside the existing delivery report.

The [OpenAssetIO handoff adapter](../specifications/openassetio-handoff-0.1.md) obtains a concrete entity reference and a local delivery root from a synthetic manager in one resolution call. It keeps the lookup evidence alongside the same delivery report, including the digest of the bytes the delivery validator checked.

The [local browser app](../specifications/local-browser-app.md) calls the same validator for a selected delivery directory and either a requirements file or generated requirements. The UI reads and displays saved evidence through the local service. History stays in the chosen workspace, and the validation code stays callable without the application.

For [generated requirements](../specifications/show-profile-requirements.md), the operator chooses a local show profile and supplies the shot and frame range. Preview and validation use the same contract generator. The generated 0.2 contract is stored with the run, and the validator uses its existing contract model.

The [CSV import](../specifications/shot-list-import.md) stores validated shot rows within the workspace. In the imported-shot workflow, both preview and validation resolve the selected row by import ID and shot name. The run retains that source identity alongside the contract.

The [0.2 specification](../specifications/delivery-conformance-0.2.md) defines the EXR profile, dependency links, and report. Version [0.1](../specifications/delivery-conformance-0.1.md) remains available for checksum-only contracts. Nuke and Houdini integrations can later invoke the same checks through adapters. The [research](../research/standards-matrix.md) and [interoperability gaps](../research/interoperability-gaps.md) identify candidate boundaries for those adapters.
