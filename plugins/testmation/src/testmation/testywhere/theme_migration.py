"""Startup step: older versions kept the user's themes ("packs") in <data folder>/packs/.

`migrate_user_themes` moves that folder to <data folder>/themes/ once. When both folders exist,
each file of packs/ that themes/ does not have yet is moved; a file themes/ already has is never
overwritten and stays in packs/. Nothing is ever deleted except packs/ itself once it is empty.
A move that fails is reported and the command still runs: the themes stay where they were.
"""

from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path

from testmation.core import paths
from testmation.i18n import message

LEGACY_DIRNAME = "packs"
THEMES_DIRNAME = "themes"


def migrate_user_themes(_args: argparse.Namespace | None) -> None:
    """Startup step (cli.STARTUP_STEPS); always lets the command run."""
    home = paths.data_home()
    legacy = home / LEGACY_DIRNAME
    target = home / THEMES_DIRNAME
    try:
        if not _is_folder(legacy):
            return
        if not os.path.lexists(target):
            _move(legacy, target)
            _report(message("theme.migrate.moved", old=str(legacy), new=str(target)))
            return
        kept = _merge(legacy, target)
    except OSError as error:
        if isinstance(error, FileNotFoundError) and not os.path.lexists(legacy):
            return  # another command moved it at the same moment
        _report(message("theme.migrate.failed", old=str(legacy), new=str(target),
                        reason=error.strerror or str(error)))
        return
    if kept:
        _report(message("theme.migrate.kept", old=str(legacy), new=str(target), files=", ".join(kept)))


def _is_folder(path: Path) -> bool:
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except FileNotFoundError:
        return False


def _merge(legacy: Path, target: Path) -> list[str]:
    """Move every entry of `legacy` that `target` lacks; return the names left behind."""
    kept: list[str] = []
    for entry in sorted(legacy.iterdir(), key=lambda path: path.name.lower()):
        if entry.name.startswith("."):
            continue  # work folders of an install that was stopped: not a theme
        if os.path.lexists(target / entry.name):
            kept.append(entry.name)
            continue
        _move(entry, target / entry.name)
    if not any(legacy.iterdir()):
        legacy.rmdir()
    return kept


def _move(source: Path, target: Path) -> None:
    # A rename on the same drive: atomic, and nothing is copied or deleted.
    os.replace(source, target)


def _report(text: str) -> None:
    print(text, file=sys.stderr)
