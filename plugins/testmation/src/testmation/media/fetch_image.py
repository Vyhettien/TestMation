"""`fetch-image` command: `cli.py` loads this module by the command's
name; the work is done in `media.py`."""

from __future__ import annotations

from testmation.media.media import register, run

__all__ = ["register", "run"]
