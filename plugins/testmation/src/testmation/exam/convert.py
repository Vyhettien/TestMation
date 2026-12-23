"""Convert `.md` exam files between OLM and Azota conventions."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from testmation.exam import platforms, project
from testmation.core import settings
from testmation.templates import template_lookup
from testmation.cli import ExitCode
from testmation.i18n import message

_PLATFORM_DISPLAY = project.PLATFORM_DISPLAY_NAMES


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for the `convert` command."""
    parser.add_argument("source", help=message("convert.help.source"))
    parser.add_argument(
        "--to",
        "-t",
        dest="target_platform",
        choices=platforms.SUPPORTED,
        default=None,
        help=message("convert.help.to"),
    )
    parser.add_argument(
        "--from",
        dest="source_platform",
        choices=platforms.SUPPORTED,
        default=None,
        help=message("convert.help.from"),
    )
    parser.add_argument("--out", "-o", dest="output_path", default=None, help=message("convert.help.out"))
    parser.add_argument(
        "--numbering",
        choices=("platform", "continuous", "per_part"),
        default=None,
        help=message("convert.help.numbering"),
    )
    parser.add_argument(
        "--groups",
        choices=("platform", "on", "off"),
        default=None,
        help=message("convert.help.groups"),
    )
    parser.add_argument(
        "--azota-style",
        dest="azota_style",
        type=int,
        choices=(1, 2),
        default=None,
        help=message("convert.help.azota_style"),
    )


_VALID_NUMBERING = ("platform", "continuous", "per_part")
_VALID_GROUPS = ("platform", "on", "off")
_VALID_AZOTA_STYLES = (1, 2)


class _ConvertError(Exception):
    """A problem to report on stderr together with its exit code."""

    def __init__(self, text: str, exit_code: int) -> None:
        super().__init__(text)
        self.text = text
        self.exit_code = exit_code


