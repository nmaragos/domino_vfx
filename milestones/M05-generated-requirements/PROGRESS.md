# M05 progress

## 2026-11-15 · Generated EXR requirements

Implemented local show profile creation, shot entry, requirements preview, validation, and saved contract view and download. The generator uses the existing delivery contract parser and validator. Generated runs save the profile name and ID, shot, contract, and validation evidence in the workspace.

| Shot | Frames | Pattern produced | Result |
| --- | --- | --- | --- |
| `shot` | 1001–1003 | `images/shot.{frame}.exr` | Pass |
| `shot_020` | 1010–1011 | `images/shot_020.{frame}.exr` | Pass |

Ran `uv run --offline python -B -W error::DeprecationWarning -m unittest discover -s tests` on Windows. All 43 tests passed. The new HTTP cases verify validation of profile and shot inputs, exact equality of previewed and saved contracts, and profile and contract recovery after a service restart.

In Chrome, created one profile, selected both delivery folders, and ran both shots. Changing the shot cleared the old preview. After refreshing, opened each saved run and checked its displayed and downloaded requirements. The requirements-file workflow still passed the sample. The layout fit a 390-pixel viewport.

Run the [sample and second shot](../../README.md#open-domino-upd) for owner review. The first profile workflow uses entered shot data and checks EXR sequence structure and headers.
