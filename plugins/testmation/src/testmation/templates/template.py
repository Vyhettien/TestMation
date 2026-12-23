"""The `template` command.

    template add <folder |.zip |.docx> [--replace] [--allow-unreadable-sample]
    template add --official <name> [--replace]
    template list
    template show [name] [exam type]
    template remove <name> | --word <name>
    template check [<folder |.zip |.docx | name of a loaded template>]
    template copy <name> [--out <path>]

A template or Word reference document is checked on a temporary copy outside the plugin
folder; only a copy that passes reaches the shared store (<data folder>/templates/) and
this install's AgentTemplate/. Both copies are staged and checked first; then the store
copy is swapped in, manifest.json records the change, and AgentTemplate/ follows: other
installs pick the change up at their next command (startup.py). `add` never touches the `platform` setting.

Results go to stdout, one item per line with full paths; problems go to stderr.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from testmation.core import paths
from testmation.templates import template_intake, template_lookup, template_store
from testmation.cli import ExitCode, import_if_present
from testmation.i18n import message

ACTIVE_MARKER = "*"
DEFAULT_REFERENCE = "default"


def register(parser: argparse.ArgumentParser) -> None:
    """Register the six actions of `template`."""
    actions = parser.add_subparsers(dest="subcommand", metavar=message("cli.metavar.subcommand"), required=True)

    add = _action(actions, "add")
    source = add.add_mutually_exclusive_group(required=True)
    source.add_argument("source", nargs="?", help=message("template.help.add_source"))
    source.add_argument("--official", metavar=message("template.metavar.name"), help=message("template.help.official"))
    add.add_argument("--replace", action="store_true", help=message("template.help.replace"))
    add.add_argument(
        "--allow-unreadable-sample",
        action="store_true",
        dest="allow_unreadable_sample",
        help=message("template.help.allow_unreadable_sample"),
    )

    _action(actions, "list")

    show = _action(actions, "show")
    show.add_argument("name", nargs="?", help=message("template.help.show_name"))
    show.add_argument("exam", nargs="?", help=message("template.help.show_exam"))

    remove = _action(actions, "remove")
    target = remove.add_mutually_exclusive_group(required=True)
    target.add_argument("name", nargs="?", help=message("template.help.remove_name"))
    target.add_argument("--word", metavar=message("template.metavar.name"), help=message("template.help.remove_word"))

    check = _action(actions, "check")
    check.add_argument("source", nargs="?", help=message("template.help.check_source"))

    copy = _action(actions, "copy")
    copy.add_argument("name", help=message("template.help.copy_name"))
    copy.add_argument("--out", metavar=message("template.metavar.path"), help=message("template.help.copy_out"))


def _action(actions: argparse._SubParsersAction, name: str) -> argparse.ArgumentParser:
    text = message(f"template.help.{name}")
    return actions.add_parser(name, help=text, description=text)


def run(args: argparse.Namespace) -> int:
    """Run one `template` action; every problem becomes a message and an exit code."""
    handlers = {
        "add": _run_add,
        "list": _run_list,
        "show": _run_show,
        "remove": _run_remove,
        "check": _run_check,
        "copy": _run_copy,
    }
    try:
        return handlers[args.subcommand](args)
    except _BadName as error:
        return _usage(error.message)
    except (template_store.StoreError, template_intake.Refused) as error:
        _problem(error.message)
        return ExitCode.ERROR
    except template_lookup.TemplateProblem as problem:
        _problem(problem.message)
        return problem.exit_code
    except OSError as error:
        _problem(template_store.io_error(error.filename or "", error).message)
        return ExitCode.ERROR


def _problem(text: str) -> None:
    print(text, file=sys.stderr)


# --- names and paths ---


class _BadName(Exception):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.message = text


def _checked_name(name: str) -> str:
    try:
        template_lookup.validate_template_name(name)
    except ValueError as error:
        raise _BadName(str(error)) from error
    return name


def _inside(root: Path, file_name: str) -> Path:
    """`root/file_name`, after checking that the final path sits directly inside `root`."""
    root_resolved = root.resolve()
    final = root_resolved / file_name
    if final.parent != root_resolved or final.name != file_name:
        raise _BadName(message("template.error.invalid_name", name=file_name))
    return final


def _refuse_linked(*folders: Path) -> None:
    """Refuse to work through a link or junction in place of a folder the plugin owns:
    resolving it would lead outside the plugin and its store."""
    for folder in folders:
        try:
            status = os.lstat(folder)
        except FileNotFoundError:
            continue
        if template_store.is_link(status):
            raise template_store.StoreError(message("template.error.linked_folder", path=str(folder)))


def _template_paths(name: str) -> tuple[Path, Path]:
    """AgentTemplate/<name> and the store's templates/<name>, for a checked name."""
    _checked_name(name)
    agent_root, store_root = template_lookup.template_root(), template_store.store_root()
    _refuse_linked(agent_root, store_root)
    return _inside(agent_root, name), _inside(store_root, name)


