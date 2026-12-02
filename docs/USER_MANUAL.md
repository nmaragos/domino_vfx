# Domino UPD user manual

Domino UPD checks whether a VFX delivery meets the receiver's technical requirements. Artists can check existing rendered outputs in Nuke or Houdini. Artists and producers can check a delivery folder, run a shot list, and share saved evidence from the browser. Creative approval remains with the reviewer.

## Before you start

Ask your pipeline admin for the local Domino UPD link and the workspace to use. The workspace is the folder that contains your deliveries and requirements and holds your saved checks. Your admin starts the service on your machine and sets up the Nuke integration if you use it. The usual address is [Domino UPD on this computer](http://127.0.0.1:8765).

Get the requirements from the receiver or pipeline team. They define the expected files, frame range, and technical properties. A saved **show profile** gives shots on a show a shared set of EXR naming and header rules. Ask which frame range to use if your shot list contains both cut and delivery ranges. The delivery range includes any handle frames the receiver asks for before and after the cut.

## Check a delivery in the browser

### Use a show profile

1. Open **New delivery** and select the show's **Show profile**. If a profile needs creating or changing, get the receiver's rules before using **New profile**.
2. Enter the shot name and first and last delivery frames. Both endpoints count. You can also pick the shot from an imported CSV.
3. Beside the delivery folder, choose **Browse**. Pick the folder that contains the delivery. If the profile pattern begins with `images/`, pick the folder that contains `images`.
4. Choose **Preview checks** to see the expected filenames, how many files UPD found, and examples of missing paths. Choose **Run validation** to inspect the files and save the result.

### Use a requirements file

1. Open **Requirements file**.
2. Browse to the receiver's requirements JSON and the delivery folder in your workspace. JSON is the machine-readable file Domino UPD uses for the receiver's rules.
3. Choose **Run validation**. The saved result includes a copy of the requirements used in the check.

### Check a BagIt handoff

Choose **BagIt package** if the receiver gave you a BagIt package to check. Browse to the unpacked folder containing `bagit.txt` and `data/`, select the separate requirements file, and choose **Run validation**. Read the package result first. If the package passes its file integrity checks, UPD checks the contents of `data/` against the receiver's requirements. Both outcomes are available in the saved report when the delivery check runs.

## Check shots from a CSV

A CSV is a spreadsheet export with one row per shot. In **New delivery**, choose **Import shot list CSV**. If **Choose CSV columns** opens, look at the sample rows and choose the shot name, first delivery frame, and last delivery frame columns. **Reuse mapping** can fill those choices from a previous import with the same headings. Review the selected columns before choosing **Import shot list**. A revised export becomes a new import, and earlier results keep the shot row used at the time.

For one shot, choose its row, select the show profile and delivery folder, then preview and run. Choose **Enter shot manually** to return to typed shot details.

For a batch, select the imported list, show profile, and a folder shared by those shots. Choose **Validate multiple shots**, pick the shots that belong in that folder, and choose **Start validation**. Use **Stop after current shot** to stop the queue. Each completed check appears under **Saved runs**. Choose **Download batch summary** in the dialog before closing it. The HTML includes completed results, request errors, and shots left unstarted.

## Check from Nuke or Houdini

For steps inside your application, use its own manual:

- [Nuke user manual](../integrations/nuke17/USER_MANUAL.md)
- [Houdini user manual](../integrations/houdini/USER_MANUAL.md)

The browser steps below apply to saved results from either application. A pipeline
admin installs the integration and supplies the workspace and receiver requirements.

## Read a result

| Result | Meaning | What to do |
| --- | --- | --- |
| **Passed** | The files met the listed technical requirements. | Continue with your team's handoff and creative review. |
| **Failed** | One or more requirements were missed. | Open the findings and check affected files or frames. For a header mismatch, compare the expected and observed values. |
| **Needs review** | UPD could not inspect a required file or the file uses an unsupported format or layout. | Read the reason and ask pipeline support if the input or reader needs attention. |

Use **Saved runs** to find a result by shot, delivery, or outcome. Open **View saved requirements** to see the contract copy where available. For a CSV run, **View shot list source** shows the import and columns used. A saved result records the check at that time. Run validation again to check changed files.

## Check a corrected delivery

1. Open the original result in **Saved runs** and choose **Load run inputs**.
2. Pick the corrected delivery folder and keep the same receiver requirements. For **Requirements file**, the form loads the recorded path. If the file there changed, retrieve the original from **View saved requirements** when available. For **New delivery**, preview the checks again.
3. Choose **Run validation** to save a new result.
4. From the new result, choose **Compare with earlier run**, then pick the original result. Read the resolved, remaining, and new issues. Comparison needs matching saved requirements and the same checks.
5. Choose **Download comparison HTML** to share both outcomes and the issue changes. The recipient can open it in a browser offline.

## Share and verify evidence

Choose **Download HTML** for a report someone can read offline, **Download JSON** for a report another tool can read, or **Download evidence ZIP** to keep both reports with their input details and saved requirements when available. The ZIP has a manifest, which lists the evidence files and their digital fingerprints.

If you receive an evidence ZIP, open **Verify evidence ZIP** in the browser header, choose the file, then choose **Verify ZIP**. Read the file integrity result and the recorded delivery outcome separately. An intact ZIP can contain a failed delivery result. This verifies the evidence inside the ZIP. To check the current delivery, use **Run validation** with its current files and requirements.

## Troubleshooting

For messages inside a DCC, use the troubleshooting section in the
[Nuke manual](../integrations/nuke17/USER_MANUAL.md) or
[Houdini manual](../integrations/houdini/USER_MANUAL.md). The cases below concern
the shared browser workspace and saved evidence.

| What you see | What to check |
| --- | --- |
| The browser link cannot connect or Nuke cannot reach Domino UPD. | Confirm the service is running locally. Ask your pipeline admin to check the workspace and port if the error continues. |
| A file or folder is missing in **Browse**, or Nuke says it is outside the workspace. | Confirm the delivery and requirements are in the configured workspace. Ask your admin which workspace the service is using. |
| The preview or report shows missing frames. | Check that you chose the correct delivery folder and expected frame range, including handles. Confirm that the rendered files use the expected names. |
| The batch option is unavailable or a CSV row fails to import. | Confirm a shot list, show profile, and shared delivery folder are selected. Check that your mapped frame columns contain whole frame numbers and that each shot appears once. |
| A saved run or earlier comparison is unavailable. | Check that the service is open in the same workspace and that filters allow the run to appear. Comparison requires saved runs with matching requirements and check identities. |

When requesting support, include the action you took, the exact error or outcome, the shot name and range, the expected requirements and chosen delivery path, and the run ID if one was saved. For a DCC check, include the application version, selected node or product, and output filename pattern. Share files and reports through your team's handoff channel.

## Try the workflow with Northline

The bundled Northline rehearsal is fictional. If your admin prepared the sample workspace, choose **Load studio rehearsal** in the browser, then validate the three shots as a batch. Expect a complete shot, a missing tail frame, and a missing blue channel. Use the sample redelivery folder to try a correction and compare the saved results. Your team can use its own workspace, delivery folders, and receiver contracts for other jobs. [Northline rehearsal steps](local-pilot.md)
