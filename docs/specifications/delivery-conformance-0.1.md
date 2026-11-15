# Delivery conformance 0.1

This specification describes the implemented local file-integrity increment of the M01 Delivery Conformance Lab. The version strings identify exact formats. A reader encountering an unsupported version must reject it. Future format changes require an explicit version and compatibility decision.

## Delivery contract

The receiver supplies a UTF-8 JSON object with exactly the fields below. Duplicate JSON members and unknown fields are invalid at each level.

| Field | Value |
| --- | --- |
| `contract_version` | String `"0.1"`. |
| `contract_id` | Caller-supplied identifier starting with an ASCII letter or digit. Remaining characters can also include dot, underscore, and hyphen. |
| `artifacts` | Non-empty ordered array of artifact requirements. |

## Artifact requirement

Each array element is an object with exactly two fields.

| Field | Value |
| --- | --- |
| `path` | Required regular file identified relative to the delivery root. Use forward slashes. Each segment starts with an ASCII letter or digit and can also contain dots, underscores, and hyphens. Trailing dots and Windows device names are invalid. Fully qualified paths, traversal, and case-insensitive duplicate paths are invalid. |
| `sha256` | Exactly 64 lowercase hexadecimal characters encoding expected SHA-256 over the file's raw bytes. |

The root is an existing local directory with native filesystem lookup semantics, including case behavior. The validator resolves the supplied root, then checks that each relative intermediate component is a directory and each final component is a regular file. Symbolic links and Windows reparse points below that root fail validation. Files absent from the contract are outside the check. The caller supplies a trusted contract and a stable local delivery tree. Concurrent mutation and hostile filesystem races are outside 0.1.

## Validation report and evidence

A valid request produces one JSON object with fields `report_version` (string `"0.1"`), `contract_version`, `contract_id`, `status`, and `artifacts`. Each evidence object has `path`, `status`, `code`, `expected_sha256`, and `observed_sha256`. Evidence follows contract order. The observed digest is JSON null when the validator did not read the file successfully.

| Code | Status | Meaning |
| --- | --- | --- |
| `match` | `pass` | Complete file read and matching digest. |
| `sha256_mismatch` | `fail` | Complete file read and different digest. |
| `missing` | `fail` | A required path component is absent. |
| `wrong_path_type` | `fail` | A required component has the wrong filesystem type. |
| `linked_path` | `fail` | A relative component is a symbolic link or reparse point. |
| `unreadable` | `review` | An operating system error prevents inspection or reading. |

The overall report uses `fail` if any check failed, `review` if any check needs review and none failed, and `pass` otherwise. Validation exit codes are 1, 3, and 0 respectively. Invalid arguments, malformed contracts and invalid delivery roots exit 2 with a diagnostic on standard error and no report. Reports contain relative paths and hash evidence. There are no timestamps or machine-specific root paths.

The tracked [contract fixture](../../fixtures/contract.json) is a complete example. EXR metadata, image sequences, dependency policies, authenticated provenance, and upstream format conformance are outside this format. Remaining M01 acceptance requirements are in the [milestone requirements](../../milestones/M01-delivery-conformance/REQUIREMENTS.md).
