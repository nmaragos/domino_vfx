"""Generate a receiver contract from a saved show profile and shot details."""

import re

from .delivery import DeliveryContract, SEQUENCE_VERSION, parse_contract


PROFILE_FIELDS = {"name", "pattern", "padding", "width", "height", "channels", "color_interop_id"}
SHOT_FIELDS = {"profile_id", "shot", "first_frame", "last_frame"}
IMPORTED_SHOT_FIELDS = {"profile_id", "shot_list_id", "shot"}
SHOT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")
SAMPLE_PROFILE = {
    "id": "sample-exr",
    "name": "Sample EXR profile",
    "pattern": "images/{shot}.{frame}.exr",
    "padding": 4,
    "width": 4,
    "height": 3,
    "channels": ["R", "G", "B"],
    "color_interop_id": "lin_rec709_scene",
}


def build_profile(profile_id: str, fields: object) -> dict:
    if not isinstance(fields, dict) or fields.keys() != PROFILE_FIELDS:
        raise ValueError("Enter a show name, filename pattern, frame padding, dimensions, channels, and color ID.")
    name = fields["name"]
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80 or not name.isprintable():
        raise ValueError("Enter a show profile name between 1 and 80 characters.")
    pattern = fields["pattern"]
    if not isinstance(pattern, str) or pattern.count("{shot}") != 1:
        raise ValueError("Include {shot} once in the filename pattern.")
    profile = {**fields, "id": profile_id, "name": name.strip()}
    build_contract(profile, "sample", 0, 0)
    return profile


def build_contract(
    profile: dict, shot: object, first_frame: object, last_frame: object
) -> tuple[dict, DeliveryContract]:
    if not isinstance(shot, str) or not SHOT_ID.fullmatch(shot):
        raise ValueError("Enter a shot name with letters, numbers, hyphens, or underscores.")
    if type(first_frame) is not int or type(last_frame) is not int:
        raise ValueError("Enter whole numbers for the first and last frames.")

    sequence = {
        "pattern": profile["pattern"].replace("{shot}", shot),
        "first_frame": first_frame,
        "last_frame": last_frame,
        "padding": profile["padding"],
        "width": profile["width"],
        "height": profile["height"],
        "channels": profile["channels"],
        "color_interop_id": profile["color_interop_id"],
        "dependencies": [],
    }
    data = {
        "contract_version": SEQUENCE_VERSION,
        "contract_id": f"{shot}.{first_frame}-{last_frame}",
        "artifacts": [],
        "sequences": [sequence],
    }
    return data, parse_contract(data)
