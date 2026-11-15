# BagIt handoff report 0.1

Run `uv run python -m domino_upd validate-bag CONTRACT BAG_ROOT` with a UPD [0.1](delivery-conformance-0.1.md) or [0.2](delivery-conformance-0.2.md) contract and an unpacked local BagIt directory.

The browser's **BagIt package** form calls the same validator. It stores the envelope and exact requirements file in the workspace and can download the saved handoff as JSON or HTML. See the [browser walkthrough](../../README.md#check-a-bagit-package-in-the-browser).

## Supported package profile

This pilot uses BagIt 1.0 with a single SHA-256 payload manifest. The pinned Library of Congress `bagit` validator checks the structure and verifies the checksums it reads from the payload manifest and any supported tag manifests. Use a stable tree of trusted local regular files and directories. The pilot rejects links, reparse points, special files, and manifest entries that refer outside the bag. Packages with `fetch.txt`, other BagIt versions, or different manifest profiles require review. [RFC 8493 §3](https://www.rfc-editor.org/rfc/rfc8493.html#section-3) · [Library of Congress validator](https://github.com/LibraryOfCongress/bagit-python/tree/v1.9.0#validation)

## Mapping to the delivery contract

After package validation passes, the adapter runs the delivery validator with `BAG_ROOT/data` as its root. Paths in receiver evidence are relative to that payload root. For example, the bag's `data/images/shot.1001.exr` maps to the receiver path `images/shot.1001.exr`. The receiver contract is a separate input with its own requirements.

The adapter preserves the two results. It records the package format and validator versions, payload manifest names, and the SHA-256 fingerprint of the validated payload manifest. The bag remains the source for individual manifest entries, tag files, and producer-supplied metadata. Sender authentication and tag inventory identification require separate evidence.

## Report and exits

The UTF-8 JSON envelope includes `handoff_report_version` (string `"0.1"`), `contract_id`, `status`, `package`, and `delivery`. The `delivery` field is an unchanged UPD report when the package passes. It is null when package validation fails or needs review. The overall status follows the last stage reached.

The `package` object includes `status`, `code`, `validator_version`, `bagit_version`, `payload_manifests`, `diagnostic`, and `payload_manifest_sha256`. Versions and diagnostics may be null. The manifest list is empty when unavailable. The fingerprint is populated after a successful package check.

| Code | Status | Meaning |
| --- | --- | --- |
| `valid_bag` | `pass` | The package passed the configured BagIt checks. |
| `invalid_bag` | `fail` | The upstream validator rejected the package or encountered malformed metadata. |
| `unsafe_bag_path` | `fail` | A filesystem entry or manifest path is outside the supported local path rules. |
| `unsupported_bag_profile` | `review` | The package uses a profile outside this pilot. |
| `bagit_reader_unavailable` | `review` | The optional BagIt reader could not be imported. |
| `bag_unreadable` | `review` | An operating system error prevented a package check. |

The CLI exits 0 if both checks pass, 1 on failure, 3 for review, or 2 for invalid arguments, contract, or bag root. Exit 2 produces a diagnostic on standard error and no JSON envelope. Render a saved handoff envelope with `uv run python -m domino_upd render-html REPORT OUTPUT`.
