"""Exam project creation (`new`) and project lookup helpers."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import unicodedata
from pathlib import Path

from testmation.core import paths, settings
from testmation.templates import template_lookup
from testmation.cli import ExitCode
from testmation.i18n import message

MARKER_DIR = ".testmation"
MARKER_FILE = "project.json"
PROJECT_SUBDIRS: tuple[str, ...] = ("raw", "media", "testywhere", MARKER_DIR)

PLATFORM_DISPLAY_NAMES: dict[str, str] = {
    "olm": "OLM",
    "azota": "Azota",
    template_lookup.TESTYWHERE: "Testywhere",
}

# What `new --output` records as the exam's deliverable; "docx" is the default and is not
# written, so the project.json of a Word exam stays as it always was.
OUTPUT_DOCX = "docx"
OUTPUTS: tuple[str, ...] = (OUTPUT_DOCX, template_lookup.TESTYWHERE)

_FORBIDDEN_NAME_CHARS = frozenset('<>:"/\\|?*')
# Reserved under <projects_root>/: `template copy` writes sample Word files to word/.
_RESERVED_PROJECT_NAMES = frozenset({"word"})
_MAX_PROJECT_NAME_LENGTH = 255


def _has_forbidden_or_control_char(text: str) -> bool:
    for ch in text:
        if ch in _FORBIDDEN_NAME_CHARS or unicodedata.category(ch) == "Cc":
            return True
    return False


def is_safe_project_name(name: object) -> bool:
    """True if `name` is safe as a single project folder name on Windows and POSIX.

    Unlike `paths.is_safe_folder_name` (which enforces ASCII lowercase IDs for
    templates and themes), exam project names allow spaces, uppercase letters,
    and Vietnamese characters.
    """
    if not isinstance(name, str):
        return False
    name = unicodedata.normalize("NFC", name)
    if not name or len(name) > _MAX_PROJECT_NAME_LENGTH:
        return False
    if name in (".", ".."):
        return False
    if name != name.strip() or name.endswith("."):
        return False
    if _has_forbidden_or_control_char(name):
        return False
    if name.casefold() in _RESERVED_PROJECT_NAMES:
        return False
    stem = name.split(".", 1)[0].rstrip(" ").casefold()
    return stem not in paths.WINDOWS_DEVICE_NAMES


def _clean_result_part(label: str, value: object) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a non-empty string")
    cleaned = value.strip()
    if not cleaned or cleaned in (".", "..") or _has_forbidden_or_control_char(cleaned):
        raise ValueError(f"{label} contains unsafe or empty text")
    return cleaned


def result_base_name(
    subject: str,
    platform: str,
    stage: str,
    grade: str,
    exam_code: str | None = None,
) -> str:
    """Build `[subject]_[platform]_[stage]_[grade]` (+ `_[exam_code]`)."""
    display_platform = PLATFORM_DISPLAY_NAMES.get(platform)
    if display_platform is None:
        raise ValueError(f"Unsupported platform: {platform!r}")

    cleaned_subject = _clean_result_part("subject", subject)
    cleaned_stage = _clean_result_part("stage", stage)
    cleaned_grade = _clean_result_part("grade", grade)

    parts = [cleaned_subject, display_platform, cleaned_stage, cleaned_grade]
    if exam_code is not None:
        if not isinstance(exam_code, str):
            raise ValueError("exam_code must be a string or None")
        cleaned_code = exam_code.strip()
        if cleaned_code:
            parts.append(_clean_result_part("exam_code", cleaned_code))
    return "_".join(parts)


def default_exam_code(position: int) -> str:
    """Return 1-based fallback exam code (`De1`, `De2`,...) for uncoded sources."""
    if not isinstance(position, int) or isinstance(position, bool) or position < 1:
        raise ValueError("position must be a positive integer (>= 1)")
    return f"De{position}"


def find_project(path: Path) -> Path | None:
    """Walk from `path` upward and return the first folder containing `.testmation/project.json`.

    A `.testmation/` folder without `project.json` (such as `~/.testmation`) is not a project.
    """
    # Use abspath instead of resolve() so relative paths and `..` are normalized
    # without rewriting symlinks in the caller's path.
    current = Path(os.path.abspath(Path(path).expanduser()))
    start = current.parent if current.is_file() else current

    for candidate in (start, *start.parents):
        marker = candidate / MARKER_DIR / MARKER_FILE
        if marker.is_file():
            return candidate
    return None


def recorded_output(project_dir: Path) -> str:
    """The deliverable project.json records (`docx` when it names none or cannot be read)."""
    marker = project_dir / MARKER_DIR / MARKER_FILE
    try:
        data = json.loads(marker.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return OUTPUT_DOCX
    output = data.get("output") if isinstance(data, dict) else None
    return output if output in OUTPUTS else OUTPUT_DOCX


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for `new`."""
    parser.add_argument("name", help=message("project.help.name"))
    parser.add_argument("--template", default=None, help=message("project.help.template"))
    parser.add_argument("--output", choices=OUTPUTS, default=OUTPUT_DOCX, help=message("project.help.output"))


def _resolve_template(template_name: str | None) -> template_lookup.Template:
    if template_name is not None:
        if not template_lookup.loaded_templates():
            raise template_lookup.TemplateProblem(
                ExitCode.NO_TEMPLATE,
                message("template.error.none_loaded"),
            )
        return template_lookup.usable_template(template_name)
    return template_lookup.active_template()