def _read_project_platform(source_path: Path) -> str | None:
    """Return the platform recorded in the enclosing project, or None outside a project.

    A project.json that cannot be read or names no supported platform is an error: silently
    falling back to detection could convert the file with the wrong platform's rules.
    """
    project_dir = project.find_project(source_path)
    if project_dir is None:
        return None
    marker = project_dir / project.MARKER_DIR / project.MARKER_FILE
    invalid = _ConvertError(message("convert.error.invalid_project_file", path=str(marker)), ExitCode.ERROR)
    try:
        data = json.loads(marker.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise invalid from error
    plat = data.get("platform") if isinstance(data, dict) else None
    if not (isinstance(plat, str) and plat in platforms.SUPPORTED):
        raise invalid
    return plat


def _filename_platform_hint(stem: str) -> str | None:
    tokens = [tok.casefold() for tok in re.split(r"[_\-\s]+", stem) if tok]
    has_olm = "olm" in tokens
    has_azota = "azota" in tokens
    if has_olm and not has_azota:
        return "olm"
    if has_azota and not has_olm:
        return "azota"
    return None


def _resolve_source_platform(
    explicit: str | None,
    source_path: Path,
    text: str,
) -> str | None:
    if explicit is not None:
        return explicit
    proj_platform = _read_project_platform(source_path)
    detected = platforms.detect_platform(text)
    hint = _filename_platform_hint(source_path.stem)
    if proj_platform is not None:
        if hint is not None and hint != proj_platform and detected == hint:
            return hint
        return proj_platform
    # The name the user gave the file is a deliberate statement; content detection is a guess.
    if hint is not None:
        return hint
    return detected


def _default_output_path(source_path: Path, source_platform: str, target_platform: str) -> Path:
    src_label = _PLATFORM_DISPLAY[source_platform]
    dst_label = _PLATFORM_DISPLAY[target_platform]
    stem = source_path.stem

    updated_stem, count = re.subn(
        rf"(?i)(^|_|-|\s){re.escape(src_label)}(_|-|\s|$)",
        rf"\g<1>{dst_label}\g<2>",
        stem,
        count=1,
    )
    if count == 0:
        updated_stem = f"{stem}_{dst_label}"
    suffix = source_path.suffix or ".md"
    return source_path.with_name(f"{updated_stem}{suffix}")


def _setting_value(key: str, valid: tuple[object, ...], template: str) -> object:
    """Read a setting and check it; settings files can be edited by hand."""
    value = settings.get_value(key, template)
    # bool is an int subclass: `true` must not pass as answer style 1.
    if isinstance(value, bool) or value not in valid:
        raise _ConvertError(message("convert.error.invalid_setting", name=key, value=str(value)), ExitCode.ERROR)
    return value


def _target_template(target_platform: str) -> str:
    """The template whose settings shape the output: the active template when it writes for
    the target platform, else the first loaded template that does, else the active template
    (where `config set` wrote the value); "" (defaults) when no template is chosen."""
    loaded = [tpl for tpl in template_lookup.loaded_templates() if tpl.platform == target_platform]
    active = settings.active_template_name()
    for tpl in loaded:
        if tpl.name == active:
            return tpl.name
    return loaded[0].name if loaded else active


def _resolve_settings_options(
    args: argparse.Namespace,
    target_platform: str,
) -> tuple[str, str, int]:
    needed = args.numbering is None or args.groups is None or args.azota_style is None
    template = _target_template(target_platform) if needed else ""
    numbering = (
        args.numbering if args.numbering is not None else _setting_value("numbering", _VALID_NUMBERING, template)
    )
    groups = args.groups if args.groups is not None else _setting_value("groups", _VALID_GROUPS, template)
    azota_style = (
        args.azota_style
        if args.azota_style is not None
        else _setting_value("azota_answer_style", _VALID_AZOTA_STYLES, template)
    )
    return str(numbering), str(groups), int(azota_style)  # type: ignore[call-overload]


def _unsynced_word_edits_problem(source_path: Path) -> _ConvertError | None:
    """Edits made in Word that the .md does not have yet stop convert (AD-06, exit 7)."""
    # Imported here: sync imports convert to regenerate the second platform's set.
    from testmation.exam import sync

    try:
        edited = sync.unsynced_word_edits(source_path)
    except sync.SyncError as error:
        return _ConvertError(error.message, error.exit_code)
    if not edited:
        return None
    return _ConvertError(
        message("convert.error.unsynced_word_edits", docx=str(source_path.with_suffix(".docx"))),
        ExitCode.UNSYNCED_WORD_EDITS,
    )


def run(args: argparse.Namespace) -> int:
    """Execute the `convert` command."""
    source_path = Path(args.source)
    if not source_path.exists():
        print(message("convert.error.missing_source", path=str(source_path)), file=sys.stderr)
        return ExitCode.ERROR
    if not source_path.is_file():
        print(message("convert.error.not_a_file", path=str(source_path)), file=sys.stderr)
        return ExitCode.ERROR

    unsynced = _unsynced_word_edits_problem(source_path)
    if unsynced is not None:
        print(unsynced.text, file=sys.stderr)
        return unsynced.exit_code

    try:
        text = source_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        reason = error.strerror if isinstance(error, OSError) and error.strerror else str(error)
        print(message("convert.error.io", path=str(source_path), reason=reason), file=sys.stderr)
        return ExitCode.ERROR

    try:
        source_platform = _resolve_source_platform(args.source_platform, source_path, text)
    except _ConvertError as error:
        print(error.text, file=sys.stderr)
        return error.exit_code
    if source_platform is None:
        # The user must name the platform with --from: a usage problem, not a file problem.
        print(message("convert.error.cannot_detect_platform", path=str(source_path)), file=sys.stderr)
        return ExitCode.USAGE

    target_platform = args.target_platform
    if target_platform is None:
        target_platform = "azota" if source_platform == "olm" else "olm"

    if source_platform == target_platform:
        print(message("convert.error.same_source_and_target", platform=source_platform), file=sys.stderr)
        return ExitCode.USAGE

    try:
        numbering, groups, azota_style = _resolve_settings_options(args, target_platform)
    except settings.SettingsError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR
    except template_lookup.TemplateProblem as problem:
        print(problem.message, file=sys.stderr)
        return problem.exit_code
    except _ConvertError as error:
        print(error.text, file=sys.stderr)
        return error.exit_code

    output_path = (
        Path(args.output_path)
        if args.output_path is not None
        else _default_output_path(source_path, source_platform, target_platform)
    )
    if output_path.resolve() == source_path.resolve():
        print(message("convert.error.same_output_path", path=str(output_path)), file=sys.stderr)
        return ExitCode.USAGE

    read_result = platforms.read(source_platform, text)
    if not read_result.ok:
        print(
            message("convert.error.syntax_header", path=str(source_path), platform=source_platform),
            file=sys.stderr,
        )
        for problem in read_result.problems:
            print(
                message("convert.error.syntax_item", line=problem.line, text=problem.message),
                file=sys.stderr,
            )
        return ExitCode.ERROR

    limitations = platforms.conversion_limitations(
        source_platform,
        target_platform,
        read_result.exam,
        groups=groups,
    )

    write_options: dict[str, object] = {
        "numbering": numbering,
        "groups": groups,
    }
    if target_platform == "azota":
        write_options["answer_style"] = azota_style

    converted_text = platforms.write(target_platform, read_result.exam, **write_options)

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(converted_text, encoding="utf-8", newline="\n")
    except OSError as error:
        reason = error.strerror or str(error)
        print(message("convert.error.io", path=str(output_path), reason=reason), file=sys.stderr)
        return ExitCode.ERROR

    print(
        message(
            "convert.success",
            from_platform=source_platform,
            to_platform=target_platform,
            source=str(source_path),
            target=str(output_path),
        )
    )
    if limitations:
        print(message("convert.limitations.header", target=target_platform))
        for limitation in limitations:
            print(message("convert.limitations.item", line=limitation.line, text=limitation.message))

    return ExitCode.OK