def _word_paths(name: str) -> tuple[Path, Path]:
    """AgentTemplate/word/<name>.docx and the store's templates/word/<name>.docx."""
    _checked_name(name)
    file_name = f"{name}{template_store.WORD_SUFFIX}"
    word = template_store.WORD_DIRNAME
    agent_root, store_root = template_lookup.template_root(), template_store.store_root()
    _refuse_linked(agent_root, agent_root / word, store_root, store_root / word)
    return _inside(agent_root / word, file_name), _inside(store_root / word, file_name)


def _usage(text: str) -> int:
    _problem(text)
    return ExitCode.USAGE


# --- check ---


def _run_check(args: argparse.Namespace) -> int:
    """Check one source, or every loaded template when none is given (the dashboard's
    "check all"). A bare name (no folder part, no .zip/.docx) of a loaded template checks
    that template, whatever folder the command runs in; `./olm` checks the folder."""
    root = template_lookup.template_root()
    if args.source is None:
        # Every template the store records, valid or not: a broken one must show up here,
        # where loaded_templates() would leave it out.
        with template_store.locked():
            recorded = sorted(template_store.read_manifest()["templates"])
        if not recorded:
            print(message("template.list.none"))
            return ExitCode.NO_TEMPLATE
        codes = [_check_one(root / name) for name in recorded]
        return ExitCode.OK if all(code == ExitCode.OK for code in codes) else ExitCode.ERROR
    # A path is checked without the store, so a damaged store never blocks a check.
    source = Path(args.source).expanduser()
    if _is_bare_name(args.source) and (root / args.source).is_dir():
        source = root / args.source
    return _check_one(source)


def _is_bare_name(text: str) -> bool:
    """True for a word such as `olm`: no folder separator, not `.`/`..`, no .zip/.docx."""
    return (not any(sep in text for sep in "/\\:") and text not in (".", "..")
            and not text.lower().endswith((".zip", ".docx")))


def _check_one(source: Path) -> int:
    """_check_source, with a refusal reported like any other failure so a check of every
    template goes on to the next one."""
    try:
        return _check_source(source)
    except template_intake.Refused as refused:
        _problem(refused.message)
        return ExitCode.ERROR


def _check_source(source: Path) -> int:
    kind = template_intake.source_kind(source)
    with template_intake.work_folder() as work:
        if kind == "docx":
            word = template_intake.check_word(source, work)
            if word.errors:
                _print_failure(source, word.errors)
                return ExitCode.ERROR
            print(message("template.check.word_ok", name=word.name, path=str(source)))
            return ExitCode.OK
        if kind not in ("folder", "zip"):
            raise template_intake.refuse_other_file(source)
        result = _check_copy(template_intake.copy_source(source, work))
        if result.errors or result.sample_problems:
            _print_failure(source, result.errors)
            _print_sample_problems(result, official=False)
            return ExitCode.ERROR
        print(message("template.check.ok", name=result.name, platform=result.platform,
                      version=result.version, path=str(source)))
        return ExitCode.OK


