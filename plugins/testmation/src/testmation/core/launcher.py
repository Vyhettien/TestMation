"""Build the dashboard launcher, dashboard/TestMationDashboard.exe, on the user's machine.

The launcher is compiled here rather than shipped: a file built locally carries no
"downloaded from the Internet" mark, so Windows SmartScreen never asks about it, and the
repository holds no binary. It is built quietly (no output) by `setup install` and by the
`dashboard` command, only on Windows, and only when the .exe is missing or older than its
source in dashboard/launcher/. The compiler is the csc.exe that ships with .NET Framework 4.

A failed build is not fatal: the reason is written to <data folder>/logs/launcher.log, and
a fallback shortcut, dashboard/TestMationDashboard.lnk, is made instead. It starts the same
command with Python (pythonw.exe when there is one, so no console window), so every Windows
machine gets something to click, even one without csc.exe. A later successful build removes it.

Only the standard library is used: `setup install` runs before the plugin's environment exists.
"""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import time
import uuid
from pathlib import Path

EXE_NAME = "TestMationDashboard.exe"
SHORTCUT_NAME = "TestMationDashboard.lnk"
DESKTOP_SHORTCUT_NAME = "TestMation Dashboard.lnk"
SOURCE_NAME = "TestMationDashboard.cs"
ICON_NAME = "TestMationDashboard.ico"
BUILD_TIMEOUT_SECONDS = 120
# CLSID of a Windows shell link (.lnk), MS-SHLLINK 2.1.
SHELL_LINK_CLSID = uuid.UUID("00021401-0000-0000-C000-000000000046")


def exe_path(plugin: Path) -> Path:
    return plugin / "dashboard" / EXE_NAME


def shortcut_path(plugin: Path) -> Path:
    return plugin / "dashboard" / SHORTCUT_NAME


