# M21 progress

## 2026-11-30 · Delivery panel and Copperline review implemented

The shared Qt delivery panel is embedded in Nuke Write properties and used in Houdini's deferred modeless window. It shows frame findings, actual-file observations, and a link to the saved run. The setup controls remain available under **Source & receiver**.

The generated [Copperline workspace](../../artifacts/copperline-visual-demo/README.txt) contains an animated USD assembly, two receiver contracts, two USD delivery bindings, and CPU reference EXRs. The [interactive review](../../artifacts/copperline-review-v1/review.html) was generated from the resulting validator runs and file observations. Original Beauty failed on missing frame 1015. Original Utility failed on the absent B channel in frame 1016. Corrected Beauty and Utility passed. The review folder contains the per-run report HTML and evidence ZIPs, observations, and offscreen captures of the Qt panel.

The [reproduction commands](../../docs/specifications/visual-delivery-review.md#reproduce-the-demo) use synthetic local data. Native Nuke layout and interaction, the Houdini panel in its host, and Solaris/Karma acceptance remain pending. The reference EXRs were produced by the demo's CPU renderer. The captures were made offscreen with PySide6.

## Integrated verification

Environment: Windows PowerShell, project uv Python 3.11 environment, OpenEXR
3.5.4, NumPy 2.4.6, OpenUSD 26.11, PySide6 6.12.0. Qt development tests run
offscreen. Native hosts use their own Qt and USD bindings.

```powershell
$env:TEMP=(Get-Location).Path
$env:TMP=$env:TEMP
$env:QT_QPA_PLATFORM='offscreen'
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -m unittest discover -s tests
```

Observed: **249 tests passed in 37.732 seconds**, including local loopback HTTP,
OpenUSD binding, actual EXR decoding, asynchronous/stale UI evidence, native-entry
dispatch doubles, bundle verification, and launcher context preservation. No
Kitsu, AYON, tracker, production data, or native DCC verification was used.
One integration run initially exposed four package-fixture failures after adding
the new demo helper to the runtime allowlist; adding the helper to that synthetic
fixture resolved them in the final full run.

The additional challenge copies the corrected files and removes R from Beauty
frame 1013, outside either prepared defect. The ordinary validator changes from
pass to a header mismatch at 1013; decoded pixels and SHA-256 change as well.

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/verify_visual_review.py artifacts/copperline-review-v1/review.html
```

Observed in offscreen Chromium: all four delivery/product states render actual
images and file digests; missing 1015 has no image; switching delivery retains
1015 and shows the corrected file; playback advances actual frame observations;
640-pixel compact layout has no horizontal overflow; zero JavaScript errors.
The initial headless D3D context failed; the verifier uses software rendering.
Wide and compact browser captures and the actual Qt widget captures were
visually inspected. [Browser observations](../../artifacts/copperline-review-v1/browser-verification.json)

The source portfolio now leads with the actual Qt review and links to Copperline,
while retaining the earlier browser workflow. Its local Chromium check confirmed
the hero image loaded, the new DCC section exists, and the wide layout has no
horizontal overflow. [Portfolio capture](../../artifacts/portfolio-m21.png)

## Runtime packaging

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/build_nuke_bundle.py --output artifacts/domino-upd-nuke-m21.zip
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/build_houdini_bundle.py --output artifacts/domino-upd-houdini-m21.zip
uv run python tools/verify_nuke_bundle.py artifacts/domino-upd-nuke-m21.zip
uv run python tools/verify_houdini_bundle.py artifacts/domino-upd-houdini-m21.zip
```

Both new ZIPs passed manifest/digest checks and byte-for-byte comparison with
their source payloads. All packaged Python parsed; package JSON parsed; both
Houdini shelf scripts parsed and their tool references resolved. Nuke has 14
payload members and Houdini 11, each plus its manifest. Both include shared Qt
widgets and separate technical/user guides. The Houdini ZIP also includes the
deferred synthetic-scene shelf helper. Older release artifacts were retained.
[Digests and check results](../../artifacts/m21-release-verification.json)

Follow-up UI review corrected the Nuke primary button font and preserves the
Houdini panel's side-by-side evidence/findings arrangement with a 14-pixel
gutter and additional inner spacing. A 300-frame synthetic test confirms the
component replaces buttons with a clickable frame map, keeps all three
missing-frame entries in the scrollable findings list, and supports
finding-to-frame navigation. Opening the generated Copperline scene now reads its
USD timing and applies 24 fps, a restricted 1011–1018 global/playback range, and
frame 1011 in Houdini. Frame stepping updates selection paint in place and uses a
fixed image size hint, preventing the evidence panel from reflowing on each frame.
Updated runtime bundles
`domino-upd-nuke-m21.2.zip` and `domino-upd-houdini-m21.2.zip` passed their own
manifest/SHA-256 verification. `git diff --check` passed with normal Windows newline notices. Relative links
in changed guides were checked locally. Restart the launcher and DCC to load the
new source or install each M21 bundle in a new dedicated directory.

## Native acceptance still required

Use the launcher Demo session. Review Nuke's embedded properties at typical panel
widths and Houdini's shelf window, including receiver selection, asynchronous
checks, frame navigation, saved report, and reopening. In unsaved Houdini,
**Open demo scene** should create a new display Sublayer; select
`/Copperline/Camera` in Scene View and scrub 1011–1018. Verify installed Sublayer
control discovery, viewport behavior, and the separate Karma render products.
These steps are owner-led and have not been claimed as completed.
