"""`figure`: turn a figure source into a .png next to it.

This module only checks the source and picks the renderer by file type:
`.tex` (TikZ, PGFPlots, tkz-tab) -> `figure_tex`, `.py` (Matplotlib) -> `figure_mpl`.
Each renderer exposes `render(source: Path, transparent: bool) -> int`: `source` is an
absolute path to an existing file; it writes `source.with_suffix(".png")` and returns an ExitCode.
"""

from __future__ import annotations

import argparse
import importlib
import os
import sys
from pathlib import Path

from testmation.cli import ExitCode
from testmation.i18n import message

RENDERER_OF_SUFFIX = {".tex": "media.tex_img.figure_tex", ".py": "media.plot.figure_mpl"}


def register(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("source", help=message("figure.help.source"))
    parser.add_argument("--transparent", action="store_true", help=message("figure.help.transparent"))


def run(args: argparse.Namespace) -> int:
    # abspath, not resolve(): the .png goes next to the path the agent named, links included.
    source = Path(os.path.abspath(Path(args.source).expanduser()))
    renderer = RENDERER_OF_SUFFIX.get(source.suffix.lower())
    if renderer is None:
        print(message("figure.error.unsupported", path=str(source)), file=sys.stderr)
        return ExitCode.USAGE
    if not source.is_file():
        print(message("figure.error.missing", path=str(source)), file=sys.stderr)
        return ExitCode.ERROR
    module = importlib.import_module(f"testmation.{renderer}")
    return module.render(source, transparent=args.transparent)
