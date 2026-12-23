"""Entry point of the `testmation` command line.

Every command of the CLI specification is registered here once. A command lives in its
own module of this package, which provides two functions:

    register(parser: argparse.ArgumentParser) -> None # add the command's arguments
    run(args: argparse.Namespace) -> int # do the work, return an ExitCode

A command with subcommands (config, testywhere, theme, template) registers them in
`register` and dispatches on `args.subcommand` in `run`.

Until a task adds its module, the command answers "not available yet", so later
tasks add their own file and never edit this one. Only the module of the command
being run is imported; modules should still import heavy packages (Pandoc,
Pillow,...) inside their functions.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from collections.abc import Callable, Sequence
from enum import IntEnum
from types import ModuleType

from testmation import __version__
from testmation.i18n import message


class ExitCode(IntEnum):
    """Exit codes of tm.py: skills react to the number, not the text."""

    OK = 0
    ERROR = 1
    USAGE = 2
    NOT_SET_UP = 3
    NO_TEMPLATE = 4
    NO_TEMPLATE_CHOSEN = 5
    TEMPLATE_UNAVAILABLE = 6
    UNSYNCED_WORD_EDITS = 7


# command -> (module in this package, subcommands); help text lives in i18n under cli.help.<command>
COMMANDS: dict[str, tuple[str, tuple[str, ...]]] = {
    "setup": ("core.setup", ()),
    "config": ("core.settings", ("list", "get", "set")),
    "new": ("exam.project", ()),
    "delete": ("exam.delete_project", ()),
    "intake": ("exam.intake", ()),
    "build": ("exam.build", ()),
    "check": ("exam.check", ()),
    "convert": ("exam.convert", ()),
    "sync": ("exam.sync", ()),
    "preview": ("exam.preview", ()),
    "export-md": ("exam.export_md", ()),
    "export-tex": ("exam.export_tex", ()),
    "figure": ("media.figure", ()),
    "animate": ("media.img_animate.animate", ()),
    "fetch-image": ("media.fetch_image", ()),
    "testywhere": ("testywhere.testywhere", ("build", "export")),
    "theme": ("testywhere.theme", ("list", "check", "new", "install", "remove")),
    "template": ("templates.template", ("add", "list", "show", "remove", "check", "copy")),
    "batch": ("exam.batch", ()),
    "dashboard": ("dashboard.server", ()),
}

# setup creates what the startup steps need, so it runs without them.
NO_STARTUP = frozenset({"setup"})

# Run in this order before every command except setup, --version and --help:
# The settings file is reconciled first, then the templates.
# Each entry is "module:function"; the function receives the parsed arguments
# (so it can let some commands through) and returns None or 0 to continue, or an
# ExitCode to stop the command.
STARTUP_STEPS: tuple[str, ...] = (
    "testmation.core.settings:reconcile_settings",
    # The user's themes folder of an older version (packs/) becomes themes/.
    "testmation.testywhere.theme_migration:migrate_user_themes",
    "testmation.core.startup:reconcile_templates",
    # After the templates: every loaded template gets its own settings file.
    "testmation.core.settings:reconcile_template_settings",
)


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return its exit code."""
    if argv is None:
        _use_utf8_output()
        argv = sys.argv[1:]
    argv = list(argv)

    selected = argv[0] if argv and argv[0] in COMMANDS else None
    parser = build_parser(selected)
    try:
        # Commands not built yet accept any arguments; built ones stay strict.
        args, unknown = parser.parse_known_args(argv)
        if unknown and not getattr(args, "accepts_any_arguments", False):
            parser.error("unrecognized arguments: " + " ".join(unknown))
    except SystemExit as stop:  # --help, --version and usage errors end here
        return _as_exit_code(stop.code)

    if args.command is None:
        parser.print_help()
        return ExitCode.USAGE

    if args.command not in NO_STARTUP:
        stopped = run_startup_steps(args)
        if stopped:
            return stopped

    return int(args.handler(args))


def build_parser(selected: str | None = None) -> argparse.ArgumentParser:
    """Build the parser; only the selected command's module is imported."""
    parser = argparse.ArgumentParser(
        prog="testmation",
        description=message("cli.description"),
    )
    parser.add_argument("--version", action="version", version=f"testmation {__version__}")
    commands = parser.add_subparsers(dest="command", metavar=message("cli.metavar.command"))

    for name, (module_name, subcommands) in COMMANDS.items():
        help_text = message(f"cli.help.{name}")
        command_parser = commands.add_parser(name, help=help_text, description=help_text)
        if name != selected:
            continue
        module = import_if_present(f"testmation.{module_name}")
        if module is None:
            _add_placeholder(command_parser, name, subcommands)
        else:
            module.register(command_parser)
            command_parser.set_defaults(handler=module.run)
    return parser


def run_startup_steps(args: argparse.Namespace) -> int:
    """Run STARTUP_STEPS in order; return the first non-zero exit code, else 0."""
    for step in STARTUP_STEPS:
        module_name, _, function_name = step.partition(":")
        module = import_if_present(module_name)
        if module is None:
            continue  # the task that adds this step is not built yet
        result = getattr(module, function_name)(args)
        if result:
            return int(result)
    return ExitCode.OK


def import_if_present(full_name: str) -> ModuleType | None:
    """Import a module, or return None when that exact module does not exist (yet).

    Any other import failure, such as a missing dependency inside an existing
    module, is a real error and is raised.
    """
    try:
        return importlib.import_module(full_name)
    except ModuleNotFoundError as error:
        if error.name == full_name:
            return None
        raise


def _add_placeholder(parser: argparse.ArgumentParser, name: str, subcommands: tuple[str, ...]) -> None:
    """Register a command whose module is not built yet; it accepts any arguments."""
    if not subcommands:
        parser.set_defaults(handler=_not_available(name), accepts_any_arguments=True)
        return
    actions = parser.add_subparsers(
        dest="subcommand",
        metavar=message("cli.metavar.subcommand"),
        required=True,
    )
    for subcommand in subcommands:
        sub_parser = actions.add_parser(subcommand)
        sub_parser.set_defaults(handler=_not_available(f"{name} {subcommand}"), accepts_any_arguments=True)


def _not_available(label: str) -> Callable[[argparse.Namespace], int]:
    def handler(_args: argparse.Namespace) -> int:
        print(message("cli.not_available", label=label), file=sys.stderr)
        return ExitCode.ERROR

    return handler


def _as_exit_code(code: object) -> int:
    if code is None:
        return ExitCode.OK
    if isinstance(code, int):
        return code
    return ExitCode.ERROR


def _use_utf8_output() -> None:
    # Agents read the output through a pipe. On Windows a pipe defaults to the ANSI
    # code page, which cannot encode Vietnamese, so printing would crash.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
