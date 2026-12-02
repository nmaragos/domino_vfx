# Evidence bundle 0.1

Houdini saved runs may additionally retain `integration_context` in manifest
inputs: the client-selected settings/product/pass, source kind, evaluated frame
count, receiver association, and output-path fingerprint. The bundled HTML also
shows this recorded source. Delivery report JSON remains the ordinary conformance
report. Source context is client-supplied and is not proof of a render invocation.

Choose **Download evidence ZIP** on a saved browser run. The ZIP is built from the saved result and its recorded inputs. Its contents reflect the run even when the delivery folder or source files have since changed.

| File | Contents |
| --- | --- |
| `report.json` | Saved delivery or BagIt handoff report. |
| `report.html` | Standalone readable rendering of the same saved report. |
| `requirements.json` | Generated requirements or original UTF-8 requirements bytes when the saved run includes a copy. |
| `manifest.json` | Bundle version, run ID, creation time, outcome, recorded inputs, and byte length and SHA-256 of each evidence file. |

The manifest records workspace-relative paths and any saved profile, shot, and CSV source details. The file hashes refer to the uncompressed bytes in the ZIP. Open `report.html` to read the evidence and `manifest.json` to identify the run and its source.

## Verify a received ZIP

Select **Verify evidence ZIP** in the browser header, choose the archive, and select **Verify ZIP**. UPD checks the byte length and SHA-256 of each evidence file against the manifest. The dialog lists files that match, are missing, have changed, or are unreadable. It displays the recorded validation outcome separately. An intact archive can contain a failed validation.

Verification reads the approved archive entries in memory and streams their checksums. It accepts evidence bundles up to 32 MiB compressed and 256 MiB expanded, with a manifest up to 1 MiB. It leaves saved runs untouched. A match establishes consistency with the archive's own manifest. The handoff channel establishes who sent it.
