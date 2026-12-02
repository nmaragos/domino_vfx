"""Inspect a local EXR and derive a bounded browser preview from its pixels."""

from base64 import b64encode
from hashlib import sha256
import math
import os
from pathlib import Path
import stat
from struct import pack
import zlib


_MAX_FILE_BYTES = 128 * 1024 * 1024
_MAX_DECODE_SAMPLES = 32 * 1024 * 1024
_MAX_PREVIEW_DIMENSION = 960
_METADATA_KEYS = (
    "type", "compression", "lineOrder", "displayWindow", "dataWindow", "pixelAspectRatio",
    "colorInteropID", "chromaticities", "owner", "comments", "software", "capDate",
    "dominoPass", "dominoFrame", "dominoPreviewEncoding",
)


def _metadata_value(value):
    if isinstance(value, str):
        return value[:2048]
    if isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, (tuple, list)):
        return [_metadata_value(item) for item in value[:16]]
    if getattr(value, "ndim", None) == 1:
        return [_metadata_value(item) for item in value[:16].tolist()]
    return str(value)[:2048]


def _png_data_url(pixels) -> str:
    def chunk(kind, data):
        return pack(">I", len(data)) + kind + data + pack(">I", zlib.crc32(kind + data))

    height, width = pixels.shape[:2]
    rows = b"".join(b"\0" + row.tobytes() for row in pixels)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(rows, level=5)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + b64encode(png).decode("ascii")


def _preview(image, evidence, max_dimension, np):
    height, width = evidence["height"], evidence["width"]
    ratio = min(1.0, max_dimension / max(width, height))
    preview_width = max(1, round(width * ratio))
    preview_height = max(1, round(height * ratio))
    ys = (np.arange(preview_height, dtype=np.float32) + 0.5) * height / preview_height - 0.5
    xs = (np.arange(preview_width, dtype=np.float32) + 0.5) * width / preview_width - 0.5
    y0, x0 = ys.astype(np.intp), xs.astype(np.intp)
    y1, x1 = np.minimum(y0 + 1, height - 1), np.minimum(x0 + 1, width - 1)
    y_weight, x_weight = (ys - y0).astype(np.float32)[:, None], (xs - x0).astype(np.float32)
    planes = image.channels()
    names = ("Y",) * 3 if "Y" in planes and not {"R", "G", "B"}.intersection(planes) else ("R", "G", "B")
    rgb = np.zeros((preview_height, preview_width, 3), dtype=np.float32)
    for component, name in enumerate(names):
        if name in planes:
            source = planes[name].pixels
            if (preview_width, preview_height) == (width, height):
                rgb[:, :, component] = source
            else:
                top = source[np.ix_(y0, x0)] * (1 - x_weight) + source[np.ix_(y0, x1)] * x_weight
                bottom = source[np.ix_(y1, x0)] * (1 - x_weight) + source[np.ix_(y1, x1)] * x_weight
                rgb[:, :, component] = top * (1 - y_weight) + bottom * y_weight
    np.nan_to_num(rgb, copy=False, nan=0, posinf=1, neginf=0)
    np.clip(rgb, 0, 1, out=rgb)
    if evidence["metadata"].get("colorInteropID") == "data":
        transform = "RGB data values (clipped 0–1, inspection only)"
    else:
        rgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(rgb, 1 / 2.4) - 0.055)
        transform = "Linear RGB to sRGB (transfer only, clipped 0–1, inspection only)"
    absent = [name for name in names if name not in planes]
    if absent:
        transform += f". Missing {', '.join(absent)} displayed as zero."
    pixels = np.rint(rgb * 255).astype(np.uint8)
    return {
        "preview_available": True,
        "preview_data_url": _png_data_url(pixels),
        "preview_width": preview_width,
        "preview_height": preview_height,
        "preview_transform": transform,
    }


