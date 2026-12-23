"""The `setup` command: find what the machine has, then install with consent.

    tm.py setup [--json] report the machine and the install plan; writes nothing
    tm.py setup install [--skip ITEM] install the plan (after the user agreed in tm-setup)
    tm.py setup install --only ITEM install one item later (figures, tex, ffmpeg)
    tm.py setup decline remember that the user said no
    tm.py setup remove-env CODE... delete environments of other plugin versions

tm.py runs this module with its own Python, before the plugin's environment
exists, so only the standard library is used here.
Items: `core` (uv + the Python environment with the core packages, required),
`figures` (Matplotlib) and `tex` (TinyTeX) are optional, `ffmpeg` only on request.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.request import urlopen

from testmation.core import launcher, machine, paths, setup_state, winsec
from testmation.cli import ExitCode
from testmation.i18n import message

OPTIONAL_ITEMS = ("figures", "tex")
ITEMS = ("core", *OPTIONAL_ITEMS, "ffmpeg")
# pyproject.toml extras that bring each item's packages.
EXTRA_OF = {"figures": "figures", "tex": "tex", "ffmpeg": "mp4"}

# uv's own installer, pinned to the uv version that wrote uv.lock.
UV_VERSION = "0.13.10"
UV_INSTALLER_PS1 = f"https://astral.sh/uv/{UV_VERSION}/install.ps1"
UV_INSTALLER_SH = f"https://astral.sh/uv/{UV_VERSION}/install.sh"

# TeX Live packages for TikZ, PGFPlots and tkz-tab figures.
TEX_PACKAGES = (
    "pgf", "pgfplots", "tkz-tab", "tkz-euclide", "standalone", "xcolor",
    "amsmath", "amsfonts", "vntex", "babel-vietnamese",
)
# TinyTeX's official Windows bundle (variation 1), the file its own installer downloads.
# Since v2026.03.02 it is a self-extracting.exe, which pytinytex 0.5.1 cannot handle.
TINYTEX_URL = "https://github.com/rstudio/tinytex-releases/releases/download/daily/TinyTeX-1-windows.exe"
# Files that prove the figure packages work (checked with kpsewhich after tlmgr).
TEX_CHECK_FILES = ("pgfplots.sty", "tkz-tab.sty", "tkz-euclide.sty", "standalone.cls", "t5enc.def")
# Lines of a quiet step's output shown when it fails.
QUIET_TAIL_LINES = 20

def register(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help=message("setup.help.json"))
    actions = parser.add_subparsers(dest="subcommand", metavar=message("cli.metavar.subcommand"))
    install = actions.add_parser("install", help=message("setup.help.install"))
    install.add_argument("--skip", action="append", choices=OPTIONAL_ITEMS, default=[], help=message("setup.help.skip"))
    install.add_argument("--only", action="append", choices=ITEMS, default=[], help=message("setup.help.only"))
    actions.add_parser("decline", help=message("setup.help.decline"))
    remove = actions.add_parser("remove-env", help=message("setup.help.remove_env"))
    remove.add_argument("codes", nargs="+", metavar="CODE", help=message("setup.help.codes"))


def run(args: argparse.Namespace) -> int:
    try:
        return _run(args)
    except setup_state.StateUnreadable as error:
        print(message("setup.error.state_unreadable", path=error.path, reason=error.reason,
                      folder=error.path.parent), file=sys.stderr)
        return ExitCode.ERROR


def _run(args: argparse.Namespace) -> int:
    subcommand = getattr(args, "subcommand", None)
    if subcommand == "install":
        return install(only=args.only, skip=args.skip)
    if subcommand == "decline":
        return decline()
    if subcommand == "remove-env":
        return remove_environments(args.codes)
    report = detect()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_report(report)
    return ExitCode.OK


def run_process(command: list[str], env: dict[str, str], cwd: Path | None = None, quiet: bool = False) -> int:
    """Run one install step with its output going straight to the agent's terminal.

    quiet: keep the output, and show only its last lines if the step fails (for steps
    that print hundreds of progress lines, like TinyTeX's self-extracting bundle).
    """
    sys.stdout.flush()  # our progress line must come before the step's own output
    try:
        if not quiet:
            return subprocess.run(command, env=env, cwd=cwd).returncode
        completed = subprocess.run(
            command, env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        )
        if completed.returncode != 0:
            print("\n".join(completed.stdout.splitlines()[-QUIET_TAIL_LINES:]), file=sys.stderr)
        return completed.returncode
    except OSError as error:
        print(message("setup.error.cannot_run", command=command[0], reason=error.strerror or str(error)), file=sys.stderr)
        return ExitCode.ERROR


# --- locations -------------------------------------------------------------------


def env_python(env_dir: Path) -> Path:
    return env_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def env_is_intact(env_dir: Path) -> bool:
    """Same rule as tm.py: the interpreter and the Python it was made from both exist."""
    if not env_python(env_dir).is_file():
        return False
    try:
        lines = (env_dir / "pyvenv.cfg").read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    for line in lines:
        key, sep, value = line.partition("=")
        if sep and key.strip() == "home":
            return Path(value.strip()).is_dir()
    return False


def other_environments(home: Path, current: str) -> list[str]:
    venv = home / "venv"
    if not venv.is_dir():
        return []
    return sorted(
        entry.name for entry in venv.iterdir()
        if entry.is_dir() and entry.name != current and setup_state.ENV_CODE_PATTERN.fullmatch(entry.name)
    )


# --- detection -------------------------------------------------------------------


def detect() -> dict:
    """What the machine has and what `install` would do; nothing is written."""
    home, plugin = paths.data_home(), paths.plugin_dir()
    lock = plugin / "uv.lock"
    code = setup_state.env_code(lock)
    env_dir = home / "venv" / code
    state = setup_state.read_state(home)
    tools = machine.find_all(home, env_dir)
    ready = code in setup_state.environments(state) and env_is_intact(env_dir)
    current_status = setup_state.status(state)
    mode = "ready" if ready else ("update" if current_status == "done" else "full")
    return {
        "mode": mode,
        "state": current_status,
        "environment": code,
        "environment_dir": str(env_dir),
        "declined": setup_state.declined_items(state),
        "tools": {key: tool.as_dict() for key, tool in tools.items()},
        "plan": [] if ready else build_plan(mode, tools, state, home, lock),
        "other_environments": other_environments(home, code),
    }


def build_plan(mode: str, tools: dict[str, machine.Tool], state: dict, home: Path, lock: Path) -> list[dict]:
    plan: list[dict] = []
    if not tools["uv"].found:
        plan.append({"item": "uv", "target": str(home / "bin")})
    plan.append({"item": "core", "packages": setup_state.locked_packages(lock)})
    for item in default_optional_items(mode, tools, state):
        step: dict = {"item": item}
        if item == "tex":
            step["target"] = str(machine.tinytex_dir(home))
        else:
            step["packages"] = setup_state.locked_packages(lock, EXTRA_OF[item])
        plan.append(step)
    return plan


def default_optional_items(mode: str, tools: dict[str, machine.Tool], state: dict, skip: tuple[str, ...] = ()) -> list[str]:
    """Optional items a plain `install` brings: all of them on a full install; on the
    short version (package list changed) the ones the user did not decline before."""
    declined = set(setup_state.declined_items(state)) if mode == "update" else set()
    items = []
    for item in OPTIONAL_ITEMS:
        if item in skip or item in declined:
            continue
        if item == "tex" and tools["tex"].found:
            continue
        items.append(item)
    return items


def print_report(report: dict) -> None:
    tools = report["tools"]
    print(message("setup.report.title", env=report["environment"]))
    found = [_tool_line(key, tool) for key, tool in tools.items() if tool["found"]]
    print(message("setup.report.found"))
    for line in found:
        print(f"  - {line}")
    planned = {step["item"] for step in report["plan"]}
    missing = [_missing_line(key) for key, tool in tools.items() if not tool["found"] and key not in planned and key != "uv"]
    if missing:
        print(message("setup.report.not_found"))
        for line in missing:
            print(f"  - {line}")
    if report["state"] == "declined":
        print(message("setup.report.declined_before"))
    if report["mode"] == "ready":
        print(message("setup.report.ready"))
    else:
        print(message("setup.report.plan_update" if report["mode"] == "update" else "setup.report.plan_full"))
        for step in report["plan"]:
            print(f"  - {_plan_line(step, report)}")
            if step.get("packages"):
                print("    " + message("setup.report.packages", packages=", ".join(step["packages"])))
        print(message("setup.report.next"))
    if report["other_environments"]:
        folder = Path(report["environment_dir"]).parent
        print(message("setup.report.other_envs", folder=str(folder), codes=", ".join(report["other_environments"])))


def _tool_line(key: str, tool: dict) -> str:
    values = {"path": tool["path"], "version": tool["version"], **tool["details"]}
    return message(f"setup.tool.{key}", **values)


def _missing_line(key: str) -> str:
    return message(f"setup.missing.{key}")


def _plan_line(step: dict, report: dict) -> str:
    item = step["item"]
    if item == "core":
        return message("setup.plan.core", target=report["environment_dir"], count=len(step["packages"]), python=machine.PYTHON_REQUEST)
    if item == "figures":
        return message("setup.plan.figures", count=len(step["packages"]))
    return message(f"setup.plan.{item}", target=step.get("target", ""))


# --- install ---------------------------------------------------------------------


def install(only: list[str], skip: list[str]) -> int:
    home, plugin = paths.data_home(), paths.plugin_dir()
    code = setup_state.env_code(plugin / "uv.lock")
    env_dir = home / "venv" / code
    state = setup_state.read_state(home)
    env_ready = code in setup_state.environments(state) and env_is_intact(env_dir)

    if only:
        items = list(dict.fromkeys(only))
        if "core" not in items and not env_ready:
            print(message("setup.error.need_core"), file=sys.stderr)
            return ExitCode.ERROR
        skipped: list[str] = []
    else:
        mode = "update" if setup_state.status(state) == "done" else "full"
        tools = {"tex": machine.find_tex(home)}
        optional = default_optional_items(mode, tools, state, tuple(skip))
        items = ["core", *optional]
        skipped = [item for item in OPTIONAL_ITEMS if item not in optional and not (item == "tex" and tools["tex"].found)]

    uv = machine.find_uv(home)
    if not uv.found:
        print(message("setup.install.uv", target=str(home / "bin")))
        returned = run_process(uv_installer_command(), installer_env(home))
        uv = machine.find_uv(home)
        if returned != 0 or not uv.found:
            return _step_failed("uv install", returned)

    print(message("setup.install.sync", target=str(env_dir)))
    extras = [EXTRA_OF[item] for item in items if item in EXTRA_OF]
    returned = run_process(sync_command(uv.path, plugin, extras), uv_env(home, env_dir))
    if returned != 0:
        return _step_failed("uv sync", returned)
    if not env_is_intact(env_dir):
        print(message("setup.error.env_broken", target=str(env_dir)), file=sys.stderr)
        return ExitCode.ERROR

    tex_failed = install_tinytex(home) if "tex" in items else 0

    installed = set(items) - ({"tex"} if tex_failed else set())
    keep_declined = setup_state.declined_items(state) if setup_state.status(state) == "done" else []
    declined = [item for item in OPTIONAL_ITEMS if (item in keep_declined or item in skipped) and item not in installed]
    listed = setup_state.environments(state)
    setup_state.write_state(home, {
        "status": "done",
        "environments": listed if code in listed else [*listed, code],
        "declined": declined,
    })
    launcher.ensure_built(plugin, home)  # quiet: the dashboard launcher .exe, Windows only
    if tex_failed:
        print(message("setup.error.tex_failed"), file=sys.stderr)
        return ExitCode.ERROR
    print(message("setup.install.done", target=str(env_dir)))
    if declined:
        print(message("setup.install.declined", items=", ".join(declined)))
    return ExitCode.OK


def _step_failed(step: str, returned: int) -> int:
    print(message("setup.error.step_failed", step=step, returned=returned), file=sys.stderr)
    return ExitCode.ERROR


def uv_installer_command() -> list[str]:
    if os.name == "nt":
        # Full path: a bare name would let a powershell.exe in the current folder run.
        return [
            str(windows_powershell()), "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-Command", f"irm {UV_INSTALLER_PS1} | iex",
        ]
    return ["sh", "-c", f"curl -LsSf {UV_INSTALLER_SH} | sh"]


def windows_powershell() -> Path:
    system_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    return system_root / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"


def installer_env(home: Path) -> dict[str, str]:
    # Drop PSModulePath: inherited from a PowerShell 7 terminal it makes Windows
    # PowerShell 5.1 load PowerShell 7 modules, which fail; without it 5.1 uses its own.
    env = {key: value for key, value in os.environ.items() if key.upper() != "PSMODULEPATH"}
    env["UV_INSTALL_DIR"] = str(home / "bin")
    env["UV_NO_MODIFY_PATH"] = "1"  # setup never edits PATH
    return env


def sync_command(uv: str, plugin: Path, extras: list[str]) -> list[str]:
    """`uv sync` for the shared environment; --inexact never removes installed items."""
    command = [
        uv, "sync", "--frozen", "--no-install-project", "--no-dev", "--inexact",
        "--python", machine.PYTHON_REQUEST,
        "--project", str(plugin),
    ]
    for extra in extras:
        command += ["--extra", extra]
    return command


def uv_env(home: Path, env_dir: Path) -> dict[str, str]:
    env = dict(os.environ)
    env.pop("VIRTUAL_ENV", None)
    env.pop("UV_PYTHON", None)
    env["UV_PROJECT_ENVIRONMENT"] = str(env_dir)
    # The consent question says everything goes into the data folder: uv's download
    # cache and any Python uv downloads too (not %LOCALAPPDATA% or %APPDATA%).
    env["UV_CACHE_DIR"] = str(home / "cache")
    env["UV_PYTHON_INSTALL_DIR"] = str(home / "python")
    env["UV_PYTHON_BIN_DIR"] = str(home / "bin")
    env["PYTHONUTF8"] = "1"
    return env


def install_tinytex(home: Path) -> int:
    """Unpack TinyTeX's official bundle aside, add the figure packages, check them,
    and only then move TinyTeX into tinytex_dir: a TinyTeX found there is complete."""
    if os.name != "nt":
        print(message("setup.error.tex_os"), file=sys.stderr)
        return ExitCode.ERROR
    target = machine.tinytex_dir(home)
    if target.parent != home:
        problem = prepare_private_root(target.parent)
        if problem:
            print(problem, file=sys.stderr)
            return ExitCode.ERROR
    print(message("setup.install.tex", target=str(target)))
    # Unpack next to the target so the final move stays on one drive.
    work = target.parent / "tinytex-download"
    if work.exists():
        shutil.rmtree(work)  # leftovers of an interrupted run
    work.mkdir(parents=True)
    try:
        unpacked = _download_and_prepare(work)
        if unpacked is None:
            return ExitCode.ERROR
        if target.exists():
            shutil.rmtree(target)  # an earlier TinyTeX of ours
        shutil.move(str(unpacked), str(target))
    finally:
        shutil.rmtree(work)
    return ExitCode.OK


def _download_and_prepare(work: Path) -> Path | None:
    """Download, unpack and complete TinyTeX inside `work`; None (reported) on failure."""
    bundle = work / TINYTEX_URL.rsplit("/", 1)[1]
    try:
        download_file(TINYTEX_URL, bundle)
    except OSError as error:  # URLError and HTTPError are OSErrors too
        print(message("setup.error.tex_download", reason=str(error)), file=sys.stderr)
        return None
    returned = run_process([str(bundle), "-y"], dict(os.environ), cwd=work, quiet=True)
    unpacked = work / "TinyTeX"
    if returned != 0 or not unpacked.is_dir():
        print(message("setup.error.tex_unpack", bundle=bundle.name, returned=returned), file=sys.stderr)
        return None
    # TinyTeX is portable: packages added here stay usable after the move.
    bin_dir = unpacked / "bin" / "windows"
    returned = run_process([str(bin_dir / "tlmgr.bat"), "install", *TEX_PACKAGES], dict(os.environ))
    # tlmgr.bat can exit 0 although it installed nothing, so ask TeX itself.
    missing = [
        name for name in TEX_CHECK_FILES
        if run_process([str(bin_dir / "kpsewhich.exe"), name], dict(os.environ), quiet=True) != 0
    ]
    if returned != 0 or missing:
        print(message("setup.error.tex_packages", files=", ".join(missing) or "-", returned=returned), file=sys.stderr)
        return None
    return unpacked


def prepare_private_root(root: Path) -> str | None:
    """Make sure the per-user folder in %ProgramData% is ours; returns a problem message."""
    try:
        if root.exists():
            if winsec.owner_sid(root) != winsec.current_user_sid():
                return message("setup.error.tex_not_owned", folder=str(root))
            return None
        winsec.make_private_folder(root)
    except OSError as error:
        return message("setup.error.tex_private", folder=str(root), reason=str(error))
    return None


def download_file(url: str, destination: Path) -> None:
    """Stream a download to disk; an interrupted download never gets the final name."""
    partial = destination.with_name(destination.name + ".part")
    with urlopen(url, timeout=60) as response, partial.open("wb") as handle:
        shutil.copyfileobj(response, handle, 1024 * 1024)
    partial.replace(destination)


# --- decline and clean-up --------------------------------------------------------


def decline() -> int:
    home = paths.data_home()
    state = setup_state.read_state(home)
    if setup_state.status(state) == "done":
        # Declining the short version must not stop an older install that works.
        print(message("setup.decline.update"))
        return ExitCode.OK
    setup_state.write_state(home, {
        "status": "declined",
        "environments": setup_state.environments(state),
        "declined": [],
    })
    print(message("setup.decline.done"))
    return ExitCode.OK


def remove_environments(codes: list[str]) -> int:
    home, plugin = paths.data_home(), paths.plugin_dir()
    current = setup_state.env_code(plugin / "uv.lock")
    for code in codes:
        if not setup_state.ENV_CODE_PATTERN.fullmatch(code) or code == current:
            print(message("setup.remove.bad_code", env=code, current=current), file=sys.stderr)
            return ExitCode.USAGE
    state = setup_state.read_state(home)
    removed: list[str] = []
    for code in codes:
        target = home / "venv" / code
        try:
            if target.is_dir():
                shutil.rmtree(target)
        except OSError as error:
            # Typically another agent still runs from it (python.exe is locked).
            print(message("setup.remove.failed", env=code, reason=str(error)), file=sys.stderr)
            continue
        removed.append(code)
        print(message("setup.remove.done", env=code))
    if state:
        state["environments"] = [code for code in setup_state.environments(state) if code not in removed]
        setup_state.write_state(home, state)
    return ExitCode.OK if len(removed) == len(codes) else ExitCode.ERROR
