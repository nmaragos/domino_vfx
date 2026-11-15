# Domino UPD

Domino Universal Pipeline Descriptor explores how VFX teams can express delivery expectations and verify a handoff across tools. The first deliverable is a local conformance lab with a reproducible synthetic example and a machine-readable report.

## Run the prototype

From the repository root, use Python 3.11 or newer. The prototype and tests use the Python standard library.

```sh
python -m domino_upd validate fixtures/contract.json fixtures/delivery
python -m unittest discover -s tests -v
```

The example should return `pass` and exit 0. The CLI checks each listed file's type and SHA-256 digest. It emits a JSON report on standard output with one evidence record per path.

| Exit | Meaning |
| --- | --- |
| 0 | All checks passed |
| 1 | At least one check failed |
| 2 | CLI usage, contract, or delivery root error |
| 3 | At least one check needs review and none failed |

See the [delivery specification](docs/specifications/delivery-conformance-0.1.md) for the interfaces and limits, and [project status](docs/STATUS.md) for verified progress. The [architecture overview](docs/architecture/OVERVIEW.md) and [standards matrix](docs/research/standards-matrix.md) track design and reuse decisions.
