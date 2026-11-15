# OpenAssetIO handoff report 0.1

Run `uv run python -m domino_upd validate-asset CONTRACT CATALOG ENTITY_REFERENCE` with the [OpenAssetIO dependency](../../requirements-openassetio.txt) installed. Use a trusted local catalog and delivery tree and an existing UPD [0.1](delivery-conformance-0.1.md) or [0.2](delivery-conformance-0.2.md) contract. The receiver's expectations remain in the UPD contract.

## Local catalog

The host loads a UTF-8 JSON snapshot for the fixture manager. The top-level object has exactly three members. Duplicate members are invalid.

| Member | Value |
| --- | --- |
| `catalog_version` | String `"0.1"`. |
| `current` | One of the version keys. |
| `versions` | Non-empty object mapping IDs of the form `vNNN` to delivery roots relative to the catalog file's directory. Each path follows the 0.1 portable relative path rules and must point to a directory when selected. |

Entity references are `domino://shot/current` or `domino://shot/vNNN`. The fixture manager identifies itself as `org.domino.upd.synthetic` and implements a private trait, `org.domino.upd.delivery`, with `resolvedReference` and `relativeRoot` properties. The host calls OpenAssetIO resolution with read access in a manager-created context. The manager returns the concrete reference and root in one lookup against the loaded snapshot. The private catalog and trait are specific to this pilot. [OpenAssetIO host examples](https://docs.openassetio.org/OpenAssetIO/examples.html) · [Manager interface](https://docs.openassetio.org/OpenAssetIO/classopenassetio_1_1v1_1_1manager_api_1_1_manager_interface.html)

The selected path is checked for directory type, links, and reparse points, then passed to the existing delivery validator. The pilot uses a stable local tree within each run. Connecting a production manager, publishing, sharing state across processes, and protecting against concurrent mutation are outside this profile.

## Report and exits

The JSON report has `asset_handoff_report_version` (string `"0.1"`), `contract_id`, `status`, `resolution`, and `delivery`. The `delivery` object contains the existing validation report and its observed digests for checksum artifacts. The overall status follows the last stage reached, and `delivery` is null when no usable root was resolved.

The resolution evidence includes `status`, `code`, `requested_reference`, `catalog_sha256`, `openassetio_version`, `manager_identifier`, `resolved_reference`, and `delivery_root`. The catalog SHA-256 fingerprints the exact snapshot bytes used to select the version. Manager, version, reference, and root fields are null when unavailable. The observed artifact digest describes bytes read by the delivery validator. A saved report keeps its selected reference and observed digest after `current` changes.

| Resolution code | Status | Meaning |
| --- | --- | --- |
| `resolved` | `pass` | OpenAssetIO resolved a concrete reference and usable local root. |
| `entity_not_found` | `fail` | The requested concrete version is absent from the catalog. |
| `missing`, `wrong_path_type`, `linked_path` | `fail` | The selected root failed a local directory check. |
| `unreadable` | `review` | An OS error prevented inspecting the selected root. |
| `openassetio_unavailable` | `review` | The optional OpenAssetIO dependency could not be imported. |

Exit 0 means resolution and delivery passed, 1 means failure, and 3 means review. An invalid contract, catalog, or reference syntax when the manager is available exits 2 with a diagnostic on standard error and no JSON report.
