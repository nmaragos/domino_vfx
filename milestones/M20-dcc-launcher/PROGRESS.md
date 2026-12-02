# M20 progress

## 2026-11-30 · Desktop launcher implemented

The Windows launcher discovers standard installations, accepts explicit executable paths, and supplies DCC-specific startup paths. The launcher owns the validation services it starts. Demo mode copies Northline fixtures or generates the USD demo in a fresh workspace. Studio mode accepts a local project, shot, and task catalog or read-only context from the calling pipeline.

### Synthetic checks

Windows, Python 3.11.9 in the existing `.venv`, Tk 8.6, OpenEXR 3.5.4, and OpenUSD 26.11. Six focused tests passed. DCC process creation was simulated. Tests covered numeric executable version discovery, CSV parsing, read-only Studio context, service identity with a simulated health response, and both sets of generated launch settings and fixtures.

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest -v `
  tests.test_dcc_launcher.LauncherTest.test_catalog_validates_and_deduplicates_launch_context `
  tests.test_dcc_launcher.LauncherTest.test_discovery_uses_numeric_versions_in_standard_install_folders `
  tests.test_dcc_launcher.LauncherTest.test_studio_locks_inherited_context_and_passes_each_argument_intact `
  tests.test_dcc_launcher.LauncherTest.test_handoff_checks_supplied_service_identity_before_startup `
  tests.test_dcc_launcher.LauncherTest.test_demo_workspace_and_environment_are_separate_from_studio `
  tests.test_dcc_launcher.LauncherTest.test_houdini_demo_sets_package_and_creates_real_usd_fixtures
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -m domino_upd.dcc_launcher_ui --help
git diff --check
```

The launcher help displayed the Demo and DCC arguments. The Git whitespace check passed with line-ending normalization notices. A check through `uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -` parsed the launcher modules, resolved local guide links, and confirmed in simulated Nuke that the demo command appears only in Demo mode and calls the existing demo helper.

The initial sandboxed `uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests` run encountered loopback socket denial and temporary paths containing characters the existing DCC validators reject. Automatic approval review declined the unrestricted full-suite repeat because its scope exceeded owner-authorized verification. Native launches, end-to-end loopback checks, and desktop acceptance remain pending. The owner can follow the [manual launcher checks](PLAN.md#deliverable-and-acceptance).

## 2026-11-30 · First native demo feedback

The owner reported a blank-script refusal in Nuke, a Houdini shelf parsing error, and a missing `IMGUI_SlapCompOptions.ui` error when switching to Solaris.

The simulated Nuke session reproduced the refusal with a default Viewer. The demo now accepts a blank script with a Viewer and still guards saved scripts and existing comp nodes. Validation against Houdini 22.0.508's installed `houdini/toolbar/shelf.xsd` rejected the original shelf element and passed after changing it to `toolshelf`. Houdini Demo now drops inherited factory install and UI path overrides so the selected Houdini executable can initialize its own paths. The installed build and SideFX shared directory contained no loose copy of `IMGUI_SlapCompOptions.ui`. Native Solaris remains pending. The external USD stage demo can be used from the current desktop layout.

Four targeted synthetic checks passed on Windows in the same Python 3.11.9 and OpenUSD 26.11 environment. The first run reproduced both the Viewer refusal and the inherited Houdini UI overrides. The tests simulated Nuke and Houdini processes.

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest -v `
  tests.test_dcc_launcher.NukeDemoTest `
  tests.test_dcc_launcher.LauncherTest.test_demo_workspace_and_environment_are_separate_from_studio `
  tests.test_dcc_launcher.LauncherTest.test_houdini_demo_sets_package_and_creates_real_usd_fixtures
git diff --check
```

The shelf check used PowerShell's `System.Xml.XmlReader` with schema validation against the locally installed XSD. Git reported only line-ending normalization notices. Native acceptance remains with the owner.
