# Domino UPD technical guide

Domino UPD validates a local VFX delivery against a versioned receiver contract. Use this guide to install, operate, or integrate the validator. For the artist and producer workflows, see the [user manual](USER_MANUAL.md).

## Architecture

```mermaid
flowchart LR
    B[Browser] --> A[Local HTTP service]
    N[Nuke Write properties] --> A
    H[Houdini USD product check] --> A
    C[Command line] --> V[Delivery validator]
    A --> V
    R[Receiver contract] --> V
    D[Delivery files] --> V
    A --> H[Workspace history and exports]
```

| Component | Responsibility |
| --- | --- |
| `delivery.py` and `exr.py` | Parse a receiver contract and produce versioned JSON evidence from local files and supported OpenEXR headers. The validator is callable from Python. |
| `__main__.py` and `html_report.py` | Expose command-line validation and render saved JSON as standalone HTML. The renderer reads the report and can operate offline. |
| `local_app.py`, `run_workspace.py`, and `web/` | Serve the local browser UI, select workspace files, generate requirements, save completed checks, and retrieve evidence for review and export. |
| `bag_handoff.py`, `asset_handoff.py`, and `openassetio_bridge.py` | Check package integrity or resolve a concrete asset version before calling the delivery validator. |
| `show_requirements.py` and `shot_lists.py` | Generate a receiver contract from show rules and shot details. Preserve the source of imported shot data. |
| `run_comparison.py`, `run_evidence.py`, and `evidence_verification.py` | Compare compatible saved checks, package their evidence, and verify received evidence bundles. |
| `integrations/nuke17/` | Resolve launcher and node context, bind a rendered Write sequence to a receiver contract, and display the local service's result in Nuke. |
| `integrations/shared/` and `integrations/houdini/` | Share DCC request binding and resolve effective Solaris settings/products/passes into exact receiver-frame image paths. |

For format and module boundaries, see the [architecture overview](architecture/OVERVIEW.md) and [local browser specification](specifications/local-browser-app.md).

## Install and run

Run from the repository root. Create the Python 3.11 environment once, then install the dependencies for the formats you check.

```powershell
uv venv --python 3.11
uv pip install -r requirements-exr.txt
uv run python -m domino_upd serve --workspace .
```

