"""Verify a Domino UPD Houdini release ZIP without extracting or executing it."""

from __future__ import annotations

from pathlib import Path

if __package__:
    from .build_houdini_bundle import PAYLOAD_NAMES
    from .verify_nuke_bundle import verification_cli, verify_bundle as verify_release_bundle
else:
    from build_houdini_bundle import PAYLOAD_NAMES
    from verify_nuke_bundle import verification_cli, verify_bundle as verify_release_bundle


def verify_bundle(path: Path, expected_sha256: str | None = None) -> tuple[str, list[str]]:
    return verify_release_bundle(
        path, expected_sha256, payload_names=PAYLOAD_NAMES, required_payload_names=PAYLOAD_NAMES
    )


def main(argv: list[str] | None = None) -> int:
    return verification_cli(argv, description=__doc__, integration="Houdini", verify=verify_bundle)


if __name__ == "__main__":
    raise SystemExit(main())
