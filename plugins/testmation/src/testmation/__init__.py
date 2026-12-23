"""TestMation plugin: the fixed Python commands that agents call through tm.py."""

from __future__ import annotations

import tomllib
from pathlib import Path

# The plugin runs straight from its own folder: the shared Python environment holds
# packages only, so there is no installed metadata to ask.
# pyproject.toml is therefore the one place the version is written.
_PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def _read_version() -> str:
    data = tomllib.loads(_PYPROJECT.read_text(encoding="utf-8"))
    return data["project"]["version"]


__version__ = _read_version()
