Copperline | Orbital Pump Assembly
Domino UPD synthetic Houdini and OpenEXR demo

This animated assembly uses 768 x 432 floating-point OpenEXRs at frames 1011–1018.
The included CPU renderer generated these reference pixels. It shares the
camera, materials, and geometry with the native render scene in scene.usda.

1. Use this directory as DOMINO_UPD_WORKSPACE for the local service and panel.
2. Load original.usda as a USD stage file. Use /Render/Settings.
3. Check /Render/Products/Beauty with contracts/beauty.json. Frame 1015 is absent.
4. Check /Render/Products/Utility with contracts/utility.json. Frame 1016 contains
   G, R, and Z; the B channel is genuinely absent from the file.
5. Load corrected.usda and check both products with the same receiver contracts.
6. Compare the corresponding original and corrected reports. Inspect frame 1016
   in each Utility sequence and frame 1015 in each Beauty sequence.

Beauty stores linear Rec.709 RGB. Utility stores encoded world-space hit normals
in its RGB channels and camera-space depth in Z, measured in meters.

For native rendering, open scene.usda in Solaris via a Sublayer LOP and frame
the /Copperline/Camera camera. The assembly, materials, lights, camera animation,
and render products are inspectable. /Render/Settings uses separate output
paths under karma/images so native renders do not change the reference evidence.
Karma's normal and depth render variables have renderer-specific channel names.
The receiver contracts apply to the CPU reference EXRs.

The USD product names are absolute. Generate a new demo at its final location.
