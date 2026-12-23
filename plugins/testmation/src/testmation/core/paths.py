"""Dynamic path lookup for the plugin folder and shared data folder.

Other modules must import this module (`from testmation import paths`) and call
`paths.plugin_dir()` / `paths.data_home()` at call time without caching at import
time, so tests can redirect both locations with `monkeypatch.setattr`.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

# Environment variable naming the plugin folder for a child command (see plugin_dir).
PLUGIN_DIR_VARIABLE = "TESTMATION_PLUGIN_DIR"
# Folder names chosen by users (templates, themes): short, lowercase, portable.
SAFE_FOLDER_NAME_PATTERN = r"^[a-z0-9][a-z0-9_-]{0,31}$"
_SAFE_FOLDER_NAME_RE = re.compile(SAFE_FOLDER_NAME_PATTERN)
# Windows refuses these as file or folder names, whatever the extension.
WINDOWS_DEVICE_NAMES = frozenset(
    {"con", "prn", "aux", "nul", "conin$", "conout$"}
    | {f"com{suffix}" for suffix in (*"123456789", "\u00b9", "\u00b2", "\u00b3")}
    | {f"lpt{suffix}" for suffix in (*"123456789", "\u00b9", "\u00b2", "\u00b3")}
)


def is_safe_folder_name(name: object) -> bool:
    """True if `name` can be used as a folder name on every supported system."""
    return (
        isinstance(name, str)
        and _SAFE_FOLDER_NAME_RE.fullmatch(name) is not None
        and name not in WINDOWS_DEVICE_NAMES
    )


def plugin_dir() -> Path:
    """Return the plugins/testmation folder containing this package.

    $TESTMATION_PLUGIN_DIR, which the dashboard sets for the commands it starts, names the
    plugin folder of that dashboard, so a child command reads and writes the same config/
    and template-to-test/ as the process that started it.
    """
    override = os.environ.get(PLUGIN_DIR_VARIABLE)
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[3]


def data_home() -> Path:
    """Return the TestMation data folder: $TESTMATION_HOME, or ~/.testmation."""
    override = os.environ.get("TESTMATION_HOME")
    if not override:
        return Path.home() / ".testmation"
    return Path(override).expanduser().resolve()


def repo_root() -> Path:
    """Return the repository root two levels above plugins/testmation."""
    return plugin_dir().parents[1]


def config_dir() -> Path:
    """Return <plugin_dir>/config (settings defaults, runtime settings, official index, reference.docx)."""
    return plugin_dir() / "config"


def template_to_test_dir() -> Path:
    """Return <plugin_dir>/template-to-test (runtime loaded templates and word/ folder)."""
    return plugin_dir() / "template-to-test"


def default_reference_docx() -> Path:
    """Return <plugin_dir>/config/reference.docx."""
    return config_dir() / "reference.docx"


def testywhere_dir() -> Path:
    """Return <plugin_dir>/testywhere (testywhere.html, themes/, docs/)."""
    return plugin_dir() / "testywhere"


def testywhere_html() -> Path:
    """Return <plugin_dir>/testywhere/testywhere.html."""
    return testywhere_dir() / "testywhere.html"


def themes_dir() -> Path:
    """Return <plugin_dir>/testywhere/themes (built-in themes)."""
    return testywhere_dir() / "themes"


def testywhere_docs_dir() -> Path:
    """Return <plugin_dir>/testywhere/docs."""
    return testywhere_dir() / "docs"


def dashboard_ui_dir() -> Path:
    """Return <plugin_dir>/dashboard (index.html, style.css, app.js, icons.js)."""
    return plugin_dir() / "dashboard"
