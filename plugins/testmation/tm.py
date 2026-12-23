#!/usr/bin/env python3
"""TestMation launcher: agents call every plugin command through this file.

    python tm.py <command> [arguments]

It uses only the Python standard library, so it runs before any package is
installed:

* `--version` prints the plugin version without touching any environment.
* `setup` is always accepted (first install).
* Every other command runs only when setup is done for this plugin's package
  list; otherwise the launcher stops with exit code 3 ("not set up") and the
  calling skill switches to tm-setup.

The Python environment lives in <data folder>/venv/<code>, where <code> is a
short hash of uv.lock: installs with the same package list share one
environment, and a plugin update that changes the list needs a new one.
The environment holds packages only; the plugin code runs straight from this
folder through PYTHONPATH. Ordinary commands run uv with --no-sync and
--offline, so they can never download anything.

The data folder is $TESTMATION_HOME, or ~/.testmation. Its setup.json, written
by `setup`, looks like {"status": "done" | "declined", "environments": [<code>,...]}.
`environments` lists the environments created with the user's consent; a
command runs when the environment for this uv.lock is listed and intact.
`status` is for the session hook and tm-setup: declining the packages
of an update must not stop an older install whose environment is ready.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

if sys.version_info < (3, 11):
    # Exit code 3 sends the calling skill to tm-setup, which finds a suitable Python.
    print("TestMation cần Python 3.11 trở lên. / TestMation needs Python 3.11 or newer.", file=sys.stderr)
    sys.exit(3)

import tomllib  # noqa: E402 (needs the version check above)

PLUGIN_DIR = Path(__file__).resolve().parent

EXIT_ERROR = 1
EXIT_NOT_SET_UP = 3  # the CLI specification

NOT_SET_UP_MESSAGE = (
    "TestMation chưa cài đặt xong cho bản plugin này: hãy chạy skill tm-setup.\n"
    "TestMation is not set up for this plugin version yet: run the tm-setup skill."
)
# setup.json exists but this process may not read it: an agent sandbox (Antigravity
# CLI) lets a command list the data folder but not open files outside the workspace.
# Reporting "not set up" here would send the agent to reinstall a working setup.
NO_ACCESS_MESSAGE = (
    "Không đọc được {path} ({reason}). Đây không phải lỗi cài đặt: lệnh đang chạy không được "
    "quyền đọc thư mục dữ liệu {folder}, thường do vùng cách ly (sandbox) của agent. Đừng chạy "
    "tm-setup. Hãy mở file đó bằng công cụ đọc file rồi chạy lại lệnh (có thể phải thử thêm "
    "một lần), hoặc cho agent quyền vào thư mục này (Antigravity CLI: --add-dir \"{folder}\").\n"
    "Cannot read {path} ({reason}). This is not a setup problem: the running command may not "
    "read the data folder {folder}, usually because of the agent's sandbox. Do not run tm-setup. "
    "Open that file with your file-reading tool and run the command again (it may take one more "
    "try), or give the agent access to the folder (Antigravity CLI: --add-dir \"{folder}\")."
)
NO_UV_MESSAGE = (
    "Không tìm thấy uv (chương trình chạy Python của plugin): hãy chạy skill tm-setup.\n"
    "uv (the program that runs the plugin's Python) was not found: run the tm-setup skill."
)


def data_home() -> Path:
    """The TestMation data folder: $TESTMATION_HOME, or ~/.testmation, as an absolute path.

    uv resolves a relative environment path against the plugin folder, so a
    relative value is made absolute here, against the current folder.
    """
    override = os.environ.get("TESTMATION_HOME")
    if not override:
        return Path.home() / ".testmation"
    return Path(override).expanduser().resolve()


def plugin_version(plugin_dir: Path = PLUGIN_DIR) -> str:
    data = tomllib.loads((plugin_dir / "pyproject.toml").read_text(encoding="utf-8"))
    return data["project"]["version"]


def env_code(lock_path: Path) -> str:
    """Short hash of uv.lock, the name of the environment for this package list.

    Line endings are normalised first: a git checkout on Windows may turn LF into
    CRLF, and the same package list must give the same environment.
    """
    content = lock_path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(content).hexdigest()[:12]


class SetupStateUnreadable(Exception):
    """setup.json exists but cannot be read, so whether setup was done is unknown."""

    def __init__(self, path: Path, error: OSError):
        super().__init__(f"{path}: {error}")
        self.path = path
        self.reason = error.strerror or str(error)


def read_setup_state(home: Path) -> dict:
    """Content of setup.json; a missing or broken file means "not set up".

    A file that exists but cannot be opened raises SetupStateUnreadable instead.
    """
    path = home / "setup.json"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError as error:
        raise SetupStateUnreadable(path, error) from error
    try:
        state = json.loads(text)
    except ValueError:
        return {}
    return state if isinstance(state, dict) else {}


def env_is_ready(home: Path, code: str) -> bool:
    """The environment for this package list was created by setup and is intact."""
    environments = read_setup_state(home).get("environments")
    if not isinstance(environments, list) or code not in environments:
        return False
    return env_is_intact(home / "venv" / code)


def env_is_intact(env_dir: Path) -> bool:
    """The environment's interpreter and the Python it was made from both exist.

    uv recreates an environment whose interpreter is missing, which would leave
    it empty for every install that shares it; such an environment goes back
    through tm-setup instead.
    """
    interpreter = env_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not interpreter.is_file():
        return False
    base_home = read_pyvenv_home(env_dir / "pyvenv.cfg")
    return base_home is not None and base_home.is_dir()


def read_pyvenv_home(cfg_path: Path) -> Path | None:
    """The `home` entry of pyvenv.cfg: the folder of the base Python."""
    try:
        lines = cfg_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        key, sep, value = line.partition("=")
        if sep and key.strip() == "home":
            return Path(value.strip())
    return None


def find_uv(home: Path) -> str | None:
    """uv.exe from an absolute PATH entry, or the copy setup puts in <data folder>/bin.

    The PATH walk is done here on purpose: shutil.which on Windows may look in
    the current folder first and accepts.bat/.cmd shims, so a file planted in
    an exam folder could run instead of uv.
    """
    name = "uv.exe" if os.name == "nt" else "uv"
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        folder = Path(entry.strip().strip('"')) if entry.strip() else None
        if folder is None or not folder.is_absolute():
            continue
        candidate = folder / name
        if candidate.is_file():
            return str(candidate)
    local = home / "bin" / name
    return str(local) if local.is_file() else None


def build_command(uv: str, plugin_dir: Path, args: list[str]) -> list[str]:
    """The uv call for an ordinary command; it never syncs, downloads or edits uv.lock."""
    return [
        uv, "run",
        "--frozen", "--no-sync", "--offline", "--no-python-downloads",
        "--project", str(plugin_dir),
        "python", "-m", "testmation", *args,
    ]


def build_env(base: dict[str, str], plugin_dir: Path, home: Path, code: str) -> dict[str, str]:
    """Environment variables for the uv call."""
    env = dict(base)
    # Another activated environment or a global Python choice would only make uv
    # warn about, or second-guess, the environment it is given.
    env.pop("VIRTUAL_ENV", None)
    env.pop("UV_PYTHON", None)
    env["UV_PROJECT_ENVIRONMENT"] = str(home / "venv" / code)
    env["UV_PYTHON_DOWNLOADS"] = "never"
    # The uv cache and Python folder that setup used, inside the data folder.
    env["UV_CACHE_DIR"] = str(home / "cache")
    env["UV_PYTHON_INSTALL_DIR"] = str(home / "python")
    # Agents read the output through a pipe; keep Vietnamese text intact, and make
    # open() default to UTF-8 instead of the Windows ANSI code page.
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    # `python -m` would put the current (exam) folder first on sys.path, where a
    # figure script named like a module could replace it.
    env["PYTHONSAFEPATH"] = "1"
    source = str(plugin_dir / "src")
    previous = env.get("PYTHONPATH")
    env["PYTHONPATH"] = source + os.pathsep + previous if previous else source
    return env


def build_setup_env(base: dict[str, str], plugin_dir: Path) -> dict[str, str]:
    """Environment for `setup`, run by this Python with the plugin code on PYTHONPATH."""
    env = dict(base)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["PYTHONSAFEPATH"] = "1"  # -P too: never import from the current (exam) folder
    env["PYTHONPATH"] = str(plugin_dir / "src")
    return env


def main(argv: list[str]) -> int:
    _use_utf8_output()

    if argv[:1] == ["--version"]:
        print(f"testmation {plugin_version()}")
        return 0
    if argv[:1] == ["setup"]:
        # setup runs before any environment exists, with this very Python: its
        # module uses only the standard library.
        completed = subprocess.run(
            [sys.executable, "-P", "-m", "testmation", *argv],
            env=build_setup_env(dict(os.environ), PLUGIN_DIR),
        )
        return completed.returncode

    home = data_home()
    code = env_code(PLUGIN_DIR / "uv.lock")
    try:
        ready = env_is_ready(home, code)
    except SetupStateUnreadable as error:
        print(NO_ACCESS_MESSAGE.format(path=error.path, reason=error.reason, folder=home), file=sys.stderr)
        return EXIT_ERROR
    if not ready:
        print(NOT_SET_UP_MESSAGE, file=sys.stderr)
        return EXIT_NOT_SET_UP

    uv = find_uv(home)
    if uv is None:
        print(NO_UV_MESSAGE, file=sys.stderr)
        return EXIT_NOT_SET_UP

    completed = subprocess.run(
        build_command(uv, PLUGIN_DIR, argv),
        env=build_env(dict(os.environ), PLUGIN_DIR, home, code),
    )
    return completed.returncode


def _use_utf8_output() -> None:
    # On Windows a pipe defaults to the ANSI code page, which cannot encode Vietnamese.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