def find_csc() -> Path | None:
    """Return the .NET Framework 4 C# compiler, 64-bit first, or None."""
    windir = Path(os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows")
    for framework in ("Framework64", "Framework"):
        candidate = windir / "Microsoft.NET" / framework / "v4.0.30319" / "csc.exe"
        if candidate.is_file():
            return candidate
    return None


def needs_build(plugin: Path) -> bool:
    """True when the source exists and the .exe is missing or older than the source or icon."""
    sources = [plugin / "dashboard" / "launcher" / name for name in (SOURCE_NAME, ICON_NAME)]
    if not sources[0].is_file():
        return False  # a plugin copy without the launcher source: nothing to build
    exe = exe_path(plugin)
    if not exe.is_file():
        return True
    built = exe.stat().st_mtime
    return any(source.is_file() and source.stat().st_mtime > built for source in sources)


def ensure_built(plugin: Path, home: Path) -> bool:
    """Build the launcher when needed. Returns True when an up-to-date .exe is in place;
    otherwise the fallback shortcut is (re)made."""
    if os.name != "nt":
        return False
    if not needs_build(plugin):
        return exe_path(plugin).is_file()
    if _compile(plugin, home):
        shortcut_path(plugin).unlink(missing_ok=True)  # the .exe replaces the fallback
        return True
    make_shortcut(plugin, home)
    return False


def _compile(plugin: Path, home: Path) -> bool:
    csc = find_csc()
    if csc is None:
        _log(home, "csc.exe (.NET Framework 4) was not found; the launcher was not built.")
        return False

    launcher = plugin / "dashboard" / "launcher"
    exe = exe_path(plugin)
    partial = exe.with_name(exe.name + ".part")
    command = [
        str(csc), "/nologo", "/target:winexe", "/optimize+", "/codepage:65001",
        "/reference:System.Windows.Forms.dll", f"/out:{partial}",
    ]
    if (launcher / ICON_NAME).is_file():
        command.append(f"/win32icon:{launcher / ICON_NAME}")
    command.append(str(launcher / SOURCE_NAME))
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=BUILD_TIMEOUT_SECONDS, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        _log(home, f"csc could not run: {error}")
        partial.unlink(missing_ok=True)
        return False
    if completed.returncode != 0 or not partial.is_file():
        _log(home, f"csc exited with {completed.returncode}:\n{completed.stdout}{completed.stderr}")
        partial.unlink(missing_ok=True)
        return False
    try:
        os.replace(partial, exe)  # never leave a half-written .exe in place
    except OSError as error:  # e.g. the old .exe is running right now
        _log(home, f"could not replace {exe}: {error}")
        partial.unlink(missing_ok=True)
        return False
    return True


def find_python(home: Path) -> Path | None:
    """The Python that runs tm.py, found the way the skills find it: `python` on PATH first,
    then the one tm-setup installs into <data folder>/bin. pythonw.exe beside it is preferred."""
    candidates: list[Path] = []
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        folder = folder.strip().strip('"')
        # The WindowsApps "python.exe" only opens the Microsoft Store.
        if folder and "windowsapps" not in folder.lower():
            candidates.append(Path(folder) / "python.exe")
    candidates.append(home / "bin" / "python.exe")
    for python in candidates:
        if python.is_file():
            windowless = python.with_name("pythonw.exe")
            return windowless if windowless.is_file() else python
    return None


def make_shortcut(plugin: Path, home: Path) -> bool:
    """Make dashboard/TestMationDashboard.lnk: Python running `tm.py dashboard --detach`."""
    python = find_python(home)
    if python is None:
        _log(home, "no Python was found; the fallback shortcut was not made.")
        return False
    powershell = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
    if powershell is None:
        _log(home, "PowerShell was not found; the fallback shortcut was not made.")
        return False
    icon = plugin / "dashboard" / "launcher" / ICON_NAME
    link = shortcut_path(plugin)
    # WScript.Shell's CreateShortcut loses non-ANSI letters (a Vietnamese folder name), so the
    # link starts as an empty MS-SHLLINK header written here and is filled in through
    # Shell.Application, whose ShellLinkObject is Unicode.
    link.parent.mkdir(parents=True, exist_ok=True)
    link.write_bytes(struct.pack(
        "<I16sIIQQQIIIHHII", 0x4C, SHELL_LINK_CLSID.bytes_le, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0,
    ))
    # Values travel in environment variables, so no path needs quoting inside the script.
    env = {
        **os.environ,
        "TM_FOLDER": str(link.parent),
        "TM_NAME": link.name,
        "TM_TARGET": str(python),
        "TM_ARGS": f'"{plugin / "tm.py"}" dashboard --detach',
        "TM_DIR": str(plugin),
        "TM_ICON": str(icon if icon.is_file() else python),
    }
    script = (
        "$link = (New-Object -ComObject Shell.Application).Namespace($env:TM_FOLDER).ParseName($env:TM_NAME).GetLink; "
        "$link.Path = $env:TM_TARGET; $link.Arguments = $env:TM_ARGS; "
        "$link.WorkingDirectory = $env:TM_DIR; $link.SetIconLocation($env:TM_ICON, 0); "
        "$link.Description = 'TestMation Dashboard'; $link.ShowCommand = 7; $link.Save()"
    )
    try:
        completed = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
            env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=BUILD_TIMEOUT_SECONDS, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        link.unlink(missing_ok=True)
        _log(home, f"the fallback shortcut could not be made: {error}")
        return False
    if completed.returncode != 0 or completed.stderr.strip():
        link.unlink(missing_ok=True)
        _log(home, f"the fallback shortcut could not be made ({completed.returncode}):\n{completed.stdout}{completed.stderr}")
        return False
    return True


def _log(home: Path, text: str) -> None:
    logs = home / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with (logs / "launcher.log").open("a", encoding="utf-8") as handle:
        handle.write(f"[{stamp}] {text.rstrip()}\n")


def desktop_dir() -> Path:
    """Return the user's real Windows Desktop folder (handles OneDrive redirection).

    Tests may override with `TESTMATION_DESKTOP_DIR`.
    """
    override = os.environ.get("TESTMATION_DESKTOP_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        try:
            import ctypes

            class _GUID(ctypes.Structure):
                _fields_ = [
                    ("Data1", ctypes.c_ulong),
                    ("Data2", ctypes.c_ushort),
                    ("Data3", ctypes.c_ushort),
                    ("Data4", ctypes.c_ubyte * 8),
                ]

            # FOLDERID_Desktop = {B4BFCC3A-DB2C-424C-B029-7FE99A87C641}
            folder_id = _GUID(
                0xB4BFCC3A, 0xDB2C, 0x424C, (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41)
            )
            ptr = ctypes.c_void_p()
            shell32 = ctypes.windll.shell32
            ole32 = ctypes.windll.ole32
            hr = shell32.SHGetKnownFolderPath(ctypes.byref(folder_id), 0, None, ctypes.byref(ptr))
            if hr == 0 and ptr.value:
                try:
                    raw = ctypes.wstring_at(ptr.value)
                    if raw:
                        return Path(raw)
                finally:
                    ole32.CoTaskMemFree(ptr)
        except Exception:
            pass
    return Path.home() / "Desktop"


def desktop_shortcut_path(desktop: Path | None = None) -> Path:
    return (desktop if desktop is not None else desktop_dir()) / DESKTOP_SHORTCUT_NAME


def _write_windows_shortcut(
    link: Path,
    *,
    target: Path,
    arguments: str,
    working_dir: Path,
    icon: Path,
    description: str,
    show_command: int = 1,
) -> tuple[bool, str]:
    """Write a Unicode-safe Windows .lnk file via MS-SHLLINK header + Shell.Application."""
    powershell = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
    if powershell is None:
        return False, "PowerShell was not found."
    link.parent.mkdir(parents=True, exist_ok=True)
    link.write_bytes(
        struct.pack(
            "<I16sIIQQQIIIHHII",
            0x4C,
            SHELL_LINK_CLSID.bytes_le,
            0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0,
        )
    )
    env = {
        **os.environ,
        "TM_FOLDER": str(link.parent),
        "TM_NAME": link.name,
        "TM_TARGET": str(target),
        "TM_ARGS": arguments,
        "TM_DIR": str(working_dir),
        "TM_ICON": str(icon),
        "TM_DESC": description,
        "TM_SHOW": str(int(show_command)),
    }
    script = (
        "$link = (New-Object -ComObject Shell.Application).Namespace($env:TM_FOLDER).ParseName($env:TM_NAME).GetLink; "
        "$link.Path = $env:TM_TARGET; $link.Arguments = $env:TM_ARGS; "
        "$link.WorkingDirectory = $env:TM_DIR; $link.SetIconLocation($env:TM_ICON, 0); "
        "$link.Description = $env:TM_DESC; $link.ShowCommand = [int]$env:TM_SHOW; $link.Save()"
    )
    try:
        completed = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=BUILD_TIMEOUT_SECONDS,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        link.unlink(missing_ok=True)
        return False, str(error)
    if completed.returncode != 0 or completed.stderr.strip():
        link.unlink(missing_ok=True)
        detail = (completed.stderr or completed.stdout or f"exit {completed.returncode}").strip()
        return False, detail
    return True, ""


def create_desktop_shortcut(
    plugin: Path,
    home: Path,
    *,
    desktop: Path | None = None,
) -> tuple[Path | None, str]:
    """Create or update `TestMation Dashboard.lnk` on the user's Desktop.

    Points to `dashboard/TestMationDashboard.exe` when available (building it if needed),
    otherwise falls back to `pythonw.exe tm.py dashboard --detach`.
    """
    if os.name != "nt":
        return None, "Desktop shortcut creation is only supported on Windows."
    ensure_built(plugin, home)
    exe = exe_path(plugin)
    icon_file = plugin / "dashboard" / "launcher" / ICON_NAME
    if exe.is_file():
        target = exe
        args = ""
        work_dir = exe.parent
        icon = icon_file if icon_file.is_file() else exe
        show_cmd = 1
    else:
        py = find_python(home)
        if py is None:
            return None, "Neither TestMationDashboard.exe nor Python was found."
        target = py
        args = f'"{plugin / "tm.py"}" dashboard --detach'
        work_dir = plugin
        icon = icon_file if icon_file.is_file() else py
        show_cmd = 7
    link = desktop_shortcut_path(desktop)
    ok, reason = _write_windows_shortcut(
        link,
        target=target,
        arguments=args,
        working_dir=work_dir,
        icon=icon,
        description="TestMation Dashboard",
        show_command=show_cmd,
    )
    if not ok:
        _log(home, f"desktop shortcut could not be made: {reason}")
        return None, reason
    return link, ""


def remove_desktop_shortcut(*, desktop: Path | None = None) -> tuple[bool, Path]:
    """Delete `TestMation Dashboard.lnk` from Desktop if it exists. Returns `(removed, path)`."""
    link = desktop_shortcut_path(desktop)
    if not link.exists():
        return False, link
    link.unlink()
    return True, link
