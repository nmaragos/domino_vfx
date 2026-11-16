# Evidence bundle 0.1

Choose **Download evidence ZIP** on a saved browser run. The ZIP is built from the saved result and its recorded inputs. Its contents reflect the run even when the delivery folder or source files have since changed.

| File | Contents |
| --- | --- |
| `report.json` | Saved delivery or BagIt handoff report. |
| `report.html` | Standalone readable rendering of the same saved report. |
| `requirements.json` | Generated requirements or original UTF-8 requirements bytes when the saved run includes a copy. |
| `manifest.json` | Bundle version, run ID, creation time, outcome, recorded inputs, and byte length and SHA-256 of each evidence file. |

The manifest records workspace-relative paths and any saved profile, shot, and CSV source details. The file hashes refer to the uncompressed bytes in the ZIP. Open `report.html` to read the evidence and `manifest.json` to identify the run and its source.
