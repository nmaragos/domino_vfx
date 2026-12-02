# Visual delivery review

The Nuke 17 Write tab and Houdini shelf window use the shared Qt delivery panel. Run **Check delivery** against existing EXRs. Select a frame or a finding to see the corresponding thumbnail and inspection status. **Inspect file details** displays available file observations, including the path, channels, and SHA-256. **Open report** opens the saved run in the local browser app. Expand **Source & receiver** for host setup controls or use **Change…** to choose a receiver contract.

## Saved validation and file observations

Each validation stores the report and bound inputs under a run ID. Selecting a frame requests a current observation of the resolved file. The observation has its own timestamp and, when readable, a file SHA-256. The thumbnail is derived from that file's pixels. Missing files and unavailable previews are shown explicitly. A later observation can reflect file changes after validation. The saved report remains as recorded, and its evidence ZIP does not include the later observation or freeze the source pixels.

## Long sequences

Up to 40 frames appear as labelled frame buttons. Longer deliveries use one compact,
clickable frame map: every position still represents an individual frame, with pass,
failure, and review states visible at a glance. Its adjacent summary gives the total
frame and issue count. Click a mark to inspect that frame, use the previous/next
controls for adjacent frames, or select a readable entry from the scrollable
findings list. This keeps a 100- or 300-frame delivery legible without hiding
missing frames behind pages of tiny buttons.

## Copperline demo

Copperline is an animated industrial pump assembly for frames 1011–1018. Its 768 × 432 floating-point CPU reference EXRs include linear Rec.709 Beauty and a Utility output with encoded world-space normals in RGB and camera-space depth in `Z`. The generator also authors `scene.usda` with geometry, materials, lights, camera animation, and render products. The delivery bindings in `original.usda` and `corrected.usda` resolve the corresponding CPU reference EXRs.

| Receiver product | Original delivery | Corrected delivery |
| --- | --- | --- |
| `/Render/Products/Beauty` | Fails on missing frame 1015 | Passes all eight frames |
| `/Render/Products/Utility` | Fails on missing B channel in frame 1016 | Passes all eight frames |

The offline review switches between versions, products, and frames. It embeds the collected file observations and exposes the per-run HTML reports, evidence ZIPs, and offscreen Qt captures through relative links. Keep the review directory together when sharing. The captures use the runtime widget in PySide6. Native host acceptance requires the installed DCCs.

## Reproduce the demo

From the checkout, use new workspace and review paths. The generated USD uses absolute output paths, so generate the demo at its final location.

```powershell
uv venv --python 3.11
uv pip install -r requirements-exr.txt -r requirements-usd.txt -r requirements-ui-dev.txt
uv run python tools/generate_visual_demo.py --output artifacts/copperline-demo-local
uv run python tools/build_visual_review.py --workspace artifacts/copperline-demo-local --output artifacts/copperline-review-local
```

Open `artifacts/copperline-review-local/review.html`. The build uses the Houdini USD binding code and local saved-run pipeline directly. PySide6 is for offscreen capture. The DCCs use their own Qt bindings.

Use **Play frames** to inspect motion, or select a frame directly. Switching
delivery preserves that frame so a missing or damaged image can be compared with
its corrected file. Product changes select the first readable failing frame.
Reports and findings remain those of the selected saved run during playback.

The optional development check exercises all four states, missing-frame selection,
same-frame comparison, playback, and compact layout in offscreen Qt WebEngine:

```powershell
uv run python tools/verify_visual_review.py artifacts/copperline-review-local/review.html
```

Preview is bounded to 128 MiB per file and 32 million decoded channel samples.
It supports single-part flat scanline EXRs with full-resolution RGB or Y channels;
unsupported previews retain available header evidence and never imply a failed
delivery solely because no thumbnail can be displayed. RGB data is clipped for
inspection; other previews apply only a linear-to-sRGB transfer, without OCIO or
color-space conversion. Use the DCC viewer for color approval.

## Native review

Start Houdini and the matching service using the generated workspace. From **Source & receiver**, set **Source type** to **USD stage file** and browse to `original.usda`. Use `/Render/Settings`, click **Read USD products**, select `/Render/Products/Beauty`, choose `contracts/beauty.json`, and check delivery. Repeat for Utility with `contracts/utility.json`, then switch to `corrected.usda` and check both products with the same contracts. [Houdini installation guide](../../integrations/houdini/INSTALL.md)

For a Nuke check, point a Write at the generated `delivery/images/beauty.####.exr` under the configured workspace and select `contracts/beauty.json`. Repeat with `redelivery/images/beauty.####.exr`. [Nuke installation guide](../../integrations/nuke17/INSTALL.md)

To inspect and render the animated scene, load `scene.usda` with a Solaris Sublayer LOP and use `/Copperline/Camera` and `/Render/Settings`. Native renders use the separate `karma/images` directory. Use the CPU reference contracts for the `delivery` and `redelivery` files. Karma can produce different renderer-specific channel names. Native Solaris and Karma verification remains pending.

In a launcher Demo session, **Domino UPD → Open demo scene** creates a new
Sublayer in `/stage` and displays the synthetic assembly. Start with an unsaved
Houdini scene, then choose `/Copperline/Camera` from the Scene View camera menu.
The action verifies the demo marker and both synthetic receiver IDs, preserves
existing nodes, reads the USD's 24 fps and 1011–1018 frame range, and sets the
Houdini playbar to that timing. It does not render or save. Its HOM setup is covered by doubles;
the installed Sublayer controls and viewport require manual native acceptance.
