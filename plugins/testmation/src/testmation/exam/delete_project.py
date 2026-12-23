"""`delete`: move one exam folder to the Windows Recycle Bin.

    delete <project name | path of an exam folder>

A bare name (no folder part) is a project of the projects folder; `.\\name` or a full
path means that folder. Only a TestMation project (a folder with .testmation/project.json)
is moved, never one given as a link or junction, and never one that is or holds the
projects folder, the home, Documents, data or plugin folder. Nothing is deleted for good:
on a drive without a Recycle Bin, or one set to delete at once or too small for the
folder, the command refuses. The result goes to stdout, a problem to stderr.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import stat
import sys
import unicodedata
from ctypes import wintypes
from pathlib import Path

from testmation.cli import ExitCode
from testmation.core import paths, settings
from testmation.exam import project
from testmation.i18n import message


class DeleteRefused(Exception):
    """The folder must not, or cannot, go to the Recycle Bin; `args[0]` is the message."""


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for `delete`."""
    parser.add_argument("target", help=message("delete.help.target"))


def run(args: argparse.Namespace) -> int:
    """Execute `testmation delete`."""
    try:
        folder = _project_folder(args.target)
        _check_recycle_bin(folder)
        _send_to_recycle_bin(folder)
        if os.path.lexists(folder):  # Windows reported success yet kept the folder
            raise DeleteRefused(message("delete.error.failed", path=str(folder), error=0))
    except DeleteRefused as refused:
        print(refused.args[0], file=sys.stderr)
        return ExitCode.ERROR
    print(message("delete.done", path=str(folder)))
    return ExitCode.OK


def _project_folder(target: str) -> Path:
    """The exam folder `target` names, after every safety check."""
    root = settings.projects_root()
    name = unicodedata.normalize("NFC", target)
    if _is_bare_name(name):
        given = root / name
    else:
        given = Path(os.path.abspath(Path(target).expanduser()))
    # A link or junction would send its target's files, or only the link, to the bin.
    if given.is_symlink() or _is_junction(given):
        raise DeleteRefused(message("delete.error.link", path=str(given)))
    folder = given.resolve()
    if not (folder / project.MARKER_DIR / project.MARKER_FILE).is_file():
        raise DeleteRefused(message("delete.error.not_project", path=str(folder)))
    if folder.parent == folder or any(_holds(folder, kept) for kept in _kept_folders(root)):
        raise DeleteRefused(message("delete.error.projects_root", path=str(folder)))
    return folder


def _is_bare_name(text: str) -> bool:
    return project.is_safe_project_name(text) and not any(sep in text for sep in "/\\:") and text not in (".", "..")


def _is_junction(path: Path) -> bool:
    is_junction = getattr(os.path, "isjunction", None)  # Python 3.12+
    if is_junction is not None:
        return bool(is_junction(path))
    # Python 3.11: a junction is a mount-point reparse point (OneDrive files are other kinds).
    try:
        tag = getattr(os.lstat(path), "st_reparse_tag", 0)
    except OSError:
        return False
    return tag == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)


def _kept_folders(root: Path) -> list[Path]:
    """Folders that must outlive any delete, with every folder holding them."""
    return [root, Path.home(), settings.documents_dir(), paths.data_home(), paths.plugin_dir()]


def _holds(folder: Path, kept: Path) -> bool:
    """True when `folder` is `kept` or holds it."""
    try:
        kept = kept.resolve()
    except OSError:
        return False
    return kept == folder or kept.is_relative_to(folder)


# --- Windows Recycle Bin ------------------------------------------------------------------------

_DRIVE_FIXED = 3
_DRIVE_REMOVABLE = 2
_FO_DELETE = 3
_FOF_SILENT = 0x0004
_FOF_NOCONFIRMATION = 0x0010
_FOF_ALLOWUNDO = 0x0040
_FOF_NOERRORUI = 0x0400
_FOF_WANTNUKEWARNING = 0x4000
_BITBUCKET_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume"
# shellapi.h packs its structures to 1 byte on 32-bit Windows only.
_PACK = 1 if ctypes.sizeof(ctypes.c_void_p) == 4 else 8


class _SHQUERYRBINFO(ctypes.Structure):
    _pack_ = _PACK
    _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _pack_ = _PACK
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", ctypes.c_ushort),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


def _check_recycle_bin(folder: Path) -> None:
    """Refuse unless the folder can really go to the Recycle Bin: a local disk with a bin,
    not set to delete at once, and big enough for the folder. Windows would otherwise
    delete for good, or ask in a dialog nobody may see (a dashboard runs hidden)."""
    if os.name != "nt":
        raise DeleteRefused(message("delete.error.windows_only"))
    refused = DeleteRefused(message("delete.error.no_recycle_bin", path=str(folder)))
    drive = os.path.splitdrive(str(folder))[0] + "\\"
    kind = ctypes.windll.kernel32.GetDriveTypeW(drive)
    info = _SHQUERYRBINFO(cbSize=ctypes.sizeof(_SHQUERYRBINFO))
    if kind not in (_DRIVE_FIXED, _DRIVE_REMOVABLE) or ctypes.windll.shell32.SHQueryRecycleBinW(drive, ctypes.byref(info)) != 0:
        raise refused
    nuke, capacity_mb = _bin_limits(folder)
    if nuke or (capacity_mb is not None and _size(folder) > capacity_mb * 1024 * 1024):
        raise refused


def _bin_limits(folder: Path) -> tuple[bool, int | None]:
    """(delete at once?, bin size in MB or None when unknown) of the folder's drive, as the
    Recycle Bin properties set them for this user."""
    import winreg

    drive = os.path.splitdrive(str(folder))[0] + "\\"
    volume = ctypes.create_unicode_buffer(64)
    if not ctypes.windll.kernel32.GetVolumeNameForVolumeMountPointW(drive, volume, len(volume)):
        return False, None
    guid = volume.value[volume.value.find("{"):volume.value.find("}") + 1]
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _BITBUCKET_KEY + "\\" + guid) as key:
            values = {}
            for name in ("NukeOnDelete", "MaxCapacity"):
                try:
                    values[name] = int(winreg.QueryValueEx(key, name)[0])
                except OSError:
                    pass
    except OSError:  # never opened in Explorer: the Windows defaults (recycle, a share of the disk)
        return False, None
    return bool(values.get("NukeOnDelete", 0)), values.get("MaxCapacity")


def _size(folder: Path) -> int:
    total = 0
    for base, _dirs, files in os.walk(folder):
        for file in files:
            try:
                total += os.lstat(os.path.join(base, file)).st_size
            except OSError:
                pass
    return total


def _send_to_recycle_bin(folder: Path) -> None:
    """Move `folder` to the Recycle Bin without any dialog. FOF_WANTNUKEWARNING stays as a
    last guard: should Windows still have to delete for good, it asks instead."""
    operation = _SHFILEOPSTRUCTW(
        wFunc=_FO_DELETE,
        pFrom=str(folder) + "\0",  # the list ends with a second NUL, added by ctypes
        fFlags=_FOF_ALLOWUNDO | _FOF_NOCONFIRMATION | _FOF_SILENT | _FOF_NOERRORUI | _FOF_WANTNUKEWARNING,
    )
    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operation))
    if result != 0 or operation.fAnyOperationsAborted:
        code = result or "aborted"
        raise DeleteRefused(message("delete.error.failed", path=str(folder), error=code))
