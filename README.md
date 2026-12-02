# Domino UPD

Domino Universal Pipeline Descriptor checks VFX deliveries against a receiver's requirements. The local browser app lets you run a check, see what passed or failed, and return to saved results.

## Set up with uv

Run commands from the repository root. On first setup, create the project's Python 3.11 environment with `uv`.

```sh
uv venv --python 3.11
```

## Launch Nuke or Houdini on Windows

Use the [desktop DCC launcher](docs/specifications/dcc-launcher.md) to open an installed Nuke 17 or Houdini in a synthetic demo or a configured local workspace.

The [Copperline visual review](artifacts/copperline-review-v1/review.html) shows actual EXR imagery, original and corrected deliveries, frame findings, and downloadable evidence. Use [the reproduction guide](docs/specifications/visual-delivery-review.md) to generate it locally. Its images are CPU reference renders; native DCC and Karma acceptance is separate.

## Open Domino UPD

```powershell
uv pip install -r requirements-exr.txt
uv run python -m domino_upd serve --workspace .
```

Open [Domino UPD](http://127.0.0.1:8765) while the command is running. Choose **Load sample** to fill the sample shot and preview its checks, then choose **Run validation**. Open the result under **Saved runs** and expand **View saved requirements** to see the exact contract used.

For your own deliveries, use **New profile** to save a show's EXR rules. On **New delivery**, select the profile, enter the shot and first and last frames, choose the delivery folder, and select **Preview checks** before running. If your team already has a UPD contract on disk, choose **Requirements file**.

The preview counts expected frame files in the selected folder and shows examples of any missing paths. If you change the folder after previewing, UPD refreshes the count. **Run validation** checks the EXR headers and saves the result.

To correct a failed delivery, open it under **Saved runs** and choose **Load run inputs**. Review or change the delivery folder, then run validation again. For generated requirements, preview the checks before running.

Search **Saved runs** by shot or delivery and filter by outcome. Open a result to download an HTML report or its JSON evidence. **View saved requirements** has the generated contract or the original requirements file saved with a new run.

Use **Download evidence ZIP** to keep the reports, saved requirements, and a manifest of inputs and file checksums together. See the [bundle contents](docs/specifications/evidence-bundle-0.1.md).

Use **Verify evidence ZIP** in the app header to check a ZIP you receive. UPD shows which files match the manifest, alongside the recorded delivery outcome.

The requirements file and delivery stay on your machine. Results are saved under `.domino-upd` in the chosen workspace, so start the app with the same workspace to see its history. Use Ctrl+C in the terminal to stop the app. See the [browser workflow](docs/specifications/local-browser-app.md) for workspace and history details.

### Try a studio handoff

Use the [local operator pilot checklist](docs/local-pilot.md) for an isolated workspace and review steps.

Select **Load studio rehearsal**, then **Validate multiple shots → Select all → Start validation**. This loads Northline, a fictional three-shot handoff with two handle frames at each end. The batch includes a complete shot, a missing tail frame, and an EXR missing its blue channel. Reopen either failed run and choose **Load run inputs**. Browse to `fixtures/rehearsal/redelivery`, preview the checks, and run again. In the passing result, choose **Compare with earlier run** and select the original failure. See [the rehearsal guide](milestones/M13-studio-rehearsal/PLAN.md) for the ranges and expected results.

Choose **Download comparison HTML** to share the two run outcomes and the list of resolved, remaining, and new issues. The recipient can open the file in a browser offline.

### Check a BagIt package in the browser

Install the local BagIt validator in the same `uv` environment as the app.

```powershell
uv pip install -r requirements-bagit.txt
```

In the app, choose **BagIt package**, then **Load sample** and **Run validation**. The sample passes package integrity and reports missing frame 1002 under delivery validation. To check your own package, select your requirements file and the unpacked folder that contains `bagit.txt` and `data/`. Both outcomes are saved together and can be downloaded as HTML or JSON.

### Pick a shot from a CSV

Choose **Load sample**, then **Import shot list CSV**. Open the bundled [shots.csv](fixtures/shots.csv) from the `fixtures` folder. Choose **shot** from the list. UPD fills frames 1001–1003. Choose **Preview checks**, then **Run validation**.

For the second sample, choose **shot_020** and keep the same delivery folder. Its imported range is 1010–1011. Preview and run again. Each result shows the imported filename and range under **Saved runs**. Expand **View shot list source** for the import ID and file fingerprint. The [shot list format](docs/specifications/shot-list-import.md) describes how to prepare your own CSV.

To try a CSV with different column names, import [shots-export.csv](fixtures/shots-export.csv). In **Choose CSV columns**, select **Shot Name**, **Delivery In**, and **Delivery Out** for the three fields. The sample also has cut-range columns so you can see the values before choosing which range to check.

When a revised export arrives, use **Reuse mapping** in the column dialog to fill in compatible column choices from an earlier import. Review the current sample rows and click **Import shot list** to save the new version.

### Check multiple shots together

With the shot list, show profile, and delivery folder selected, choose **Validate multiple shots**. Select the shots that use that folder, then choose **Start validation**. To stop, choose **Stop after current shot**. Open an individual result from the batch or find it later in **Saved runs**.

Choose **Download batch summary** when the batch finishes or stops. The HTML opens offline and includes the outcomes, saved run IDs, request errors, and any selected shots that were left unstarted.

### Reuse the sample profile for a second shot

After running the sample, keep **Sample EXR profile** and the same delivery folder. Enter shot `shot_020`, first frame `1010`, and last frame `1011`. Preview and run. Both results should pass. Open each saved result to compare its requirements. These generated requirements cover frame coverage and EXR headers. The [show profiles specification](docs/specifications/show-profile-requirements.md) defines the fields and generated contract.

## Run the file-integrity demo

Contract 0.1 uses the Python standard library.

```sh
uv run python -m domino_upd validate fixtures/contract.json fixtures/delivery
uv run python -m unittest discover -s tests -v
```

The example should return `pass` and exit 0. The CLI checks each listed file's type and SHA-256 digest. It emits a JSON report on standard output with one evidence record per path.

## Run the OpenEXR demo

Install the optional [EXR dependencies](requirements-exr.txt) into the project's `.venv`. The redirection example uses PowerShell 7.

```powershell
uv pip install -r requirements-exr.txt
uv run python -m domino_upd validate fixtures/exr/contract.json fixtures/exr/delivery > report.json
uv run python -m domino_upd render-html report.json report.html
uv run python tools/compare_delivery.py
uv run python -m unittest discover -s tests -v
```

Open `report.html` to inspect the three EXR frames and the checksum for their declared dependency. The comparison runner makes temporary copies of the sample delivery and checks how both implementations respond to missing frames, an incorrect width, and a changed dependency. To rebuild the tracked sample locally, run `uv run python tools/generate_exr_fixture.py`.

Without OpenEXR, the CLI can still validate a 0.1 contract and render saved reports. The tests skip cases that need native EXR inspection. The [0.2 specification](docs/specifications/delivery-conformance-0.2.md) defines the synthetic EXR profile and its limits.

## Run the BagIt handoff demo

```powershell
uv pip install -r requirements-exr.txt -r requirements-bagit.txt
uv run python -m domino_upd validate-bag fixtures/exr/contract.json fixtures/bagit/missing-frame
```

The demo returns exit 1. The package passes its BagIt checks, and the receiver's delivery check reports missing frame 1002. The [handoff specification](docs/specifications/bagit-handoff-0.1.md) defines both results in the JSON report.

## Run the OpenAssetIO version demo

```powershell
uv pip install -r requirements-openassetio.txt
uv run python -m domino_upd validate-asset fixtures/openassetio/contract.json fixtures/openassetio/catalog-v001.json domino://shot/current
uv run python -m domino_upd validate-asset fixtures/openassetio/contract.json fixtures/openassetio/catalog-v002.json domino://shot/current
uv run python -m domino_upd validate-asset fixtures/openassetio/contract.json fixtures/openassetio/catalog-v002.json domino://shot/v001
```

The three validations return exits 0, 1, and 0. Compare the concrete reference in `resolution.resolved_reference` and the digest in `delivery.artifacts[0].observed_sha256`. The second catalog moves `current` to v002. The explicit v001 reference still produces the original digest. See the [OpenAssetIO handoff specification](docs/specifications/openassetio-handoff-0.1.md).

## Validation exit codes

| Exit | Meaning |
| --- | --- |
| 0 | All checks passed |
| 1 | At least one check failed |
| 2 | CLI usage, contract, or delivery root error |
| 3 | At least one check needs review and none failed |

See [project status](docs/STATUS.md) for verified progress. The [architecture overview](docs/architecture/OVERVIEW.md) and [standards matrix](docs/research/standards-matrix.md) track design and reuse decisions.
