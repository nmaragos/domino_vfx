# M21 · Visual delivery review

## Owner brief

Redesign the Windows Nuke and Houdini delivery-check interfaces for artists reviewing rendered deliveries. Give the owner and portfolio reviewers a synthetic example that makes the difference between a failed handoff and a corrected delivery visible in the image, frame findings, and saved evidence. Deliver the host interfaces and the local review together.

The milestone uses the existing local validation service, Nuke 17, and the Houdini integration. The demonstration uses generated data. Studio deployment, production data, and tracker verification are outside this milestone.

## Deliverable and acceptance

- In the Nuke Write properties and Houdini shelf panel, confirm the active output and receiver contract, run the check, select a frame or finding, inspect available pixels and file details, and open the exact saved report.
- Review the original and corrected Copperline Beauty and Utility products. Confirm missing Beauty frame 1015 and the missing Utility B channel on frame 1016. Check that the corrected versions pass under the same contracts.
- Open the offline review and its reports independently of a running service. Verify that the frame observations identify the source file, observation time, and digest when available.
- In installed Houdini, inspect the animated assembly and camera in Solaris and render the scene to its separate Karma destinations. Check the resulting native product configuration in the installed renderer. Review both host interfaces in their actual windows.

The owner carries out native acceptance manually. The [specification](../../docs/specifications/visual-delivery-review.md) describes the demo commands and evidence.