The browser app listens on `127.0.0.1:8765` by default. Pass `--workspace` with an existing directory to give a delivery its own selections and saved history. Pass `--port` to use another free local port, and use that port in the browser and Nuke launcher configuration. Stop the service with Ctrl+C. Open its [default local address](http://127.0.0.1:8765).

Install BagIt or OpenAssetIO support as needed in the same environment. Contract 0.1 file checks and JSON-to-HTML rendering use the Python standard library.

```powershell
uv pip install -r requirements-bagit.txt
uv pip install -r requirements-openassetio.txt
```

The following commands use the repository's synthetic fixtures. The file check passes. The sample BagIt payload is missing an expected frame. In the OpenAssetIO catalog shown here, `current` resolves to v002 and fails, while explicit v001 passes.

```powershell
uv run python -m domino_upd validate fixtures/contract.json fixtures/delivery
uv run python -m domino_upd validate-bag fixtures/exr/contract.json fixtures/bagit/missing-frame
uv run python -m domino_upd validate-asset fixtures/openassetio/contract.json fixtures/openassetio/catalog-v002.json domino://shot/current
uv run python -m domino_upd validate-asset fixtures/openassetio/contract.json fixtures/openassetio/catalog-v002.json domino://shot/v001
```

Use `uv run python -m domino_upd render-html REPORT OUTPUT` to produce standalone HTML from a saved JSON validation report. On the validation commands, exit `0` means passed, `1` failed, `2` indicates an input or usage error, and `3` means needs review. Rendering has its own exit outcome. See the [setup and demos in the README](../README.md).

## Receiver contracts and inputs

| Contract | Checks and evidence |
| --- | --- |
| 0.1 | Each listed artifact must be a regular file with the expected SHA-256 digest. Evidence identifies the path, expected and observed digests, and outcome. |
| 0.2 | Adds inclusive EXR sequence ranges, filename padding, data-window dimensions, exact channel names, and a `colorInteropID` header value. A sequence can require checksum-checked dependency files. Frame evidence records the expected and observed metadata. |

Contracts are UTF-8 JSON with an explicit version and identifier. Use forward-slash paths relative to the delivery root. The parser rejects unknown and duplicate members and unsupported versions. Sequence checks inspect single-part scanline headers. Pixel contents and additional files beyond the contract require separate checks. A failed check takes precedence in the overall result, followed by checks that need review. [Contract 0.1](specifications/delivery-conformance-0.1.md) · [Contract 0.2](specifications/delivery-conformance-0.2.md)

**New delivery** combines a saved show profile with a shot name and inclusive frame range to generate a 0.2 contract. The profile supplies the filename pattern, padding, dimensions, channels, and color ID. The preview and run use the same generator. The preview counts expected paths, while the run inspects their headers. Use **Requirements file** for a receiver-supplied contract, including any dependency rules. [Show profiles](specifications/show-profile-requirements.md)

CSV import accepts UTF-8 shot lists. Default columns are `shot`, `first_frame`, and `last_frame`. An export with other or extra headings uses the mapping dialog. Earlier compatible mappings can fill the three choices for a revised export. Import saves a new version with its own ID and file fingerprint. Preview and validation use the stored row identified by the import ID and shot. Batch validation sends one request at a time for the selected shots with one shared profile and delivery folder. Stopping finishes the active request. Every saved check has its own run ID. [CSV format and limits](specifications/shot-list-import.md) · [Batch behavior](specifications/local-browser-app.md#batch-validation)

## Package and version resolution

**BagIt.** Use an unpacked local BagIt 1.0 bag with the supported SHA-256 manifest profile and a separate receiver contract. The package stage checks the structure and manifest digests. When it passes, the delivery stage uses `data/` as the delivery root. The handoff report preserves both outcomes, including the package validator version and, after a successful package check, the manifest fingerprint. The original bag retains its individual manifest entries and producer metadata. [BagIt handoff specification](specifications/bagit-handoff-0.1.md)

**OpenAssetIO.** The CLI pilot uses a trusted local catalog and a synthetic read-only manager. Each resolution provides the selected concrete entity reference and local root together. The report captures the requested and resolved reference, manager identity, catalog SHA-256, and the delivery evidence. Keep the catalog snapshot and concrete reference to replay a selection after `current` changes. The catalog schema and trait belong to the pilot. A production manager and publishing workflow would require a separate integration. [OpenAssetIO handoff specification](specifications/openassetio-handoff-0.1.md)

## Saved runs and evidence

The browser service saves a JSON record per completed check under `.domino-upd` in the workspace. The record includes the run ID, creation time, input paths, and report. New runs keep the exact generated contract or selected requirements bytes. CSV runs also retain the import ID, source filename, file fingerprint, selected row, and available column mapping. Older requirements-file records may have only the source path. The service writes records through a temporary file before making them visible in history. [Saved run format and behavior](specifications/local-browser-app.md#saved-runs)

| Output | What it preserves |
| --- | --- |
| Saved report JSON and HTML | Evidence from one completed check. The HTML can be opened offline. |
| Comparison HTML | Two compatible saved delivery runs, their outcomes and run IDs, and the resolved, remaining, and new issues. Compatibility requires matching saved requirements and check identities. |
| Batch summary HTML | One row for each selected shot, including saved run IDs, request errors, and unstarted shots. Download it from the completed or stopped batch dialog before closing it. |
| Evidence ZIP | `report.json`, `report.html`, `manifest.json`, and `requirements.json` when available. The manifest records source details, byte lengths, and SHA-256 digests. |

Evidence ZIP verification compares the archived files with the archive's own manifest and displays the recorded validation outcome. Sender identity comes from the handoff channel. To inspect the current delivery files, run validation again. **Load run inputs** restores the form from a saved check. A requirements-file rerun reads from the selected path, so confirm that the contract still matches the original saved bytes before comparing. [Evidence bundle specification](specifications/evidence-bundle-0.1.md)

## DCC documentation

Use the dedicated guides for host-specific installation, configuration and operation.
The sections above describe the shared validator, local service and browser workspace.

| Application | Technical guide | Artist and producer manual |
| --- | --- | --- |
| Nuke | [Nuke technical guide](../integrations/nuke17/TECHNICAL_GUIDE.md) | [Nuke user manual](../integrations/nuke17/USER_MANUAL.md) |
| Houdini | [Houdini technical guide](../integrations/houdini/TECHNICAL_GUIDE.md) | [Houdini user manual](../integrations/houdini/USER_MANUAL.md) |

## Local trust boundary

For dedicated Nuke startup deployment, versioned studio naming/contract mappings,
reproducible runtime bundles, and read-only diagnostics, see the
[studio onboarding specification](specifications/studio-onboarding.md) and
[installation guide](../integrations/nuke17/INSTALL.md). Native **Check setup**
does not validate a delivery. The diagnostics CLI defaults to offline checks;
`--probe` checks only the local service identity and workspace fingerprint.
The fingerprint is not authentication. Registry JSON is trusted studio
configuration, while all resolved receiver files remain workspace-bound.

The [Houdini investigation](research/houdini-integration-options.md) compares shelf,
panel, ROP, Solaris, and existing publish/validation tools against primary sources.
Its proposed first adapter informed M19. Standalone USD and synthetic tests pass;
native Houdini and renderer verification remain pending.

Operate the loopback service as one user against a trusted and stable local workspace. The browser and Nuke use the same service and workspace. The service restricts workspace traversal and excludes nested links and reparse points. Separate users, remote access, or concurrent changes to a delivery require a different deployment and verification plan. The current project workflows use local data and synthetic fixtures. Kitsu and AYON integration and production verification are outside this implementation. [Local workspace constraints](specifications/local-browser-app.md#workspace) · [DCC integration scope](dcc-integration-scope.md)
