"""Generate the tiny, synthetic EXR delivery used by the M01 rehearsal."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import OpenEXR


ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "fixtures" / "exr" / "delivery"
COLOR_ID = "lin_rec709_scene"
COLOR_BYTES = b'{"colorInteropID":"lin_rec709_scene"}\n'


def main() -> None:
    metadata = DELIVERY / "metadata" / "color.json"
    metadata.parent.mkdir(parents=True, exist_ok=True)
    metadata.write_bytes(COLOR_BYTES)

    for frame in range(1001, 1004):
        path = DELIVERY / "images" / f"shot.{frame}.exr"
        path.parent.mkdir(parents=True, exist_ok=True)
        header = {
            "type": OpenEXR.scanlineimage,
            "colorInteropID": COLOR_ID,
        }
        pixels = {
            name: np.full((3, 4), (frame - 1000) / 10 + i / 10, dtype=np.float32)
            for i, name in enumerate("RGB")
        }
        output = OpenEXR.File([OpenEXR.Part(header, pixels)])
        output.write(str(path))

    for frame, original in ((1010, 1001), (1011, 1002)):
        name = f"shot_020.{frame}.exr"
        source = DELIVERY / "images" / f"shot.{original}.exr"
        for images in (DELIVERY / "images", ROOT / "fixtures/exr-second/delivery/images"):
            images.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, images / name)

    contract = {
        "contract_version": "0.2",
        "contract_id": "m01-synthetic-exr",
        "artifacts": [
            {
                "path": "metadata/color.json",
                "sha256": hashlib.sha256(COLOR_BYTES).hexdigest(),
            }
        ],
        "sequences": [
            {
                "pattern": "images/shot.{frame}.exr",
                "first_frame": 1001,
                "last_frame": 1003,
                "padding": 4,
                "width": 4,
                "height": 3,
                "channels": ["R", "G", "B"],
                "color_interop_id": COLOR_ID,
                "dependencies": ["metadata/color.json"],
            }
        ],
    }
    contract_path = ROOT / "fixtures" / "exr" / "contract.json"
    contract_path.parent.mkdir(parents=True, exist_ok=True)
    contract_path.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
