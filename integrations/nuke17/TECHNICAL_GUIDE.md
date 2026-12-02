# Domino UPD for Nuke 17 technical guide

For pipeline engineers deploying the Windows integration with a single-user Domino UPD service on the workstation. Use the [Nuke user manual](USER_MANUAL.md) for artist and producer workflows and the [bundle installation guide](INSTALL.md) for a packaged evaluation.

The current implementation uses a native **Domino UPD** tab in Write properties. Desktop verification on Nuke 17.1v1 covered the original M17 dialogs. Native acceptance of the revised tab and studio adapters remains pending. The project recorded 191 passing synthetic tests at M19. [Project status](../../docs/STATUS.md) · [M17 progress](../../milestones/M17-nuke-write-check/PROGRESS.md) · [M19 progress](../../milestones/M19-houdini-usd/PROGRESS.md)

## Components and execution

| Component | Responsibility |
| --- | --- |
| [`menu.py`](menu.py) and [`domino_upd_studio.py`](domino_upd_studio.py) | Bootstrap during interactive startup and install any configured studio name translations, receiver provider, and custom output mappings. |
| [`domino_upd_nuke.py`](domino_upd_nuke.py) | Attach the review tab, read Nuke state, run checks, track the result for each node, and open the exact saved report. |
| [`domino_upd_nuke_ui.py`](domino_upd_nuke_ui.py) and [shared Qt widgets](../shared/domino_upd_widgets.py) | Embed the delivery panel with a Nuke `PyCustom_Knob` and connect it to saved runs and current frame observations. |
| [`domino_upd_context.py`](domino_upd_context.py) | Resolve and validate workspace, port, identity, and receiver inputs. |
| [Shared DCC client](../shared/domino_upd_client.py) | Bind the Write path to receiver requirements, prepare the digest and request, submit to the local service, and format findings. The current ZIP includes this module beside the Nuke adapter. A source checkout supports package imports and a sibling `shared` directory fallback for direct plug-in loading. |
| [Local service](../../domino_upd/local_app.py) | Enforce workspace restrictions, verify the output binding, validate files on disk, and save the run for the browser viewer. |
| [`domino_upd_diagnostics.py`](domino_upd_diagnostics.py) | Check local setup and optionally probe service compatibility. |

Nuke reads knobs and resolves context on its main thread. Preparation reads the receiver JSON, normalizes the literal Write filename, and derives the delivery root by removing the entire matching receiver-relative suffix. For example, `D:\review\deliveries\shot-v003\images\shot.####.exr` and `images/shot.{frame}.exr` bind to `D:\review\deliveries\shot-v003`. Both the existing delivery directory and requirements file must resolve inside the same workspace.

One check can run at a time per Nuke session. A worker handles the HTTP request while the service inspects files. `nuke.executeInMainThread` dispatches completion back to the host. Validation reads rendered output and writes its evidence under `.domino-upd` in the workspace. [Nuke context specification](../../docs/specifications/nuke-check-context.md) · [Browser service specification](../../docs/specifications/local-browser-app.md) · [Visual delivery review](../../docs/specifications/visual-delivery-review.md)

## Deploy a dedicated evaluation

Start the service from the current source checkout in PowerShell. Replace the example workspace with an existing local folder containing the approved receiver contracts and test deliveries. Use the same workspace and port for the service and the Nuke launcher.

```powershell
uv venv --python 3.11
uv pip install -r requirements-exr.txt
uv run python -m domino_upd serve --workspace 'D:\review' --port 8765
```

Keep that terminal open. In a separate PowerShell session, use the path to the extracted bundle, the selected workspace, and your installed Nuke executable in the following launch example. An optional trusted studio configuration can be set with `$env:DOMINO_UPD_STUDIO_CONFIG` before launch.

```powershell
$updPlugin = 'D:\tools\domino-upd-nuke'
$env:NUKE_PATH = if ($env:NUKE_PATH) { "$updPlugin;$env:NUKE_PATH" } else { $updPlugin }
$env:DOMINO_UPD_WORKSPACE = 'D:\review'
$env:DOMINO_UPD_PORT = '8765'
& 'C:\Program Files\Nuke17.1v1\Nuke17.1.exe'
```