def _check_copy(root: Path) -> template_intake.TemplateCheck:
    """check_template, plus: every Markdown file must be UTF-8 text (BOM allowed), since
    the plugin reads and shows these files as UTF-8. sample.md has its own check."""
    result = template_intake.check_template(root)
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root).as_posix()
        if relative == "sample.md":
            continue
        try:
            path.read_bytes().decode("utf-8-sig")
        except UnicodeDecodeError:
            result.errors.append(message("template.check.not_utf8", file=relative))
    return result


def _print_failure(source: Path, errors: list[str]) -> None:
    if not errors:
        return
    _problem(message("template.check.failed", path=str(source)))
    for error in errors:
        _problem(message("template.check.item", problem=error))


def _print_sample_problems(result: template_intake.TemplateCheck, *, official: bool) -> None:
    if not result.sample_problems:
        return
    _problem(message("template.check.sample_header", platform=result.platform))
    for problem in result.sample_problems:
        _problem(problem)
    if not official:
        _problem(message("template.check.sample_confirm"))


# --- add ---


def _run_add(args: argparse.Namespace) -> int:
    if args.official is not None:
        return _add_official(args)
    source = Path(args.source).expanduser()
    if not source.exists():
        if template_store.is_template_name(args.source):
            _problem(message("template.error.source_missing_official", path=str(source), name=args.source))
        else:
            _problem(message("template.error.source_missing", path=str(source)))
        return ExitCode.ERROR
    kind = template_intake.source_kind(source)
    if kind == "docx":
        if args.allow_unreadable_sample:
            return _usage(message("template.error.option_not_for_word"))
        return _add_word(source, args.replace)
    if kind not in ("folder", "zip"):
        raise template_intake.refuse_other_file(source)
    record = {"kind": "local", "path": str(source.resolve())}
    return _add_template(source, official=False, record=record, args=args, expected_name=None)


def _add_official(args: argparse.Namespace) -> int:
    try:
        name = _checked_name(args.official)
    except _BadName as error:
        return _usage(error.message)
    if args.allow_unreadable_sample:
        return _usage(message("template.error.option_not_for_official"))
    official = import_if_present("testmation.templates.official")
    if official is None:
        _problem(message("template.error.official_unavailable", name=name))
        return ExitCode.ERROR
    with template_intake.work_folder() as work:
        target = work / "official"
        target.mkdir()
        try:
            record = official.fetch(name, target)
        except official.FetchError as error:
            _problem(str(error))  # already a translated message
            return ExitCode.ERROR
        if not isinstance(record, dict):
            raise TypeError("testmation.official.fetch must return the source record as a dict")
        return _add_template(target, official=True, record=record, args=args, expected_name=name)


def _add_template(source: Path, *, official: bool, record: dict, args: argparse.Namespace,
                  expected_name: str | None) -> int:
    with template_intake.work_folder() as work:
        result = _check_copy(template_intake.copy_source(source, work))
        if result.errors:
            _print_failure(source, result.errors)
            return ExitCode.ERROR
        if expected_name is not None and result.name != expected_name:
            _problem(message("template.error.official_name_mismatch", name=expected_name, found=result.name))
            return ExitCode.ERROR
        if result.sample_problems:
            _print_sample_problems(result, official=official)
            if official or not args.allow_unreadable_sample:
                key = "template.add.sample_refused_official" if official else "template.add.sample_refused"
                _problem(message(key, name=result.name))
                return ExitCode.ERROR
            _problem(message("template.add.sample_accepted", name=result.name))
        return _install_template(result, official=official, record=record, replace=args.replace)


