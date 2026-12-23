"""setup.json and the environment code.

setup.json lives in the data folder and looks like
    {"status": "done" | "declined", "environments": [<code>,...], "declined": [<item>,...]}
`status` is read by the session hook and tm-setup; `environments` by tm.py;
`declined` lists optional items the user said no to (tex, figures).
Standard library only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import tomllib
from pathlib import Path

STATE_FILE = "setup.json"
ENV_CODE_PATTERN = re.compile(r"^[0-9a-f]{12}$")


def env_code(lock_path: Path) -> str:
    """Short hash of uv.lock with line endings normalised; must match tm.py.env_code."""
    content = lock_path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(content).hexdigest()[:12]


class StateUnreadable(Exception):
    """setup.json exists but cannot be read (same rule as tm.py.SetupStateUnreadable)."""

    def __init__(self, path: Path, error: OSError):
        super().__init__(f"{path}: {error}")
        self.path = path
        self.reason = error.strerror or str(error)


def read_state(home: Path) -> dict:
    """setup.json as a dict; missing or broken means "not set up" ({}).

    A file that exists but cannot be opened, for example inside an agent sandbox,
    raises StateUnreadable: reading it as "not set up" would plan a reinstall.
    """
    path = home / STATE_FILE
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError as error:
        raise StateUnreadable(path, error) from error
    try:
        state = json.loads(text)
    except ValueError:
        return {}
    return state if isinstance(state, dict) else {}


def write_state(home: Path, state: dict) -> None:
    """Write setup.json atomically: a crash never leaves a half-written file."""
    home.mkdir(parents=True, exist_ok=True)
    text = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=home, prefix=".setup.json.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, home / STATE_FILE)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def status(state: dict) -> str:
    value = state.get("status")
    return value if value in ("done", "declined") else "missing"


def environments(state: dict) -> list[str]:
    listed = state.get("environments")
    if not isinstance(listed, list):
        return []
    return [code for code in listed if isinstance(code, str) and ENV_CODE_PATTERN.fullmatch(code)]


def declined_items(state: dict) -> list[str]:
    listed = state.get("declined")
    return [item for item in listed if isinstance(item, str)] if isinstance(listed, list) else []


def locked_packages(lock_path: Path, extra: str | None = None) -> list[str]:
    """`name version` of every locked package the core (or one extra) brings in.

    For an extra, only the packages the core does not already bring are listed,
    so the two lists can be shown one after the other.
    """
    data = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    by_name: dict[str, list[dict]] = {}
    for package in data.get("package", []):
        by_name.setdefault(package["name"], []).append(package)
    root = by_name.get("testmation", [{}])[0]
    core = _closure(by_name, [dep["name"] for dep in root.get("dependencies", [])])
    if extra is None:
        names = core
    else:
        wanted = [dep["name"] for dep in root.get("optional-dependencies", {}).get(extra, [])]
        names = _closure(by_name, wanted) - core
    # A package can have one entry per Python range; uv picks one at install time.
    return [f"{name} {'/'.join(_versions(by_name[name]))}" for name in sorted(names) if name in by_name]


def _versions(entries: list[dict]) -> list[str]:
    numbers = {entry["version"] for entry in entries}
    return sorted(numbers, key=lambda version: [int(part) if part.isdigit() else 0 for part in version.split(".")])


def _closure(by_name: dict[str, list[dict]], start: list[str]) -> set[str]:
    seen: set[str] = set()
    pending = list(start)
    while pending:
        name = pending.pop()
        if name in seen or name not in by_name:
            continue
        seen.add(name)
        for entry in by_name[name]:
            pending.extend(dep["name"] for dep in entry.get("dependencies", []))
    return seen