def _inspect_exr(stream, evidence, max_dimension):
    try:
        import numpy as np
        import OpenEXR
    except ImportError:
        return "OpenEXR and NumPy are required to read this frame."

    with OpenEXR.File(stream, separate_channels=True, header_only=True, num_threads=1) as image:
        evidence["part_count"] = len(image.parts)
        if len(image.parts) != 1:
            return "Preview supports single-part EXR files."
        header = image.header()
        minimum, maximum = header["dataWindow"]
        width = int(maximum[0]) - int(minimum[0]) + 1
        height = int(maximum[1]) - int(minimum[1]) + 1
        channels = {channel.name: channel for channel in header["channels"]}
        metadata = {key: _metadata_value(header[key]) for key in _METADATA_KEYS if key in header}
        evidence.update(width=width, height=height, channels=sorted(channels), metadata=metadata)
        if image.parts[0].type() != OpenEXR.scanlineimage:
            return "Preview supports flat EXR files with scanline storage."
        if width < 1 or height < 1 or width * height * len(channels) > _MAX_DECODE_SAMPLES:
            return "The EXR dimensions and channel count exceed the preview decode limit."
        preview_channels = {"R", "G", "B", "Y"}.intersection(channels)
        if not preview_channels:
            return "Preview needs an R, G, B, or Y channel."
        if any(channels[name].xSampling != 1 or channels[name].ySampling != 1 for name in preview_channels):
            return "Preview needs full-resolution RGB or Y channels."
    stream.seek(0)
    with OpenEXR.File(stream, separate_channels=True, num_threads=1) as image:
        evidence.update(_preview(image, evidence, max_dimension, np))
    return None


def inspect_frame(path: Path, *, max_dimension: int = 640) -> dict:
    """Return live file evidence, keeping header details when pixels cannot be shown."""
    if type(max_dimension) is not int or not 1 <= max_dimension <= _MAX_PREVIEW_DIMENSION:
        raise ValueError(f"Preview dimension must be between 1 and {_MAX_PREVIEW_DIMENSION} pixels.")
    path = Path(path)
    evidence = {
        "path": str(path), "exists": False, "width": None, "height": None, "channels": [], "metadata": {},
        "part_count": None, "file_bytes": None, "sha256": None, "preview_available": False,
        "preview_data_url": None, "preview_width": None, "preview_height": None,
        "preview_transform": None, "preview_error": None,
    }
    try:
        entry = path.lstat()
        evidence["exists"] = True
        if not stat.S_ISREG(entry.st_mode) or getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            evidence["preview_error"] = "The frame path needs to be a regular local file."
            return evidence
        with path.open("rb") as stream:
            initial = os.fstat(stream.fileno())
            if (entry.st_dev, entry.st_ino) != (initial.st_dev, initial.st_ino):
                evidence["preview_error"] = "The frame path changed while being inspected."
                return evidence
            evidence["file_bytes"] = initial.st_size
            if initial.st_size > _MAX_FILE_BYTES:
                evidence["preview_error"] = "The file exceeds the 128 MiB inspection limit."
                return evidence
            digest = sha256()
            remaining = initial.st_size
            while remaining:
                data = stream.read(min(1024 * 1024, remaining))
                if not data:
                    break
                digest.update(data)
                remaining -= len(data)
            if remaining or stream.read(1):
                evidence["preview_error"] = "The file changed while being inspected."
                return evidence
            evidence["sha256"] = digest.hexdigest()
            stream.seek(0)
            try:
                evidence["preview_error"] = _inspect_exr(stream, evidence, max_dimension)
            except (RuntimeError, OSError, ValueError, KeyError, IndexError, TypeError, OverflowError):
                evidence["preview_error"] = "OpenEXR could not read the frame header or pixels."
            final = os.fstat(stream.fileno())
            if (initial.st_size, initial.st_mtime_ns) != (final.st_size, final.st_mtime_ns):
                evidence.update(sha256=None, preview_available=False, preview_data_url=None,
                                preview_width=None, preview_height=None, preview_transform=None,
                                preview_error="The file changed while being inspected.")
    except FileNotFoundError:
        evidence["preview_error"] = "The frame file was not found."
    except OSError:
        evidence["preview_error"] = "The frame file could not be read."
    return evidence
