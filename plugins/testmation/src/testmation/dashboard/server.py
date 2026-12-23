"""Local web control panel (Dashboard) for TestMation (`tm.py dashboard`).

Runs a loopback-only HTTP/1.1 + SSE server using the Python standard library and
delegates all mutations to existing TestMation commands and modules so the CLI,
AI agent skills, and Dashboard share a single source of truth.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.cookies
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import testmation
from testmation.dashboard import dashboard_prompts
from testmation import i18n
from testmation.testywhere import testywhere, theme as theme_lib
from testmation.core import launcher, paths, settings
from testmation.exam import check, project, sync
from testmation.templates import template_lookup
from testmation.cli import ExitCode
from testmation.i18n import message

STATE_FILENAME = "dashboard.json"
EXTERNAL_PROJECTS_FILENAME = "external_projects.json"
UI_DIR = Path(__file__).resolve().parents[3] / "dashboard"
# The page files are read from disk on every request, but the Python code is loaded once: after an
# update, a server still running answers new requests with old code ("Not found"). It compares the
# newest change time of its code with the one it started with, and the page asks for a restart.
_CODE_DIR = Path(__file__).resolve().parents[1]


def _code_signature() -> int:
    newest = 0
    with contextlib.suppress(OSError):
        for file in _CODE_DIR.rglob("*.py"):
            with contextlib.suppress(OSError):
                newest = max(newest, file.stat().st_mtime_ns)
    return newest


_STARTED_CODE_SIGNATURE = _code_signature()
# The dashboard's typefaces (SIL Open Font License 1.1), served by fixed name only.
_FONT_ROUTES = {
    "/fonts/space-grotesk.ttf": "space-grotesk.ttf",
    "/fonts/space-mono.ttf": "space-mono.ttf",
}

_MAX_JSON_BODY = 2 * 1024 * 1024  # 2 MB
_MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB, for a theme .zip (a source file has no limit)
_COPY_CHUNK = 1024 * 1024  # a source file is written in 1 MB pieces, never held whole in memory
_ALLOWED_RAW_EXTS = frozenset({".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"})
_QUESTION_HEADING_RE = re.compile(r"^##\s+\*\*(?:Câu|Question)\s+\d+", re.MULTILINE)
_MAX_JOBS_KEPT = 50

_EXIT_HINTS_VI: dict[int, str] = {
    0: "Hoàn tất thành công.",
    1: "Lệnh gặp lỗi; xem chi tiết trong nhật ký.",
    2: "Tham số không hợp lệ.",
    3: "TestMation chưa cài đặt xong cho bản plugin này (chạy tm-setup).",
    4: "Chưa nạp mẫu nền tảng nào (chạy tm-template).",
    5: "Chưa chọn mẫu nền tảng đang dùng.",
    6: "Mẫu đang chọn không còn khả dụng hoặc không tương thích.",
    7: "File Word có chỉnh sửa chưa đồng bộ — hãy bấm Sync trước.",
}
_EXIT_HINTS_EN: dict[int, str] = {
    0: "Completed successfully.",
    1: "Command failed; check the log output for details.",
    2: "Invalid command arguments.",
    3: "TestMation is not set up for this plugin version (run tm-setup).",
    4: "No exam templates are loaded yet (run tm-template).",
    5: "No active exam template is selected.",
    6: "The selected template is missing or incompatible.",
    7: "Word file has unsynced edits — run Sync first.",
}


def _exit_hint(code: int) -> str:
    table = _EXIT_HINTS_EN if settings.language() == "en" else _EXIT_HINTS_VI
    return table.get(code, table[1])


_PROMPT_ATTACHMENT_EXTS = frozenset(
    {
        ".pdf",
        ".docx",
        ".doc",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".gif",
        ".svg",
        ".md",
        ".txt",
        ".csv",
        ".json",
        ".tex",
        ".py",
        ".zip",
        ".xlsx",
    }
)


def _prompt_attachments_root() -> Path:
    return paths.data_home() / "prompt-attachments"


def _resolve_prompt_attachments(raw: object) -> list[Path]:
    """Validate attachment references so a prompt can only reference files uploaded via the dashboard."""
    if not raw:
        return []
    if not isinstance(raw, list):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid attachments list")
    root = _prompt_attachments_root().resolve()
    resolved: list[Path] = []
    for item in raw[:20]:
        candidate_str = item.get("path") if isinstance(item, dict) else (item if isinstance(item, str) else "")
        if not candidate_str:
            continue
        candidate = Path(str(candidate_str)).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as error:
            raise ApiError(HTTPStatus.FORBIDDEN, "Attachment path escapes prompt attachments folder") from error
        if not candidate.is_file():
            raise ApiError(HTTPStatus.NOT_FOUND, f"Attachment not found: {candidate.name}")
        if candidate not in resolved:
            resolved.append(candidate)
    return resolved


# --- CLI registration and lifecycle -------------------------------------------------------------


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for `dashboard`."""
    parser.add_argument("--port", type=int, default=0, help=message("dashboard.help.port"))
    parser.add_argument("--detach", action="store_true", help=message("dashboard.help.detach"))
    parser.add_argument("--no-open", action="store_true", dest="no_open", help=message("dashboard.help.no_open"))
    parser.add_argument(
        "--idle-timeout",
        type=int,
        default=1800,
        dest="idle_timeout",
        help=message("dashboard.help.idle_timeout"),
    )
    parser.add_argument("--status", action="store_true", help=message("dashboard.help.status"))
    parser.add_argument("--stop", action="store_true", help=message("dashboard.help.stop"))
    parser.add_argument("--shortcut", action="store_true", help=message("dashboard.help.shortcut"))
    parser.add_argument("--remove-shortcut", action="store_true", dest="remove_shortcut", help=message("dashboard.help.remove_shortcut"))
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--token", default=None, help=argparse.SUPPRESS)


def _state_path() -> Path:
    return paths.data_home() / STATE_FILENAME


def _read_state() -> dict[str, Any] | None:
    path = _state_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_state(pid: int, port: int, token: str) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "pid": pid,
        "port": port,
        "token": token,
        "started_at": time.time(),
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
        os.replace(tmp_path, path)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise


def _remove_state_if_matching(token: str) -> None:
    state = _read_state()
    if state is not None and state.get("token") == token:
        with contextlib.suppress(OSError):
            _state_path().unlink(missing_ok=True)


def _dashboard_url(port: int, token: str) -> str:
    return f"http://127.0.0.1:{port}/?token={urllib.parse.quote(token, safe='')}"


def _probe_running(state: dict[str, Any] | None = None) -> tuple[str, int, str] | None:
    """Return `(url, port, token)` if a live Dashboard server responds to `/api/ping`."""
    data = _read_state() if state is None else state
    if not data:
        return None
    port = data.get("port")
    token = data.get("token")
    if not isinstance(port, int) or port <= 0 or not isinstance(token, str) or not token:
        return None
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/ping",
        headers={"X-TM-Token": token},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            if resp.status != 200:
                return None
            body = json.loads(resp.read().decode("utf-8"))
            if isinstance(body, dict) and body.get("ok") is True:
                return _dashboard_url(port, token), port, token
    except (OSError, urllib.error.URLError, ValueError):
        return None
    return None


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["PYTHONSAFEPATH"] = "1"
    # The child acts on this dashboard's plugin folder (config/, template-to-test/).
    env[paths.PLUGIN_DIR_VARIABLE] = str(paths.plugin_dir())
    source = str(paths.plugin_dir() / "src")
    previous = env.get("PYTHONPATH")
    if not previous:
        env["PYTHONPATH"] = source
    elif source not in previous.split(os.pathsep):
        env["PYTHONPATH"] = source + os.pathsep + previous
    return env


def _run_tm_subcommand(cmd_args: list[str], *, timeout: float = 120.0) -> tuple[int, str, str]:
    """Run one `testmation` CLI subcommand in the current Python environment."""
    completed = subprocess.run(
        [sys.executable, "-P", "-m", "testmation", *cmd_args],
        **dashboard_prompts.NO_WINDOW,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_child_env(),
        timeout=timeout,
        check=False,
    )
    return completed.returncode, completed.stdout, completed.stderr


