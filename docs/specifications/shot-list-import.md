# Import a local shot list

In **New delivery**, select **Import shot list CSV**, choose the file, and pick a shot. UPD fills in its name and expected frame range. Choose a show profile and delivery folder, then preview and run. **Enter shot manually** returns to typed shot details.

## CSV format

Use a comma-separated UTF-8 file with at least three uniquely named columns. The browser imports a file containing only the three standard columns directly, in any order. A UTF-8 byte order mark and Windows line endings are supported.

```csv
shot,first_frame,last_frame
shot,1001,1003
shot_020,1010,1011
```

For extra columns or different names, UPD shows a sample and asks you to choose the source columns for shot name, first delivery frame, and last delivery frame. It preselects the standard columns when all three are present. Choose three distinct columns. Other columns can remain in the source file. If it contains cut and delivery ranges, use the range your receiver expects. The [example export](../../fixtures/shots-export.csv) includes both.

**Reuse mapping** lists earlier imports whose three saved headers are all present in the new file. UPD suggests the latest compatible import with the same filename. Choose a mapping to fill the three editable controls. Click **Import shot list** after reviewing the choices and sample rows.

Shot names follow the [generated requirements rules](show-profile-requirements.md) and are unique within each list regardless of case. Frame numbers are non-negative whole numbers of up to eight digits. A range includes both endpoints and has at most 10,000 frames. The selected show profile's padding must fit those numbers. One import accepts up to 10,000 shots and 1 MiB. UPD rejects the whole import if a row is invalid and shows the CSV line when available.

## Saved source

UPD stores each validated list under `.domino-upd/shot-lists` inside the workspace. A revised file becomes another import, including when its filename stays the same. The selector numbers imports of the same filename in order.

Preview and validation read the stored row using the import ID and shot name. A saved run retains the source filename, import ID, SHA-256 fingerprint of the original CSV bytes, the selected shot and range, and the column mapping when recorded by the import. The raw CSV remains the source for the original file bytes. Opening a saved run shows the same row, mapping, and generated contract after a revision is imported. **View shot list source** shows the import ID, fingerprint, and source columns.
