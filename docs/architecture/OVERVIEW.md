# Architecture overview

The producer supplies a delivery directory. The receiver supplies a versioned contract expressing expectations for that handoff. A validator evaluates local artifacts and returns evidence the receiver can archive or consume in another tool. Identical data and expectations should produce identical evidence on the same filesystem while the inputs are stable.

```mermaid
flowchart LR
    C[Receiver contract JSON] --> P[Contract reader]
    P --> V[Local validator]
    D[Delivery directory] --> V
    V --> R[Versioned JSON report]
```

The contract reader constructs an ordered collection of artifact requirements. The validator checks paths and hashes bytes. The command line handles argument parsing, exit codes, and JSON serialization. The data model and validator are callable from Python without a command-line process.

The [0.1 specification](../specifications/delivery-conformance-0.1.md) defines the current receiver contract, artifact requirements, and evidence. Frame ranges, EXR inspection, dependency resolution, and human-readable rendering are subsequent M01 increments. Nuke and Houdini integrations can later invoke the same checks through adapters. The [research](../research/standards-matrix.md) and [interoperability gaps](../research/interoperability-gaps.md) identify candidate boundaries for those adapters.
