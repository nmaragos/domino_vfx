# Domino UPD for Nuke 17 user manual

Use Domino UPD to check a rendered EXR delivery from a Write node in Nuke on Windows. The check reads the files already on disk and saves a report you can share with a producer or receiver. Keep using your team's normal render and approval process.

## Before you start

Ask your pipeline admin to set up the **Domino UPD** tab, start the local service, and confirm which workspace and receiver requirements to use. The workspace is the folder that holds the delivery files, requirements, and saved checks. Ask your admin for the browser link, which opens Domino UPD on your workstation. [Pipeline setup guide](TECHNICAL_GUIDE.md) · [Installation guide](INSTALL.md)

Have the rendered sequence ready. The current check supports one four-digit, single-view EXR sequence on a Windows drive, with proxy mode off and the Write node's normal frame numbering. Your receiver or pipeline team supplies the requirements JSON. It specifies which frames to deliver, including handles, and which image properties to check.

## Check a rendered Write

1. Open the Write node's properties and select **Domino UPD**. For a studio output your admin has registered, select the output and choose **Domino UPD → Show check tab on selected output** from the Nuke menu.
2. Check the displayed shot and **Requirements**. If the contract is missing or the receiver supplied a different one, follow [Choose a requirements file for this node](#choose-a-requirements-file-for-this-node).
3. Confirm the Write node points to the rendered delivery, then click **Check delivery**. You can continue working while the check runs. Wait for it to finish before starting another check.
4. Read the outcome and any frame findings in the tab. Click **Open report** to open the saved check in your browser.

### Choose a requirements file for this node

1. Expand **Source & receiver**.
2. Use **Change…** to choose the JSON file supplied by your receiver or pipeline team. Choose a file inside the configured workspace.
3. Click **Refresh selection** and confirm that **Requirements** shows the intended file. Save the Nuke script if you want to keep this choice for the node.

The override applies to this node. **Use resolved requirements** clears it so the tab can use the configured requirements again. Save the script to keep that reset. When you reopen the script, the chosen override is restored and you can run a fresh check. Earlier reports are available under **Saved runs** in the original workspace.

## Read the outcome

| What the tab shows | What it means and what to do |
| --- | --- |
| **Passed** | The files met the technical requirements for this check. Continue with your team's handoff and creative review. |
| **Failed** | One or more requirements were missed. Check the listed frames or files. For a header mismatch, compare the expected and observed values in the report. |
| **Needs review** | A required file could not be fully checked. Open the report for the reason and ask pipeline support if the file or reader needs attention. |
| **Previous inputs** | The Write path or another check input changed while the check was running. The report is for the earlier inputs. Check delivery again for the current input. |
| **Setup needed**, **Check needs attention**, or **Check could not complete** | The tab could not show a completed result for this attempt. Follow the message and use the troubleshooting steps below. |

**Passed**, **Failed**, and **Needs review** are saved check outcomes. Select a frame or finding to inspect the available thumbnail. For deliveries longer than 40 frames, the row becomes a compact frame map: every mark is one frame, with pass/failure/review states shown by colour. Click a mark or select an item in the scrollable findings list. **Inspect file details** shows the path and available file metadata. The preview observes the current file, and the saved report retains the earlier validation outcome. Setup and rejected requests produce no report. If a check timed out or the response was unexpected, look in **Saved runs** before retrying. The service may have finished after Nuke stopped waiting. [Browser result guide](../../docs/USER_MANUAL.md#read-a-result)

## Check and compare a redelivery

1. Correct the files in your usual render workflow. If the corrected sequence is in a new folder, point the Write node at that sequence. Keep the same receiver requirements for the comparison.
2. Click **Check delivery** again. Each completed check gets its own saved report. Open the new report with **Open report**.
3. In the browser, choose **Compare with earlier run** and select the original check. Read which issues were resolved, which remain, and which are new. The comparison uses the saved requirements and check details. You can open both results from **Saved runs** even after the Write settings change. [Browser comparison steps](../../docs/USER_MANUAL.md#check-a-corrected-delivery)

## Share a report

Open the exact result with **Open report**, or find it under **Saved runs** if someone gives you the run ID and you have access to the same workspace. A localhost browser link opens the service on the computer using it. To share with someone on another computer, download the report or evidence from the browser and send it through your team's handoff channel.

- **Download HTML** gives the recipient a report they can open offline.
- **Download evidence ZIP** includes the saved reports, input details, and requirements when available.
- **Download comparison HTML** shares both results and the change in findings from the comparison window.

If you receive an evidence ZIP, open it through **Verify evidence ZIP** in Domino UPD to check its integrity and see the outcome recorded by the sender. [Share and verify evidence](../../docs/USER_MANUAL.md#share-and-verify-evidence)

## Troubleshooting

Use **Source & receiver → Check setup** for local guidance on the selected node, requirements file, and output. It checks setup without running delivery validation. Use **Check delivery** once the setup is ready.

| What you see | What to do |
| --- | --- |
| The Domino UPD tab is missing. | Open a native Write's properties. For a registered studio output use **Show check tab on selected output**. If the menu or tab is missing, ask your admin to check how Nuke was launched. |
| Nuke asks for receiver requirements. | Choose the approved JSON with **Change…**, then click **Refresh selection**. If the shot should have a default, show the displayed shot and requirements to your admin. |
| The Write path does not match the receiver sequence. | Check the folder names and filename, including the single `####` or `%04d` frame token. Ask your admin or receiver to confirm the intended file and pattern if they differ. |
| The output settings are unsupported, or a path is outside the workspace. | Confirm you're using a Windows drive path, a single view, proxy mode off, and normal frame numbering. Ask your admin to confirm the workspace contains the delivery and requirements. |
| Nuke cannot reach Domino UPD or the browser will not open the result. | Ask your admin to confirm the local service is running for the same workspace and launch settings. Open the browser app and look in **Saved runs** for the recorded result. |
| A report link disappeared after an edit or reload. | Open **Saved runs** in the original workspace to find the earlier result. Check delivery again for the current Write settings or changed files. |

When asking for help, include your Nuke version, shot, Write filename pattern, selected requirements, the exact message, and the run ID if available.

## Optional practice with Northline

Ask your admin to prepare the fictional Northline demo. On `Northline_Original`, expect a missing-frame finding for frame 1018. On `Northline_Corrected`, expect all eight frames to pass. Open both reports and try the comparison. Use your own configured paths and receiver requirements for regular work. [Synthetic Nuke demo](README.md#create-the-synthetic-nuke-demo)