def _install_template(result: template_intake.TemplateCheck, *, official: bool, record: dict,
                      replace: bool) -> int:
    name = result.name
    agent_dir, store_dir = _template_paths(name)
    files = template_store.describe_tree(result.root)
    with template_store.locked():
        manifest = template_store.read_manifest()
        taken = _existing_path(agent_dir, store_dir)
        if not replace and (name in manifest["templates"] or taken is not None):
            _problem(message("template.add.exists", name=name, path=str(taken or agent_dir)))
            return ExitCode.ERROR
        entry = template_store.template_entry(
            result.data, files, official=official, source=record, added=template_store.now_text()
        )
        replaced = manifest["templates"].get(name)
        if replaced is not None:
            # Another install may still hold the replaced version; if this name is removed
            # later, that copy is exactly plugin content and is cleaned up.
            template_store.remember_removed(manifest, "removed", name, template_store.tree_digest(replaced["files"]))
        manifest["templates"][name] = entry
        # This install's copy is staged first: a template that cannot be copied here (a path
        # too long for a deep plugin folder) is refused before the store or manifest changes.
        agent_staging = template_store.stage_tree(result.root, agent_dir, files)
        try:
            _commit_to_store(manifest, store_dir, template_store.stage_tree(result.root, store_dir, files))
        except BaseException:
            template_store.discard(agent_staging)
            raise
        installed = _install_here(agent_staging, agent_dir, name)
        # Each template keeps its own exam-writing settings (config/template/<name>/).
        template_store.ensure_template_settings(name)
        platform = template_store.setting("platform")
    source_text = _source_text(entry)
    print(message("template.add.done", name=name, platform=result.platform, version=result.version,
                  source=source_text, path=str(agent_dir)))
    print(message("template.add.store", path=str(store_dir)))
    if not official:
        print(message("template.add.unofficial_note"))
    if platform == "":
        loaded = ", ".join(sorted(manifest["templates"]))
        print(message("template.add.none_chosen", templates=loaded))
    return ExitCode.OK if installed else ExitCode.ERROR


def _commit_to_store(manifest: dict, store_path: Path, staging: Path) -> None:
    """Swap the staged copy into the store, then record the change in manifest.json.
    If manifest.json cannot be written, the store goes back to what it was."""
    try:
        aside = template_store.swap_into_place(staging, store_path)
    except BaseException:
        template_store.discard(staging)
        raise
    try:
        template_store.write_manifest(manifest)
    except BaseException:
        template_store.undo_swap(store_path, aside)
        raise
    template_store.discard(aside)


def _existing_path(*paths_to_check: Path) -> Path | None:
    """The first of `paths_to_check` that exists (a folder or file manifest.json may not record)."""
    return next((path for path in paths_to_check if os.path.lexists(path)), None)


def _install_here(staging: Path, final: Path, name: str) -> bool:
    """Move the staged copy into this install's AgentTemplate/ after the store has the
    change. A failure here (a file held open) leaves the old copy whole; the next command
    copies the new one from the store."""
    try:
        aside = template_store.swap_into_place(staging, final)
    except OSError as error:
        template_store.discard(staging)
        _problem(template_store.io_error(error.filename or final, error).message)
        _problem(message("template.add.installed_in_store_only", name=name))
        return False
    template_store.discard(aside)
    return True


def _source_text(entry: dict) -> str:
    source = entry.get("source") if isinstance(entry.get("source"), dict) else {}
    if entry.get("official"):
        if source.get("folder"):  # loaded through TESTMATION_OFFICIAL_SOURCE set to a folder
            return message("official.source.folder", path=str(source["folder"]))
        return message("template.source.official", ref=str(source.get("ref", ""))).strip()
    return message("template.source.local", path=str(source.get("path", "")))


def _add_word(source: Path, replace: bool) -> int:
    with template_intake.work_folder() as work:
        result = template_intake.check_word(source, work)
        if result.errors:
            _print_failure(source, result.errors)
            return ExitCode.ERROR
        name = result.name
        agent_file, store_file = _word_paths(name)
        record = template_store.describe_file(result.path)
        with template_store.locked():
            manifest = template_store.read_manifest()
            taken = _existing_path(agent_file, store_file)
            if not replace and (name in manifest["word"] or taken is not None):
                _problem(message("template.add.word_exists", name=name, path=str(taken or agent_file)))
                return ExitCode.ERROR
            replaced = manifest["word"].get(name)
            if replaced is not None:
                template_store.remember_removed(manifest, "removed_word", name, replaced["sha256"])
            manifest["word"][name] = {
                "name": name,
                "source": {"kind": "local", "path": str(source.resolve())},
                "added": template_store.now_text(),
                **record,
            }
            agent_staging = template_store.stage_file(result.path, agent_file, record["sha256"])
            try:
                staging = template_store.stage_file(result.path, store_file, record["sha256"])
                _commit_to_store(manifest, store_file, staging)
            except BaseException:
                template_store.discard(agent_staging)
                raise
            installed = _install_here(agent_staging, agent_file, name)
    print(message("template.add.word_done", name=name, path=str(agent_file)))
    print(message("template.add.store", path=str(store_file)))
    print(message("template.add.word_hint", value=f"{name}{template_store.WORD_SUFFIX}"))
    return ExitCode.OK if installed else ExitCode.ERROR


