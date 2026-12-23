"""Real-time AI prompt execution engine for TestMation Dashboard.

Spawns locally installed AI coding agent CLIs (`agy` / `claude`) in print mode
with NDJSON streaming (`--output-format stream-json`), normalizes their events
into a single SSE protocol, tracks multi-turn conversation IDs, supports clean
cancellation, and persists recent prompt history in `TESTMATION_HOME`.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from testmation.core import paths

# Programs the dashboard starts get no console window of their own on Windows (on Windows 11 each
# new console opens as a Terminal window); their output is read through pipes. Elsewhere: nothing.
NO_WINDOW: dict[str, Any] = (
    {"creationflags": subprocess.CREATE_NO_WINDOW} if hasattr(subprocess, "CREATE_NO_WINDOW") else {}
)

HISTORY_FILENAME = "dashboard_prompts.json"
_MAX_PROMPT_CHARS = 32000
_MAX_HISTORY = 40
_AGENT_CACHE_TTL = 300.0

_MODEL_RE = re.compile(r"^[a-zA-Z0-9._-]{0,64}$")
_CONV_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{0,128}$")

# "auto" first: TestMation skills run commands (python tm.py ...), and in accept-edits agy's print
# mode refuses every command, as it cannot ask anyone ("headless mode cannot prompt for ...").
AGY_MODES: tuple[str, ...] = ("auto", "accept-edits", "plan")
CLAUDE_MODES: tuple[str, ...] = ("acceptEdits", "auto", "plan", "default")
ALLOWED_EFFORTS: tuple[str, ...] = ("", "low", "medium", "high")

_CLAUDE_MODELS: list[dict[str, str]] = [
    {"id": "", "label": "Mặc định của Claude Code"},
    {"id": "sonnet", "label": "Claude Sonnet"},
    {"id": "opus", "label": "Claude Opus"},
    {"id": "haiku", "label": "Claude Haiku"},
]


class PromptError(Exception):
    """Validation or launch error returned as HTTP 400."""


# --- Agent discovery ----------------------------------------------------------------------------

_agent_cache_lock = threading.Lock()
_agent_cache_at: float = 0.0
_agent_cache_value: dict[str, Any] | None = None


def _find_on_path(base_name: str) -> str | None:
    """Walk absolute PATH entries for `<base_name>` (.exe on Windows)."""
    names = [f"{base_name}.exe", f"{base_name}.cmd", base_name] if os.name == "nt" else [base_name]
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        cleaned = entry.strip().strip('"')
        if not cleaned:
            continue
        folder = Path(cleaned)
        if not folder.is_absolute():
            continue
        for name in names:
            candidate = folder / name
            if candidate.is_file():
                return str(candidate)
    return None


def _probe_version(exe: str) -> str:
    try:
        proc = subprocess.run(
            [exe, "--version"],
            **NO_WINDOW,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5.0,
            check=False,
        )
        first = (proc.stdout or proc.stderr or "").strip().splitlines()
        return first[0].strip() if first else ""
    except (OSError, subprocess.SubprocessError):
        return ""


# agy bakes the reasoning level into the model id ("gemini-4-neon-high" = Gemini Neon, High): the
# label's last "(Low|Medium|High|XHigh)" names it. The dashboard shows the family as the model and
# the level as the reasoning effort.
_AGY_LEVEL_RE = re.compile(r"^(?P<family>.+?)\s*\((?P<level>low|medium|high|xhigh)\)$", re.IGNORECASE)


def _agy_model_entry(mid: str, label: str) -> dict[str, str]:
    """One agy model, with `family` and `level` when its label names a reasoning level."""
    entry = {"id": mid, "label": label}
    match = _AGY_LEVEL_RE.match(label)
    if match:
        entry["family"] = match.group("family")
        entry["level"] = match.group("level").lower()
    return entry


def _probe_agy_models(exe: str) -> list[dict[str, str]]:
    models = [{"id": "", "label": "Mặc định của Antigravity"}]
    try:
        proc = subprocess.run(
            [exe, "models"],
            **NO_WINDOW,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8.0,
            check=False,
        )
        for line in (proc.stdout or "").splitlines():
            if "\t" not in line:
                continue
            mid, _, label = line.partition("\t")
            mid = mid.strip()
            label = label.strip()
            if mid and _MODEL_RE.fullmatch(mid):
                models.append(_agy_model_entry(mid, label or mid))
    except (OSError, subprocess.SubprocessError):
        pass
    return models


# `logged_in` is True / False when the CLI answered, None when it could not tell (old CLI without the
# status command, timeout, crash): the UI then shows the version only instead of a wrong verdict.
_AUTH_UNKNOWN: dict[str, Any] = {"logged_in": None, "method": ""}
_AGY_METHOD_RE = re.compile(r"\(([^()]{1,60})\)\.?\s*$")


def _run_status(cmd: list[str]) -> subprocess.CompletedProcess[str] | None:
    """Run a quick read-only status command; None when it cannot run or hangs."""
    try:
        return subprocess.run(
            cmd,
            **NO_WINDOW,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _probe_claude_auth(exe: str) -> dict[str, Any]:
    """Read `claude auth status --json`; keep only the verdict and sign-in method (never the email)."""
    proc = _run_status([exe, "auth", "status", "--json"])
    if proc is None:
        return dict(_AUTH_UNKNOWN)
    try:
        data = json.loads(proc.stdout or "")
    except json.JSONDecodeError:
        return dict(_AUTH_UNKNOWN)
    if not isinstance(data, dict) or not isinstance(data.get("loggedIn"), bool):
        return dict(_AUTH_UNKNOWN)
    logged_in = data["loggedIn"]
    method = str(data.get("authMethod") or "") if logged_in else ""
    return {"logged_in": logged_in, "method": method}


def _probe_agy_auth(exe: str) -> dict[str, Any]:
    """`agy login --status` exits 0 when signed in, 1 when not; any other code means it cannot tell."""
    proc = _run_status([exe, "login", "--status"])
    if proc is None or proc.returncode not in (0, 1):
        return dict(_AUTH_UNKNOWN)
    if proc.returncode == 1:
        return {"logged_in": False, "method": ""}
    # "Signed in as <email> (Google OAuth)." -> keep the method only.
    lines = (proc.stdout or "").strip().splitlines()
    match = _AGY_METHOD_RE.search(lines[0]) if lines else None
    return {"logged_in": True, "method": match.group(1).strip() if match else ""}


# `agy models` takes about 3 s and its list changes only with an agy update: it is kept on disk per
# agy version for a day, so the Prompt tab opens without waiting for it. "Quét lại CLI" refreshes it.
AGY_MODELS_CACHE_FILENAME = "dashboard_agy_models.json"
_AGY_MODELS_TTL = 24 * 3600.0


def _cached_agy_models(exe: str, version: str, *, force_refresh: bool) -> list[dict[str, str]]:
    path = paths.data_home() / AGY_MODELS_CACHE_FILENAME
    if not force_refresh:
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            fresh = time.time() - float(saved.get("saved_at", 0)) < _AGY_MODELS_TTL
            if fresh and saved.get("version") == version and isinstance(saved.get("models"), list):
                return saved["models"]
        except (OSError, ValueError, TypeError, AttributeError):
            pass
    models = _probe_agy_models(exe)
    if len(models) > 1:  # only a real list: a failed probe gives the default alone
        with contextlib.suppress(OSError):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps({"version": version, "saved_at": time.time(), "models": models}, ensure_ascii=False),
                encoding="utf-8",
            )
    return models


def warm_agent_cache() -> None:
    """Detect the CLIs in the background when the server starts, so the Prompt tab opens at once."""
    threading.Thread(target=detect_agents, name="tm-agent-warmup", daemon=True).start()


def detect_agents(*, force_refresh: bool = False) -> dict[str, Any]:
    """Return available local AI CLI agents, versions, sign-in status, modes, and models."""
    global _agent_cache_at, _agent_cache_value
    now = time.monotonic()
    with _agent_cache_lock:
        if not force_refresh and _agent_cache_value is not None and (now - _agent_cache_at) < _AGENT_CACHE_TTL:
            return _agent_cache_value

    agy_exe = _find_on_path("agy")
    claude_exe = _find_on_path("claude")

    # Every probe is a separate CLI start: run them side by side (the slowest sets the wait).
    def agy_models() -> list[dict[str, str]]:
        return _cached_agy_models(agy_exe, agy_version.result(), force_refresh=force_refresh)

    with ThreadPoolExecutor(max_workers=5, thread_name_prefix="tm-agent-probe") as pool:
        agy_version = pool.submit(_probe_version, agy_exe) if agy_exe else None
        agy_model_list = pool.submit(agy_models) if agy_exe else None
        agy_auth = pool.submit(_probe_agy_auth, agy_exe) if agy_exe else None
        claude_version = pool.submit(_probe_version, claude_exe) if claude_exe else None
        claude_auth = pool.submit(_probe_claude_auth, claude_exe) if claude_exe else None

    agents: list[dict[str, Any]] = [
        {
            "id": "agy",
            "name": "Antigravity CLI",
            "available": agy_exe is not None,
            "path": agy_exe or "",
            "version": agy_version.result() if agy_version else "",
            "modes": list(AGY_MODES),
            "default_mode": "auto",
            "efforts": list(ALLOWED_EFFORTS),
            "models": agy_model_list.result() if agy_model_list else [{"id": "", "label": "Mặc định của Antigravity"}],
            "auth": agy_auth.result() if agy_auth else dict(_AUTH_UNKNOWN),
        },
        {
            "id": "claude",
            "name": "Claude Code CLI",
            "available": claude_exe is not None,
            "path": claude_exe or "",
            "version": claude_version.result() if claude_version else "",
            "modes": list(CLAUDE_MODES),
            "default_mode": "acceptEdits",
            "efforts": list(ALLOWED_EFFORTS),
            "models": list(_CLAUDE_MODELS),
            "auth": claude_auth.result() if claude_auth else dict(_AUTH_UNKNOWN),
        },
    ]

    result = {"agents": agents}
    with _agent_cache_lock:
        _agent_cache_value = result
        _agent_cache_at = time.monotonic()
    return result


# --- NDJSON stream parsers ----------------------------------------------------------------------


def _describe_agy_step(step: dict[str, Any]) -> str:
    step_type = str(step.get("step_type") or "")
    tool_name = step.get("tool_name") or step.get("name") or ""
    if tool_name:
        return f"{step_type}: {tool_name}"
    if step_type == "agent_response":
        return "Đang trả lời..."
    if step_type:
        return step_type
    return "Đang xử lý..."


def parse_agy_line(line: str) -> list[dict[str, Any]]:
    """Normalize one stdout line from `agy -p... --output-format stream-json`."""
    stripped = line.strip()
    if not stripped:
        return []
    try:
        obj = json.loads(stripped)
    except ValueError:
        return [{"type": "raw", "line": stripped}]
    if not isinstance(obj, dict):
        return [{"type": "raw", "line": stripped}]

    ev = obj.get("event")
    if ev == "init":
        conv = obj.get("conversation_id")
        return [{"type": "session", "conversation_id": str(conv or "")}]

    if ev == "step_update":
        su = obj.get("step_update")
        if not isinstance(su, dict):
            return []
        out: list[dict[str, Any]] = []
        delta = su.get("text_delta")
        if isinstance(delta, str) and delta:
            out.append({"type": "delta", "text": delta})
        else:
            step_type = str(su.get("step_type") or "")
            if step_type and step_type != "user_input":
                out.append(
                    {
                        "type": "step",
                        "step_type": step_type,
                        "state": str(su.get("state") or ""),
                        "label": _describe_agy_step(su),
                    }
                )
        return out

    if ev == "result":
        res = obj.get("result")
        if not isinstance(res, dict):
            return []
        return [
            {
                "type": "result_meta",
                "conversation_id": str(res.get("conversation_id") or ""),
                "status": str(res.get("status") or ""),
                "response": str(res.get("response") or ""),
                "duration_seconds": res.get("duration_seconds"),
                "usage": res.get("usage") if isinstance(res.get("usage"), dict) else {},
            }
        ]

    return []


def parse_claude_line(line: str) -> list[dict[str, Any]]:
    """Normalize one stdout line from `claude -p... --output-format stream-json --verbose`."""
    stripped = line.strip()
    if not stripped:
        return []
    try:
        obj = json.loads(stripped)
    except ValueError:
        return [{"type": "raw", "line": stripped}]
    if not isinstance(obj, dict):
        return [{"type": "raw", "line": stripped}]

    kind = obj.get("type")
    if kind == "system" and obj.get("session_id"):
        return [{"type": "session", "conversation_id": str(obj["session_id"])}]

    if kind == "assistant":
        msg = obj.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, list):
            return []
        out: list[dict[str, Any]] = []
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "text" and isinstance(block.get("text"), str) and block["text"]:
                out.append({"type": "delta", "text": block["text"]})
            elif btype == "tool_use":
                name = str(block.get("name") or "tool")
                out.append({"type": "step", "step_type": "tool_use", "state": "ACTIVE", "label": f"Tool: {name}"})
        return out

    if kind == "result":
        duration_ms = obj.get("duration_ms")
        dur_sec = (float(duration_ms) / 1000.0) if isinstance(duration_ms, (int, float)) else None
        return [
            {
                "type": "result_meta",
                "conversation_id": str(obj.get("session_id") or ""),
                "status": "ERROR" if obj.get("is_error") else "SUCCESS",
                "response": str(obj.get("result") or ""),
                "duration_seconds": dur_sec,
                "usage": obj.get("usage") if isinstance(obj.get("usage"), dict) else {},
            }
        ]

    return []


# --- Run state & persistence --------------------------------------------------------------------


def _agent_env() -> dict[str, str]:
    """The environment for an agent CLI started from the dashboard.

    The dashboard runs with $TESTMATION_PLUGIN_DIR and its own src/ on PYTHONPATH so the
    commands it starts share its config/. An agent runs the plugin installed for it, so
    neither is passed on: with them, agy's tm.py wrote the dashboard's config/, outside
    the folders agy's sandbox lets a command read and write.
    """
    env = dict(os.environ)
    # Variables a parent Claude Code session sets for its children: scrub them so a nested
    # `claude -p` run started from the dashboard runs cleanly. Keep user settings such as
    # CLAUDE_CODE_USE_*, CLAUDE_CODE_GIT_BASH_PATH, ANTHROPIC_*, and PATH.
    for key in list(env):
        upper = key.upper()
        if upper in (
            "CLAUDECODE",
            "CLAUDE_CODE_ENTRYPOINT",
            "CLAUDE_CODE_SSE_PORT",
            "CLAUDE_CODE_SESSION_ID",
        ) or upper.startswith(("CLAUDE_CODE_MESSAGING_", "CLAUDE_AGENT_SDK_")):
            env.pop(key, None)
    env.pop(paths.PLUGIN_DIR_VARIABLE, None)
    own_src = os.path.normcase(str(paths.plugin_dir() / "src"))
    kept = [entry for entry in env.get("PYTHONPATH", "").split(os.pathsep)
            if entry and os.path.normcase(entry) != own_src]
    if kept:
        env["PYTHONPATH"] = os.pathsep.join(kept)
    else:
        env.pop("PYTHONPATH", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


@dataclass
class PromptRun:
    run_id: str
    agent: str
    prompt: str
    project: str | None
    cwd: str
    mode: str
    model: str
    effort: str
    conversation_id: str = ""
    status: str = "running"  # "running" | "done" | "failed" | "cancelled"
    exit_code: int | None = None
    response_text: str = ""
    duration_seconds: float | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    cancelled: bool = False
    events: list[dict[str, Any]] = field(default_factory=list)
    cond: threading.Condition = field(default_factory=threading.Condition)
    proc: subprocess.Popen[str] | None = None

    def summary(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "agent": self.agent,
            "prompt": self.prompt,
            "project": self.project,
            "mode": self.mode,
            "model": self.model,
            "effort": self.effort,
            "conversation_id": self.conversation_id,
            "status": self.status,
            "exit_code": self.exit_code,
            "response_text": self.response_text,
            "duration_seconds": self.duration_seconds,
            "usage": self.usage,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }


def _history_path() -> Path:
    return paths.data_home() / HISTORY_FILENAME


def _read_history_file() -> list[dict[str, Any]]:
    path = _history_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _write_history_file(items: list[dict[str, Any]]) -> None:
    path = _history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(items[:_MAX_HISTORY], ensure_ascii=False, indent=2) + "\n"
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


class PromptManager:
    """Manages active and historical AI prompt executions."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._runs: dict[str, PromptRun] = {}

    def get(self, run_id: str) -> PromptRun | None:
        with self._guard:
            return self._runs.get(run_id)

    def history(self) -> list[dict[str, Any]]:
        persisted = _read_history_file()
        with self._guard:
            active_summaries = {r.run_id: r.summary() for r in self._runs.values()}
        merged: list[dict[str, Any]] = list(active_summaries.values())
        for item in persisted:
            rid = item.get("run_id")
            if isinstance(rid, str) and rid not in active_summaries:
                merged.append(item)
        merged.sort(key=lambda x: float(x.get("started_at") or 0), reverse=True)
        return merged[:_MAX_HISTORY]

    def clear_history(self) -> int:
        """Forget every finished prompt (saved file and memory); return how many were removed.

        A prompt still running is kept: its stream is still open in the browser and it saves itself
        to the history when it ends.
        """
        with self._guard:
            removed = {item.get("run_id") for item in _read_history_file()}
            for run_id, run in list(self._runs.items()):
                if run.status != "running":
                    removed.add(run_id)
                    del self._runs[run_id]
            removed -= set(self._runs)
            _history_path().unlink(missing_ok=True)
        return len(removed)

    def delete_history_item(self, run_id: str) -> bool | None:
        """Forget one finished prompt (saved file and memory).

        Returns True when it was removed, False when no such prompt exists, and None for a prompt
        still running (stop it first: its stream is open and it saves itself when it ends).
        """
        with self._guard:
            run = self._runs.get(run_id)
            if run is not None and run.status == "running":
                return None
            items = _read_history_file()
            kept = [item for item in items if item.get("run_id") != run_id]
            found = run is not None or len(kept) != len(items)
            self._runs.pop(run_id, None)
            if len(kept) != len(items):
                if kept:
                    _write_history_file(kept)
                else:
                    _history_path().unlink(missing_ok=True)
        return found

    def start_run(
        self,
        *,
        agent: str,
        prompt: str,
        project_name: str | None,
        cwd: Path,
        mode: str = "",
        model: str = "",
        effort: str = "",
        conversation_id: str = "",
        extra_dirs: list[Path] | tuple[Path, ...] = (),
    ) -> PromptRun:
        agent = agent.strip().lower()
        if agent not in ("agy", "claude"):
            raise PromptError("Agent must be 'agy' or 'claude'.")

        prompt = prompt.strip()
        if not prompt:
            raise PromptError("Prompt must not be empty.")
        if len(prompt) > _MAX_PROMPT_CHARS:
            raise PromptError(f"Prompt exceeds maximum length ({_MAX_PROMPT_CHARS} characters).")

        exe = _find_on_path(agent)
        if not exe:
            raise PromptError(f"CLI `{agent}` was not found on PATH.")

        allowed_modes = AGY_MODES if agent == "agy" else CLAUDE_MODES
        chosen_mode = mode.strip() or allowed_modes[0]
        if chosen_mode not in allowed_modes:
            raise PromptError(f"Unsupported mode {chosen_mode!r} for {agent}. Allowed: {', '.join(allowed_modes)}")

        chosen_model = model.strip()
        if not _MODEL_RE.fullmatch(chosen_model):
            raise PromptError("Invalid model identifier.")

        chosen_effort = effort.strip().lower()
        if chosen_effort not in ALLOWED_EFFORTS:
            raise PromptError(f"Unsupported effort {chosen_effort!r}.")

        chosen_conv = conversation_id.strip()
        if not _CONV_ID_RE.fullmatch(chosen_conv):
            raise PromptError("Invalid conversation ID.")

        cmd = self._build_command(
            agent=agent,
            exe=exe,
            prompt=prompt,
            cwd=cwd,
            mode=chosen_mode,
            model=chosen_model,
            effort=chosen_effort,
            conversation_id=chosen_conv,
            extra_dirs=extra_dirs,
        )

        run_id = secrets.token_hex(8)
        run = PromptRun(
            run_id=run_id,
            agent=agent,
            prompt=prompt,
            project=project_name,
            cwd=str(cwd),
            mode=chosen_mode,
            model=chosen_model,
            effort=chosen_effort,
            conversation_id=chosen_conv,
        )
        with self._guard:
            self._runs[run_id] = run

        thread = threading.Thread(target=self._worker, args=(run, cmd), daemon=True)
        thread.start()
        return run

    def _build_command(
        self,
        *,
        agent: str,
        exe: str,
        prompt: str,
        cwd: Path,
        mode: str,
        model: str,
        effort: str,
        conversation_id: str,
        extra_dirs: list[Path] | tuple[Path, ...] = (),
    ) -> list[str]:
        dirs: list[str] = [str(cwd)]
        if agent == "agy":
            # agy's sandbox lets a command list folders outside the workspace but not
            # read them, and tm.py reads setup.json, settings and templates there.
            dirs.append(str(paths.data_home()))
        for extra in extra_dirs:
            text = str(extra)
            if text not in dirs:
                dirs.append(text)

        if agent == "agy":
            cmd = [exe, "-p", prompt, "--output-format", "stream-json", "--mode", mode]
            if model:
                cmd.extend(["--model", model])
            if effort:
                cmd.extend(["--effort", effort])
            if conversation_id:
                cmd.extend(["--conversation", conversation_id])
            for directory in dirs:
                cmd.extend(["--add-dir", directory])
            return cmd

        cmd = [exe, "-p", prompt, "--output-format", "stream-json", "--verbose", "--permission-mode", mode]
        if model:
            cmd.extend(["--model", model])
        if effort:
            cmd.extend(["--effort", effort])
        if conversation_id:
            cmd.extend(["--resume", conversation_id])
        for directory in dirs:
            cmd.extend(["--add-dir", directory])
        return cmd

    def cancel_run(self, run_id: str) -> bool:
        run = self.get(run_id)
        if run is None:
            return False
        with run.cond:
            run.cancelled = True
            proc = run.proc
        if proc is not None and proc.poll() is None:
            with contextlib.suppress(OSError):
                proc.terminate()
            def _force_kill_if_stuck() -> None:
                time.sleep(1.0)
                if proc.poll() is None:
                    if os.name == "nt":
                        with contextlib.suppress(OSError):
                            subprocess.run(
                                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                                **NO_WINDOW,
                                capture_output=True,
                                check=False,
                            )
                    else:
                        with contextlib.suppress(OSError):
                            proc.kill()
            threading.Thread(target=_force_kill_if_stuck, daemon=True).start()
        return True

    def _worker(self, run: PromptRun, cmd: list[str]) -> None:
        parser = parse_agy_line if run.agent == "agy" else parse_claude_line
        env = _agent_env()

        rc = 1
        try:
            proc = subprocess.Popen(
                cmd,
                **NO_WINDOW,
                cwd=run.cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
            )
            with run.cond:
                run.proc = proc

            assert proc.stdout is not None
            for raw_line in proc.stdout:
                parsed_events = parser(raw_line)
                if not parsed_events:
                    continue
                with run.cond:
                    for ev in parsed_events:
                        etype = ev.get("type")
                        if etype == "session" and ev.get("conversation_id"):
                            run.conversation_id = ev["conversation_id"]
                        elif etype == "delta":
                            run.response_text += str(ev.get("text") or "")
                        elif etype == "result_meta":
                            if ev.get("conversation_id"):
                                run.conversation_id = ev["conversation_id"]
                            if not run.response_text and ev.get("response"):
                                run.response_text = str(ev["response"])
                                run.events.append({"type": "delta", "text": run.response_text})
                            if ev.get("duration_seconds") is not None:
                                run.duration_seconds = float(ev["duration_seconds"])
                            if isinstance(ev.get("usage"), dict):
                                run.usage = ev["usage"]
                            continue
                        run.events.append(ev)
                    run.cond.notify_all()
            proc.wait()
            rc = int(proc.returncode)
        except Exception as error:  # noqa: BLE001 - surface unexpected launch failure cleanly to UI
            with run.cond:
                run.events.append({"type": "raw", "line": f"Error: {error}"})
                run.cond.notify_all()
            rc = 1
        finally:
            finished_at = time.time()
            with run.cond:
                run.exit_code = rc
                run.finished_at = finished_at
                if run.duration_seconds is None:
                    run.duration_seconds = round(finished_at - run.started_at, 2)
                if run.cancelled:
                    run.status = "cancelled"
                elif rc == 0:
                    run.status = "done"
                else:
                    run.status = "failed"
                run.events.append(
                    {
                        "type": "done",
                        "status": run.status,
                        "exit_code": rc,
                        "conversation_id": run.conversation_id,
                        "response": run.response_text,
                        "duration_seconds": run.duration_seconds,
                        "usage": run.usage,
                    }
                )
                run.proc = None
                run.cond.notify_all()
            self._persist(run)

    def _persist(self, run: PromptRun) -> None:
        with self._guard:
            if self._runs.get(run.run_id) is not run:
                return  # the history was cleared between the end of the run and this save
            items = _read_history_file()
            items = [i for i in items if i.get("run_id") != run.run_id]
            items.insert(0, run.summary())
            with contextlib.suppress(OSError):
                _write_history_file(items)
