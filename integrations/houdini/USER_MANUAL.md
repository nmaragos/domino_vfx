# Domino UPD for Houdini user manual

Use **Check delivery** to see whether rendered EXRs meet the receiver's technical
requirements. It checks the expected frames, filenames, image headers, and any
required supporting files. Creative approval still happens in your review process.

## Before you start

- Open the Houdini session set up by your pipeline team. Look for the **Domino
  UPD** shelf and **Check delivery** tool. Ask the team for the configured session
  if the shelf is missing.
- Have the rendered files and the receiver requirements for the output you want
  to check. Requirements are supplied as a JSON file or filled in by your studio
  setup. Both the files and the requirements need to be in the delivery workspace
  configured for your session.
- The current integration targets Houdini 22.0.508 on Windows. The synthetic
  checks have passed. Desktop and renderer acceptance are still pending.

## Choose what to check

Prepare the node selection below, then click **Check delivery** on the shelf. Expand **Source & receiver** to configure the source.

| If you have | In Houdini |
| --- | --- |
| A Solaris scene or a supported USD Render output node | Select one final LOP or USD Render ROP and use **Solaris node**. If the panel shows a previous selection, click **Refresh selection**. |
| A saved USD stage | Deselect the nodes for a standalone check. Choose **USD stage file**, then **Browse…**, and open the effective `.usd`, `.usda`, or `.usdc` used for the render. If a selected ROP uses an existing USD file, keep that ROP selected and pick its effective stage file. |
| An existing image sequence on disk | Deselect the nodes and select **Explicit EXR sequence**. In **EXR sequence**, enter the full local sequence path from the render setup, including its frame numbering token. |

The panel stays open while you work. Confirm the displayed node and shot before
choosing an output. For a USD source, leave **Image output override** blank to use the path
from the render setup. For an explicit sequence, go straight to selecting the
receiver requirements.

## Choose a USD output

1. Leave **Render settings** blank to follow the stage or ROP default, or keep
   the preset supplied by your studio. Render settings group outputs such as
   Beauty and Utility. If your setup needs an explicit settings prim, use the
   exact path supplied by your pipeline team.
2. Leave **Render pass** blank unless your team has given you a pass to check.
   A pass can select a different set of render settings. Use the exact pass
   prim path from the same stage.
3. Click **Read USD products**. A product is one named output. Choose the one
   you want under **USD product**, such as Beauty or a separate AOV sequence.
   When several products are listed, make the choice explicitly. Choose a raster
   product that writes an EXR sequence. A display destination is for viewing
   inside Houdini.
4. Read the products again after changing the stage, settings, or pass. Verify
   the selected product and requirements before checking.

## Select receiver requirements and run the check

1. Review **Receiver requirements**. If the studio filled in the contract, confirm
   it is the one for this shot and product. Otherwise click **Change…** and select
   the receiver's JSON for this output. Choose the product first for a USD check.
2. Click **Check delivery**. The panel resolves every frame in the receiver's
   range, then the local service checks the existing files and saves the result.
3. To stop before submission, click **Stop preparation**. It takes effect between
   frames after any stage cook in progress finishes. Once file validation has
   been submitted, let it finish and look for the result under **Saved runs**.

**Change…** remembers the requirements separately for each product on the selected
node. Save your `.hip` file to keep those node choices. A standalone check with
no selected node remembers the choice while the current panel session is open.
To clear the saved choice for the selected product or sequence, click **Use
resolved requirements**. The studio's configured choice appears if one is
available.

UPD works on existing renders. The panel may evaluate the Solaris stage to find
the output filenames. Rendering and farm submission remain separate studio steps.

## Read and share the result

Select a frame or finding to inspect its thumbnail or see why an image is unavailable. For deliveries longer than 40 frames, use the compact frame map: every mark represents one frame, and colour shows pass, failure, or review. Click a mark, use the adjacent-frame controls, or choose an entry in the scrollable findings list. **Inspect file details** shows current file observations, including the file digest when available. The saved report retains the original validation outcome.