# --- list ---


def _run_list(_args: argparse.Namespace) -> int:
    with template_store.locked():
        manifest = template_store.read_manifest()
        platform = template_store.setting("platform")
        reference = template_store.setting("reference_docx")
    _print_templates(manifest["templates"], platform)
    _print_word_files(manifest["word"], reference)
    return ExitCode.OK


def _print_templates(templates: dict, platform: object) -> None:
    if not templates:
        print(message("template.list.none"))
        return
    print(message("template.list.templates_header", marker=ACTIVE_MARKER))
    root = template_lookup.template_root()
    for name in sorted(templates):
        entry = templates[name]
        exams = entry.get("exams") if isinstance(entry.get("exams"), list) else []
        line = message(
            "template.list.template",
            marker=ACTIVE_MARKER if name == platform else " ",
            name=name,
            platform=str(entry.get("platform", "")),
            version=str(entry.get("version", "")),
            source=_source_text(entry),
            exams=",".join(str(exam.get("id")) for exam in exams if isinstance(exam, dict)),
            path=str(root / name),
        )
        problem = template_store.entry_problem(name, entry)
        if problem is None and not (root / name).is_dir():
            problem = message("template.list.missing_here")
        elif problem is None and not template_store.tree_matches(root / name, entry["files"]):
            problem = message("template.list.changed_here")
        if problem is not None:
            line += message("template.list.unavailable", reason=problem)
        print(line)
    if platform == "":
        print(message("template.list.none_chosen"))
    elif platform not in templates:
        print(message("template.list.active_missing", name=str(platform)))


def _print_word_files(words: dict, reference: object) -> None:
    print(message("template.list.word_header", marker=ACTIVE_MARKER))
    default = paths.default_reference_docx()
    line = message(
        "template.list.word_default",
        marker=ACTIVE_MARKER if reference == DEFAULT_REFERENCE else " ",
        path=str(default),
    )
    print(line if default.is_file() else line + message("template.list.unavailable",
                                                         reason=message("template.list.missing_here")))
    word_root = template_lookup.template_root() / template_store.WORD_DIRNAME
    active_found = reference == DEFAULT_REFERENCE
    for name in sorted(words):
        selected = template_store.names_reference_docx(reference, name)
        active_found = active_found or selected
        path = word_root / f"{name}{template_store.WORD_SUFFIX}"
        line = message(
            "template.list.word",
            marker=ACTIVE_MARKER if selected else " ",
            name=name,
            source=_source_text(words[name]),
            path=str(path),
        )
        if not path.is_file():
            line += message("template.list.unavailable", reason=message("template.list.missing_here"))
        print(line)
    if not active_found:
        print(message("template.list.active_word_missing", name=str(reference)))


# --- show ---


def _run_show(args: argparse.Namespace) -> int:
    if args.name is None:
        template = template_lookup.active_template()
    else:
        try:
            _checked_name(args.name)
        except _BadName as error:
            return _usage(error.message)
        # Exit code 4 only when nothing is loaded; a recorded template that this plugin
        # version cannot use is unavailable (6), with the reason.
        if not _is_recorded(args.name) and not template_lookup.loaded_templates():
            raise template_lookup.TemplateProblem(ExitCode.NO_TEMPLATE, message("template.error.none_loaded"))
        template = template_lookup.usable_template(args.name)
    data = template_lookup.read_template_json(template.path)
    exams = [exam for exam in data.get("exams", []) if isinstance(exam, dict)]
    print(message("template.show.header", name=template.name, platform=template.platform,
                  version=template.version, path=str(template.path)))
    if args.exam is not None:
        exam = next((item for item in exams if item.get("id") == args.exam), None)
        if exam is None:
            ids = ", ".join(str(item.get("id")) for item in exams)
            return _usage(message("template.show.unknown_exam", exam=args.exam, name=template.name, ids=ids))
    _print_file(template.path, "platform.md")
    if args.exam is None:
        print(message("template.show.exams_header"))
        for item in exams:
            print(message("template.show.exam", exam_id=str(item.get("id")), title=str(item.get("title")),
                          path=str(_template_file(template.path, str(item.get("file"))))))
        print(message("template.show.sample", path=str(_template_file(template.path, "sample.md"))))
    else:
        _print_file(template.path, str(exam.get("file")))
    return ExitCode.OK


