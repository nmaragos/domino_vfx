"""Read a portable, offline shot-list CSV for the browser workspace."""

import csv
import hashlib
from io import StringIO
import re

from .delivery import MAX_FRAMES
from .show_requirements import SHOT_ID


CSV_FIELDS = {"shot", "first_frame", "last_frame"}
MAX_CSV_BYTES = 1_048_576
MAX_SHOTS = 10_000
FRAME = re.compile(r"[0-9]{1,8}")


def parse_shot_list(filename: str, content: bytes) -> dict:
    if (
        not 1 <= len(filename) <= 255
        or not filename.isprintable()
        or any(char in filename for char in ("/", "\\", ":"))
        or not filename.lower().endswith(".csv")
    ):
        raise ValueError("Choose a CSV file with a valid filename.")
    if not 0 < len(content) <= MAX_CSV_BYTES:
        raise ValueError("Choose a non-empty CSV file up to 1 MiB.")
    try:
        source = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Save the shot list as UTF-8 CSV and try again.") from exc

    reader = csv.reader(StringIO(source, newline=""), strict=True)
    try:
        headings = [field.strip() for field in next(reader, [])]
        if len(headings) != len(CSV_FIELDS) or set(headings) != CSV_FIELDS:
            raise ValueError("The CSV needs the shot, first_frame, and last_frame columns.")
        shots = read_rows(reader, headings)
    except csv.Error as exc:
        raise ValueError(f"Check the CSV formatting near line {reader.line_num}.") from exc
    if not shots:
        raise ValueError("The CSV needs at least one shot.")
    return {"filename": filename, "sha256": hashlib.sha256(content).hexdigest(), "shots": shots}


def read_rows(reader, headings: list[str]) -> list[dict]:
    shots = []
    seen = set()
    for values in reader:
        row_label = f"CSV line {reader.line_num}"
        values = [field.strip() for field in values]
        if not any(values):
            continue
        if len(shots) == MAX_SHOTS:
            raise ValueError(f"The shot list can contain up to {MAX_SHOTS:,} shots.")
        if len(values) != len(headings):
            raise ValueError(f"{row_label} must have a shot and two frame numbers.")
        row = dict(zip(headings, values))
        shot = row["shot"]
        if not SHOT_ID.fullmatch(shot):
            raise ValueError(f"{row_label} has an invalid shot name.")
        if shot.casefold() in seen:
            raise ValueError(f"{row_label} repeats shot {shot}.")
        if not all(FRAME.fullmatch(row[key]) for key in ("first_frame", "last_frame")):
            raise ValueError(f"{row_label} needs whole frame numbers up to eight digits.")
        first, last = int(row["first_frame"]), int(row["last_frame"])
        if last < first or last - first >= MAX_FRAMES:
            raise ValueError(f"{row_label} needs an ordered range of up to {MAX_FRAMES:,} frames.")
        seen.add(shot.casefold())
        shots.append({"shot": shot, "first_frame": first, "last_frame": last})
    return shots
