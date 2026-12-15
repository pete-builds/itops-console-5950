"""Private record directories (rule L2): owner-only only when the console creates them."""

from __future__ import annotations

from pathlib import Path


def ensure_private_dir(directory: Path) -> None:
    """Create the directory owner-only (0700) if missing; leave an existing one as it is."""
    if directory.is_dir():
        return
    directory.mkdir(mode=0o700, parents=True)
    directory.chmod(0o700)  # mkdir's mode is reduced by the umask
