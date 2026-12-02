Domino UPD Houdini USD demo

Use this directory as DOMINO_UPD_WORKSPACE for the local service and Houdini.
Open the Domino UPD shelf panel. Choose USD stage file, select original.usda,
and click Read USD products. Leave Render settings blank to use /Render/Settings.

1. Select /Render/Products/Beauty and choose contracts/beauty.json as the
   receiver requirements. Click Check delivery. Frame 1002 is missing.
   Click View full report to see the saved run.
2. Keep original.usda, select /Render/Products/Utility and contracts/utility.json,
   and check again. All three Utility frames pass.
3. Choose corrected.usda and read its products. Select /Render/Products/Beauty
   with the same contracts/beauty.json. All three Beauty frames now pass.
   Open the new saved report and compare it with the original Beauty run.

These stages only describe already-staged synthetic EXRs. They do not have
geometry or camera data for rendering. Product paths are absolute, so regenerate
the demo at its destination if you need it in a different directory.