def _is_recorded(name: str) -> bool:
    with template_store.locked():
        return name in template_store.read_manifest()["templates"]


def _template_file(folder: Path, relative: str) -> Path:
    """A file of a loaded template, checked to stay inside its folder."""
    target = folder.joinpath(*relative.split("/"))
    if not template_store.is_safe_relative(relative) or not target.resolve().is_relative_to(folder.resolve()):
        raise template_store.StoreError(message("template.show.bad_file", file=relative, path=str(folder)))
    return target


def _print_file(folder: Path, relative: str) -> None:
    target = _template_file(folder, relative)
    try:
        text = target.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError as error:
        raise template_store.StoreError(message("template.show.not_utf8", path=str(target))) from error
    print(message("template.show.file", path=str(target)))
    print(text, end="" if text.endswith("\n") else "\n")
    print(message("template.show.file_end"))


# --- remove ---


def _run_remove(args: argparse.Namespace) -> int:
    try:
        if args.word is not None:
            return _remove_word(args.word)
        return _remove_template(args.name)
    except _BadName as error:
        return _usage(error.message)


def _remove_template(name: str) -> int:
    agent_dir, store_dir = _template_paths(name)
    with template_store.locked():
        manifest = template_store.read_manifest()
        entry = manifest["templates"].get(name)
        if entry is None and not (os.path.lexists(agent_dir) or os.path.lexists(store_dir)):
            _problem(message("template.remove.not_loaded", name=name, templates=", ".join(sorted(manifest["templates"]))))
            return ExitCode.ERROR
        if entry is not None:
            # Other installs remove their copy when it is exactly this content.
            template_store.remember_removed(manifest, "removed", name, template_store.tree_digest(entry["files"]))
            del manifest["templates"][name]
        cleared = _record_removal(manifest, "platform", name, "", entry is not None)
        leftovers = _retire_all(store_dir, agent_dir)
    print(message("template.remove.done", name=name, path=str(agent_dir)))
    if cleared:
        print(message("template.remove.platform_cleared", name=name))
    _report_leftovers(leftovers)
    return ExitCode.OK


def _record_reference_removal(manifest: dict, name: str, write: bool) -> list[str]:
    """Put `reference_docx` back to `default` in every template whose settings name the Word
    file `name`, then write manifest.json (when `write`); like _record_removal, the settings
    go first and are set back if manifest.json cannot be written. Returns those templates."""
    previous = template_store.templates_with_setting(
        "reference_docx", lambda value: template_store.names_reference_docx(value, name)
    )
    done: list[str] = []
    try:
        for template in sorted(previous):
            template_store.write_setting("reference_docx", DEFAULT_REFERENCE, template)
            done.append(template)
        if write:
            template_store.write_manifest(manifest)
    except BaseException:
        for template in done:
            template_store.write_setting("reference_docx", previous[template], template)
        raise
    return done


def _record_removal(manifest: dict, key: str, name: str, empty_value: str, write: bool) -> bool:
    """Reset the setting `key` if it names `name`, then write manifest.json (when `write`).
    The setting goes first, so an interrupted removal never leaves it naming a template that
    manifest.json no longer records; if manifest.json cannot be written, it is set back.
    Returns True if the setting was reset."""
    previous = template_store.setting(key)
    cleared = previous == name
    if cleared:
        template_store.write_setting(key, empty_value)
    if write:
        try:
            template_store.write_manifest(manifest)
        except BaseException:
            if cleared:
                template_store.write_setting(key, previous)
            raise
    return cleared


