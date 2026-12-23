"""`batch`: track progress when running multiple exam projects in one prompt.

Subcommands:
    batch init <project> [<project>...] [--reset] [--file <path>]
    batch next [--json] [--file <path>]
    batch start <project> [--source <text>] [--file <path>]
    batch done <project> [--files <text>] [--questions <int>] [--note <text>] [--file <path>]
    batch fail <project> --reason <text> [--file <path>]
    batch status [--json] [--file <path>]
    batch summary [--fail-on-error] [--json] [--file <path>]

The batch state file defaults to `$TESTMATION_HOME/batch.json` (or `~/.testmation/batch.json`)
and is written atomically. Re-running `batch init` without `--reset` preserves projects already
marked `done` so they are skipped, while resetting `failed` and `doing` projects to `todo`.
Recording a project failure with `batch fail` returns exit code 0 so the remaining projects keep
running.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

from testmation.core import paths
from testmation.exam import project
from testmation.cli import ExitCode
from testmation.i18n import message

STATE_FORMAT = 1
STATE_FILENAME = "batch.json"
VALID_STATES = frozenset({"todo", "doing", "done", "failed"})


class BatchError(Exception):
    """Expected `batch` failure with a translated message and exit code."""

    def __init__(self, text: str, exit_code: int = ExitCode.ERROR) -> None:
        super().__init__(text)
        self.message = text
        self.exit_code = exit_code


def _add_file_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--file", dest="state_file", default=None, help=message("batch.help.file"))


def register(parser: argparse.ArgumentParser) -> None:
    """Register subcommands and arguments for `batch`."""
    subparsers = parser.add_subparsers(
        dest="subcommand",
        metavar=message("cli.metavar.subcommand"),
        required=True,
    )

    p_init = subparsers.add_parser("init", help=message("batch.help.init"), description=message("batch.help.init"))
    p_init.add_argument("projects", nargs="+", help=message("batch.help.projects"))
    p_init.add_argument("--reset", action="store_true", help=message("batch.help.reset"))
    _add_file_arg(p_init)

    p_next = subparsers.add_parser("next", help=message("batch.help.next"), description=message("batch.help.next"))
    p_next.add_argument("--json", dest="as_json", action="store_true", help=message("batch.help.json"))
    _add_file_arg(p_next)

    p_start = subparsers.add_parser("start", help=message("batch.help.start"), description=message("batch.help.start"))
    p_start.add_argument("project", help=message("batch.help.project"))
    p_start.add_argument("--source", default=None, help=message("batch.help.source"))
    _add_file_arg(p_start)

    p_done = subparsers.add_parser("done", help=message("batch.help.done"), description=message("batch.help.done"))
    p_done.add_argument("project", help=message("batch.help.project"))
    p_done.add_argument("--files", dest="exam_files", default=None, help=message("batch.help.files"))
    p_done.add_argument("--questions", type=int, default=None, help=message("batch.help.questions"))
    p_done.add_argument("--note", default=None, help=message("batch.help.note"))
    _add_file_arg(p_done)

    p_fail = subparsers.add_parser("fail", help=message("batch.help.fail"), description=message("batch.help.fail"))
    p_fail.add_argument("project", help=message("batch.help.project"))
    p_fail.add_argument("--reason", required=True, help=message("batch.help.reason"))
    _add_file_arg(p_fail)

    p_status = subparsers.add_parser("status", help=message("batch.help.status"), description=message("batch.help.status"))
    p_status.add_argument("--json", dest="as_json", action="store_true", help=message("batch.help.json"))
    _add_file_arg(p_status)

    p_summary = subparsers.add_parser("summary", help=message("batch.help.summary"), description=message("batch.help.summary"))
    p_summary.add_argument("--fail-on-error", action="store_true", help=message("batch.help.fail_on_error"))
    p_summary.add_argument("--json", dest="as_json", action="store_true", help=message("batch.help.json"))
    _add_file_arg(p_summary)


def _state_path(override: str | None) -> Path:
    if override:
        return Path(os.path.abspath(Path(override).expanduser()))
    return paths.data_home() / STATE_FILENAME


def _normalize_project_name(raw: str) -> str:
    return unicodedata.normalize("NFC", raw.strip())


def _read_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise BatchError(message("batch.error.missing_state", path=str(path)))
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise BatchError(message("batch.error.invalid_state", path=str(path))) from error
    except OSError as error:
        raise BatchError(message("batch.error.io", path=str(path), reason=error.strerror or str(error))) from error

    if not isinstance(data, dict) or data.get("format") != STATE_FORMAT or not isinstance(data.get("items"), list):
        raise BatchError(message("batch.error.invalid_state", path=str(path)))

    for item in data["items"]:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("project"), str)
            or item.get("state") not in VALID_STATES
        ):
            raise BatchError(message("batch.error.invalid_state", path=str(path)))
    return data


def _write_state_atomic(path: Path, state: dict[str, Any]) -> None:
    payload = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
            os.replace(temp_name, path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(temp_name)
            raise
    except OSError as error:
        raise BatchError(message("batch.error.io", path=str(path), reason=error.strerror or str(error))) from error


def _find_item(state: dict[str, Any], name: str) -> dict[str, Any]:
    target = _normalize_project_name(name).casefold()
    for item in state["items"]:
        if _normalize_project_name(item["project"]).casefold() == target:
            return item
    raise BatchError(message("batch.error.unknown_project", name=name))


def _make_item(name: str) -> dict[str, Any]:
    return {
        "project": name,
        "state": "todo",
        "source": "",
        "exam_files": "",
        "questions": None,
        "note": "",
        "reason": "",
    }


def _run_init(args: argparse.Namespace, path: Path) -> int:
    seen: set[str] = set()
    cleaned_names: list[str] = []
    for raw in args.projects:
        name = _normalize_project_name(raw)
        if not project.is_safe_project_name(name):
            raise BatchError(message("batch.error.invalid_name", name=raw))
        folded = name.casefold()
        if folded in seen:
            raise BatchError(message("batch.error.duplicate_name", name=name))
        seen.add(folded)
        cleaned_names.append(name)

    previous_done: dict[str, dict[str, Any]] = {}
    if not args.reset and path.is_file():
        old_state = _read_state(path)
        for item in old_state["items"]:
            if item["state"] == "done":
                previous_done[_normalize_project_name(item["project"]).casefold()] = item

    new_items: list[dict[str, Any]] = []
    skipped = 0
    for name in cleaned_names:
        prev = previous_done.get(name.casefold())
        if prev is not None:
            preserved = dict(prev)
            preserved["project"] = name
            new_items.append(preserved)
            skipped += 1
        else:
            new_items.append(_make_item(name))

    _write_state_atomic(path, {"format": STATE_FORMAT, "items": new_items})
    print(message("batch.init.done", total=len(new_items), skipped=skipped, todo=len(new_items) - skipped))
    return ExitCode.OK


def _run_next(args: argparse.Namespace, path: Path) -> int:
    state = _read_state(path)
    items: list[dict[str, Any]] = state["items"]

    selected_idx: int | None = None
    for idx, item in enumerate(items):
        if item["state"] == "doing":
            selected_idx = idx
            break
    if selected_idx is None:
        for idx, item in enumerate(items):
            if item["state"] == "todo":
                selected_idx = idx
                break

    if selected_idx is not None:
        chosen = items[selected_idx]
        if args.as_json:
            print(
                json.dumps(
                    {
                        "done": False,
                        "project": chosen["project"],
                        "state": chosen["state"],
                        "index": selected_idx + 1,
                        "total": len(items),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            print(chosen["project"])
        return ExitCode.OK

    completed = sum(1 for item in items if item["state"] == "done")
    failed = sum(1 for item in items if item["state"] == "failed")
    if args.as_json:
        print(
            json.dumps(
                {
                    "done": True,
                    "project": None,
                    "total": len(items),
                    "completed": completed,
                    "failed": failed,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(message("batch.next.complete", completed=completed, failed=failed))
    return ExitCode.OK


def _run_start(args: argparse.Namespace, path: Path) -> int:
    state = _read_state(path)
    item = _find_item(state, args.project)
    item["state"] = "doing"
    if args.source is not None:
        item["source"] = args.source.strip()
    item["reason"] = ""
    _write_state_atomic(path, state)
    print(message("batch.start.done", project=item["project"]))
    return ExitCode.OK


def _run_done(args: argparse.Namespace, path: Path) -> int:
    if args.questions is not None and args.questions < 0:
        raise BatchError(message("batch.error.negative_questions"), ExitCode.USAGE)
    state = _read_state(path)
    item = _find_item(state, args.project)
    item["state"] = "done"
    if args.exam_files is not None:
        item["exam_files"] = args.exam_files.strip()
    if args.questions is not None:
        item["questions"] = args.questions
    if args.note is not None:
        item["note"] = args.note.strip()
    item["reason"] = ""
    _write_state_atomic(path, state)
    print(message("batch.done.done", project=item["project"]))
    return ExitCode.OK


def _run_fail(args: argparse.Namespace, path: Path) -> int:
    reason = args.reason.strip()
    if not reason:
        raise BatchError(message("batch.error.empty_reason"), ExitCode.USAGE)
    state = _read_state(path)
    item = _find_item(state, args.project)
    item["state"] = "failed"
    item["reason"] = reason
    _write_state_atomic(path, state)
    print(message("batch.fail.done", project=item["project"], reason=reason))
    return ExitCode.OK


def _format_details(item: dict[str, Any]) -> str:
    if item["state"] == "failed":
        return item.get("reason") or ""
    parts: list[str] = []
    if item.get("exam_files"):
        parts.append(item["exam_files"])
    if item.get("questions") is not None:
        parts.append(f"{item['questions']} Q")
    if item.get("note"):
        parts.append(item["note"])
    if not parts and item.get("source"):
        parts.append(item["source"])
    return "; ".join(parts)


def _escape_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\r\n", " ").replace("\n", " ")


def _run_report(args: argparse.Namespace, path: Path, *, fail_on_error: bool) -> int:
    state = _read_state(path)
    items: list[dict[str, Any]] = state["items"]
    total = len(items)
    done = sum(1 for item in items if item["state"] == "done")
    failed = sum(1 for item in items if item["state"] == "failed")
    remaining = total - done - failed
    ok = failed == 0 and remaining == 0

    if args.as_json:
        print(
            json.dumps(
                {
                    "total": total,
                    "done": done,
                    "failed": failed,
                    "remaining": remaining,
                    "ok": ok,
                    "items": items,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(message("batch.table.header"))
        print("|---|---|---|---|")
        for idx, item in enumerate(items, start=1):
            label = message(f"batch.state.{item['state']}")
            details = _escape_cell(_format_details(item))
            proj = _escape_cell(item["project"])
            print(f"| {idx} | {proj} | {label} | {details} |")
        print(message("batch.summary.totals", done=done, total=total, failed=failed, remaining=remaining))

    if fail_on_error and not ok:
        return ExitCode.ERROR
    return ExitCode.OK


def run(args: argparse.Namespace) -> int:
    """Execute `testmation batch`."""
    path = _state_path(args.state_file)
    try:
        if args.subcommand == "init":
            return _run_init(args, path)
        if args.subcommand == "next":
            return _run_next(args, path)
        if args.subcommand == "start":
            return _run_start(args, path)
        if args.subcommand == "done":
            return _run_done(args, path)
        if args.subcommand == "fail":
            return _run_fail(args, path)
        if args.subcommand == "status":
            return _run_report(args, path, fail_on_error=False)
        return _run_report(args, path, fail_on_error=bool(args.fail_on_error))
    except BatchError as error:
        print(error.message, file=sys.stderr)
        return int(error.exit_code)
