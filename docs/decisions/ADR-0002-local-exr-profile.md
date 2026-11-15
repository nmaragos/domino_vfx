# ADR-0002 · Local OpenEXR delivery profile

**Status:** Adopted for prototype 0.2 on 2026-11-15

## Context

M01 needs a runnable, application-independent way to verify synthetic EXR handoffs. A receiving party needs explicit frame coverage, image metadata, and referenced-file evidence. Some deliveries need only the existing 0.1 checksum profile.

## Decision

Keep 0.1 readable and add 0.2 for explicitly declared, contiguous single-part scanline EXR sequences. Use the upstream Python library in header-only mode. Compare dimensions from the inclusive data window, channel names as a set, and the declared `colorInteropID` string. The receiver lists dependencies as references to checksum artifacts in the same contract. Render reviewable HTML from the saved JSON report.

The OpenEXR source defines the data window, channel list, and color identification attributes. [OpenEXR Python module](https://openexr.com/en/latest/python.html#the-datawindow-attribute-and-image-size) · [Standard Attributes](https://openexr.com/en/latest/StandardAttributes.html#encoded-image-color-characteristics)

## Consequences

OpenEXR and NumPy are optional for checksum-only validation and HTML rendering. The EXR profile checks declarations and local file presence. Pixel integrity and color-transform correctness require further evidence. Unreadable or unsupported headers need review. A future delivery profile can decide how to cover other storage types, richer dependency discovery, and standards-specific verification.
