"""Create deterministic, entirely synthetic Northline rehearsal inputs."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import OpenEXR


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "fixtures" / "rehearsal"
DELIVERY = BASE / "delivery" / "images"
REDELIVERY = BASE / "redelivery" / "images"
COLOR_ID = "lin_rec709_scene"
SHOTS = (
    ("NTH_010_0010", 1003, 1006, 1001, 1008, None, None),
    ("NTH_010_0020", 1013, 1016, 1011, 1018, 1018, None),
    ("NTH_020_0010", 1023, 1026, 1021, 1028, None, 1025),
)


def write_frame(path: Path, frame: int, missing_b: bool) -> None:
    # Large uniform HALF planes compress to a tiny deterministic scanline EXR.
    rows, columns = np.indices((1080, 1920), dtype=np.float32)
    base = np.float16(((frame % 97) + rows % 8 + columns % 8) / 128)
    channels = {
        "R": base,
        "G": np.float16(base + np.float16(0.125)),
    }
    if not missing_b:
        channels["B"] = np.float16(base + np.float16(0.25))
    header = {
        "type": OpenEXR.scanlineimage,
        "compression": OpenEXR.ZIP_COMPRESSION,
        "colorInteropID": COLOR_ID,
    }
    OpenEXR.File([OpenEXR.Part(header, channels)]).write(str(path))


def main() -> None:
    DELIVERY.mkdir(parents=True, exist_ok=True)
    REDELIVERY.mkdir(parents=True, exist_ok=True)
    csv_path = BASE / "shot-export.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("Show", "Shot Name", "Cut In", "Cut Out", "Delivery In", "Delivery Out", "Vendor"))
        for shot, cut_in, cut_out, delivery_in, delivery_out, _, _ in SHOTS:
            writer.writerow(("Northline", shot, cut_in, cut_out, delivery_in, delivery_out, "Northstar Post"))

    for shot, _, _, first, last, omitted_frame, missing_b_frame in SHOTS:
        for frame in range(first, last + 1):
            if frame == omitted_frame:
                continue
            path = DELIVERY / f"{shot}.{frame:04}.exr"
            write_frame(path, frame, frame == missing_b_frame)

    for shot, _, _, first, last, _, _ in SHOTS[1:]:
        for frame in range(first, last + 1):
            path = REDELIVERY / f"{shot}.{frame:04}.exr"
            write_frame(path, frame, missing_b=False)


if __name__ == "__main__":
    main()
