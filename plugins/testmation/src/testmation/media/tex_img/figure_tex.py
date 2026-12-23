"""`figure` for `.tex` sources: TikZ, PGFPlots, tkz-tab figures to a `.png`.

The figure is compiled with the engine named by the `tex_engine` setting (pdfLaTeX or
LuaLaTeX), using the TeX that `machine.find_tex` finds (a TeX on PATH, or the TinyTeX
that `setup` installed). Page 1 of the PDF becomes `<source>.png` next to the source,
inside or outside an exam folder alike: solid white background by
default, transparent only when asked. No `.jpg` is written: `build` converts to JPEG.

How the compile is set up, and why:
- The source is copied to `tm-figure-<random>.tex` in a fresh temporary folder and
  compiled from there, so the job name is plain ASCII whatever the source is called, and
  the `.aux`, `.log` and `.pdf` files never land next to the source. The random part
  matters: TeX also looks for `<job>.aux` in the folder it runs in (the source's), so a
  fixed name such as `figure` would read a stale `figure.aux` left there by an editor.
- The compiler still runs in the source's folder, so `\\includegraphics{cau3.jpg}`
  finds an image cut from the source exam next to the `.tex`.
- The new `.png` replaces the old one in a single step, after everything succeeded:
  a failed compile leaves the previous image as it was.
"""

from __future__ import annotations

import os
import re
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from testmation.core import machine, paths, settings
from testmation.cli import ExitCode
from testmation.i18n import message

if TYPE_CHECKING:
    from PIL import Image

ENGINES = ("pdflatex", "lualatex")
# Resolution of the image. `build` scales images down to the width allowed in an exam.
DPI = 300
# A first compile on MiKTeX may install missing packages, which takes a while.
COMPILE_TIMEOUT_SECONDS = 300
# Most lines of the TeX log shown for a failed compile.
LOG_LINES = 20
# Start of the name of the copy of the source in the temporary folder, which is also the
# TeX job name; a random part follows (see the module docstring).
JOB_PREFIX = "tm-figure-"

# Start of a TeX error: "! Undefined control sequence." or, in file:line:error style,
# "./figure.tex:7: Package pgfkeys Error:...".
_ERROR_START = re.compile(r"^(?:! |\S.*?:\d+: )")
# The line that shows where in the source TeX stopped: "l.12 \draw...".
_SOURCE_LINE = re.compile(r"^l\.\d+")
# A letter the font does not have, left out of the output: "Missing character: There is no
# Đ (U+0110) in font ec-lmr10!".
_MISSING_CHARACTER = re.compile(r"^\s*Missing character: There is no ")
# The same note for TeX's empty `nullfont`: inside a tikzpicture, anything outside a node
# (a doubled ";", stray words) is typeset in it and dropped on purpose. No real font lacks a
# letter there, and TikZ never drew those characters, so they do not fail the figure.
_NULLFONT = re.compile(r" in font nullfont!\s*$")
# Start of the statistics block TeX writes at the end of every log: "Here is how much of
# TeX's memory you used:" from pdfTeX, "... of LuaTeX's memory..." from LuaTeX.
_MEMORY_STATISTICS = re.compile(r"^Here is how much of (?:Lua)?TeX's memory you used")


class TexFigureError(Exception):
    """A figure could not be made. `text` is the message for the user; `log_lines` is
    the part of the TeX log that explains it (may be empty)."""

    def __init__(self, text: str, log_lines: list[str] | None = None) -> None:
        super().__init__(text)
        self.text = text
        self.log_lines = log_lines or []


