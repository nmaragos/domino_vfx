"""Prepare isolated synthetic workspaces for the desktop DCC launcher."""

from pathlib import Path


def prepare_demo(host: str, workspace: Path) -> None:
    """Build the Copperline reference deliveries in a fresh demo workspace."""
    if host not in ("nuke", "houdini"):
        raise ValueError(f"Unsupported demo host: {host!r}")
    from tools.generate_visual_demo import build_demo

    build_demo(workspace)
