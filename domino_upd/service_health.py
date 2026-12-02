"""Read-only local protocol identity; fingerprints are diagnostics, not authentication."""

from hashlib import sha256
import os
from pathlib import Path


def workspace_fingerprint(root: Path) -> str:
    return sha256(os.path.normcase(str(root.resolve(strict=True))).encode("utf-8")).hexdigest()


def health(root: Path) -> dict:
    return {"service": "domino-upd", "api_version": 1,
            "workspace_fingerprint": workspace_fingerprint(root),
            "capabilities": ["saved-runs", "nuke-output-binding", "houdini-output-binding", "usd-product-provenance", "receiver-digest-binding", "visual-frame-evidence"]}