def render(source: Path, transparent: bool) -> int:
    """Compile `source` (an existing `.tex` file, absolute path) and write page 1 of the
    result to `source.with_suffix(".png")`. Returns an ExitCode."""
    target = source.with_suffix(".png")
    try:
        _engine, program = tex_engine()
        with tempfile.TemporaryDirectory(prefix="testmation-tex-") as work:
            pdf = compile_pdf(source, program, Path(work))
            image, pages = render_pdf_page(pdf, transparent)
    except TexFigureError as error:
        _print_error(error)
        return ExitCode.ERROR
    try:
        write_png(image, target)
    except OSError as error:
        print(message("figure.tex.error.write", path=str(target), reason=error.strerror or str(error)), file=sys.stderr)
        return ExitCode.ERROR
    if pages > 1:
        print(message("figure.tex.warning.pages", path=str(source), pages=pages), file=sys.stderr)
    print(message("figure.tex.done", path=str(target)))
    return ExitCode.OK


def tex_engine() -> tuple[str, Path]:
    """The engine named by the `tex_engine` setting and the program that runs it.

    Raises TexFigureError when the setting cannot be read or the program is not on the machine.
    """
    try:
        engine = settings.get_value("tex_engine")
    except settings.SettingsError as error:
        raise TexFigureError(error.message) from error
    if engine not in ENGINES:
        raise TexFigureError(message("figure.tex.error.bad_engine", engine=str(engine), choices=", ".join(ENGINES)))
    tex = machine.find_tex(paths.data_home())
    if not tex.found:
        raise TexFigureError(message("figure.tex.error.no_tex"))
    program = tex.path if engine == "pdflatex" else tex.details.get("lualatex", "")
    if not program:
        raise TexFigureError(message("figure.tex.error.no_engine", engine=engine, folder=str(Path(tex.path).parent)))
    return str(engine), Path(program)