| Outcome | What to do |
| --- | --- |
| **Passed** | The checked output met the receiver's technical requirements. Open the report if you need evidence for handoff. |
| **Failed** | Read the frame or supporting-file findings. Correct the files or confirm you selected the right product and receiver requirements. |
| **Needs review** | Open the report for details. The service could not confirm one or more checks, for example because a file was unreadable or used unsupported EXR storage. |

**Open report** opens the exact saved check in the browser. Use **Download
HTML** for an offline report or **Download evidence ZIP** to keep the reports,
saved requirements, and evidence details together. Check the product again
after editing the scene or replacing files. Use the same receiver requirements
when comparing a corrected delivery with the earlier result.
Send downloaded files through your team's handoff channel. A local browser link
opens the service on the computer using that link; use the exported HTML or ZIP
to share evidence with someone on another workstation.
[Compare deliveries](../../docs/USER_MANUAL.md#check-a-corrected-delivery) · [Share and verify evidence](../../docs/USER_MANUAL.md#share-and-verify-evidence)

## If a check cannot start

| What you see | What to try |
| --- | --- |
| Houdini stops responding when opening the panel | Stop retrying the launch. Ask pipeline for the current startup fix and use the shelf tool. The older Python Shell launch created the panel on an unsafe thread. Recover the session before retrying; forced closure can lose unsaved work. |
| The panel asks for a node or stage | Select one final LOP or supported ROP, then use **Refresh selection**. For a saved stage, choose the USD file directly. |
| Products are missing, ambiguous, or unsupported | Check the effective stage, settings, and pass. Click **Read USD products** and choose one raster EXR output. Ask pipeline to inspect custom setups or a ROP output override shared by several products. |
| The output does not match the receiver sequence | Confirm the correct product and requirements. Check the full path, filename, frame numbering, and any subfolder in the expected sequence. |
| Requirements are missing, changed, or outside the workspace | Choose the current matching JSON from the configured workspace and start the check again. Ask for the receiver's file if it was never supplied. |
| The service is unavailable or points to another workspace | Ask pipeline to start the matching local service and confirm your Houdini session's workspace. For a timeout, look in **Saved runs** before retrying. |
| Stage timing, output expressions, or file storage are unsupported | Send pipeline the panel message and the output setup. They can confirm whether the existing output needs a studio-specific check. |

When asking for help, include the panel message, selected node or stage file,
product, receiver file, and the report or run ID if the check was saved.

## Try the synthetic demo

Use [Copperline visual delivery review](../../docs/specifications/visual-delivery-review.md) for the animated assembly, missing Beauty frame 1015, and missing Utility B channel on frame 1016. The review also includes both corrected passes.

In a launcher Demo session with an unsaved scene, click **Open demo scene** on the
Domino UPD shelf. It loads the assembly into Solaris. Choose `/Copperline/Camera`
from the Scene View camera menu. The demo sets Houdini's timeline and playback
range to the USD's authored 24 fps, frames 1011–1018, and starts at frame 1011;
scrub or play the animation from the normal Houdini timeline. This opens the scene;
it does not render or save it. Deselect the nodes and use **Check delivery** for
the preset CPU reference delivery. A native render writes to separate files.

For the earlier two-product binding demo, check `original.usda` as a
standalone stage file. Use `contracts/beauty.json` for Beauty and
`contracts/utility.json` for Utility. Beauty should report missing frame 1002 and
Utility should pass. Both should pass for `corrected.usda` with the same contracts.
These example stages point to synthetic images and are for checking existing
files only. They contain no render-ready scene.

[Installation and demo setup](INSTALL.md) · [Houdini technical guide](TECHNICAL_GUIDE.md) · [Supported workflow specification](../../docs/specifications/houdini-usd-check.md)
