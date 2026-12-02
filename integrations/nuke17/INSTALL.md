# Install Domino UPD for a Nuke evaluation

The separate [Nuke technical guide](TECHNICAL_GUIDE.md) covers the integration in
detail. Artists and producers should use the [Nuke user manual](USER_MANUAL.md).

This bundle contains the Nuke-side Python integration and reference studio
adapters. It does not contain Nuke, the Domino UPD validation service, receiver
contracts, or render files. Current support is Nuke 17 on Windows with a local
single-user service and literal, single-view, four-digit scanline EXR sequences.
The revised desktop controls await manual acceptance.

## Dedicated configuration

Use a matching current Domino UPD service with `receiver-digest-binding` support.
The current integration submits the prepared receiver's digest so a contract edit
between preparation and validation cannot silently change the criteria. The
optional setup probe checks this capability; older M18 clients remain compatible
with the current service.

1. Extract the bundle into a new dedicated directory. Keep its files together.
2. Your pipeline team starts the Domino UPD service with the chosen workspace and
   port. Use the same values when launching Nuke.
3. Add the extracted directory to the process-local `NUKE_PATH`. Keep any existing
   plug-in paths. Its `menu.py` loads the integration during interactive startup.
4. Open a Write node and select its **Domino UPD** tab. Choose receiver requirements
   with **Change…** if a default was not supplied.

Example launch settings, using paths supplied by your pipeline team:

```powershell
$updPlugin = 'D:\tools\domino-upd-nuke'
$env:NUKE_PATH = if ($env:NUKE_PATH) { "$updPlugin;$env:NUKE_PATH" } else { $updPlugin }
$env:DOMINO_UPD_WORKSPACE = 'D:\show-deliveries'
$env:DOMINO_UPD_PORT = '8765'
& 'C:\Program Files\Nuke17.1v1\Nuke17.1.exe'
```

Use the executable installed on your workstation. `--safe` skips normal startup
customization and is unsuitable for exercising this installation route. For an
isolated safe-mode test, import and call the integration explicitly instead.
These settings apply to the launched process, not the machine's global environment.
Remove the bundle directory from the launch configuration to uninstall it; keep
saved scripts and delivery evidence.

Foundry documents dedicated plug-in directories through `NUKE_PATH` and startup
`menu.py` files in its [Nuke 17.1 installation guide](https://learn.foundry.com/nuke/developers/17.1/pythondevguide/installing_plugins.html).

## Studio naming and receiver mapping

Copy `studio-config.example.json` to a separate studio configuration and set
`DOMINO_UPD_STUDIO_CONFIG` to that file before launching. The example has no
receiver mappings, so it cannot silently select demonstration criteria.

Environment aliases map canonical Domino names to the launcher's names. Node
aliases map canonical identity knobs to studio knobs without changing the nodes.
Explicit canonical values take precedence. Receiver mappings match exact project,
shot and task values and point to workspace-relative contract JSON files. For
example, add a receiver-approved mapping to the `requirements` list:

```json
{"project":"YOUR_SHOW","shot":"YOUR_SHOT","task":"Comp","contract":"contracts/approved-comp.json"}
```

`output_nodes` maps the actual studio node class to its literal internal Write
name, for example `{"StudioOutput":"render_write"}`. The selected node retains
identity and receiver overrides; its underlying Write supplies the image path.
Use **Show check tab on selected output** for a custom node. A studio with different
node behavior can register a Python output resolver instead.

Invalid studio configuration blocks checks and appears inline. Missing exact
receiver mappings leave the configured default or per-Write selection available.
Do not use Write settings to manufacture receiver acceptance criteria.

## Diagnose setup

In Nuke, **Source & receiver → Check setup** checks local configuration and
output binding without running delivery validation or creating evidence.

From the service environment, use the bundled diagnostics module:

```powershell
uv run python D:\tools\domino-upd-nuke\domino_upd_diagnostics.py --workspace D:\show-deliveries --requirements D:\show-deliveries\contracts\approved-comp.json
```

Add `--probe` to request only `GET /api/health` from localhost. It checks service
identity, protocol capability, and workspace fingerprint without listing deliveries
or creating a run. A fingerprint is a configuration comparison, not authentication.
Exit 0 means setup checks passed; exit 1 means attention is needed. A readable
contract still needs full validation when **Check delivery** runs.

## Acceptance before deployment

Use synthetic files first. Verify missing frames, header mismatches, passing
redelivery, offline service, contract overrides/reset, saved-script reload,
changed inputs, and custom-node edits. A passed check establishes only the
receiver's listed technical criteria, not artistic approval or secure transport.

The bundle manifest records file sizes and SHA-256 hashes for inspection and
reproducibility. It is not a signature or proof of sender identity. Obtain the
bundle through your team's trusted release channel.