This uses the launch process's plug-in path and preserves existing entries. **Domino UPD** appears on existing and newly created native Writes. Select a registered studio output and choose **Domino UPD → Show check tab on selected output** to attach or reveal its tab. Remove the bundle directory from the launch configuration to stop loading the integration. For an isolated safe-mode session, use the explicit Script Editor bootstrap. [Bundle installation](INSTALL.md) · [Source checkout test session](README.md#start-a-test-session)

## Studio context and receiver selection

| Input | Resolution |
| --- | --- |
| Workspace and port | `DOMINO_UPD_WORKSPACE` is required. `DOMINO_UPD_PORT` defaults to `8765`. |
| Project, shot, task | Each field uses its nonempty `domino_upd_project`, `domino_upd_shot`, or `domino_upd_task` knob ahead of its corresponding `DOMINO_UPD_PROJECT`, `DOMINO_UPD_SHOT`, or `DOMINO_UPD_TASK` environment value. Identity is optional and can drive receiver selection. |
| Receiver requirements | `domino_upd_requirements` (per-node override) takes precedence over `domino_upd_default_requirements` (node default), then the registered provider, then `DOMINO_UPD_REQUIREMENTS` (environment pointer). Invalid values and provider errors block the check. |

Copy [`studio-config.example.json`](studio-config.example.json) to a separate studio file and set `DOMINO_UPD_STUDIO_CONFIG` to its path. The example starts with empty receiver and output mappings. The version 1 JSON accepts the following fields in addition to `version`.

| Field | Configure |
| --- | --- |
| `environment_aliases` | Map documented canonical `DOMINO_UPD_*` names to the launcher's variable names. A nonempty canonical value wins. |
| `node_aliases` | Map canonical identity knobs and `domino_upd_default_requirements` to studio knob names. A nonempty canonical knob wins. Aliased knobs are watched for changes. |
| `requirements` | Supply `project`, `shot`, `task`, and `contract` for each receiver assignment. Identity matching is exact and case-sensitive after trimming surrounding whitespace. Use a workspace-relative JSON path such as `contracts/approved-comp.json`. An unmatched identity defers to the configured environment pointer if one exists. |
| `output_nodes` | Map a node class to its literal internal Write name, such as `{"StudioOutput":"render_write"}`. A dotted internal name can address a nested group. The outer node owns context, the override, and the result. The native inner Write provides the file and frame settings. |

The configuration is UTF-8 JSON capped at 1 MiB. Invalid fields, duplicate keys or identities, and unsupported versions block checks and surface a setup message in Nuke. The registry selects receiver-approved requirements by identity. The chosen contract defines the expected frame range, including handles, and the image properties to check. [Studio onboarding specification](../../docs/specifications/studio-onboarding.md) · [Receiver contract 0.2](../../docs/specifications/delivery-conformance-0.2.md)

### Python extension points

`domino_upd_studio.bootstrap()` loads the configured adapters and installs the tab. `domino_upd_nuke.install()` installs the host controls without reading the studio JSON. In a `NUKE_PATH` deployment, import `domino_upd_nuke` by its startup module name when registering hooks. Keep imports consistent with the module loaded by `menu.py` so the hooks and callbacks share their state.

| Hook | Contract |
| --- | --- |
| `register_context_adapter(adapter, watched_knobs=())` | Receive `(node, environment)` as arguments and return `(node_proxy, environment)` for canonical resolution. Watch the alias knobs that affect resolution. Pass `None` to clear the adapter. |
| `register_requirements_provider(provider)` | Receive a copy of normalized context and return an absolute contract JSON path inside the workspace, or `None` to defer. Pass `None` to clear the provider. |
| `register_output_adapter(node_class, resolver)` | Receive the outer node and return one native Write from the resolver. Register one resolver for each supported studio class. Attach the tab with `attach_to_node(node)` or the Domino UPD menu. |

Keep lookups fast and local because they run on Nuke's main thread. Call `refresh_all_contexts()` after changing the active configuration explicitly. [Extension contract](../../docs/specifications/nuke-check-context.md#context-interface)

## Service protocol and saved results

- `POST /api/runs` receives `workspace_path`, workspace-relative `delivery_path` and `contract_path`, and delivery-relative `output_pattern`. Current clients also send `requirements_sha256`, the SHA-256 of the exact receiver bytes prepared by the adapter. The current service checks the digest and output binding against the bytes it parses before saving the run. It also accepts the legacy four-field Nuke request.
- `GET /api/health` identifies `service: domino-upd`, `api_version: 1`, the workspace fingerprint, and available capabilities. Deploy with both `nuke-output-binding` and `receiver-digest-binding`. The fingerprint is the SHA-256 of the resolved, platform case-normalized workspace path encoded as UTF-8.
- Successful requests return a saved run ID and a validation report, including for **Failed** and **Needs review** results. The panel shows frame findings and requests current file observations for selected frames. **Open report** opens `http://127.0.0.1:<port>/?run=<id>` using the port and ID from that completed check.

