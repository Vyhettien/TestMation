"""Message catalog for user-facing texts in Vietnamese and English."""

from __future__ import annotations

import functools
import importlib
import json
from pathlib import Path

LANGUAGES: tuple[str, ...] = ("vi", "en")

_CATALOG_DIR = Path(__file__).parent


def current_language() -> str:
    """Return the active language from testmation.settings, defaulting to 'vi'."""
    try:
        settings = importlib.import_module("testmation.core.settings")
    except ModuleNotFoundError as error:
        if error.name in ("testmation.core.settings", "testmation.core"):
            return "vi"
        raise
    return settings.language()


@functools.lru_cache(maxsize=len(LANGUAGES))
def _load_catalog(language: str) -> dict[str, str]:
    path = _CATALOG_DIR / f"{language}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Message catalog {path.name} must be a JSON object")
    return data


def message(code: str, language: str | None = None, **values: object) -> str:
    """Look up a message code in the chosen (or current) language and format it."""
    selected = current_language() if language is None else language
    if selected not in LANGUAGES:
        raise ValueError(f"Unsupported language {selected!r}; expected one of {LANGUAGES}")
    catalog = _load_catalog(selected)
    if code not in catalog:
        raise KeyError(f"Unknown message code {code!r} for language {selected!r}")
    return catalog[code].format(**values)
