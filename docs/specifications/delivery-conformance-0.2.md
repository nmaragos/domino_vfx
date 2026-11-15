# Delivery conformance 0.2

This version profiles local, synthetic OpenEXR sequence delivery. The [0.1 specification](delivery-conformance-0.1.md) still applies to 0.1 inputs. Its artifact requirements, file checks, CLI exit codes, and stable local tree assumptions also apply to 0.2.

## Delivery contract

Use a UTF-8 JSON object with exactly `contract_version` (string `"0.2"`), `contract_id`, `artifacts`, and `sequences`. The identifier and artifact entries follow 0.1. The `artifacts` array may be empty. The `sequences` array must contain at least one object. Unknown and duplicate members are invalid.

| Sequence field | Value |
| --- | --- |
| `pattern` | Relative path with exactly one literal `{frame}` in the filename and a case-insensitive `.exr` suffix. Expanded paths follow the 0.1 path restrictions. Patterns must be distinct ignoring ASCII case. |
| `first_frame`, `last_frame` | Inclusive non-negative integer bounds, in ascending order. At most 10,000 frames per sequence. |
| `padding` | Integer 1–8. Both bounds fit within this width. Replace `{frame}` with a zero-padded decimal frame number. |
| `width`, `height` | Positive integer dimensions of the EXR `dataWindow`, calculated as maximum minus minimum plus one on each axis. |
| `channels` | Non-empty array of unique non-empty strings. Compare the exact set of case-sensitive channel names. |
| `color_interop_id` | Required exact match for the string `colorInteropID` EXR header attribute. The value follows the 0.1 identifier syntax. A missing or non-string attribute yields a mismatch. |
| `dependencies` | Array of distinct, exact paths declared in `artifacts`. Each referenced artifact contributes its validation status to this sequence. The array may be empty. |

The [synthetic fixture contract](../../fixtures/exr/contract.json) is a complete example. Extra files and frames are outside the listed requirements. Dependency discovery, dependency content semantics, and color conversion are outside this profile. Dimensions refer to the data window. The validator checks headers of single-part scanline EXRs and leaves pixel payload checks to other checks or tools. Use the prototype on trusted local inputs. [OpenEXR Python module](https://openexr.com/en/latest/python.html) · [OpenEXR standard attributes](https://openexr.com/en/latest/StandardAttributes.html#encoded-image-color-characteristics)

## Report and evidence

The report preserves the 0.1 envelope and artifact evidence, changes both version strings to `"0.2"`, and adds `sequences` in contract order. Each entry contains `pattern`, `status`, `dependencies`, and `frames`. Frame evidence uses ascending frame order and includes `frame`, `path`, `status`, `code`, `expected`, and `observed`. Metadata objects have `width`, `height`, `channels` (sorted), and `color_interop_id`. A missing color attribute has an observed value of null. If the inspector produces no metadata, `observed` is null.

| Frame code | Status | Meaning |
| --- | --- | --- |
| `match` | `pass` | All expected fields match the header. |
| `header_mismatch` | `fail` | At least one expected field differs. |
| `missing`, `linked_path`, `wrong_path_type` | `fail` | A relative path fails the 0.1 file checks. |
| `unreadable` | `review` | An OS error prevents path inspection. |
| `exr_unreadable` | `review` | The EXR reader could not produce a usable header. |
| `exr_reader_unavailable` | `review` | The optional OpenEXR dependency could not be imported. |
| `unsupported_exr` | `review` | Storage falls outside the single-part scanline profile. |

The sequence aggregates its frames and referenced artifact checks. The report aggregates all artifact and sequence statuses. Both use the order fail, review, pass from 0.1. A failed dependency can therefore fail a sequence whose frames all pass. Its detailed checksum evidence is in `artifacts`.

## HTML view

`uv run python -m domino_upd render-html REPORT OUTPUT` accepts saved 0.1 or 0.2 JSON evidence and writes standalone UTF-8 HTML. It displays the report's statuses and evidence. It exits 0 on successful rendering even for a failed delivery, or 2 for invalid input or an output error. Validation exit codes remain independent.
