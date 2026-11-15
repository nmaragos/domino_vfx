# Show profiles and generated requirements

A show profile holds rules reused across shots. The operator supplies the shot name and expected first and last frames by entering them or choosing a row from an [imported shot list](shot-list-import.md). UPD previews the checks and generates an existing [0.2 contract](delivery-conformance-0.2.md) before validation.

## Profile fields

| Field | Meaning |
| --- | --- |
| Name | Label shown in the workspace's profile picker. |
| Filename pattern | Path relative to the delivery folder. Include one `{shot}` and one `{frame}`. For example, `images/{shot}.{frame}.exr`. |
| Frame padding | Number of digits in each expected frame number. |
| Width and height | Expected EXR data-window dimensions in pixels. |
| Channels | Exact expected set of channel names. |
| Color ID | Expected value of the EXR `colorInteropID` header attribute. |

UPD stores user-created profiles under `.domino-upd/profiles` inside the selected workspace. Choose **New profile** when the show rules change. The built-in **Sample EXR profile** is available in every workspace and fits the bundled demonstration deliveries.

## Preview, validation, and history

Shot names contain letters, digits, hyphens, and underscores, and start with a letter or digit. The inclusive frame range follows the 0.2 sequence rules. The generator substitutes the shot name and leaves the frame pattern for the validator to expand. It supplies an EXR sequence requirement and empty artifact and dependency lists. Use a [requirements file](local-browser-app.md) to supply additional checksum and dependency rules.

The preview and run use the same generator. Changing the profile, shot, or frame range clears the preview. On completion, the saved run contains the generated contract and the associated validation evidence. The contract can be reopened or downloaded from the report. A team can later supply shot fields from a production-system adapter through the same generation step.

When a delivery folder is selected, the preview counts expected frame paths that point to regular files and shows up to three missing or unavailable paths relative to that folder. Selecting a different folder refreshes an open preview. The operator can run validation to inspect the EXR headers and save the result, including a failure for missing frames.
