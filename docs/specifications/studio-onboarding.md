# Studio onboarding version 1

## Reference configuration

`DOMINO_UPD_STUDIO_CONFIG` names an explicitly trusted local JSON configuration.
The Nuke `menu.py` calls `domino_upd_studio.bootstrap()`. Without configuration,
the base canonical settings still work. Invalid supplied configuration blocks
checks and appears in native properties; it does not silently fall back.

The JSON root has integer `version: 1` and optional `environment_aliases`,
`node_aliases`, `requirements`, and `output_nodes` fields. Unknown and duplicate
keys, duplicate receiver identities, and unsupported versions are errors. Loading
is limited to 1 MiB. The file is data; it cannot load Python code.

| Field | Meaning |
| --- | --- |
| `environment_aliases` | Canonical `DOMINO_UPD_WORKSPACE`, `PORT`, `PROJECT`, `SHOT`, `TASK`, or `REQUIREMENTS` names mapped to studio environment names. Nonempty canonical values take precedence. |
| `node_aliases` | `domino_upd_project`, `domino_upd_shot`, `domino_upd_task`, or `domino_upd_default_requirements` mapped to studio knob names. Nonempty canonical knobs take precedence. Nodes and process environment are not modified by translation. |
| `requirements` | List of entries with `project`, `shot`, `task`, and workspace-relative `contract`. Match the exact case-sensitive identity after trimming surrounding identity whitespace. Contract traversal/absolute paths are rejected. No match returns unresolved, allowing the explicit configured fallback or per-node selection. |
| `output_nodes` | Map a studio node class to a literal internal Write name, optionally dotted for nested groups. Each mapped node must actually resolve to one native Write before checking. |

Environment alias translation reads a snapshot, not a chain of substitutions.
Environment-name lookup is case-insensitive on Windows, matching process-variable
behavior; node knob names remain case-sensitive.
The receiver provider uses normalized context as a key; it never manufactures
criteria from the working frame range. Canonical per-node overrides still take
precedence over node defaults, provider results, and environment contract pointers.

The underlying extension interface is
`register_context_adapter(callable(node, environment) -> (node_proxy, environment), watched_knobs=())`.
The core context resolver still validates translated inputs. Aliased knob edits
invalidate cached evidence through the watched names. Explicit reconfiguration
refreshes contexts and invalidates earlier session results.

## Runtime bundle

`uv run python tools/build_nuke_bundle.py --output artifacts/NEW-NAME.zip` creates
a new archive inside the checkout. It rejects existing targets, source-path
collisions, linked/reparse sources, and unsupported destination paths. It does
not alter a user's Nuke configuration. Extract the archive to a dedicated plug-in
directory and use process-local `NUKE_PATH`; see the bundled installation guide.

The allowlist contains runtime Python, startup code, the empty-mapping example
JSON, and installation/readme text. It excludes private registries, environment
values, delivery files, and test fixtures. `MANIFEST.json` has `bundle_format: 1`
and a `files` array of `name`, `bytes`, and `sha256` entries for each payload file.
ZIP timestamps, permissions, ordering, and storage mode are fixed for reproducible
bytes from identical source bytes. The manifest is not signed and is not evidence
of sender identity. Publishing the final archive is exclusive: existing output
must never be replaced.

## Read-only diagnostics

Native **Check setup** performs offline context, receiver JSON, and output-binding
checks. It creates no saved run and does not replace validation evidence. The CLI
`domino_upd_diagnostics.py` accepts workspace, port, requirements and config
overrides. Default behavior is offline. JSON output contains `ready` plus named
pass/fail setup checks, with exit code 0 for passed setup or 1 for attention.
Readable JSON is not a full receiver conformance guarantee. The explicit CLI
`--requirements` selection takes precedence over the studio registry for that
diagnostic invocation, just as a per-Write override would.

With `--probe`, the CLI sends `GET /api/health` to `127.0.0.1` with a 3-second
timeout. The response identifies `service: domino-upd`, `api_version: 1`,
`capabilities`, and `workspace_fingerprint`. The fingerprint is SHA-256 of the
resolved workspace path normalized by the platform's `os.path.normcase`, UTF-8
encoded. It is a diagnostic comparison, not an authentication token. The endpoint
returns neither the raw workspace path nor delivery listings, and creates no
history. Existing Host and Origin checks apply. Wrong identity, unsupported
capability, timeout, or a different fingerprint fails the probe.

Desktop installation and custom studio adapters remain subject to owner acceptance.

The M19 release tools add read-only Nuke and Houdini ZIP verification without
extraction or execution. Verifiers compare exact archive/manifest membership,
file sizes and digests, enforce archive limits, and optionally compare a trusted
whole-archive SHA-256. They do not verify publisher signatures. The Nuke runtime
now includes a shared DCC client and sends an expected receiver digest; the current
service accepts it while preserving legacy four-field requests.
