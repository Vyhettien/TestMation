"""Find the tools TestMation uses on this machine.

Standard library only: `setup` runs before the plugin's Python environment
exists. Nothing here installs, downloads or writes anything.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

# Python versions the plugin's packages are locked for (pyproject requires >=3.11).
PYTHON_REQUEST = ">=3.11,<3.15"
MIN_PYTHON = (3, 11)


@dataclass
class Tool:
    """One tool: whether it is there, where, which version, and a short note key."""

    key: str
    found: bool
    path: str = ""
    version: str = ""
    details: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def find_executable(names: tuple[str, ...], extra_dirs: tuple[Path, ...] = ()) -> Path | None:
    """First matching file in an absolute PATH entry, then in `extra_dirs`.

    PATH is walked by hand on purpose: shutil.which on Windows may look in the
    current (exam) folder first, where a planted program could run instead.
    """
    folders: list[Path] = []
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        cleaned = entry.strip().strip('"')
        if cleaned and Path(cleaned).is_absolute():
            folders.append(Path(cleaned))
    folders.extend(extra_dirs)
    for folder in folders:
        for name in names:
            candidate = folder / name
            if candidate.is_file():
                return candidate
    return None


def exe_names(stem: str) -> tuple[str, ...]:
    return (f"{stem}.exe",) if os.name == "nt" else (stem,)


def first_line_of(command: list[str]) -> str:
    """First non-empty output line of `command`, or "" if it cannot run."""
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    for line in (completed.stdout + "\n" + completed.stderr).splitlines():
        if line.strip():
            return line.strip()
    return ""


def version_in(text: str) -> str:
    match = re.search(r"\d+(?:\.\d+)+", text)
    return match.group(0) if match else ""


def find_python() -> Tool:
    """The Python running this code: setup always runs under the launcher's Python."""
    version = ".".join(str(part) for part in sys.version_info[:3])
    return Tool("python", sys.version_info >= MIN_PYTHON, sys.executable, version)


def find_uv(home: Path) -> Tool:
    path = find_executable(exe_names("uv"), (home / "bin",))
    if path is None:
        return Tool("uv", False)
    return Tool("uv", True, str(path), version_in(first_line_of([str(path), "--version"])))


def find_pandoc() -> Tool:
    """Pandoc on the machine; informational, the plugin uses the copy in pypandoc_binary."""
    path = find_executable(exe_names("pandoc"))
    if path is None:
        return Tool("pandoc", False)
    return Tool("pandoc", True, str(path), version_in(first_line_of([str(path), "--version"])))


def tinytex_dir(home: Path) -> Path:
    """Where setup installs TinyTeX: <data folder>/tinytex when that path is ASCII
    (spaces are fine). TinyTeX stops in a path with other letters ("Can't get long
    name", even through the 8.3 short path), so on Windows it then goes to a
    folder of this user only: %ProgramData%/TestMation/<user SID>/tinytex."""
    target = home / "tinytex"
    if os.name != "nt" or str(target).isascii():
        return target
    return private_tex_root() / "tinytex"


def private_tex_root() -> Path:
    from testmation.core import winsec

    return Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "TestMation" / winsec.current_user_sid()


def tinytex_is_trusted(home: Path, root: Path) -> bool:
    """A TinyTeX outside the data folder is used only from a folder this user owns:
    anyone can create folders in %ProgramData% and plant programs there."""
    if root.parent == home:
        return True
    from testmation.core import winsec

    return winsec.owner_sid(root.parent) == winsec.current_user_sid()


def tinytex_bin(home: Path) -> Path | None:
    """bin folder of a complete TinyTeX that setup installed (see tinytex_dir); setup
    moves TinyTeX into place only after its packages are checked."""
    root = tinytex_dir(home)
    folders = [root / "bin" / "windows"] if os.name == "nt" else sorted(root.glob("bin/*"))
    for folder in folders:
        if (folder / exe_names("pdflatex")[0]).is_file() and tinytex_is_trusted(home, root):
            return folder
    return None


def find_tex(home: Path) -> Tool:
    """pdflatex/lualatex on PATH (MiKTeX, TeX Live), else a TinyTeX installed by setup."""
    extra = tuple(folder for folder in (tinytex_bin(home),) if folder is not None)
    pdflatex = find_executable(exe_names("pdflatex"), extra)
    if pdflatex is None:
        return Tool("tex", False)
    lualatex = find_executable(exe_names("lualatex"), (pdflatex.parent,))
    banner = first_line_of([str(pdflatex), "--version"])
    distribution = "MiKTeX" if "MiKTeX" in banner else ("TinyTeX" if "tinytex" in str(pdflatex).lower() else "TeX Live")
    details = {"distribution": distribution, "lualatex": str(lualatex) if lualatex else ""}
    return Tool("tex", True, str(pdflatex), version_in(banner), details)


def _registered_app(exe: str) -> str:
    """Path of an application registered under Windows "App Paths", or ""."""
    if os.name != "nt":
        return ""
    import winreg

    key_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, key_path) as key:
                value, _ = winreg.QueryValueEx(key, "")
        except OSError:
            continue
        if value and Path(str(value).strip('"')).is_file():
            return str(value).strip('"')
    return ""


def find_docx_viewer() -> Tool:
    """Word or LibreOffice, needed only to look at.docx pages."""
    word = _registered_app("WINWORD.EXE")
    if word:
        return Tool("docx_viewer", True, word, details={"program": "Word"})
    office = _registered_app("soffice.exe") or str(find_executable(exe_names("soffice")) or "")
    if office:
        return Tool("docx_viewer", True, office, details={"program": "LibreOffice"})
    return Tool("docx_viewer", False)


def env_site_packages(env_dir: Path) -> Path:
    if os.name == "nt":
        return env_dir / "Lib" / "site-packages"
    matches = sorted((env_dir / "lib").glob("python3*/site-packages"))
    return matches[0] if matches else env_dir / "lib" / "site-packages"


def find_ffmpeg(env_dir: Path) -> Tool:
    """ffmpeg on PATH, else the copy that the `mp4` extra (imageio-ffmpeg) brings."""
    path = find_executable(exe_names("ffmpeg"))
    if path is not None:
        return Tool("ffmpeg", True, str(path), version_in(first_line_of([str(path), "-version"])))
    binaries = env_site_packages(env_dir) / "imageio_ffmpeg" / "binaries"
    bundled = sorted(binaries.glob("ffmpeg*")) if binaries.is_dir() else []
    if bundled:
        return Tool("ffmpeg", True, str(bundled[0]), details={"source": "imageio-ffmpeg"})
    return Tool("ffmpeg", False)


def has_package(env_dir: Path, import_name: str) -> bool:
    """True if the environment has the package (checked on disk, without running it)."""
    site = env_site_packages(env_dir)
    return (site / import_name).is_dir() or (site / f"{import_name}.py").is_file()


def find_all(home: Path, env_dir: Path) -> dict[str, Tool]:
    tools = (
        find_python(),
        find_uv(home),
        find_pandoc(),
        find_tex(home),
        find_docx_viewer(),
        find_ffmpeg(env_dir),
    )
    return {tool.key: tool for tool in tools}
