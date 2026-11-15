"""Read the metadata needed by the local OpenEXR delivery profile."""

from pathlib import Path


class EXRInspectionError(Exception):
    """The reader could not produce comparable metadata."""


def inspect_header(path: Path) -> dict:
    try:
        import OpenEXR
    except ImportError as exc:
        raise EXRInspectionError("exr_reader_unavailable") from exc

    try:
        with OpenEXR.File(str(path), header_only=True) as image:
            if len(image.parts) != 1 or image.parts[0].type() != OpenEXR.scanlineimage:
                raise EXRInspectionError("unsupported_exr")
            header = image.header()
            minimum, maximum = header["dataWindow"]
            color_id = header.get("colorInteropID")
            return {
                "width": int(maximum[0]) - int(minimum[0]) + 1,
                "height": int(maximum[1]) - int(minimum[1]) + 1,
                "channels": sorted(channel.name for channel in header["channels"]),
                "color_interop_id": color_id if isinstance(color_id, str) else None,
            }
    except (RuntimeError, OSError, ValueError, KeyError) as exc:
        raise EXRInspectionError("exr_unreadable") from exc