def _resolve_project_dir(root: Path, name: str) -> Path:
    """Return an existing matching project folder (NFC + case-insensitive) or `root / name`."""
    if root.is_dir():
        target_key = unicodedata.normalize("NFC", name).casefold()
        try:
            entries = sorted(root.iterdir(), key=lambda entry: entry.name)
        except OSError:
            entries = []
        for entry in entries:
            if entry.name == name:
                return entry
        for entry in entries:
            if unicodedata.normalize("NFC", entry.name).casefold() == target_key:
                return entry
    return root / name


def _validate_target_paths(root: Path, project_dir: Path, marker_path: Path) -> str | None:
    """Return an error message if any target path has a file/folder type conflict."""
    # lexists: a broken link (symlink or junction) is not a folder, and mkdir would fail
    # on it after the earlier folders were already created.
    for folder in (root, project_dir, *(project_dir / subdir for subdir in PROJECT_SUBDIRS)):
        if os.path.lexists(folder) and not folder.is_dir():
            return message("project.error.not_a_directory", path=str(folder))
    if (marker_path.exists() or marker_path.is_symlink()) and not marker_path.is_file():
        return message("project.error.marker_not_file", path=str(marker_path))
    return None


def _mkdir_tracked(folder: Path, created_dirs: list[Path]) -> bool:
    """Create one folder; return True if this run created it, False if it already existed."""
    try:
        folder.mkdir()
    except FileExistsError:
        if not folder.is_dir():
            raise
        return False
    created_dirs.append(folder)
    return True


def _ensure_dir_tree(target: Path, created_dirs: list[Path]) -> None:
    """Create missing ancestor directories for `target` and record each new one in order."""
    missing: list[Path] = []
    current = target
    while not current.exists():
        missing.append(current)
        if current.parent == current:
            break
        current = current.parent
    for folder in reversed(missing):
        _mkdir_tracked(folder, created_dirs)


def _rollback_created_dirs(created_dirs: list[Path]) -> None:
    """Remove only the empty folders created during this failed run, deepest first."""
    for folder in reversed(created_dirs):
        with contextlib.suppress(OSError):
            folder.rmdir()


def _write_marker(marker_path: Path, template: template_lookup.Template, output: str) -> bool:
    """Write `.testmation/project.json` exclusively; return False if it already existed."""
    payload: dict[str, object] = {
        "platform": template.platform,
        "template": {
            "name": template.name,
            "version": template.version,
        },
    }
    if output != OUTPUT_DOCX:
        payload["output"] = output
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    try:
        handle = open(marker_path, "x", encoding="utf-8", newline="\n")
    except FileExistsError:
        if marker_path.is_file():
            return False
        raise
    try:
        with handle:
            handle.write(text)
    except OSError:
        with contextlib.suppress(OSError):
            marker_path.unlink(missing_ok=True)
        raise
    return True


def run(args: argparse.Namespace) -> int:
    """Create a new exam project folder or fill in missing parts of an existing one."""
    name = unicodedata.normalize("NFC", args.name) if isinstance(args.name, str) else args.name
    if not is_safe_project_name(name):
        print(message("project.error.invalid_name", name=str(args.name)), file=sys.stderr)
        return ExitCode.USAGE

    try:
        template = _resolve_template(args.template)
        root = settings.projects_root()
    except template_lookup.TemplateProblem as problem:
        print(problem.message, file=sys.stderr)
        return problem.exit_code
    except settings.SettingsError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR

    output = getattr(args, "output", OUTPUT_DOCX)
    # A Testywhere exam is written in OLM syntax, so only an OLM template can make one.
    if output == template_lookup.TESTYWHERE and template.platform != template_lookup.TESTYWHERE_SYNTAX:
        print(
            message(
                "project.error.testywhere_needs_olm",
                template=template.name,
                platform=template.platform,
                syntax=template_lookup.TESTYWHERE_SYNTAX,
            ),
            file=sys.stderr,
        )
        return ExitCode.USAGE

    project_dir = _resolve_project_dir(root, name)
    marker_path = project_dir / MARKER_DIR / MARKER_FILE

    conflict = _validate_target_paths(root, project_dir, marker_path)
    if conflict is not None:
        print(conflict, file=sys.stderr)
        return ExitCode.ERROR

    marker_existed = marker_path.is_file()
    created: list[str] = []
    created_dirs: list[Path] = []

    try:
        _ensure_dir_tree(root, created_dirs)
        _mkdir_tracked(project_dir, created_dirs)
        for subdir in PROJECT_SUBDIRS:
            if _mkdir_tracked(project_dir / subdir, created_dirs):
                created.append(f"{subdir}/")
        if not marker_existed:
            if _write_marker(marker_path, template, output):
                created.append(f"{MARKER_DIR}/{MARKER_FILE}")
            else:
                marker_existed = True
    except OSError as error:
        _rollback_created_dirs(created_dirs)
        failed_path = error.filename or str(project_dir)
        reason = error.strerror or str(error)
        print(message("project.error.io", path=str(failed_path), reason=reason), file=sys.stderr)
        return ExitCode.ERROR

    if marker_existed:
        recorded = recorded_output(project_dir)
        if output != recorded:
            # project.json is never rewritten; say so rather than drop the request silently.
            print(message("project.output_not_changed", path=str(marker_path), output=recorded, asked=output), file=sys.stderr)
        if created:
            print(
                message(
                    "project.already_exists_created",
                    path=str(project_dir),
                    parts=", ".join(created),
                )
            )
        else:
            print(message("project.already_exists", path=str(project_dir)))
    else:
        print(message("project.created", path=str(project_dir), parts=", ".join(created)))

    return ExitCode.OK