def _retire_all(*paths_to_retire: Path) -> list[tuple[Path, OSError]]:
    """Take each path out of its place. The removal is already recorded, so a path that
    cannot be moved now (a file held open) is reported, and the startup step removes it at
    a later command, because manifest.json keeps the hash of what was removed."""
    leftovers = []
    for path in paths_to_retire:
        try:
            template_store.retire(path)
        except OSError as error:
            leftovers.append((path, error))
    return leftovers


def _report_leftovers(leftovers: list[tuple[Path, OSError]]) -> None:
    for path, error in leftovers:
        _problem(template_store.io_error(path, error).message)
        _problem(message("template.remove.leftover", path=str(path)))


def _remove_word(name: str) -> int:
    agent_file, store_file = _word_paths(name)
    with template_store.locked():
        manifest = template_store.read_manifest()
        entry = manifest["word"].get(name)
        if entry is None and not (os.path.lexists(agent_file) or os.path.lexists(store_file)):
            _problem(message("template.remove.word_not_loaded", name=name, names=", ".join(sorted(manifest["word"]))))
            return ExitCode.ERROR
        if entry is not None:
            template_store.remember_removed(manifest, "removed_word", name, entry["sha256"])
            del manifest["word"][name]
        cleared = _record_reference_removal(manifest, name, entry is not None)
        leftovers = _retire_all(store_file, agent_file)
    print(message("template.remove.word_done", name=name, path=str(agent_file)))
    if cleared:
        print(message("template.remove.reference_cleared", name=name, templates=", ".join(cleared)))
    _report_leftovers(leftovers)
    return ExitCode.OK


# --- copy ---


def _run_copy(args: argparse.Namespace) -> int:
    try:
        name = _checked_name(args.name)
    except _BadName as error:
        return _usage(error.message)
    default = paths.default_reference_docx()
    if not default.is_file():
        _problem(message("template.copy.no_default", path=str(default)))
        return ExitCode.ERROR
    file_name = f"{name}{template_store.WORD_SUFFIX}"
    if args.out is not None:
        target = Path(args.out).expanduser()
        if target.is_dir():
            target = target / file_name
        elif target.suffix.lower() != template_store.WORD_SUFFIX:
            return _usage(message("template.copy.not_docx", path=str(target)))
    else:
        target = _inside(_projects_root() / "word", file_name)
    if target.resolve().is_relative_to(paths.plugin_dir().resolve()):
        _problem(message("template.copy.inside_plugin", path=str(target)))
        return ExitCode.ERROR
    if _is_template_place(target):
        _problem(message("template.copy.inside_template_place", path=str(target)))
        return ExitCode.ERROR
    if os.path.lexists(target):
        _problem(message("template.copy.exists", path=str(target)))
        return ExitCode.ERROR
    target.parent.mkdir(parents=True, exist_ok=True)
    _copy_new_file(default, target)
    print(message("template.copy.done", path=str(target)))
    print(message("template.copy.next", path=str(target)))
    return ExitCode.OK


def _is_template_place(target: Path) -> bool:
    """True inside the shared store or any install's AgentTemplate/: only `template add`
    and `remove` change those, and the copy is meant to be edited by the user."""
    resolved = target.resolve()
    if resolved.is_relative_to(template_store.store_root().resolve()):
        return True
    agent_folder = template_lookup.template_root().name.casefold()
    return any(part.casefold() == agent_folder for part in resolved.parent.parts)


def _projects_root() -> Path:
    from testmation.core import settings

    try:
        return settings.projects_root()
    except settings.SettingsError as error:
        raise template_store.StoreError(error.message) from error


def _copy_new_file(source: Path, target: Path) -> None:
    """Copy into a file that must not exist yet ("x" mode), removing a partial copy on failure."""
    with open(source, "rb") as reader, open(target, "xb") as writer:
        try:
            shutil.copyfileobj(reader, writer)
        except BaseException:
            writer.close()
            template_store.discard(target)
            raise