def compile_pdf(source: Path, program: Path, work_dir: Path, prefix: str = "") -> Path:
    """Compile `source` with the TeX `program` and return the PDF, written in `work_dir`.

    `prefix` is TeX code put in front of the first line of the source, so line numbers in
    errors still match the source (`animate` defines its frame macros this way).
    Nothing is written next to the source. Raises TexFigureError when the compile fails,
    and when it succeeded but the font lacked letters that TeX therefore left out.
    """
    try:
        text = source.read_bytes()
    except OSError as error:
        raise TexFigureError(
            message("figure.tex.error.read", path=str(source), reason=error.strerror or str(error))
        ) from error
    # A new name for every compile, so a work folder used again never hands back an older PDF.
    job = JOB_PREFIX + secrets.token_hex(6)
    main = work_dir / f"{job}.tex"
    main.write_bytes(prefix.encode("utf-8") + text)
    pdf = work_dir / f"{job}.pdf"
    log = work_dir / f"{job}.log"
    command = [
        str(program),
        "-interaction=nonstopmode",
        "-halt-on-error",
        "-no-shell-escape",
        f"-output-directory={work_dir}",
        str(main),
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=source.parent,  # relative \includegraphics and \input resolve next to the source
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=COMPILE_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        # A stopped compile has no error in its log; the end of it shows how far TeX got.
        last_lines = _log_lines(log, "", source)
        if last_lines:
            last_lines = [message("figure.tex.error.timeout_log")] + last_lines
        raise TexFigureError(
            message("figure.tex.error.timeout", path=str(source), seconds=COMPILE_TIMEOUT_SECONDS),
            last_lines,
        ) from error
    except OSError as error:
        raise TexFigureError(
            message("figure.tex.error.cannot_run", program=str(program), reason=error.strerror or str(error))
        ) from error

    if completed.returncode != 0:
        raise TexFigureError(
            message("figure.tex.error.compile", path=str(source), engine=program.stem),
            _log_lines(log, completed.stdout, source),
        )
    if not pdf.is_file():
        raise TexFigureError(
            message("figure.tex.error.no_pages", path=str(source)),
            _log_lines(log, completed.stdout, source),
        )
    # LuaLaTeX (and pdfLaTeX for a letter the encoding has but the font lacks) leaves out a
    # missing letter and only notes it in the log: the image would silently lose Vietnamese text.
    lost = missing_character_lines(log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "")
    if lost:
        raise TexFigureError(message("figure.tex.error.missing_chars", path=str(source), engine=program.stem), lost)
    return pdf


def render_pdf_page(pdf: Path, transparent: bool, dpi: int = DPI) -> tuple[Image.Image, int]:
    """Page 1 of `pdf` as an image, and the number of pages of the PDF.

    Solid white background ("RGB", no alpha channel) unless `transparent`, then "RGBA"
    with the empty parts fully transparent. Raises TexFigureError for a PDF that
    cannot be read.
    """
    import pypdfium2 as pdfium

    fill = (0, 0, 0, 0) if transparent else (255, 255, 255, 255)
    try:
        document = pdfium.PdfDocument(pdf.read_bytes())
    except pdfium.PdfiumError as error:
        raise TexFigureError(message("figure.tex.error.bad_pdf", reason=str(error))) from error
    try:
        pages = len(document)
        if pages == 0:
            raise TexFigureError(message("figure.tex.error.empty_pdf"))
        page = document[0]
        bitmap = page.render(scale=dpi / 72, fill_color=fill)
        image = bitmap.to_pil()
        # to_pil() shares memory with the bitmap, which is freed with the document.
        image = image.convert("RGBA" if transparent else "RGB")
    finally:
        document.close()
    return image, pages


def write_png(image: Image.Image, target: Path) -> None:
    """Write `image` as `target` (PNG), replacing an older file only once the new one is
    complete. Raises OSError when the folder cannot be written or the old file is locked."""
    handle, temporary_name = tempfile.mkstemp(prefix=f".{target.stem}-", suffix=".png.part", dir=target.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(handle, "wb") as stream:
            image.save(stream, format="PNG")
        os.replace(temporary, target)
    finally:
        # Only left behind when saving or replacing failed; the error itself is raised.
        temporary.unlink(missing_ok=True)


def relevant_log_lines(log_text: str) -> list[str]:
    """The part of a TeX log that explains a failure, at most LOG_LINES lines.

    That is the first error, from its "!" (or "file:line:") line down to the "l.<n>" line
    that shows the source line where TeX stopped, and the line after it. A log without an
    error line (for example "No pages of output.") gives its last non-empty lines.
    """
    lines = log_text.splitlines()
    start = next((index for index, line in enumerate(lines) if _ERROR_START.match(line)), None)
    if start is None:
        return [line for line in lines if line.strip()][-LOG_LINES:]
    excerpt: list[str] = []
    for index in range(start, len(lines)):
        if _MEMORY_STATISTICS.match(lines[index]):
            break  # a fatal error ("Emergency stop") has no l.<n> line; what follows is noise
        excerpt.append(lines[index])
        if _SOURCE_LINE.match(lines[index]):
            if index + 1 < len(lines):
                excerpt.append(lines[index + 1])
            break
    while excerpt and not excerpt[-1].strip():
        excerpt.pop()
    return excerpt[:LOG_LINES]


def missing_character_lines(log_text: str) -> list[str]:
    """The "Missing character: There is no..." lines of a TeX log for real fonts (not
    `nullfont`), each once, at most LOG_LINES of them, in the order they first appear."""
    found = [
        line.strip()
        for line in log_text.splitlines()
        if _MISSING_CHARACTER.match(line) and not _NULLFONT.search(line)
    ]
    return list(dict.fromkeys(found))[:LOG_LINES]


def _log_lines(log: Path, output: str, source: Path) -> list[str]:
    """Relevant lines of the compile's log file, or of its terminal output when TeX
    stopped before writing a log. The temporary copy compiled is named as `source`, the
    file the user knows (TeX may shorten the path to "...cal/Temp/.../tm-figure-x.tex")."""
    text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else output
    temporary_copy = re.compile(r"\S*" + re.escape(log.stem) + r"\.tex")
    return [temporary_copy.sub(lambda _match: str(source), line) for line in relevant_log_lines(text)]


def _print_error(error: TexFigureError) -> None:
    print(error.text, file=sys.stderr)
    for line in error.log_lines:
        print(line, file=sys.stderr)
