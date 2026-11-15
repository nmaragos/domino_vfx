# Domino UPD

Domino Universal Pipeline Descriptor explores how VFX teams can express delivery expectations and verify a handoff across tools. The first deliverable is a local conformance lab with a reproducible synthetic example and a machine-readable report.

## Run the file-integrity demo

From the repository root, use Python 3.11 or newer. Contract 0.1 uses the Python standard library.

```sh
python -m domino_upd validate fixtures/contract.json fixtures/delivery
python -m unittest discover -s tests -v
```

The example should return `pass` and exit 0. The CLI checks each listed file's type and SHA-256 digest. It emits a JSON report on standard output with one evidence record per path.

## Run the OpenEXR demo

Install the optional [EXR dependencies](requirements-exr.txt) in a local virtual environment. Use `python -m pip install -r requirements-exr.txt` in a pip-enabled environment, or `uv pip install -r requirements-exr.txt` in the project's uv environment. Run these commands from the repository root in PowerShell 7 with the environment active.

```powershell
python -m domino_upd validate fixtures/exr/contract.json fixtures/exr/delivery > report.json
python -m domino_upd render-html report.json report.html
python tools/compare_delivery.py
python -m unittest discover -s tests -v
```

Open `report.html` to inspect the three EXR frames and the checksum for their declared dependency. The comparison runner makes temporary copies of the sample delivery and checks how both implementations respond to missing frames, an incorrect width, and a changed dependency. To rebuild the tracked sample locally, run `python tools/generate_exr_fixture.py`.

Without OpenEXR, the CLI can still validate a 0.1 contract and render saved reports. The tests skip cases that need native EXR inspection. The [0.2 specification](docs/specifications/delivery-conformance-0.2.md) defines the synthetic EXR profile and its limits.

## Validation exit codes

| Exit | Meaning |
| --- | --- |
| 0 | All checks passed |
| 1 | At least one check failed |
| 2 | CLI usage, contract, or delivery root error |
| 3 | At least one check needs review and none failed |

See [project status](docs/STATUS.md) for verified progress. The [architecture overview](docs/architecture/OVERVIEW.md) and [standards matrix](docs/research/standards-matrix.md) track design and reuse decisions.
