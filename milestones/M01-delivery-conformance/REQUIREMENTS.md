# M01 requirements

| ID | Requirement | Increment |
| --- | --- | --- |
| M01-R01 | Read a versioned receiver contract and reject malformed or unsupported inputs. | File integrity |
| M01-R02 | Represent each required artifact with a relative path and expected SHA-256. Detect missing, altered, wrong-type, and inaccessible artifacts. | File integrity |
| M01-R03 | Emit ordered machine-readable evidence and distinguish pass, fail, and review. Expose outcomes through CLI exit codes. | File integrity |
| M01-R04 | Demonstrate reproducible validation using synthetic fixtures and documented local commands. | File integrity |
| M01-R05 | Validate EXR sequence coverage, dimensions, channels, color metadata, and declared dependencies using synthetic deliveries. | Planned |
| M01-R06 | Render evidence in HTML for a recipient to inspect. | Planned |
| M01-R07 | Evaluate a conventional Python implementation against the same fixtures and representative contract changes. | Planned |

The [0.1 specification](../../docs/specifications/delivery-conformance-0.1.md) defines R01–R03 for the first increment. Full M01 acceptance requires R01–R07, test evidence, and owner review. DCC integrations, production systems, and external conformance certifications are outside milestone acceptance.