The session result tracks the submitted binding, service port, and receiver digest. **Refresh selection** and watched input edits clear the old link. If those request inputs differ when a check completes, Nuke labels its result **Previous inputs** and keeps the exact report link. Reopening a tab preserves its result. Reopening the script restores saved overrides and starts with fresh session results. Recheck changes to rendered files or to the contract on disk. [Result lifecycle specification](../../docs/specifications/nuke-check-context.md#validation-and-lifecycle)

## Diagnose a deployment

In Nuke, use **Source & receiver → Check setup** to check local context, the receiver file, and output binding without submitting a run. From the service checkout, replace the example paths with the installed diagnostics script, workspace, and approved requirements file.

```powershell
uv run python 'D:\tools\domino-upd-nuke\domino_upd_diagnostics.py' --workspace 'D:\review' --port 8765 --requirements 'D:\review\contracts\approved-comp.json'
```

The command runs offline by default. Add `--probe` for a three-second localhost health check. Use `--config` when supplying a separate studio file for diagnostics. An explicit `--requirements` value acts as an override for that invocation. The CLI returns named JSON checks and exit `0` if ready or `1` if attention is needed. Use **Check delivery** for the actual validation and saved evidence. [Diagnostics specification](../../docs/specifications/studio-onboarding.md#read-only-diagnostics)

## Build and inspect the release ZIP

From the repository root, choose a new ZIP filename inside the checkout and outside the runtime source directories. The builder publishes only to a new path. Its fixed ordering and ZIP metadata give reproducible bytes for identical source bytes.

```powershell
uv run python tools/build_nuke_bundle.py --output artifacts/domino-upd-nuke-evaluation.zip
uv run python tools/verify_nuke_bundle.py artifacts/domino-upd-nuke-evaluation.zip
```

The release allowlist includes the startup and runtime modules, shared DCC client and Qt widgets, empty-mapping example, installation/readme text, technical guide, and user manual. Private settings, contracts, rendered files, and saved evidence stay outside the bundle. `MANIFEST.json` lists the payload names, sizes, and SHA-256 digests. The verifier checks membership, limits, sizes, and digests without extracting or executing runtime files. Pass `--sha256` with an expected whole-archive digest from your trusted release channel when available. The verifier reports `publisher_signature_verified: false`. [Builder](../../tools/build_nuke_bundle.py) · [Verifier](../../tools/verify_nuke_bundle.py)

## Limits and acceptance

Use a literal absolute Windows drive path with a single `####` or `%04d` token in the EXR filename. Use one version 0.2 contract sequence with four-digit padding, one Nuke view, proxy mode off, and default frame numbering. The validator checks single-part scanline EXR headers. Dynamic path expressions, UNC paths, remapped frames, pixel payload validation, deep or multipart layouts, automatic rendering, and tracker connections are outside the current integration. [Delivery profile](../../docs/specifications/delivery-conformance-0.2.md) · [Nuke scope](../../docs/specifications/nuke-check-context.md)

Use a trusted, stable local workspace and matching localhost service. Workspace path checks and loopback Host and Origin checks enforce the local service boundary. The fingerprint checks configuration alignment. Treat requirements, scripts, reports, and exported evidence as studio data and use your team's approved sharing channel. [Local service scope](../../docs/specifications/local-browser-app.md)

Before accepting a deployment, have the owner exercise the native workflow with synthetic local files in the intended Nuke version and launcher setup.

- Check a missing frame, a header mismatch, and a passing redelivery. Confirm exact saved run links and matching requirements in the browser.
- Exercise a per-node override and reset, saved-script reload, and an inner Write edit on a registered studio output. Confirm each affected result updates or clears as appropriate.
- Try invalid paths, mismatched requirements, proxy mode, and an offline service. Confirm actionable messages and a responsive host. Change the output during a delayed check and confirm the earlier result says **Previous inputs** and opens its own report.

Use the [synthetic demo and native acceptance checklist](README.md#manual-acceptance-for-the-revised-tab) to record the observed outcome for the target deployment.