def run(args: argparse.Namespace) -> int:
    """Execute `testmation dashboard`."""
    if getattr(args, "shortcut", False):
        link, reason = launcher.create_desktop_shortcut(paths.plugin_dir(), paths.data_home())
        if link is None:
            print(message("dashboard.error.shortcut_failed", reason=reason), file=sys.stderr)
            return ExitCode.ERROR
        print(message("dashboard.shortcut_created", path=str(link)))
        return ExitCode.OK

    if getattr(args, "remove_shortcut", False):
        removed, link = launcher.remove_desktop_shortcut()
        if removed:
            print(message("dashboard.shortcut_removed", path=str(link)))
        else:
            print(message("dashboard.shortcut_not_found", path=str(link)))
        return ExitCode.OK

    if args.status:
        found = _probe_running()
        if found is None:
            print(message("dashboard.not_running"))
            return ExitCode.ERROR
        print(message("dashboard.reused", url=found[0]))
        return ExitCode.OK

    if args.stop:
        found = _probe_running()
        if found is None:
            with contextlib.suppress(OSError):
                _state_path().unlink(missing_ok=True)
            print(message("dashboard.not_running"))
            return ExitCode.OK
        _, port, token = found
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/shutdown",
            data=b"{}",
            headers={
                "X-TM-Token": token,
                "X-TM-Request": "1",
                "Origin": f"http://127.0.0.1:{port}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with contextlib.suppress(OSError, urllib.error.URLError):
            with urllib.request.urlopen(req, timeout=2.0):
                pass
        _remove_state_if_matching(token)
        print(message("dashboard.stopped"))
        return ExitCode.OK

    if not args.serve:
        # Quiet: (re)build the Windows launcher .exe, e.g. after a plugin update.
        launcher.ensure_built(paths.plugin_dir(), paths.data_home())

    if args.detach and not args.serve:
        return _run_detached(args)

    if not args.serve:
        existing = _probe_running()
        if existing is not None:
            url = existing[0]
            if not args.no_open:
                with contextlib.suppress(Exception):
                    webbrowser.open(url)
            print(message("dashboard.reused", url=url))
            return ExitCode.OK

    token = args.token or secrets.token_urlsafe(24)
    try:
        server = DashboardServer(
            ("127.0.0.1", args.port),
            token=token,
            idle_timeout=max(0, int(args.idle_timeout)),
        )
    except OSError as error:
        print(message("dashboard.error.start_failed", reason=error.strerror or str(error)), file=sys.stderr)
        return ExitCode.ERROR

    actual_port = server.server_address[1]
    url = _dashboard_url(actual_port, token)
    _write_state(os.getpid(), actual_port, token)

    if not args.serve:
        print(message("dashboard.started", url=url), flush=True)
        if not args.no_open:
            with contextlib.suppress(Exception):
                webbrowser.open(url)

    server.start_watchdog()
    dashboard_prompts.warm_agent_cache()
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop_event.set()
        server.server_close()
        _remove_state_if_matching(token)
    return ExitCode.OK


def _spawn_detached_server(*, port: int, idle_timeout: int, token: str, timeout: float = 6.0) -> str | None:
    """Start a detached Dashboard server with `token`, wait for it to answer, and return its URL."""
    cmd = [
        sys.executable,
        "-P",
        "-m",
        "testmation",
        "dashboard",
        "--serve",
        "--port",
        str(port),
        "--idle-timeout",
        str(idle_timeout),
        "--token",
        token,
    ]
    popen_kwargs: dict[str, Any] = {
        "env": _child_env(),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        # A hidden console, not none: a process without a console makes Windows open a new,
        # visible Terminal window for every console program it starts.
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    else:
        popen_kwargs["start_new_session"] = True

    subprocess.Popen(cmd, **popen_kwargs)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = _read_state()
        if state and state.get("token") == token:
            found = _probe_running(state)
            if found is not None:
                return found[0]
        time.sleep(0.1)
    return None


def _run_detached(args: argparse.Namespace) -> int:
    existing = _probe_running()
    if existing is not None:
        url = existing[0]
        if not args.no_open:
            with contextlib.suppress(Exception):
                webbrowser.open(url)
        print(message("dashboard.reused", url=url))
        return ExitCode.OK

    token = secrets.token_urlsafe(24)
    try:
        url = _spawn_detached_server(port=args.port, idle_timeout=args.idle_timeout, token=token)
    except OSError as error:
        print(message("dashboard.error.start_failed", reason=error.strerror or str(error)), file=sys.stderr)
        return ExitCode.ERROR

    if url is not None:
        if not args.no_open:
            with contextlib.suppress(Exception):
                webbrowser.open(url)
        print(message("dashboard.started", url=url))
        return ExitCode.OK

    print(message("dashboard.error.start_failed", reason="timeout"), file=sys.stderr)
    return ExitCode.ERROR


# --- Async job runner ---------------------------------------------------------------------------


@dataclass
class Job:
    job_id: str
    action: str
    target_key: str
    cmd: list[str]
    status: str = "running"  # "running" | "done" | "failed"
    exit_code: int | None = None
    lines: list[str] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    cond: threading.Condition = field(default_factory=threading.Condition)


class JobManager:
    """Runs whitelisted TestMation commands asynchronously with per-target locking."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._active_targets: set[str] = set()

    def start_job(self, action: str, target_key: str, cmd: list[str]) -> Job | None:
        """Start a new job, or return None if `target_key` already has an active job."""
        with self._guard:
            if target_key in self._active_targets:
                return None
            job_id = secrets.token_hex(8)
            job = Job(job_id=job_id, action=action, target_key=target_key, cmd=cmd)
            self._jobs[job_id] = job
            self._order.append(job_id)
            self._active_targets.add(target_key)
            while len(self._order) > _MAX_JOBS_KEPT:
                oldest = self._order.pop(0)
                if oldest != job_id:
                    self._jobs.pop(oldest, None)

        thread = threading.Thread(target=self._run_worker, args=(job,), daemon=True)
        thread.start()
        return job

    def get(self, job_id: str) -> Job | None:
        with self._guard:
            return self._jobs.get(job_id)

    @contextlib.contextmanager
    def hold(self, *target_keys: str):
        """Keep jobs off `target_keys` for the block; raise ApiError 409 if one is running."""
        with self._guard:
            if any(key in self._active_targets for key in target_keys):
                raise ApiError(HTTPStatus.CONFLICT, "A command is running on this project")
            self._active_targets.update(target_keys)
        try:
            yield
        finally:
            with self._guard:
                self._active_targets.difference_update(target_keys)

    def _run_worker(self, job: Job) -> None:
        rc = int(ExitCode.ERROR)
        try:
            proc = subprocess.Popen(
                [sys.executable, "-P", "-m", "testmation", *job.cmd],
                **dashboard_prompts.NO_WINDOW,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=_child_env(),
            )
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line = raw_line.rstrip("\r\n")
                with job.cond:
                    job.lines.append(line)
                    job.cond.notify_all()
            proc.wait()
            rc = int(proc.returncode)
        except Exception as error:  # noqa: BLE001 - report unexpected launch failure to the UI stream
            with job.cond:
                job.lines.append(f"Error: {error}")
                job.cond.notify_all()
            rc = int(ExitCode.ERROR)
        finally:
            with self._guard:
                self._active_targets.discard(job.target_key)
            with job.cond:
                job.exit_code = rc
                job.status = "done" if rc == 0 else "failed"
                job.finished_at = time.time()
                job.cond.notify_all()


# --- Path guard & data helpers ------------------------------------------------------------------


class ApiError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _safe_filename(name: str) -> str:
    if not name or "/" in name or "\\" in name or name in (".", "..") or "\x00" in name:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid file name")
    return name


_EXTERNAL_ID_RE = re.compile(r"^ext_[0-9a-f]{12}$")


def _external_projects_path() -> Path:
    return paths.data_home() / EXTERNAL_PROJECTS_FILENAME


def _external_project_id(folder: Path) -> str:
    digest = hashlib.sha256(str(folder.resolve()).casefold().encode("utf-8")).hexdigest()[:12]
    return f"ext_{digest}"


def _load_external_projects() -> list[dict[str, str]]:
    path = _external_projects_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    entries = raw.get("projects") if isinstance(raw, dict) else None
    if not isinstance(entries, list):
        return []
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in entries:
        if not isinstance(item, dict):
            continue
        pid = str(item.get("id") or "").strip()
        pstr = str(item.get("path") or "").strip()
        if not _EXTERNAL_ID_RE.fullmatch(pid) or not pstr or pid in seen:
            continue
        seen.add(pid)
        result.append({"id": pid, "path": pstr})
    return result


def _save_external_projects(entries: list[dict[str, str]]) -> None:
    path = _external_projects_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"projects": entries}, ensure_ascii=False, indent=2)
    path.write_text(payload, encoding="utf-8")


def _find_external_entry(proj_id: str) -> dict[str, str] | None:
    if not _EXTERNAL_ID_RE.fullmatch(proj_id):
        return None
    for entry in _load_external_projects():
        if entry["id"] == proj_id:
            return entry
    return None


def _is_external_project(proj_id: str) -> bool:
    return _find_external_entry(proj_id) is not None


def _safe_project_dir(name: str) -> Path:
    ext = _find_external_entry(name)
    if ext is not None:
        raw_path = Path(ext["path"])
        if raw_path.is_symlink():
            raise ApiError(HTTPStatus.FORBIDDEN, "External project path cannot be a link")
        candidate = raw_path.resolve()
        if not candidate.is_dir() or not (candidate / project.MARKER_DIR / project.MARKER_FILE).is_file():
            raise ApiError(HTTPStatus.NOT_FOUND, "External project not found")
        return candidate

    if not project.is_safe_project_name(name):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid project name")
    root = settings.projects_root()
    if not root.is_dir():
        raise ApiError(HTTPStatus.NOT_FOUND, "Projects root does not exist")
    root_resolved = root.resolve()
    candidate = (root / name).resolve()
    if candidate == root_resolved or not candidate.is_relative_to(root_resolved):
        raise ApiError(HTTPStatus.FORBIDDEN, "Project path escapes projects_root")
    if not (candidate / project.MARKER_DIR / project.MARKER_FILE).is_file():
        raise ApiError(HTTPStatus.NOT_FOUND, "Project not found")
    return candidate


def _open_external_project(raw_path: Any) -> dict[str, Any]:
    """Register an existing TestMation project folder located anywhere on disk."""
    text = str(raw_path or "").strip().strip('"').strip("'").strip()
    if not text:
        raise ApiError(HTTPStatus.BAD_REQUEST, "empty_path")
    folder = Path(os.path.expandvars(os.path.expanduser(text)))
    if folder.is_symlink():
        raise ApiError(HTTPStatus.BAD_REQUEST, "symlink_rejected")
    if not folder.is_dir():
        raise ApiError(HTTPStatus.NOT_FOUND, "folder_not_found")
    resolved = folder.resolve()

    marker = resolved / project.MARKER_DIR / project.MARKER_FILE
    if not marker.is_file():
        # Check if user picked a parent directory containing TestMation projects
        child_count = 0
        with contextlib.suppress(OSError):
            child_count = sum(
                1
                for child in resolved.iterdir()
                if child.is_dir() and (child / project.MARKER_DIR / project.MARKER_FILE).is_file()
            )
        if child_count > 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"parent_folder:{child_count}")
        raise ApiError(HTTPStatus.BAD_REQUEST, "not_project")

    # If the chosen folder is already a direct child of projects_root, open it as a normal project.
    root = settings.projects_root()
    if root.is_dir():
        root_resolved = root.resolve()
        if resolved.parent == root_resolved and project.is_safe_project_name(resolved.name):
            return {
                "ok": True,
                "id": resolved.name,
                "name": resolved.name,
                "external": False,
                "path": str(resolved),
            }

    ext_id = _external_project_id(resolved)
    entries = _load_external_projects()
    norm_key = str(resolved).casefold()
    entries = [e for e in entries if e["id"] != ext_id and str(Path(e["path"]).resolve()).casefold() != norm_key]
    entries.insert(0, {"id": ext_id, "path": str(resolved)})
    _save_external_projects(entries)
    return {
        "ok": True,
        "id": ext_id,
        "name": resolved.name,
        "external": True,
        "path": str(resolved),
    }


def _unlink_external_project(proj_id: str) -> dict[str, Any]:
    """Remove an external project from the dashboard list without touching files on disk."""
    entries = _load_external_projects()
    kept = [e for e in entries if e["id"] != proj_id]
    if len(kept) == len(entries):
        raise ApiError(HTTPStatus.NOT_FOUND, "External project not found")
    _save_external_projects(kept)
    return {"ok": True, "id": proj_id}


def _pick_folder_dialog() -> dict[str, Any]:
    """Open a native Windows folder browser dialog on the user's desktop and return the chosen path."""
    if os.name != "nt":
        raise ApiError(HTTPStatus.NOT_IMPLEMENTED, "Folder picker is only available on Windows")
    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$f = New-Object System.Windows.Forms.Form; "
        "$f.TopMost = $true; $f.StartPosition = 'CenterScreen'; "
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$d.Description = 'Chon thu muc du an TestMation / Select a TestMation project folder'; "
        "$d.UseDescriptionForTitle = $true; "
        "$d.ShowNewFolderButton = $false; "
        "if ($d.ShowDialog($f) -eq [System.Windows.Forms.DialogResult]::OK) { "
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "[Console]::Write($d.SelectedPath) }"
    )
    try:
        proc = subprocess.run(
            ["powershell.exe", "-STA", "-NoProfile", "-Command", ps_script],
            **dashboard_prompts.NO_WINDOW,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, f"Could not open folder picker: {error}") from error
    chosen = (proc.stdout or "").strip()
    if not chosen:
        return {"ok": True, "cancelled": True, "path": ""}
    return {"ok": True, "cancelled": False, "path": chosen}


def _rename_project(name: str, new_name: Any, jobs: "JobManager") -> dict[str, Any]:
    """Rename the project folder `name` to `new_name` in its parent folder.

    Refuses a name that is not a safe folder name, one already taken, and a project with a
    command running. A case-only change ("toan" to "Toan") is allowed. Windows refuses the move
    while a file inside is open (a .docx in Word): that comes back as 409 too.
    """
    ext = _find_external_entry(name)
    proj_dir = _safe_project_dir(name)
    new_name = unicodedata.normalize("NFC", str(new_name or "").strip())
    if not project.is_safe_project_name(new_name):
        raise ApiError(HTTPStatus.BAD_REQUEST, "invalid_name")
    if new_name == proj_dir.name:
        return {"ok": True, "id": name, "name": new_name}
    target = proj_dir.parent / new_name
    if target.exists() and new_name.casefold() != proj_dir.name.casefold():
        raise ApiError(HTTPStatus.CONFLICT, "name_taken")
    with jobs.hold(f"project:{proj_dir.name}", f"project:{new_name}"):
        try:
            proj_dir.rename(target)
        except OSError as error:
            raise ApiError(HTTPStatus.CONFLICT, "in_use") from error
    new_id = new_name
    if ext is not None:
        new_id = _external_project_id(target)
        entries = _load_external_projects()
        entries = [
            {"id": new_id, "path": str(target.resolve())} if e["id"] == name else e
            for e in entries
        ]
        _save_external_projects(entries)
    return {"ok": True, "id": new_id, "name": new_name}


def _write_raw_file(raw_dir: Path, dest: Path, fill: Any) -> None:
    """Write `dest` through a temporary file in raw/, so a broken copy never leaves half a file."""
    fd, tmp_name = tempfile.mkstemp(dir=raw_dir, prefix=f".{dest.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            fill(handle)
        os.replace(tmp_path, dest)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise


def _import_raw_paths(proj_name: str, body: dict[str, Any]) -> dict[str, Any]:
    """Copy source files named by their path on this machine into the project's raw/ folder.

    Nothing passes through the browser, so a file of any size works. Each path is reported on its
    own: one bad path does not stop the others. Quotes around a path (Windows "Copy as path") are
    dropped."""
    proj_dir = _safe_project_dir(proj_name)
    written = body.get("paths")
    if not isinstance(written, list) or not written:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Expected a non-empty list of paths")
    raw_dir = proj_dir / "raw"
    imported: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for item in written:
        text = str(item).strip().strip('"').strip("'").strip()
        if not text:
            continue
        source = Path(os.path.expandvars(os.path.expanduser(text)))
        if not source.is_file():
            errors.append({"path": text, "error": "not_found"})
            continue
        if source.suffix.lower() not in _ALLOWED_RAW_EXTS:
            errors.append({"path": text, "error": "unsupported"})
            continue
        raw_dir.mkdir(parents=True, exist_ok=True)
        dest = _safe_child_file(raw_dir, _safe_filename(source.name), must_exist=False)
        if dest.exists() and source.resolve() == dest.resolve():
            errors.append({"path": text, "error": "already_in_raw"})
            continue

        def copy(handle: Any, source: Path = source) -> None:
            with source.open("rb") as src:
                shutil.copyfileobj(src, handle, _COPY_CHUNK)

        try:
            _write_raw_file(raw_dir, dest, copy)
        except OSError as error:
            errors.append({"path": text, "error": "read_failed", "detail": error.strerror or str(error)})
            continue
        imported.append({"filename": dest.name, "size": dest.stat().st_size})
    return {"ok": not errors, "imported": imported, "errors": errors}


def _project_settings_payload(name: str) -> dict[str, Any]:
    """What `.testmation/project.json` records about a project, and the Word files it may use."""
    proj_dir = _safe_project_dir(name)
    marker = proj_dir / project.MARKER_DIR / project.MARKER_FILE
    meta = _read_project_marker(marker)
    reference = meta.get("reference_docx")
    template = meta.get("template")
    return {
        "id": name,
        "name": proj_dir.name,
        "external": _is_external_project(name),
        "platform": meta.get("platform") if isinstance(meta.get("platform"), str) else None,
        "template": template if isinstance(template, dict) else {},
        "primary": meta.get("primary") if isinstance(meta.get("primary"), str) else None,
        "output": meta.get("output") if isinstance(meta.get("output"), str) else "docx",
        "reference_docx": reference if isinstance(reference, str) and reference else "default",
        "word_files": ["default", *sorted(template_lookup.recorded_word_files())],
    }


def _read_project_marker(marker: Path) -> dict[str, Any]:
    try:
        data = json.loads(marker.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ApiError(HTTPStatus.CONFLICT, f"Cannot read {marker.name}: {error}") from error
    if not isinstance(data, dict):
        raise ApiError(HTTPStatus.CONFLICT, f"{marker.name} is not a JSON object")
    return data


def _update_project_settings(name: str, body: dict[str, Any]) -> dict[str, Any]:
    """Change the Word file a project builds with: `default` or a Word file `template add` loaded.

    Only this key is editable here: the platform, the template and the primary set decide how
    the exam is read and synced, and change only through `convert`/`build`.
    """
    if set(body) != {"reference_docx"}:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Only `reference_docx` can be changed")
    value = body["reference_docx"]
    allowed = {"default", *template_lookup.recorded_word_files()}
    if not isinstance(value, str) or value not in allowed:
        raise ApiError(HTTPStatus.BAD_REQUEST, "Unknown Word file: load it with `template add` first")
    marker = _safe_project_dir(name) / project.MARKER_DIR / project.MARKER_FILE
    meta = _read_project_marker(marker)
    meta["reference_docx"] = value
    _write_json_atomic(marker, meta)
    return _project_settings_payload(name)


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
        os.replace(tmp_path, path)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise


def _safe_child_file(base_dir: Path, filename: str, *, must_exist: bool = True) -> Path:
    clean = _safe_filename(filename)
    base_resolved = base_dir.resolve()
    target = (base_dir / clean).resolve()
    if target.parent != base_resolved:
        raise ApiError(HTTPStatus.FORBIDDEN, "File path escapes allowed directory")
    if must_exist and not target.is_file():
        raise ApiError(HTTPStatus.NOT_FOUND, "File not found")
    return target


def _fast_sync_state(proj_dir: Path, md_path: Path, docx_path: Path) -> str:
    """Fast hash-based sync status for project listings (never invokes Pandoc)."""
    record_path = sync.record_path_of(proj_dir, md_path.stem)
    if not docx_path.is_file() or not record_path.is_file():
        return "unbuilt"
    try:
        baseline = sync.read_baseline(record_path)
        docx_hash = sync.sha256_file(docx_path)
    except sync.SyncError:
        return "unbuilt"
    if docx_hash not in baseline.vouched_hashes():
        return "docx_modified"
    if baseline.md_path.is_file():
        try:
            if sync.sha256_file(md_path) != sync.sha256_file(baseline.md_path):
                return "md_modified"
        except sync.SyncError:
            pass
    return "synced"


def _testywhere_page(proj_dir: Path, md_path: Path) -> Path:
    """Where `testywhere build` puts the page of `md_path` in an exam folder."""
    return proj_dir / testywhere.PAGE_FOLDER / f"{md_path.stem}.html"


def _page_state(proj_dir: Path, md_path: Path) -> str:
    """State of a Testywhere exam, which has a Testywhere page and no `.docx`: no page yet, a
    page made before the `.md` last changed, or a page made from the current `.md`."""
    page = _testywhere_page(proj_dir, md_path)
    try:
        page_mtime = page.stat().st_mtime
    except OSError:
        return "page_missing"
    try:
        md_mtime = md_path.stat().st_mtime
    except OSError:
        return "page_ready"
    return "page_stale" if md_mtime > page_mtime else "page_ready"


def _exam_state(proj_dir: Path, md_path: Path, output: str) -> str:
    if output == template_lookup.TESTYWHERE:
        return _page_state(proj_dir, md_path)
    return _fast_sync_state(proj_dir, md_path, md_path.with_suffix(".docx"))


def _output_of(meta: dict[str, Any]) -> str:
    output = meta.get("output")
    return output if output in project.OUTPUTS else project.OUTPUT_DOCX


def _exam_md_files(proj_dir: Path) -> list[Path]:
    result: list[Path] = []
    for entry in sorted(proj_dir.iterdir(), key=lambda p: p.name.casefold()):
        if not entry.is_file() or entry.suffix.lower() != ".md":
            continue
        low = entry.name.casefold()
        if low == "report.md" or low.endswith("_base64.md"):
            continue
        result.append(entry)
    return result


def _guess_platform_from_stem(stem: str, default_platform: str) -> str:
    tokens = stem.casefold().split("_")
    if template_lookup.TESTYWHERE in tokens:
        return template_lookup.TESTYWHERE
    if "azota" in tokens:
        return "azota"
    if "olm" in tokens:
        return "olm"
    return default_platform


def _read_project_json(proj_dir: Path) -> dict[str, Any]:
    marker = proj_dir / project.MARKER_DIR / project.MARKER_FILE
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _list_projects_payload() -> dict[str, Any]:
    root = settings.projects_root()
    root_exists = root.is_dir()
    candidates: list[tuple[str, Path, bool]] = []
    seen_resolved: set[str] = set()

    if root_exists:
        try:
            entries = sorted(root.iterdir(), key=lambda p: p.name.casefold())
        except OSError:
            entries = []
        for entry in entries:
            if not entry.is_dir():
                continue
            if not (entry / project.MARKER_DIR / project.MARKER_FILE).is_file():
                continue
            key = str(entry.resolve()).casefold()
            seen_resolved.add(key)
            candidates.append((entry.name, entry, False))

    for ext in _load_external_projects():
        ext_path = Path(ext["path"])
        if ext_path.is_symlink() or not ext_path.is_dir():
            continue
        if not (ext_path / project.MARKER_DIR / project.MARKER_FILE).is_file():
            continue
        key = str(ext_path.resolve()).casefold()
        if key in seen_resolved:
            continue
        seen_resolved.add(key)
        candidates.append((ext["id"], ext_path, True))

    items: list[dict[str, Any]] = []
    for proj_id, entry, is_external in candidates:
        marker = entry / project.MARKER_DIR / project.MARKER_FILE
        meta = _read_project_json(entry)
        output = _output_of(meta)
        # A Testywhere exam is written in OLM syntax; it is shown under its own name.
        default_platform = template_lookup.TESTYWHERE if output == template_lookup.TESTYWHERE else str(meta.get("platform") or "")
        primary_stem = meta.get("primary") if isinstance(meta.get("primary"), str) else None

        md_files = _exam_md_files(entry)
        exams: list[dict[str, Any]] = []
        platforms_seen: list[str] = []
        overall_sync = "unbuilt"
        unknown_marks = 0
        missing_images = 0
        latest_mtime = marker.stat().st_mtime

        for md_path in md_files:
            docx_path = md_path.with_suffix(".docx")
            state = _exam_state(entry, md_path, output)
            plat = _guess_platform_from_stem(md_path.stem, default_platform)
            if plat and plat not in platforms_seen:
                platforms_seen.append(plat)
            try:
                text = md_path.read_text(encoding="utf-8-sig")
                unknown_marks += text.count("[???]")
                missing_images += check.missing_image_count(md_path, text)
            except OSError:
                pass
            latest_mtime = max(latest_mtime, md_path.stat().st_mtime)
            if docx_path.is_file():
                latest_mtime = max(latest_mtime, docx_path.stat().st_mtime)
            exams.append(
                {
                    "stem": md_path.stem,
                    "md": md_path.name,
                    "docx": docx_path.name if docx_path.is_file() else None,
                    # The project card lists the embedded-image Markdown once it exists.
                    "base64_md": (entry / f"{md_path.stem}_base64.md").is_file(),
                    "platform": plat,
                    "primary": primary_stem == md_path.stem if primary_stem else len(exams) == 0,
                    "sync_state": state,
                }
            )

        states = {ex["sync_state"] for ex in exams}
        if output == template_lookup.TESTYWHERE:
            # The page that most needs work speaks for the project.
            overall_sync = next(
                (s for s in ("page_missing", "page_stale", "page_ready") if s in states), "page_missing"
            )
        elif "docx_modified" in states:
            overall_sync = "docx_modified"
        elif "md_modified" in states:
            overall_sync = "md_modified"
        elif "synced" in states:
            overall_sync = "synced"
        else:
            overall_sync = "unbuilt"

        raw_dir = entry / "raw"
        media_dir = entry / "media"
        preview_dir = entry / project.MARKER_DIR / "preview"
        lt_dir = entry / "testywhere"

        raw_count = sum(1 for p in raw_dir.iterdir() if p.is_file()) if raw_dir.is_dir() else 0
        media_count = sum(1 for p in media_dir.iterdir() if p.is_file()) if media_dir.is_dir() else 0
        preview_count = (
            sum(1 for p in preview_dir.iterdir() if p.is_file() and p.suffix.lower() == ".png")
            if preview_dir.is_dir()
            else 0
        )
        lt_count = (
            sum(1 for p in lt_dir.iterdir() if p.is_file() and p.suffix.lower() == ".html")
            if lt_dir.is_dir()
            else 0
        )
        has_report = (entry / "report.md").is_file()

        items.append(
            {
                "id": proj_id,
                "name": entry.name,
                "external": is_external,
                "path": str(entry),
                "platform": default_platform,
                "platforms": platforms_seen or ([default_platform] if default_platform else []),
                "template": meta.get("template") or {},
                "reference_docx": meta.get("reference_docx") or "default",
                "output": output,
                "sync_state": overall_sync,
                "exams": exams,
                "counts": {
                    "raw": raw_count,
                    "media": media_count,
                    "preview": preview_count,
                    "testywhere": lt_count,
                    "unknown_marks": unknown_marks,
                    # Images an exam names without a file, as `check` finds them (DAT-01).
                    "missing_images": missing_images,
                },
                "has_report": has_report,
                "updated_at": latest_mtime,
            }
        )

    items.sort(key=lambda item: item["updated_at"], reverse=True)
    return {"projects_root": str(root), "exists": root_exists, "projects": items}


def _project_detail_payload(name: str) -> dict[str, Any]:
    proj_dir = _safe_project_dir(name)
    meta = _read_project_json(proj_dir)
    output = _output_of(meta)
    default_platform = template_lookup.TESTYWHERE if output == template_lookup.TESTYWHERE else str(meta.get("platform") or "")
    primary_stem = meta.get("primary") if isinstance(meta.get("primary"), str) else None

    exams: list[dict[str, Any]] = []
    for md_path in _exam_md_files(proj_dir):
        docx_path = md_path.with_suffix(".docx")
        base64_path = proj_dir / f"{md_path.stem}_base64.md"
        page_path = _testywhere_page(proj_dir, md_path)
        fast_state = _exam_state(proj_dir, md_path, output)
        unsynced = False
        if fast_state == "docx_modified":
            try:
                unsynced = sync.unsynced_word_edits(md_path)
            except sync.SyncError:
                unsynced = True
            if not unsynced:
                fast_state = "synced"

        text = ""
        try:
            text = md_path.read_text(encoding="utf-8-sig")
        except OSError:
            pass

        exams.append(
            {
                "stem": md_path.stem,
                "md": md_path.name,
                "docx": docx_path.name if docx_path.is_file() else None,
                "base64_md": base64_path.name if base64_path.is_file() else None,
                "testywhere": page_path.name if page_path.is_file() else None,
                "platform": _guess_platform_from_stem(md_path.stem, default_platform),
                "primary": primary_stem == md_path.stem if primary_stem else len(exams) == 0,
                "sync_state": fast_state,
                "unsynced_word_edits": unsynced,
                "questions": len(_QUESTION_HEADING_RE.findall(text)),
                "unknown_marks": text.count("[???]"),
                "lines": len(text.splitlines()),
                "md_size": md_path.stat().st_size,
                "docx_size": docx_path.stat().st_size if docx_path.is_file() else 0,
            }
        )

    raw_dir = proj_dir / "raw"
    raw_files = (
        [
            {"name": p.name, "size": p.stat().st_size, "ext": p.suffix.lower()}
            for p in sorted(raw_dir.iterdir(), key=lambda x: x.name.casefold())
            if p.is_file()
        ]
        if raw_dir.is_dir()
        else []
    )

    media_dir = proj_dir / "media"
    media_files: list[dict[str, Any]] = []
    if media_dir.is_dir():
        all_media = {p.name: p for p in media_dir.iterdir() if p.is_file()}
        for fname in sorted(all_media, key=str.casefold):
            p = all_media[fname]
            ext = p.suffix.lower()
            if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"):
                src_code = None
                for code_ext in (".tex", ".py"):
                    cand = f"{p.stem}{code_ext}"
                    if cand in all_media:
                        src_code = cand
                        break
                media_files.append(
                    {
                        "name": fname,
                        "size": p.stat().st_size,
                        "ext": ext,
                        "source_file": src_code,
                    }
                )

    preview_dir = proj_dir / project.MARKER_DIR / "preview"
    preview_files = (
        [
            {"name": p.name, "size": p.stat().st_size}
            for p in sorted(preview_dir.iterdir(), key=lambda x: x.name.casefold())
            if p.is_file() and p.suffix.lower() == ".png"
        ]
        if preview_dir.is_dir()
        else []
    )

    lt_dir = proj_dir / "testywhere"
    testywhere_files = (
        [
            {"name": p.name, "size": p.stat().st_size, "mtime": p.stat().st_mtime}
            for p in sorted(lt_dir.iterdir(), key=lambda x: x.name.casefold())
            if p.is_file() and p.suffix.lower() == ".html"
        ]
        if lt_dir.is_dir()
        else []
    )

    report_path = proj_dir / "report.md"
    report_text = ""
    if report_path.is_file():
        with contextlib.suppress(OSError):
            report_text = report_path.read_text(encoding="utf-8-sig")

    return {
        "id": name,
        "name": proj_dir.name,
        "external": _is_external_project(name),
        "path": str(proj_dir),
        "meta": meta,
        "exams": exams,
        "raw_files": raw_files,
        "media_files": media_files,
        "preview_files": preview_files,
        "testywhere_files": testywhere_files,
        "report_markdown": report_text,
    }


def _overview_payload() -> dict[str, Any]:
    values = settings.current_values()
    settings_items: list[dict[str, Any]] = []
    for spec in settings.KEY_SPECS:
        val = values[spec.key]
        settings_items.append(
            {
                "key": spec.key,
                "kind": spec.kind,
                "scope": spec.scope,
                "choices": list(spec.choices),
                "value": val,
                "default_value": settings.default_value(spec.key),
                "valid": settings._is_valid_value(spec, val),
                "accepted": settings._accepted_text(spec),
                "meaning": i18n.message(f"settings.key.{spec.key}"),
            }
        )

    active_platform = values.get("platform") if isinstance(values.get("platform"), str) else ""
    templates_list: list[dict[str, Any]] = []
    for tpl in template_lookup.loaded_templates():
        exams_meta: list[dict[str, Any]] = []
        tpl_json = tpl.path / "template.json"
        with contextlib.suppress(OSError, ValueError):
            parsed = json.loads(tpl_json.read_text(encoding="utf-8"))
            if isinstance(parsed, dict) and isinstance(parsed.get("exams"), list):
                exams_meta = parsed["exams"]
        templates_list.append(
            {
                "name": tpl.name,
                "platform": tpl.platform,
                "version": tpl.version,
                "path": str(tpl.path),
                "active": tpl.name == active_platform,
                "exams": exams_meta,
                "problem": template_lookup.recorded_problem(tpl.name),
            }
        )

    word_files = ["default", *sorted(template_lookup.recorded_word_files())]
    active_word = values.get("reference_docx") if isinstance(values.get("reference_docx"), str) else "default"

    active_theme = values.get("testywhere.theme") if isinstance(values.get("testywhere.theme"), str) else "default"
    # The setting may name a sub-theme (the_world/the_end); a theme alone shows its first one
    active_name, _, active_sub = str(theme_lib.canonical_spec(active_theme)).partition(theme_lib.SUBTHEME_SEPARATOR)
    themes_list: list[dict[str, Any]] = []
    for entry in theme_lib.list_themes():
        subthemes = [{"id": key, "title": title} for key, title in entry.subthemes]
        is_active = entry.name == active_name
        # A sub-theme the theme does not have shows its first one
        shown_sub = active_sub if is_active and active_sub in {item["id"] for item in subthemes} else ""
        themes_list.append(
            {
                "name": entry.name,
                "title": entry.title or entry.name,
                "builtin": entry.builtin,
                "dark": entry.dark,
                "ok": entry.ok,
                "active": is_active,
                "path": str(entry.path),
                "subthemes": subthemes,
                "active_sub": shown_sub or (subthemes[0]["id"] if subthemes else ""),
            }
        )

    resolved_root = settings.projects_root()
    return {
        "version": testmation.__version__,
        "language": settings.language(),
        "plugin_dir": str(paths.plugin_dir()),
        "data_home": str(paths.data_home()),
        "projects_root": {
            "raw": values.get("projects_root", "~/Documents/TestMation"),
            "resolved": str(resolved_root),
            "exists": resolved_root.is_dir(),
            "default_raw": "~/Documents/TestMation",
            "default_resolved": str(settings.documents_dir() / "TestMation"),
        },
        "settings": settings_items,
        # Per-template keys above belong to this template ("" = none chosen, defaults shown).
        "settings_template": settings.active_template_name(),
        "templates": templates_list,
        "word_templates": word_files,
        "active_word": active_word,
        "themes": themes_list,
    }


def _serialize_setting_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return str(value)


def _require_subtheme_id(sub: str | None) -> None:
    if sub is not None and not theme_lib.is_subtheme_id(sub):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid sub-theme name")


def _theme_detail_payload(name: str, sub: str | None = None) -> dict[str, Any]:
    """A theme's options for Theme Studio; for a theme with sub-themes, those of `sub` (else the first)."""
    _require_subtheme_id(sub)
    # An old built-in name (minecraft, default?sub=xanh_la) means the theme it names today
    spec = theme_lib.canonical_spec(f"{name}{theme_lib.SUBTHEME_SEPARATOR}{sub}" if sub else name)
    name, _, renamed_sub = str(spec).partition(theme_lib.SUBTHEME_SEPARATOR)
    sub = renamed_sub or None
    try:
        source = theme_lib.find_theme(name)
        checked = theme_lib.check_theme(source)
    except theme_lib.ThemeError as error:
        raise ApiError(HTTPStatus.NOT_FOUND, error.message) from error
    builtin = source.is_dir() and source.resolve().is_relative_to(theme_lib.builtin_themes_dir().resolve())
    shown, chosen = checked, None
    if checked.subthemes:
        chosen = sub or next(iter(checked.subthemes))
        if chosen not in checked.subthemes:
            raise ApiError(HTTPStatus.NOT_FOUND, f"The theme {name} has no sub-theme {chosen}")
        shown = checked.subthemes[chosen]
    elif sub is not None:
        raise ApiError(HTTPStatus.NOT_FOUND, f"The theme {name} has no sub-themes")
    return {
        "name": name,
        "builtin": builtin,
        "manifest": shown.manifest,
        "strings": shown.strings,
        "errors": list(checked.errors),
        "warnings": list(checked.warnings),
        "color_keys": list(theme_lib.COLOR_KEYS),
        "subthemes": [{"id": key, "title": item.manifest.get("name") or key} for key, item in checked.subthemes.items()],
        "subtheme": chosen,
    }


def _theme_background(name: str, scheme: str, sub: str | None = None, picture: str = "background") -> Any:
    """The picture Theme Studio shows on a theme's card: its page background for the scheme
    (the other scheme's, then the plain one, when missing), else the theme's own picture. For a
    theme with sub-themes: the background of `sub` (else of the first).

    Only files `check_theme` accepted are served, so an SVG here has passed its checks.
    """
    if scheme not in ("light", "dark"):
        raise ApiError(HTTPStatus.BAD_REQUEST, "scheme must be light or dark")
    if picture not in ("background", "icon"):
        raise ApiError(HTTPStatus.BAD_REQUEST, "picture must be background or icon")
    if not paths.is_safe_folder_name(name):
        raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid theme name")
    _require_subtheme_id(sub)
    try:
        files = theme_lib.load_theme(name if sub is None else name + theme_lib.SUBTHEME_SEPARATOR + sub).files
    except theme_lib.ThemeError as error:
        raise ApiError(HTTPStatus.NOT_FOUND, error.message) from error
    other = "dark" if scheme == "light" else "light"
    slots = (f"img:background_{scheme}", f"img:background_{other}", "img:background")
    # picture=icon: the theme's own picture first (the round preview of a sub-theme)
    for slot in (("theme:icon", *slots) if picture == "icon" else (*slots, "theme:icon")):
        if slot in files:
            return files[slot]
    raise ApiError(HTTPStatus.NOT_FOUND, "The theme has no background or picture")


def _studio_base_folder(staging: Path, source: Path, sub: str | None) -> Path:
    """The folder Theme Studio copies: the base theme itself, or for a theme with sub-themes the
    folder of `sub` (else of the first), which is a whole theme of its own."""
    checked = theme_lib.check_theme(source)
    if not checked.subthemes:
        if sub is not None:
            raise ApiError(HTTPStatus.BAD_REQUEST, f"The theme {source.stem} has no sub-themes")
        return staging
    chosen = sub or next(iter(checked.subthemes))
    if chosen not in checked.subthemes:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"The theme {source.stem} has no sub-theme {chosen}")
    found = sorted((path.parent for path in staging.rglob("*.json")
                    if path.name.lower() in (theme_lib.THEME_JSON, theme_lib.LEGACY_THEME_JSON)
                    and path.parent.name.lower() == chosen
                    and path.parent.parent.name.lower() == theme_lib.SUBTHEMES_DIRNAME),
                   key=lambda folder: len(folder.parts))
    if not found:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"The theme {source.stem} has no sub-theme {chosen}")
    folder = found[0]
    # The theme's picture comes along when the sub-theme has none of its own
    top_picture = folder.parent.parent / "theme.png"
    if top_picture.is_file() and not (folder / "theme.png").exists():
        shutil.copy2(top_picture, folder / "theme.png")
    return folder


def _studio_install_theme(body: dict[str, Any]) -> dict[str, Any]:
    name = str(body.get("name") or "").strip()
    base_theme = str(body.get("base_theme") or "default").strip()
    if not paths.is_safe_folder_name(name):
        raise ApiError(HTTPStatus.BAD_REQUEST, f"Invalid theme name: {name!r}")
    if name in {p.name for p in theme_lib.list_themes() if p.builtin}:
        raise ApiError(HTTPStatus.BAD_REQUEST, f"Cannot overwrite built-in theme {name!r}")

    # The base may be a sub-theme: the_world/the_end
    try:
        base_name, base_sub = theme_lib.split_theme_spec(theme_lib.canonical_spec(base_theme))
        base_source = theme_lib.find_theme(base_name)
    except theme_lib.ThemeError as error:
        raise ApiError(HTTPStatus.BAD_REQUEST, error.message) from error

    with tempfile.TemporaryDirectory(prefix="tm_studio_") as tmp_dir:
        staging = Path(tmp_dir) / ".base"  # a theme name never starts with a dot: never the draft's folder
        if base_source.is_dir():
            shutil.copytree(base_source, staging)
        else:
            staging.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(base_source) as archive:
                for member in archive.infolist():
                    if member.is_dir():
                        continue
                    rel = Path(member.filename)
                    if rel.is_absolute() or ".." in rel.parts:
                        continue
                    dest = (staging / rel).resolve()
                    if not dest.is_relative_to(staging.resolve()):
                        continue
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(archive.read(member))
        draft_dir = Path(tmp_dir) / name
        shutil.copytree(_studio_base_folder(staging, base_source, base_sub), draft_dir)

        manifest_path = draft_dir / theme_lib.THEME_JSON
        legacy_manifest = draft_dir / theme_lib.LEGACY_THEME_JSON
        if not manifest_path.is_file() and legacy_manifest.is_file():
            # A theme made for Template-To-Test names its manifest pack.json: keep its options.
            legacy_manifest.replace(manifest_path)
        manifest: dict[str, Any] = {}
        if manifest_path.is_file():
            with contextlib.suppress(OSError, ValueError):
                loaded = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
                if isinstance(loaded, dict):
                    manifest = loaded

        manifest["format"] = theme_lib.THEME_FORMAT
        manifest["name"] = str(body.get("title") or name).strip() or name
        if "description" in body:
            manifest["description"] = str(body.get("description") or "").strip()
        if "author" in body:
            manifest["author"] = str(body.get("author") or "").strip()

        colors: dict[str, Any] = {}
        light_in = body.get("colors_light")
        if isinstance(light_in, dict):
            colors["light"] = {str(k): str(v) for k, v in light_in.items() if str(v).strip()}
        if body.get("enable_dark") and isinstance(body.get("colors_dark"), dict):
            colors["dark"] = {str(k): str(v) for k, v in body["colors_dark"].items() if str(v).strip()}
        if colors:
            manifest["colors"] = colors

        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        strings_in = body.get("strings")
        if isinstance(strings_in, dict) and strings_in:
            cleaned_strings = {str(k): str(v) for k, v in strings_in.items() if isinstance(v, str) and v.strip()}
            (draft_dir / theme_lib.STRINGS_JSON).write_text(
                json.dumps(cleaned_strings, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        rc, stdout, stderr = _run_tm_subcommand(["theme", "install", str(draft_dir), "--name", name, "--replace"])
        output = (stdout + ("\n" + stderr if stderr else "")).strip()
        if rc != 0:
            return {"ok": False, "exit_code": rc, "output": output}

        if body.get("set_active"):
            _run_tm_subcommand(["config", "set", "testywhere.theme", name])

        return {"ok": True, "exit_code": 0, "name": name, "output": output}


def _filesystem_fingerprint() -> tuple[Any, ...]:
    """Lightweight snapshot of projects_root and settings mtimes for SSE change notifications."""
    sig: list[Any] = []
    with contextlib.suppress(OSError):
        p = paths.config_dir() / settings.SETTINGS_FILENAME
        sig.append(("settings", p.stat().st_mtime_ns if p.is_file() else 0))
    with contextlib.suppress(OSError, settings.SettingsError):
        active = settings.active_template_name()
        if active:
            p = settings.template_settings_path(active)
            sig.append(("template_settings", active, p.stat().st_mtime_ns if p.is_file() else 0))
    try:
        root = settings.projects_root()
    except settings.SettingsError:
        return tuple(sig)
    if not root.is_dir():
        return tuple(sig)
    with contextlib.suppress(OSError):
        for entry in sorted(root.iterdir(), key=lambda x: x.name):
            if not entry.is_dir():
                continue
            marker = entry / project.MARKER_DIR / project.MARKER_FILE
            if not marker.is_file():
                continue
            proj_sig: list[Any] = [entry.name, marker.stat().st_mtime_ns]
            for f in sorted(entry.iterdir(), key=lambda x: x.name):
                if f.is_file() and f.suffix.lower() in (".md", ".docx"):
                    st = f.stat()
                    proj_sig.append((f.name, st.st_mtime_ns, st.st_size))
            for sub in ("raw", "media", "testywhere"):
                sub_dir = entry / sub
                if sub_dir.is_dir():
                    proj_sig.append((sub, sum(1 for _ in sub_dir.iterdir())))
            sig.append(tuple(proj_sig))
    return tuple(sig)


# --- HTTP Server & Request Handler --------------------------------------------------------------


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], *, token: str, idle_timeout: int = 1800) -> None:
        self.token = token
        self.idle_timeout = idle_timeout
        self.last_activity = time.monotonic()
        self.job_manager = JobManager()
        self.prompt_manager = dashboard_prompts.PromptManager()
        self.stop_event = threading.Event()
        super().__init__(server_address, DashboardHandler)

    def touch(self) -> None:
        self.last_activity = time.monotonic()

    def start_watchdog(self) -> None:
        if self.idle_timeout <= 0:
            return

        def _watch() -> None:
            while not self.stop_event.wait(5.0):
                if time.monotonic() - self.last_activity >= self.idle_timeout:
                    self.stop_event.set()
                    threading.Thread(target=self.shutdown, daemon=True).start()
                    return

        threading.Thread(target=_watch, daemon=True).start()


class DashboardHandler(BaseHTTPRequestHandler):
    server: DashboardServer  # type: ignore[assignment]
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - BaseHTTPRequestHandler signature
        # Quiet console output; errors are surfaced to the UI.
        return

    # --- Security checks ---

    def _expected_host(self) -> str:
        return f"127.0.0.1:{self.server.server_address[1]}"

    def _check_host(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        return host == self._expected_host().lower()

    def _cookie_token(self) -> str:
        raw = self.headers.get("Cookie")
        if not raw:
            return ""
        jar = http.cookies.SimpleCookie()
        with contextlib.suppress(http.cookies.CookieError):
            jar.load(raw)
        morsel = jar.get("tm_session")
        return morsel.value if morsel is not None else ""

    def _is_authenticated(self) -> bool:
        header_tok = (self.headers.get("X-TM-Token") or "").strip()
        if header_tok and secrets.compare_digest(header_tok, self.server.token):
            return True
        cookie_tok = self._cookie_token()
        if cookie_tok and secrets.compare_digest(cookie_tok, self.server.token):
            return True
        return False

    def _check_mutation_origin(self) -> bool:
        origin = (self.headers.get("Origin") or "").strip()
        expected_origin = f"http://{self._expected_host()}"
        if origin and origin.lower() != expected_origin.lower():
            return False
        sec_fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if sec_fetch_site and sec_fetch_site not in ("same-origin", "none"):
            return False
        has_token_hdr = bool((self.headers.get("X-TM-Token") or "").strip())
        has_req_hdr = (self.headers.get("X-TM-Request") or "").strip() == "1"
        return has_token_hdr or has_req_hdr

    # --- Response helpers ---

    def _drain_unread_body(self) -> None:
        """Consume or close an unread request body so HTTP/1.1 keep-alive never desyncs."""
        if getattr(self, "_body_consumed", False):
            return
        self._body_consumed = True
        length_raw = self.headers.get("Content-Length")
        if not length_raw:
            return
        try:
            length = int(length_raw)
        except ValueError:
            self.close_connection = True
            return
        if length <= 0:
            return
        if length <= _MAX_JSON_BODY:
            with contextlib.suppress(OSError):
                self.rfile.read(length)
        else:
            self.close_connection = True

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        if getattr(self, "command", "") in ("POST", "PATCH", "PUT", "DELETE"):
            self._drain_unread_body()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: object) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, raw, "application/json; charset=utf-8")

    def _read_json_body(self) -> dict[str, Any]:
        length_raw = self.headers.get("Content-Length") or "0"
        try:
            length = int(length_raw)
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid Content-Length") from error
        if length < 0 or length > _MAX_JSON_BODY:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Payload too large")
        if length == 0:
            self._body_consumed = True
            return {}
        raw = self.rfile.read(length)
        self._body_consumed = True
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid JSON body") from error
        if not isinstance(parsed, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, "Expected JSON object")
        return parsed

    # --- HTTP verbs ---

    def do_GET(self) -> None:  # noqa: N802
        if not self._check_host():
            self._send_json(HTTPStatus.MISDIRECTED_REQUEST, {"error": "Invalid Host header"})
            return

        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # Token exchange on landing URL: GET /?token=<secret>
        if route == "/" and "token" in query:
            candidate = query["token"][0] if query["token"] else ""
            if not secrets.compare_digest(candidate, self.server.token):
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Invalid token"})
                return
            self.server.touch()
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", "/")
            self.send_header(
                "Set-Cookie",
                f"tm_session={self.server.token}; HttpOnly; SameSite=Strict; Path=/",
            )
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return

        if not self._is_authenticated():
            if route == "/":
                self._send_bytes(
                    HTTPStatus.UNAUTHORIZED,
                    b"Unauthorized: open TestMation Dashboard using the token URL printed by `tm.py dashboard`.",
                    "text/plain; charset=utf-8",
                )
            else:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            return

        self.server.touch()

        try:
            self._dispatch_get(route, query)
        except ApiError as error:
            self._send_json(error.status, {"error": error.detail})
        except settings.SettingsError as error:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": error.message})
        except Exception as error:  # noqa: BLE001
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)})

    def do_POST(self) -> None:  # noqa: N802
        self._handle_mutation("POST")

    def do_PATCH(self) -> None:  # noqa: N802
        self._handle_mutation("PATCH")

    def _handle_mutation(self, method: str) -> None:
        self._body_consumed = False
        if not self._check_host():
            self._send_json(HTTPStatus.MISDIRECTED_REQUEST, {"error": "Invalid Host header"})
            return
        if not self._is_authenticated():
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
            return
        if not self._check_mutation_origin():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Origin or request header rejected"})
            return

        self.server.touch()
        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        try:
            self._dispatch_mutation(method, route, query)
        except ApiError as error:
            self._send_json(error.status, {"error": error.detail})
        except settings.SettingsError as error:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": error.message})
        except Exception as error:  # noqa: BLE001
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)})

    # --- GET routes ---

    def _dispatch_get(self, route: str, query: dict[str, list[str]]) -> None:
        if route == "/":
            html = (UI_DIR / "index.html").read_bytes()
            csp = (
                "default-src 'self'; img-src 'self' data: blob:; media-src 'self' data:; "
                "font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'"
            )
            self._send_bytes(
                HTTPStatus.OK,
                html,
                "text/html; charset=utf-8",
                extra_headers={"Content-Security-Policy": csp},
            )
            return

        if route == "/app.css":
            self._send_bytes(HTTPStatus.OK, (UI_DIR / "style.css").read_bytes(), "text/css; charset=utf-8")
            return

        if route == "/app.js":
            self._send_bytes(
                HTTPStatus.OK,
                (UI_DIR / "app.js").read_bytes(),
                "application/javascript; charset=utf-8",
            )
            return

        if route == "/icons.js":
            self._send_bytes(
                HTTPStatus.OK,
                (UI_DIR / "icons.js").read_bytes(),
                "application/javascript; charset=utf-8",
            )
            return

        if route == "/i18n.js":
            self._send_bytes(
                HTTPStatus.OK,
                (UI_DIR / "i18n.js").read_bytes(),
                "application/javascript; charset=utf-8",
            )
            return

        if route == "/theme.js":
            self._send_bytes(
                HTTPStatus.OK,
                (UI_DIR / "theme.js").read_bytes(),
                "application/javascript; charset=utf-8",
            )
            return

        if route in _FONT_ROUTES:
            self._send_bytes(HTTPStatus.OK, (UI_DIR / "fonts" / _FONT_ROUTES[route]).read_bytes(), "font/ttf")
            return

        if route == "/logo.png":
            self._send_bytes(HTTPStatus.OK, (UI_DIR / "logo.png").read_bytes(), "image/png")
            return

        if route == "/favicon.svg":
            self._send_bytes(HTTPStatus.OK, (UI_DIR / "favicon.svg").read_bytes(), "image/svg+xml")
            return

        if route == "/bootstrap.js":
            boot = {
                "overview": _overview_payload(),
                "projects": _list_projects_payload(),
            }
            js_body = f"window.__TM_BOOTSTRAP__ = {json.dumps(boot, ensure_ascii=False)};\n".encode("utf-8")
            self._send_bytes(HTTPStatus.OK, js_body, "application/javascript; charset=utf-8")
            return

        if route == "/api/ping":
            self._send_json(
                HTTPStatus.OK,
                {"ok": True, "version": testmation.__version__, "pid": os.getpid()},
            )
            return

        if route == "/api/events":
            self._stream_global_events()
            return

        if route == "/api/overview":
            self._send_json(HTTPStatus.OK, _overview_payload())
            return

        if route == "/api/server-status":
            self._send_json(HTTPStatus.OK, {"outdated": _code_signature() > _STARTED_CODE_SIGNATURE})
            return

        if route == "/api/system":
            rc, stdout, stderr = _run_tm_subcommand(["setup", "--json"])
            if rc != 0 and not stdout.strip():
                raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, stderr.strip() or "setup --json failed")
            report = json.loads(stdout)
            report["plugin_dir"] = str(paths.plugin_dir())
            report["data_home"] = str(paths.data_home())
            self._send_json(HTTPStatus.OK, report)
            return

        if route == "/api/projects":
            self._send_json(HTTPStatus.OK, _list_projects_payload())
            return

        if route.startswith("/api/projects/"):
            rest = route[len("/api/projects/") :]
            parts = rest.split("/")
            proj_name = urllib.parse.unquote(parts[0])
            if len(parts) == 1:
                self._send_json(HTTPStatus.OK, _project_detail_payload(proj_name))
                return
            if len(parts) == 2 and parts[1] == "settings":
                self._send_json(HTTPStatus.OK, _project_settings_payload(proj_name))
                return
            if len(parts) == 2 and parts[1] == "file":
                self._serve_project_file(proj_name, query)
                return
            if len(parts) == 2 and parts[1] == "text":
                self._serve_project_text(proj_name, query)
                return

        if route.startswith("/api/themes/") and route.endswith("/background"):
            theme_name = urllib.parse.unquote(route[len("/api/themes/") : -len("/background")])
            scheme = (query.get("scheme") or ["light"])[0]
            sub_theme = (query.get("sub") or [None])[0]
            picture = _theme_background(theme_name, scheme, sub_theme, (query.get("picture") or ["background"])[0])
            self._send_bytes(HTTPStatus.OK, picture.data, picture.mime)
            return

        if route.startswith("/api/themes/"):
            theme_name = urllib.parse.unquote(route[len("/api/themes/") :])
            if "/" not in theme_name:
                self._send_json(HTTPStatus.OK, _theme_detail_payload(theme_name, (query.get("sub") or [None])[0]))
                return

        if route.startswith("/api/jobs/") and route.endswith("/events"):
            job_id = route[len("/api/jobs/") : -len("/events")]
            self._stream_job_events(job_id)
            return

        if route == "/api/prompts/agents":
            force = (query.get("refresh") or [""])[0] == "1"
            self._send_json(HTTPStatus.OK, dashboard_prompts.detect_agents(force_refresh=force))
            return

        if route == "/api/prompts/history":
            self._send_json(HTTPStatus.OK, {"runs": self.server.prompt_manager.history()})
            return

        if route.startswith("/api/prompts/") and route.endswith("/events"):
            run_id = route[len("/api/prompts/") : -len("/events")]
            self._stream_prompt_events(run_id)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def _serve_project_file(self, proj_name: str, query: dict[str, list[str]]) -> None:
        proj_dir = _safe_project_dir(proj_name)
        kind = (query.get("kind") or [""])[0]
        filename = (query.get("file") or [""])[0]
        folder_map = {
            "raw": proj_dir / "raw",
            "media": proj_dir / "media",
            "preview": proj_dir / project.MARKER_DIR / "preview",
            "testywhere": proj_dir / "testywhere",
        }
        base_dir = folder_map.get(kind)
        if base_dir is None:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Unknown file kind")
        target = _safe_child_file(base_dir, filename)
        ctype, _ = mimetypes.guess_type(target.name)
        if target.suffix.lower() == ".html":
            ctype = "text/html; charset=utf-8"
        elif not ctype:
            ctype = "application/octet-stream"
        extra: dict[str, str] = {}
        if kind == "testywhere":
            extra["Content-Security-Policy"] = "default-src 'self' 'unsafe-inline' data: blob:"
        self._send_bytes(HTTPStatus.OK, target.read_bytes(), ctype, extra_headers=extra)

    def _serve_project_text(self, proj_name: str, query: dict[str, list[str]]) -> None:
        proj_dir = _safe_project_dir(proj_name)
        kind = (query.get("kind") or [""])[0]
        filename = (query.get("file") or [""])[0]
        if kind == "report":
            target = proj_dir / "report.md"
            if not target.is_file():
                self._send_json(HTTPStatus.OK, {"name": "report.md", "content": ""})
                return
        elif kind == "exam_md":
            target = _safe_child_file(proj_dir, filename)
            if target.suffix.lower() != ".md":
                raise ApiError(HTTPStatus.BAD_REQUEST, "Only .md files allowed")
        elif kind == "media_source":
            target = _safe_child_file(proj_dir / "media", filename)
            if target.suffix.lower() not in (".tex", ".py", ".md", ".txt"):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Unsupported source file type")
        else:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Unknown text kind")
        self._send_json(HTTPStatus.OK, {"name": target.name, "content": target.read_text(encoding="utf-8-sig")})

    # --- Mutation routes ---

    def _dispatch_mutation(self, method: str, route: str, query: dict[str, list[str]]) -> None:
        if method == "POST" and route == "/api/dashboard/shortcut":
            self._drain_unread_body()
            link, reason = launcher.create_desktop_shortcut(paths.plugin_dir(), paths.data_home())
            if link is None:
                raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, reason or "Could not create Desktop shortcut")
            self._send_json(HTTPStatus.OK, {"ok": True, "path": str(link)})
            return

        if method == "POST" and route == "/api/shutdown":
            self._send_json(HTTPStatus.OK, {"ok": True})
            self.server.stop_event.set()
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return

        if method == "POST" and route == "/api/restart":
            new_token = secrets.token_urlsafe(24)
            try:
                new_url = _spawn_detached_server(
                    port=0,
                    idle_timeout=self.server.idle_timeout,
                    token=new_token,
                )
            except OSError as error:
                raise ApiError(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    f"Could not start the updated dashboard server: {error.strerror or error}",
                ) from error
            if new_url is None:
                raise ApiError(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    "The updated dashboard server did not answer in time.",
                )
            self._send_json(HTTPStatus.OK, {"ok": True, "url": new_url})
            self.server.stop_event.set()
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return

        if method == "PATCH" and route == "/api/settings":
            body = self._read_json_body()
            updates = body.get("updates")
            if not isinstance(updates, dict) or not updates:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Expected non-empty `updates` object")
            results: list[dict[str, Any]] = []
            all_ok = True
            # `platform` goes last: per-template keys in the same save belong to the template
            # whose values the page showed, the one active before the switch.
            ordered = sorted(updates.items(), key=lambda item: item[0] == "platform")
            for key, value in ordered:
                serialized = _serialize_setting_value(value)
                rc, stdout, stderr = _run_tm_subcommand(["config", "set", str(key), serialized])
                ok = rc == 0
                if not ok:
                    all_ok = False
                msg = (stdout.strip() if ok else stderr.strip()) or stdout.strip()
                results.append({"key": str(key), "ok": ok, "exit_code": rc, "message": msg})
            settings.reconcile_settings(None)
            self._send_json(
                HTTPStatus.OK if all_ok else HTTPStatus.BAD_REQUEST,
                {"ok": all_ok, "results": results, "overview": _overview_payload()},
            )
            return

        if method == "POST" and route == "/api/pick-folder":
            self._drain_unread_body()
            self._send_json(HTTPStatus.OK, _pick_folder_dialog())
            return

        if method == "POST" and route == "/api/projects/open-external":
            body = self._read_json_body()
            self._send_json(HTTPStatus.OK, _open_external_project(body.get("path")))
            return

        if method == "POST" and route.startswith("/api/projects/") and route.endswith("/unlink"):
            self._drain_unread_body()
            proj_id = urllib.parse.unquote(route[len("/api/projects/") : -len("/unlink")])
            self._send_json(HTTPStatus.OK, _unlink_external_project(proj_id))
            return

        if method == "POST" and route == "/api/projects":
            body = self._read_json_body()
            name = str(body.get("name") or "").strip()
            tpl = str(body.get("template") or "").strip()
            if not name:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Project name is required")
            cmd = ["new", name]
            if tpl:
                cmd.extend(["--template", tpl])
            rc, stdout, stderr = _run_tm_subcommand(cmd)
            out = (stdout.strip() if rc == 0 else stderr.strip()) or stdout.strip()
            self._send_json(
                HTTPStatus.OK if rc == 0 else HTTPStatus.BAD_REQUEST,
                {"ok": rc == 0, "exit_code": rc, "message": out, "hint": _exit_hint(rc)},
            )
            return

        if method == "POST" and route.startswith("/api/projects/") and route.endswith("/rename"):
            proj_name = urllib.parse.unquote(route[len("/api/projects/") : -len("/rename")])
            body = self._read_json_body()
            self._send_json(HTTPStatus.OK, _rename_project(proj_name, body.get("name"), self.server.job_manager))
            return

        if method == "PATCH" and route.startswith("/api/projects/") and route.endswith("/settings"):
            proj_name = urllib.parse.unquote(route[len("/api/projects/") : -len("/settings")])
            self._send_json(HTTPStatus.OK, _update_project_settings(proj_name, self._read_json_body()))
            return

        if method == "POST" and route.startswith("/api/projects/") and route.endswith("/raw/import"):
            proj_name = urllib.parse.unquote(route[len("/api/projects/") : -len("/raw/import")])
            self._send_json(HTTPStatus.OK, _import_raw_paths(proj_name, self._read_json_body()))
            return

        if method == "POST" and route.startswith("/api/projects/") and route.endswith("/raw"):
            proj_name = urllib.parse.unquote(route[len("/api/projects/") : -len("/raw")])
            self._handle_raw_upload(proj_name, query)
            return

        if method == "POST" and route == "/api/open-local":
            body = self._read_json_body()
            proj_name = str(body.get("project") or "")
            target_kind = str(body.get("target") or "folder")
            filename = str(body.get("file") or "")
            # reveal: open the folder holding the file, with the file selected, instead of the file.
            reveal = bool(body.get("reveal"))
            proj_dir = _safe_project_dir(proj_name)
            if target_kind == "folder":
                target = proj_dir
            elif target_kind == "docx":
                target = _safe_child_file(proj_dir, filename)
                if target.suffix.lower() != ".docx":
                    raise ApiError(HTTPStatus.BAD_REQUEST, "Only .docx allowed")
            elif target_kind == "testywhere":
                target = _safe_child_file(proj_dir / "testywhere", filename)
            elif target_kind == "md":
                # An exam .md or its embedded-image copy, both at the project's top level.
                target = _safe_child_file(proj_dir, filename)
                if target.suffix.lower() != ".md":
                    raise ApiError(HTTPStatus.BAD_REQUEST, "Only .md allowed")
            elif target_kind == "raw":
                target = proj_dir / "raw"
                if not target.is_dir():
                    raise ApiError(HTTPStatus.NOT_FOUND, "No raw/ folder")
            elif target_kind == "media":
                target = proj_dir / "media"
                if not target.is_dir():
                    raise ApiError(HTTPStatus.NOT_FOUND, "No media/ folder")
            elif target_kind == "raw_file":
                target = _safe_child_file(proj_dir / "raw", filename)
            else:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid target kind")
            if reveal and target.is_file():
                if os.name == "nt":
                    # Explorer opens the folder with the file selected (it exits with 1 even then).
                    subprocess.Popen(["explorer", f"/select,{target}"], **dashboard_prompts.NO_WINDOW)
                else:
                    subprocess.Popen(["xdg-open", str(target.parent)], **dashboard_prompts.NO_WINDOW)
            elif os.name == "nt":
                os.startfile(str(target))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", str(target)], **dashboard_prompts.NO_WINDOW)
            self._send_json(HTTPStatus.OK, {"ok": True, "path": str(target)})
            return

        if method == "POST" and route == "/api/themes/upload":
            self._handle_theme_upload(query)
            return

        if method == "POST" and route == "/api/themes/studio-install":
            body = self._read_json_body()
            result = _studio_install_theme(body)
            self._send_json(HTTPStatus.OK if result["ok"] else HTTPStatus.BAD_REQUEST, result)
            return

        if method == "POST" and route == "/api/jobs":
            body = self._read_json_body()
            action, target_key, cmd = self._build_job_command(body)
            job = self.server.job_manager.start_job(action, target_key, cmd)
            if job is None:
                raise ApiError(HTTPStatus.CONFLICT, "Một lệnh khác đang chạy trên cùng dự án/mục tiêu.")
            self._send_json(
                HTTPStatus.ACCEPTED,
                {"job_id": job.job_id, "action": job.action, "cmd": job.cmd},
            )
            return

        if method == "POST" and route == "/api/prompts/attachments":
            self._handle_prompt_attachment_upload(query)
            return

        if method == "POST" and route.startswith("/api/prompts/attachments/") and route.endswith("/delete"):
            attach_id = route[len("/api/prompts/attachments/") : -len("/delete")]
            if not re.fullmatch(r"[0-9a-f]{16}", attach_id):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid attachment ID")
            attach_dir = _prompt_attachments_root() / attach_id
            if attach_dir.is_dir():
                shutil.rmtree(attach_dir, ignore_errors=True)
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if method == "POST" and route == "/api/prompts/run":
            body = self._read_json_body()
            proj_name = str(body.get("project") or "").strip() or None
            if proj_name:
                cwd = _safe_project_dir(proj_name)
            else:
                root = settings.projects_root()
                cwd = root if root.is_dir() else paths.data_home()
            attached_paths = _resolve_prompt_attachments(body.get("attachments"))
            prompt_text = str(body.get("prompt") or "")
            if attached_paths and prompt_text.strip():
                lines = "\n".join(f"- {path}" for path in attached_paths)
                prompt_text = f"{prompt_text.rstrip()}\n\nAttached files:\n{lines}"
            extra_dirs = [_prompt_attachments_root()] if attached_paths else []
            try:
                run = self.server.prompt_manager.start_run(
                    agent=str(body.get("agent") or "agy"),
                    prompt=prompt_text,
                    project_name=proj_name,
                    cwd=cwd,
                    mode=str(body.get("mode") or ""),
                    model=str(body.get("model") or ""),
                    effort=str(body.get("effort") or ""),
                    conversation_id=str(body.get("conversation_id") or ""),
                    extra_dirs=extra_dirs,
                )
            except dashboard_prompts.PromptError as error:
                raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from error
            self._send_json(
                HTTPStatus.ACCEPTED,
                {"run_id": run.run_id, "agent": run.agent, "project": run.project},
            )
            return

        if method == "POST" and route == "/api/prompts/history/clear":
            cleared = self.server.prompt_manager.clear_history()
            self._send_json(HTTPStatus.OK, {"cleared": cleared})
            return

        if method == "POST" and route.startswith("/api/prompts/") and route.endswith("/delete"):
            run_id = route[len("/api/prompts/") : -len("/delete")]
            deleted = self.server.prompt_manager.delete_history_item(run_id)
            if deleted is None:
                raise ApiError(HTTPStatus.CONFLICT, "Stop the prompt before deleting it")
            if not deleted:
                raise ApiError(HTTPStatus.NOT_FOUND, "Prompt run not found")
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if method == "POST" and route.startswith("/api/prompts/") and route.endswith("/cancel"):
            run_id = route[len("/api/prompts/") : -len("/cancel")]
            ok = self.server.prompt_manager.cancel_run(run_id)
            if not ok:
                raise ApiError(HTTPStatus.NOT_FOUND, "Prompt run not found")
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def _read_upload_bytes(self) -> bytes:
        length_raw = self.headers.get("Content-Length") or "0"
        try:
            length = int(length_raw)
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid Content-Length") from error
        if length <= 0 or length > _MAX_UPLOAD_BYTES:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "File size must be between 1 byte and 50 MB")
        data = self.rfile.read(length)
        self._body_consumed = True
        return data

    def _handle_prompt_attachment_upload(self, query: dict[str, list[str]]) -> None:
        """Save a file attached to an AI prompt under `<data home>/prompt-attachments/<id>/`."""
        filename = _safe_filename((query.get("filename") or [""])[0])
        suffix = Path(filename).suffix.lower()
        if suffix not in _PROMPT_ATTACHMENT_EXTS:
            raise ApiError(
                HTTPStatus.BAD_REQUEST,
                f"Unsupported attachment type {suffix or '(none)'}.",
            )
        data = self._read_upload_bytes()
        attach_id = secrets.token_hex(8)
        dest_dir = _prompt_attachments_root() / attach_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / filename
        dest.write_bytes(data)
        self._send_json(
            HTTPStatus.OK,
            {"id": attach_id, "name": filename, "path": str(dest), "size": len(data)},
        )

    def _handle_theme_upload(self, query: dict[str, list[str]]) -> None:
        """Install a theme .zip sent from Theme Studio, named after the file, as `theme install` does.

        The theme is checked first (`install_theme`); an installed theme of the same name is
        replaced only when the request says so, so the page can ask the user before.
        """
        filename = _safe_filename((query.get("filename") or [""])[0])
        if Path(filename).suffix.lower() != theme_lib.ZIP_SUFFIX:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Chỉ nhận file .zip của theme.")
        replace = (query.get("replace") or [""])[0] == "1"
        data = self._read_upload_bytes()
        name = Path(filename).stem
        installed = {entry.name for entry in theme_lib.list_themes() if not entry.builtin}
        if name in installed and not replace:
            self._send_json(
                HTTPStatus.CONFLICT,
                {"ok": False, "exists": True, "name": name, "error": f"Đã có theme {name}."},
            )
            return
        with tempfile.TemporaryDirectory(prefix="tm_theme_upload_") as tmp_dir:
            source = Path(tmp_dir) / filename
            source.write_bytes(data)
            try:
                result = theme_lib.install_theme(source, replace=replace)
            except theme_lib.ThemeError as error:
                # The check names the temporary copy; the user knows the file by its own name.
                text = error.message.replace(str(source), filename).replace(tmp_dir, "")
                raise ApiError(HTTPStatus.BAD_REQUEST, text) from error
        self._send_json(
            HTTPStatus.OK,
            {"ok": True, "name": result.name, "replaced": result.replaced, "warnings": list(result.warnings)},
        )

    def _handle_raw_upload(self, proj_name: str, query: dict[str, list[str]]) -> None:
        proj_dir = _safe_project_dir(proj_name)
        filename = _safe_filename((query.get("filename") or [""])[0])
        if Path(filename).suffix.lower() not in _ALLOWED_RAW_EXTS:
            raise ApiError(
                HTTPStatus.BAD_REQUEST,
                f"Unsupported extension; allowed: {', '.join(sorted(_ALLOWED_RAW_EXTS))}",
            )
        length_raw = self.headers.get("Content-Length") or "0"
        try:
            length = int(length_raw)
        except ValueError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, "Invalid Content-Length") from error
        if length <= 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, "The file is empty")
        raw_dir = proj_dir / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        dest = _safe_child_file(raw_dir, filename, must_exist=False)

        def copy(handle: Any) -> None:
            left = length
            while left > 0:
                piece = self.rfile.read(min(_COPY_CHUNK, left))
                if not piece:
                    raise ApiError(HTTPStatus.BAD_REQUEST, "The upload stopped before the end of the file")
                handle.write(piece)
                left -= len(piece)

        _write_raw_file(raw_dir, dest, copy)
        self._body_consumed = True
        self._send_json(HTTPStatus.OK, {"ok": True, "filename": dest.name, "size": length})

    def _build_job_command(self, body: dict[str, Any]) -> tuple[str, str, list[str]]:
        action = str(body.get("action") or "").strip()
        proj_name = str(body.get("project") or "").strip()

        if action in ("sync", "build", "check", "convert", "export_md", "preview", "testywhere_build", "testywhere_export"):
            proj_dir = _safe_project_dir(proj_name)
            target_key = f"project:{proj_dir.name}"
            file_name = str(body.get("file") or "").strip()

            if action == "preview":
                docx_path = _safe_child_file(proj_dir, file_name)
                return action, target_key, ["preview", str(docx_path)]

            if action == "testywhere_export":
                html_path = _safe_child_file(proj_dir / "testywhere", file_name)
                return action, target_key, ["testywhere", "export", str(html_path)]

            md_path = _safe_child_file(proj_dir, file_name)
            if action == "sync":
                return action, target_key, ["sync", str(md_path)]
            if action == "build":
                return action, target_key, ["build", str(md_path)]
            if action == "check":
                return action, target_key, ["check", str(md_path)]
            if action == "export_md":
                return action, target_key, ["export-md", str(md_path)]
            if action == "convert":
                to_plat = str(body.get("to") or "").strip()
                if to_plat not in ("olm", "azota"):
                    raise ApiError(HTTPStatus.BAD_REQUEST, "Target platform must be olm or azota")
                return action, target_key, ["convert", str(md_path), "--to", to_plat]
            if action == "testywhere_build":
                cmd = ["testywhere", "build", str(md_path)]
                theme_name = str(body.get("theme") or "").strip()
                if theme_name:
                    cmd.extend(["--theme", theme_name])
                return action, target_key, cmd

        if action == "template_add_official":
            tpl = str(body.get("name") or "").strip()
            if tpl not in ("olm", "azota"):
                raise ApiError(HTTPStatus.BAD_REQUEST, "Official template must be olm or azota")
            cmd = ["template", "add", "--official", tpl]
            if body.get("replace"):
                cmd.append("--replace")
            return action, "__global__", cmd

        if action == "template_add_source":
            source = str(body.get("source") or "").strip()
            if not source:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Source path is required")
            cmd = ["template", "add", source]
            if body.get("replace"):
                cmd.append("--replace")
            return action, "__global__", cmd

        if action == "template_remove":
            name = str(body.get("name") or "").strip()
            if not name:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Name is required")
            cmd = ["template", "remove", "--word", name] if body.get("word") else ["template", "remove", name]
            return action, "__global__", cmd

        if action == "project_delete":
            ext = _find_external_entry(proj_name)
            proj_dir = _safe_project_dir(proj_name)
            # The folder as listed (not resolved): `delete` refuses a link instead of following it.
            raw_target = ext["path"] if ext is not None else str(settings.projects_root() / proj_name)
            return action, f"project:{proj_dir.name}", ["delete", raw_target]

        if action == "template_check":
            target = str(body.get("name") or "").strip()
            cmd = ["template", "check", target] if target else ["template", "check"]
            return action, "__global__", cmd

        if action == "template_copy_word":
            word_name = str(body.get("name") or "").strip()
            if not word_name:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Word template name is required")
            return action, "__global__", ["template", "copy", word_name]

        if action == "theme_check":
            target = str(body.get("target") or "").strip()
            if not target:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Theme target is required")
            return action, "__global__", ["theme", "check", target]

        if action == "theme_remove":
            theme_name = str(body.get("name") or "").strip()
            if not theme_name:
                raise ApiError(HTTPStatus.BAD_REQUEST, "Theme name is required")
            return action, "__global__", ["theme", "remove", theme_name]

        raise ApiError(HTTPStatus.BAD_REQUEST, f"Unsupported job action: {action!r}")

    # --- SSE Streams ---

    def _begin_sse(self) -> None:
        self.close_connection = True
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

    def _send_sse_event(self, event: str, data: object) -> None:
        payload = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")
        self.wfile.write(payload)
        self.wfile.flush()

    def _stream_job_events(self, job_id: str) -> None:
        job = self.server.job_manager.get(job_id)
        if job is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Job not found"})
            return
        self._begin_sse()
        cursor = 0
        try:
            while True:
                with job.cond:
                    while cursor >= len(job.lines) and job.status == "running" and not self.server.stop_event.is_set():
                        job.cond.wait(timeout=10.0)
                        if cursor >= len(job.lines) and job.status == "running":
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                    new_lines = job.lines[cursor:]
                    cursor = len(job.lines)
                    done = job.status != "running"
                    exit_code = job.exit_code
                    status = job.status
                for line in new_lines:
                    self._send_sse_event("log", {"line": line})
                if done:
                    code = int(exit_code) if exit_code is not None else 1
                    self._send_sse_event(
                        "done",
                        {"status": status, "exit_code": code, "hint": _exit_hint(code)},
                    )
                    break
                if self.server.stop_event.is_set():
                    break
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return

    def _stream_prompt_events(self, run_id: str) -> None:
        run = self.server.prompt_manager.get(run_id)
        if run is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Prompt run not found"})
            return
        self._begin_sse()
        cursor = 0
        try:
            while True:
                with run.cond:
                    while cursor >= len(run.events) and run.status == "running" and not self.server.stop_event.is_set():
                        run.cond.wait(timeout=10.0)
                        if cursor >= len(run.events) and run.status == "running":
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                    batch = run.events[cursor:]
                    cursor = len(run.events)
                    done = run.status != "running"
                for ev in batch:
                    self._send_sse_event("prompt", ev)
                if done:
                    break
                if self.server.stop_event.is_set():
                    break
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return

    def _stream_global_events(self) -> None:
        self._begin_sse()
        last_fp = _filesystem_fingerprint()
        last_beat = time.monotonic()
        try:
            self._send_sse_event("ready", {"ok": True})
            while not self.server.stop_event.wait(2.5):
                now = time.monotonic()
                fp = _filesystem_fingerprint()
                if fp != last_fp:
                    last_fp = fp
                    self._send_sse_event("change", {"kind": "filesystem"})
                elif now - last_beat >= 15.0:
                    last_beat = now
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return
