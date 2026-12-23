"""`sync`: two-way sync between an exam `.docx` and its `.md`.

`build` keeps a baseline of each result in `.testmation/baseline/`: the `.md` it built
from (`<name>.md`), the Pandoc AST of the `.docx` it wrote, read back with `docx+styles`
(`<name>.ast.json`), and a record (`<name>.json`) with the hashes of both files, of the images
of the `.md`, and of the images inside the `.docx` (`docx_media`).

How a sync works:

- Word -> `.md`. The baseline AST and the AST of the `.docx` now on disk are cut into units,
  one per Word paragraph (a table is one unit), and compared unit by unit after removing what
  Word changes on a plain save: image file names (images are compared by the hash
  of their bytes; their size and alt text count), table column widths, how Word re-spells
  a formula (formulas are compared by the symbols they show, `formula_key`), the
  `First Paragraph`/`Body Text` paragraph styles. Code lines
  are compared by their text in document.xml, leading spaces included. The baseline `.md` is
  cut into source blocks (runs of lines between blank lines; a caption stays with its
  table); each block's units are known by reading the blocks with Pandoc and the same
  transform `build` applies, so every baseline unit has its lines in the `.md`. Only the
  blocks holding a changed, added or removed unit are written again; every other character
  of the `.md` stays as it was, a paragraph Word added at the end of a question goes with
  that question, and in a pipe table only the rows Word changed are written again (a grid
  table, or a cell with several paragraphs, cannot hold Word's edit: nothing is written and
  the table is named). In a block written again, a formula, image or footnote Word did not
  touch takes back its original spelling in the `.md` (`\\dfrac`, `2{,}5`, `\\mathrm{..}`, the
  image path, `[^1]`); text is written so that tags such as `[[..]]`, `[HDG]`, `[DIV][FIX]`
  never gain a backslash. A footnote edited in Word is written into its definition
  (`[^1]:..`), whose lines are the only ones written again outside the changed blocks; one
  whose every reference Word removed loses its definition. A footnote edit the one
  definition cannot hold (several references share it) stops the sync before anything is
  written, and so does any result that would leave a note without its definition. A
  formula typed or changed in Word is written in the `.md`'s spelling
  (`word_formula_spelling`: `\\sin`, `2{,}5`) with the replacements of math.py applied
  (`supported_spelling`); what has no supported spelling is kept and its
  question (or, outside a question, its line) is named in report.md.
- `.md` -> Word: `build` writes the `.docx` again.
- The same question changed in Word and in the `.md`: nothing is written and the questions
  are reported (a conflict); a number used in several parts (Azota) is named with its line.
- After the main set, a second platform's set made with `convert` is converted again
  with the options it was made with and built, when the main set changed; one edited by
  hand (its `.md`, or its `.docx` in Word) is reported and left alone. The new `.md` of
  the main set and of every second set are made in memory first, and a problem with any of
  them stops the sync before a file is written (all or nothing).

After a sync that changed anything `build` runs, which refreshes the baseline, so a second
sync changes nothing. `unsynced_word_edits` (for a `.md`) and `docx_differs_from_baseline`
(for a `.docx` and its record) are the shared test for Word edits not synced yet: `build`
stops on them with exit 7 and `check` reports TM-031; `export-md` and `testywhere build`
(later tasks) are meant to call the same function.
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from testmation.exam import front_matter
from testmation.exam import math as math_syntax
from testmation.exam import platforms, project
from testmation.cli import ExitCode
from testmation.i18n import message

DOCX_READ_FORMAT = "docx+styles"
MD_READ_FORMAT = "markdown-fancy_lists-implicit_figures-smart-raw_html"  # the reader of `build`
PANDOC_TIMEOUT_SECONDS = 600
BASELINE_DIR = "baseline"
REPORT_NAME = "report.md"
NEW_IMAGE_PREFIX = "word_"

# Paragraph styles that the .md expresses; every other style is plain text for the .md.
_TM_STYLES = frozenset({"TM Center", "TM Right", "TM Code"})
# Splits the baseline.md into its source blocks when it is read in one Pandoc run.
_BOUNDARY = "TMSYNCBOUNDARY7F3A"
_HASH_KEYS = ("docx_sha256", "pending_docx_sha256", "synced_docx_sha256")
# Word saves `\sin x` as a function that Pandoc reads back as `sin x`.
_FUNCTION_NAMES = (
    "arccos", "arcsin", "arctan", "arg", "cos", "cosh", "cot", "coth", "csc", "deg", "det", "dim",
    "exp", "gcd", "hom", "inf", "ker", "lg", "lim", "liminf", "limsup", "ln", "log", "max", "min",
    "Pr", "sec", "sin", "sinh", "sup", "tan", "tanh",
)
_CONTAINERS = {"Strong": "**", "Emph": "*", "Strikeout": "~~", "Superscript": "^", "Subscript": "~"}

_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
_DIV_OPEN_RE = re.compile(r"^ {0,3}:{3,}[ \t]*\S")
_DIV_CLOSE_RE = re.compile(r"^ {0,3}:{3,}[ \t]*$")
_IMAGE_RE = re.compile(r"!\[[^\]\n]*\]\((?:[^()\n]|\([^()\n]*\))*\)(?:\{[^}\n]*\})?")


class SyncError(Exception):
    """Expected failure of `sync`, carrying localized text and an exit code."""

    def __init__(self, text: str, exit_code: int = ExitCode.ERROR) -> None:
        super().__init__(text)
        self.message = text
        self.exit_code = exit_code


# --- hashes and files ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            while chunk := handle.read(65536):
                digest.update(chunk)
    except OSError as error:
        raise SyncError(message("sync.error.io", path=str(path), reason=error.strerror or str(error))) from error
    return digest.hexdigest()


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise SyncError(message("sync.error.io", path=str(path), reason=error.strerror or str(error))) from error


def _read_text(path: Path) -> str:
    try:
        return _read_bytes(path).decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise SyncError(message("sync.error.not_utf8", path=str(path))) from error


def _write_bytes_atomic(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp_name, path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp_name)
            raise
    except OSError as error:
        raise SyncError(message("sync.error.io", path=str(path), reason=error.strerror or str(error))) from error


def docx_media_hashes(docx: Path) -> dict[str, str]:
    """sha256 of every image inside `docx`, keyed by the target Pandoc gives it (`media/x.png`)."""
    try:
        with zipfile.ZipFile(docx) as archive:
            return {
                name[len("word/") :]: sha256_bytes(archive.read(name))
                for name in archive.namelist()
                if name.startswith("word/media/")
            }
    except (zipfile.BadZipFile, OSError) as error:
        raise SyncError(message("sync.error.unreadable_docx", path=str(docx), details=str(error))) from error


# --- Pandoc -------------------------------------------------------------------------------------


def _pandoc(args: list[str], *, stdin: str | None = None) -> str:
    import pypandoc

    try:
        proc = subprocess.run(
            [pypandoc.get_pandoc_path(), *args],
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=PANDOC_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise SyncError(message("sync.error.pandoc", details=f"timeout {PANDOC_TIMEOUT_SECONDS} s")) from error
    if proc.returncode != 0:
        raise SyncError(message("sync.error.pandoc", details=proc.stderr.strip() or f"exit {proc.returncode}"))
    return proc.stdout


def read_docx_ast(docx: Path) -> dict[str, object]:
    """The Pandoc AST of `docx`, read the way `build` reads its own result (`docx+styles`)."""
    try:
        return json.loads(_pandoc([str(docx), "-f", DOCX_READ_FORMAT, "-t", "json"]))
    except SyncError as error:
        raise SyncError(message("sync.error.unreadable_docx", path=str(docx), details=error.message)) from error


# --- the baseline -------------------------------------------------------------------------------


@dataclass
class Baseline:
    """What `build` kept of one result in `.testmation/baseline/`."""

    record_path: Path
    record: dict[str, object]

    @property
    def md_path(self) -> Path:
        return self.record_path.with_name(self.record_path.name[: -len(".json")] + ".md")

    @property
    def ast_path(self) -> Path:
        return self.record_path.with_name(self.record_path.name[: -len(".json")] + ".ast.json")

    def vouched_hashes(self) -> set[str]:
        """Hashes of .docx files whose content is known: what build wrote (or was writing when
        it was cut off), and a Word-edited file whose edits sync already put into the .md."""
        return {value for key in _HASH_KEYS if isinstance(value := self.record.get(key), str) and value}

    def media(self) -> dict[str, str] | None:
        media = self.record.get("docx_media")
        return media if isinstance(media, dict) else None

    def code(self) -> list[str]:
        """The `TM Code` lines `build` wrote, spaces kept: the code lines of the baseline.md
        after build's transform (Pandoc's reading of the .docx drops leading spaces)."""
        from testmation.exam import build

        ast = json.loads(_pandoc(["-f", MD_READ_FORMAT, "-t", "json"], stdin=_read_text(self.md_path)))
        units = flatten(build._transform_blocks(ast.get("blocks", [])))
        return [_plain_text(unit.block.get("c")) for unit in units if unit.style == "TM Code"]

    def ast(self) -> dict[str, object]:
        try:
            data = json.loads(_read_text(self.ast_path))
        except ValueError as error:
            raise SyncError(message("sync.error.invalid_baseline", path=str(self.ast_path))) from error
        if not isinstance(data, dict) or not isinstance(data.get("blocks"), list):
            raise SyncError(message("sync.error.invalid_baseline", path=str(self.ast_path)))
        return data


def read_baseline(record_path: Path) -> Baseline:
    try:
        record = json.loads(_read_text(record_path))
    except ValueError as error:
        raise SyncError(message("sync.error.invalid_baseline", path=str(record_path))) from error
    if not isinstance(record, dict):
        raise SyncError(message("sync.error.invalid_baseline", path=str(record_path)))
    return Baseline(record_path, record)


def record_path_of(exam_dir: Path, stem: str) -> Path:
    return exam_dir / project.MARKER_DIR / BASELINE_DIR / f"{stem}.json"


def _docx_of(md_path: Path, exam_dir: Path, baseline: Baseline | None) -> Path:
    recorded = baseline.record.get("docx") if baseline is not None else None
    if isinstance(recorded, str) and recorded:
        docx = Path(recorded)
        return docx if docx.is_absolute() else exam_dir / docx
    return md_path.with_suffix(".docx")


# --- the shared test: unsynced Word edits -------------------------------------------------------


def unsynced_word_edits(md_path: Path) -> bool:
    """True when the `.docx` twin of the exam `.md` at `md_path` holds edits, made in Word or
    elsewhere, that are not in the `.md` yet: commands that work from the `.md` stop with exit
    7 and the agent runs `sync` first.

    Only content counts: a `.docx` that Word opened and saved without an edit is not edited. False when there is no `.docx`, or no baseline to compare it with (outside an
    exam folder, never built). Raises SyncError when the baseline or the `.docx` is unreadable.
    """
    md_path = Path(os.path.abspath(md_path))
    exam_dir = project.find_project(md_path)
    if exam_dir is None:
        return False
    record_path = record_path_of(exam_dir, md_path.stem)
    if not record_path.is_file():
        return False
    docx = _docx_of(md_path, exam_dir, read_baseline(record_path))
    if not docx.is_file():
        return False
    return docx_differs_from_baseline(docx, record_path)


def docx_differs_from_baseline(docx: Path, record_path: Path) -> bool:
    """True when the content of `docx` differs from the baseline whose record is `record_path`."""
    baseline = read_baseline(record_path)
    if sha256_file(docx) in baseline.vouched_hashes():
        return False
    base_units, current_units, _ = _compared_units(baseline, docx)
    return [unit.key for unit in base_units] != [unit.key for unit in current_units]


@dataclass
class Media:
    """Image hashes (target -> sha256) of the baseline.docx and of the one on disk; None for
    both when the record predates them (images are then compared by position)."""

    base: dict[str, str] | None
    current: dict[str, str] | None


def _compared_units(baseline: Baseline, docx: Path) -> tuple[list[Unit], list[Unit], Media]:
    """The units of the baseline and of `docx`, made comparable: image hashes are used only
    when the record holds them for the baseline too, and the raw text of code lines only
    when the baseline's code lines are known."""
    media = Media(baseline.media(), docx_media_hashes(docx) if baseline.media() is not None else None)
    ast = baseline.ast()
    base_code_units = [unit for unit in flatten(ast.get("blocks", [])) if unit.style == "TM Code"]  # type: ignore[arg-type]
    code = baseline.code() if base_code_units else []
    known = len(code) == len(base_code_units)
    base_units = units_of(ast, media.base, code if known else None)
    current_units = units_of(read_docx_ast(docx), media.current, docx_code_lines(docx) if known else None)
    return base_units, current_units, media


_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_code_lines(docx: Path) -> list[str]:
    """The text of every `TM Code` paragraph of `docx` as document.xml holds it, leading
    spaces included (Pandoc's reader drops them, and they matter in code)."""
    from xml.etree import ElementTree

    try:
        with zipfile.ZipFile(docx) as archive:
            document = ElementTree.fromstring(archive.read("word/document.xml"))
            styles = ElementTree.fromstring(archive.read("word/styles.xml")) if "word/styles.xml" in archive.namelist() else None
    except (zipfile.BadZipFile, KeyError, OSError, ElementTree.ParseError) as error:
        raise SyncError(message("sync.error.unreadable_docx", path=str(docx), details=str(error))) from error
    style_ids = {"TMCode"}
    for style in styles.iter(f"{_W_NS}style") if styles is not None else []:
        name = style.find(f"{_W_NS}name")
        if name is not None and name.get(f"{_W_NS}val") == "TM Code":
            style_ids.add(style.get(f"{_W_NS}styleId", ""))
    body = document.find(f"{_W_NS}body")
    lines: list[str] = []
    for paragraph in body.findall(f"{_W_NS}p") if body is not None else []:
        style = paragraph.find(f"{_W_NS}pPr/{_W_NS}pStyle")
        if style is None or style.get(f"{_W_NS}val") not in style_ids:
            continue
        parts = []
        for node in paragraph.iter():
            if node.tag == f"{_W_NS}t":
                parts.append(node.text or "")
            elif node.tag == f"{_W_NS}tab":
                parts.append("\t")
        text = "".join(parts).replace("\u200b", "")
        if text.strip():
            lines.append(text)
    return lines


# --- units: one per Word paragraph --------------------------------------------------------------


@dataclass
class Unit:
    """One paragraph (or table) of the exam as Word holds it."""

    style: str  # "TM Center", "TM Right", "TM Code", or "" for every other paragraph style
    block: dict[str, object]
    key: str = ""  # what is compared: the content without what a plain Word save changes
    raw: str | None = None  # a TM Code line: its text as document.xml holds it, spaces kept


def _custom_style(attr: object) -> str:
    if isinstance(attr, list) and len(attr) >= 3 and isinstance(attr[2], list):
        for pair in attr[2]:
            if isinstance(pair, list) and len(pair) == 2 and pair[0] == "custom-style":
                return str(pair[1])
    return ""


def _is_empty_inlines(inlines: object) -> bool:
    if not isinstance(inlines, list):
        return True
    for node in inlines:
        tag = node.get("t") if isinstance(node, dict) else None
        if tag in ("Space", "SoftBreak", "LineBreak"):
            continue
        if tag == "Str" and not str(node.get("c", "")).replace("\u200b", "").strip():
            continue
        return False
    return True


def flatten(blocks: list[dict[str, object]], style: str = "") -> list[Unit]:
    """The paragraphs of `blocks` in order: Divs are opened, empty paragraphs dropped."""
    units: list[Unit] = []
    for block in blocks:
        tag = block.get("t")
        content = block.get("c")
        if tag == "Div" and isinstance(content, list) and len(content) >= 2:
            div_style = _custom_style(content[0])
            units.extend(flatten(content[1], div_style if div_style in _TM_STYLES else style))
        elif tag == "Null":
            continue
        elif tag in ("Para", "Plain") and _is_empty_inlines(content):
            continue
        else:
            units.append(Unit(style, block))
    return units


def units_of(ast: dict[str, object], media: dict[str, str] | None, code: list[str] | None = None) -> list[Unit]:
    """The units of a .docx AST, each with its comparison key. `media` maps image targets to
    the hash of their bytes; None compares images by position only. `code` is the raw text
    of the `TM Code` lines (docx_code_lines); with it, code lines compare spaces too."""
    units = flatten(ast.get("blocks", []))  # type: ignore[arg-type]
    code_units = [unit for unit in units if unit.style == "TM Code"]
    if code is not None and len(code) == len(code_units):
        for unit, line in zip(code_units, code, strict=True):
            unit.raw = line.rstrip()
    for unit in units:
        content = ["code", unit.raw] if unit.raw is not None else _norm_block(unit.block, media)
        unit.key = json.dumps([unit.style, content], ensure_ascii=False, sort_keys=True)
    return units


# --- comparing formulas -------------------------------------------------------------------------
#
# Word rewrites a formula it saves even when nobody edited it, so the TeX Pandoc reads back
# is spelled differently: a font run is regrouped (`t \in \mathbb{R})` comes back as
# `t\mathbb{\in R)}`), `\;` becomes `\mspace{6mu}`, braces move, `\sin` becomes `sin`, a
# `cases` block is `\left\{\begin{matrix}..\end{matrix}\right.`. So formulas are compared by
# what they show, not by their spelling: the symbols in order, where
#   - spacing, grouping braces, `\left`/`\right`/`\big` and an invisible `.` delimiter are dropped,
#     and spellings of one glyph are one symbol (`\le`/`\leq`, `\dfrac`/`\frac`, `cases`/`\{`+matrix);
#   - a font changes only letters and digits (the glyphs that have a bold or double-struck
#     form): `\mathbb{\in R)}` is `\in`, R in double-struck, `)`; upright and italic count as one;
#   - the parts of a fraction, root, accent and script stay apart, so moving a symbol between
#     them (`\frac{ab}{c}` / `\frac{a}{bc}`, `x^2y` / `x^{2y}`) is an edit.
# Every other difference of a symbol, number or operator is an edit (the rule is conservative).

_TEX_TOKEN_RE = re.compile(r"\\[A-Za-z]+\*?|\\.|\s+|.", re.DOTALL)
_TEX_SPACES = frozenset({
    "\\,", "\\;", "\\:", "\\!", "\\ ", "\\>", "~", "\\quad", "\\qquad", "\\enspace", "\\thinspace",
    "\\medspace", "\\thickspace", "\\negthinspace", "\\negmedspace", "\\negthickspace", "\\hfill",
    "\\displaystyle", "\\textstyle", "\\scriptstyle", "\\scriptscriptstyle", "\\limits", "\\nolimits",
})
_TEX_SKIP_ARGUMENT = frozenset({"\\mspace", "\\hspace", "\\hspace*", "\\vspace", "\\phantom", "\\hphantom", "\\vphantom"})
_TEX_SIZED = frozenset({
    "\\left", "\\right", "\\middle", "\\big", "\\Big", "\\bigg", "\\Bigg", "\\bigl", "\\bigr", "\\Bigl",
    "\\Bigr", "\\biggl", "\\biggr", "\\Biggl", "\\Biggr", "\\bigm", "\\Bigm",
})
_TEX_SAME_GLYPH = {
    "\\le": "\\leq", "\\ge": "\\geq", "\\ne": "\\neq", "\\to": "\\rightarrow", "\\gets": "\\leftarrow",
    "\\lbrace": "\\{", "\\rbrace": "\\}", "\\vert": "|", "\\lvert": "|", "\\rvert": "|", "\\Vert": "\\|",
    "\\lVert": "\\|", "\\rVert": "\\|", "\\land": "\\wedge", "\\lor": "\\vee", "\\lnot": "\\neg",
    "\\dfrac": "\\frac", "\\tfrac": "\\frac", "\\cfrac": "\\frac", "\\dbinom": "\\binom", "\\tbinom": "\\binom",
}
_TEX_TWO_ARGUMENTS = frozenset({"\\frac", "\\binom", "\\overset", "\\underset", "\\stackrel"})
_TEX_ONE_ARGUMENT = frozenset({
    "\\vec", "\\hat", "\\widehat", "\\bar", "\\overline", "\\underline", "\\tilde", "\\widetilde", "\\dot",
    "\\ddot", "\\check", "\\breve", "\\acute", "\\grave", "\\mathring", "\\overrightarrow", "\\overleftarrow",
    "\\overleftrightarrow", "\\overbrace", "\\underbrace", "\\boxed", "\\cancel",
})
# Fonts that change how a letter or digit looks; the plain ones (upright, italic, text) do not count.
_TEX_FONTS = {
    "\\mathbb": "bb", "\\mathbf": "bf", "\\boldsymbol": "bf", "\\bm": "bf", "\\textbf": "bf",
    "\\mathcal": "cal", "\\mathscr": "scr", "\\mathfrak": "frak", "\\mathsf": "sf", "\\textsf": "sf",
    "\\mathtt": "tt", "\\texttt": "tt",
}
_TEX_PLAIN_FONTS = frozenset({
    "\\mathrm", "\\mathit", "\\mathnormal", "\\mathup", "\\text", "\\textrm", "\\textit", "\\textup",
    "\\textnormal", "\\mbox", "\\operatorname", "\\operatorname*", "\\mathop", "\\mathrel", "\\mathbin", "\\mathord",
})
_TEX_GREEK = frozenset(
    "alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi "
    "rho varrho sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma "
    "Upsilon Phi Psi Omega partial nabla".split()
)
# Environments that are a matrix between delimiters: (opening, closing).
_TEX_MATRICES = {
    "matrix": ("", ""), "smallmatrix": ("", ""), "array": ("", ""), "pmatrix": ("(", ")"), "bmatrix": ("[", "]"),
    "Bmatrix": ("\\{", "\\}"), "vmatrix": ("|", "|"), "Vmatrix": ("\\|", "\\|"), "cases": ("\\{", ""),
    "dcases": ("\\{", ""), "rcases": ("", "\\}"),
}


class _FormulaReader:
    """Reads TeX into the symbols it shows (see the comment above)."""

    def __init__(self, tex: str) -> None:
        self.tokens = [token for token in _TEX_TOKEN_RE.findall(tex) if not token.isspace()]
        self.position = 0

    def _next(self) -> str | None:
        if self.position >= len(self.tokens):
            return None
        token = self.tokens[self.position]
        self.position += 1
        return token

    def sequence(self, font: str, closing: str | None = None) -> list[str]:
        symbols: list[str] = []
        while self.position < len(self.tokens):
            if self.tokens[self.position] == closing:
                self.position += 1
                break
            symbols.extend(self.atom(font))
        return symbols

    def _argument(self, font: str) -> list[str]:
        return ["{", *self.atom(font), "}"]

    def _raw_group(self) -> str:
        """The text of the `{..}` group that follows, braces balanced (an environment name,
        a width); "" when no group follows."""
        if self.position >= len(self.tokens) or self.tokens[self.position] != "{":
            return ""
        self.position += 1
        depth, parts = 1, []
        while (token := self._next()) is not None:
            depth += {"{": 1, "}": -1}.get(token, 0)
            if depth == 0:
                break
            parts.append(token)
        return "".join(parts)

    def atom(self, font: str) -> list[str]:
        """The symbols of the next atom: one symbol, a group, or a command with its arguments."""
        token = self._next()
        if token is None:
            return []
        token = _TEX_SAME_GLYPH.get(token, token)
        if token == "{":
            return self.sequence(font, "}")
        if token in ("^", "_"):
            return [token, *self._argument(font)]
        if token in _TEX_SPACES:
            return []
        if token in _TEX_SKIP_ARGUMENT:
            self._raw_group()
            return []
        if token in _TEX_SIZED:
            delimiter = self._next()
            delimiter = _TEX_SAME_GLYPH.get(delimiter, delimiter) if delimiter is not None else None
            return [] if delimiter in (None, ".") else [delimiter]
        if token in _TEX_FONTS:
            return self.atom(_TEX_FONTS[token])
        if token in _TEX_PLAIN_FONTS:
            return self.atom("")
        if token in _TEX_TWO_ARGUMENTS:
            return [token, *self._argument(font), *self._argument(font)]
        if token == "\\sqrt":
            index: list[str] = []
            if self.position < len(self.tokens) and self.tokens[self.position] == "[":
                self.position += 1
                index = ["[", *self.sequence(font, "]"), "]"]
            return [token, *index, *self._argument(font)]
        if token in _TEX_ONE_ARGUMENT:
            return [token, *self._argument(font)]
        if token in ("\\begin", "\\end"):
            return self._environment(token)
        if token[1:] in _FUNCTION_NAMES:
            return list(token[1:])  # `\sin` shows the letters Word keeps as `sin`
        takes_font = token.isalnum() or token[1:] in _TEX_GREEK
        return [f"{token}@{font}" if font and takes_font else token]

    def _environment(self, command: str) -> list[str]:
        name = self._raw_group()
        if command == "\\begin" and name == "array":
            self._raw_group()  # the column spec
        if name not in _TEX_MATRICES:
            return [f"{command}{{{name}}}"]
        opening, closing = _TEX_MATRICES[name]
        if command == "\\begin":
            return [*([opening] if opening else []), "\\begin{matrix}"]
        return ["\\end{matrix}", *([closing] if closing else [])]


def formula_key(tex: str) -> str:
    """What a formula shows, for comparing it with another (see the comment above)."""
    symbols = _FormulaReader(tex).sequence("")
    # A row break before the end of a matrix starts no row.
    kept = [
        symbol
        for at, symbol in enumerate(symbols)
        if not (symbol == "\\\\" and at + 1 < len(symbols) and symbols[at + 1].startswith("\\end{"))
    ]
    return " ".join(kept)


def _norm_block(block: dict[str, object], media: dict[str, str] | None) -> object:
    tag = block.get("t")
    content = block.get("c")
    if tag in ("Para", "Plain"):
        return ["P", _norm_inlines(content, media)]
    if tag == "Header" and isinstance(content, list):
        return ["H", content[0], _norm_inlines(content[2], media)]
    if tag == "Table" and isinstance(content, list):
        return ["T", _norm_table(content, media)]
    if tag == "CodeBlock" and isinstance(content, list):
        return ["C", content[1]]
    if tag == "LineBlock" and isinstance(content, list):
        return ["L", [_norm_inlines(line, media) for line in content]]
    return [tag, content]


def _table_rows(content: list[object]) -> list[list[list[object]]]:
    """Every row of a Pandoc table (head, bodies, foot), each a list of cells."""
    rows: list[list[list[object]]] = []

    def add(row_list: object) -> None:
        if isinstance(row_list, list):
            for row in row_list:
                if isinstance(row, list) and len(row) >= 2 and isinstance(row[1], list):
                    rows.append(row[1])

    head, bodies, foot = content[3], content[4], content[5]
    if isinstance(head, list) and len(head) >= 2:
        add(head[1])
    if isinstance(bodies, list):
        for body in bodies:
            if isinstance(body, list) and len(body) >= 4:
                add(body[2])
                add(body[3])
    if isinstance(foot, list) and len(foot) >= 2:
        add(foot[1])
    return rows


def _table_head_size(content: list[object]) -> int:
    head = content[3]
    return len(head[1]) if isinstance(head, list) and len(head) >= 2 and isinstance(head[1], list) else 0


def _norm_aligns(content: list[object]) -> list[object]:
    return [spec[0].get("t") for spec in content[2] if isinstance(spec, list) and spec and isinstance(spec[0], dict)]  # type: ignore[union-attr]


def _norm_row(row: list[list[object]], media: dict[str, str] | None) -> list[object]:
    return [[cell[2], cell[3], [_norm_block(unit.block, media) for unit in flatten(cell[4])]] for cell in row]  # type: ignore[arg-type]


def _norm_caption(content: list[object], media: dict[str, str] | None) -> list[object]:
    caption = content[1]
    blocks = caption[1] if isinstance(caption, list) and len(caption) >= 2 and isinstance(caption[1], list) else []
    return [_norm_block(unit.block, media) for unit in flatten(blocks)]


def _norm_table(content: list[object], media: dict[str, str] | None) -> object:
    rows = [_norm_row(row, media) for row in _table_rows(content)]
    return [_norm_aligns(content), _table_head_size(content), rows, _norm_caption(content, media)]


def _norm_inlines(inlines: object, media: dict[str, str] | None) -> list[object]:
    items: list[object] = []
    for node in inlines if isinstance(inlines, list) else []:
        items.extend(_norm_inline(node, media))
    return _merge(items)


def _norm_inline(node: dict[str, object], media: dict[str, str] | None) -> list[object]:
    tag = node.get("t")
    content = node.get("c")
    if tag == "Str":
        text = str(content).replace("\u200b", "")
        return [text] if text else []
    if tag in ("Space", "SoftBreak"):
        return [" "]
    if tag == "LineBreak":
        return [["br"]]
    if tag == "Math" and isinstance(content, list):
        return [["math", content[0].get("t"), formula_key(str(content[1]))]]
    if tag == "Image" and isinstance(content, list):
        target = content[2][0]
        identity = "?" if media is None else media.get(target, target)
        return [["image", identity, image_size(content[0]), _norm_inlines(content[1], media)]]
    if tag == "Note" and isinstance(content, list):
        return [["Note", [_norm_block(unit.block, media) for unit in flatten(content)]]]
    if tag == "Code" and isinstance(content, list):
        return [["code", content[1]]]
    if tag == "Span" and isinstance(content, list):
        attr = content[0]
        if _custom_style(attr) == "Verbatim Char":
            return [["code", _plain_text(content[1])]]
        if isinstance(attr, list) and "underline" in attr[1]:
            return [["Underline", _norm_inlines(content[1], media)]]
        return [item for child in content[1] for item in _norm_inline(child, media)]
    if tag in _CONTAINERS or tag in ("Underline", "SmallCaps"):
        return [[tag, _norm_inlines(content, media)]]
    if tag == "Quoted" and isinstance(content, list):
        return [["Quoted", content[0].get("t"), _norm_inlines(content[1], media)]]
    if tag == "Link" and isinstance(content, list):
        return [["Link", _norm_inlines(content[1], media), content[2][0]]]
    if tag == "Cite" and isinstance(content, list):
        return [item for child in content[1] for item in _norm_inline(child, media)]
    return [[tag, content]]


def image_size(attr: object) -> list[float | None]:
    """Width and height of an image in inches, rounded so that Word's rounding to whole
    EMUs on a save does not count as an edit."""
    pairs = dict(pair for pair in attr[2] if isinstance(pair, list) and len(pair) == 2) if isinstance(attr, list) and len(attr) >= 3 else {}
    size: list[float | None] = []
    for name in ("width", "height"):
        found = re.fullmatch(r"([0-9.]+)in", str(pairs.get(name, "")))
        size.append(round(float(found.group(1)), 2) if found else None)
    return size


def _merge(items: list[object]) -> list[object]:
    """Join neighbouring text, collapse spaces, move spaces out of containers, merge
    neighbouring containers of one kind: Word splits and joins runs freely."""
    merged: list[object] = []
    for item in items:
        if isinstance(item, list) and item and item[0] in (*_CONTAINERS, "Underline", "SmallCaps"):
            children = item[1]
            leading = bool(children) and isinstance(children[0], str) and children[0].startswith(" ")
            trailing = bool(children) and isinstance(children[-1], str) and children[-1].endswith(" ")
            if leading:
                children = [children[0].lstrip(" "), *children[1:]] if children[0].strip(" ") else children[1:]
            if trailing and children:
                children = [*children[:-1], children[-1].rstrip(" ")] if children[-1].strip(" ") else children[:-1]
            if leading:
                _append_text(merged, " ")
            if children:
                previous = merged[-1] if merged else None
                if isinstance(previous, list) and previous and previous[0] == item[0]:
                    merged[-1] = [item[0], _merge([*previous[1], *children])]
                else:
                    merged.append([item[0], children])
            if trailing:
                _append_text(merged, " ")
        elif isinstance(item, str):
            _append_text(merged, item)
        else:
            merged.append(item)
    if merged and isinstance(merged[0], str):
        merged[0] = merged[0].lstrip(" ")
    if merged and isinstance(merged[-1], str):
        merged[-1] = merged[-1].rstrip(" ")
    return [item for item in merged if item != ""]


def _append_text(merged: list[object], text: str) -> None:
    if merged and isinstance(merged[-1], str):
        merged[-1] = re.sub(r" {2,}", " ", merged[-1] + text)
    else:
        merged.append(re.sub(r" {2,}", " ", text))


def _plain_text(inlines: object) -> str:
    parts: list[str] = []
    for node in inlines if isinstance(inlines, list) else []:
        tag = node.get("t")
        content = node.get("c")
        if tag == "Str":
            parts.append(str(content).replace("\u200b", ""))
        elif tag in ("Space", "SoftBreak", "LineBreak"):
            parts.append(" ")
        elif tag == "Code" and isinstance(content, list):
            parts.append(str(content[1]))
        elif tag == "Math" and isinstance(content, list):
            parts.append(str(content[1]))
        elif tag in ("Span", "Quoted", "Cite", "Link") and isinstance(content, list):
            parts.append(_plain_text(content[1]))
        elif isinstance(content, list):
            parts.append(_plain_text(content))
    return "".join(parts)


def walk_inlines(block: dict[str, object]) -> Iterator[dict[str, object]]:
    """Every inline of a unit's block in tree order: table cells row by row, then the
    caption; a note's inlines follow the note."""
    tag = block.get("t")
    content = block.get("c")
    if tag in ("Para", "Plain"):
        yield from _walk(content)
    elif tag == "Header" and isinstance(content, list):
        yield from _walk(content[2])
    elif tag == "LineBlock" and isinstance(content, list):
        for line in content:
            yield from _walk(line)
    elif tag == "Table" and isinstance(content, list):
        for row in _table_rows(content):
            for cell in row:
                for unit in flatten(cell[4]):
                    yield from walk_inlines(unit.block)
        caption = content[1]
        if isinstance(caption, list) and len(caption) >= 2 and isinstance(caption[1], list):
            for unit in flatten(caption[1]):
                yield from walk_inlines(unit.block)


def _walk(inlines: object) -> Iterator[dict[str, object]]:
    for node in inlines if isinstance(inlines, list) else []:
        yield node
        tag = node.get("t")
        content = node.get("c")
        if tag in ("Span", "Quoted", "Cite", "Link", "Image") and isinstance(content, list):
            yield from _walk(content[1])
        elif tag in _CONTAINERS or tag in ("Underline", "SmallCaps"):
            yield from _walk(content)
        elif tag == "Note" and isinstance(content, list):
            for unit in flatten(content):
                yield from walk_inlines(unit.block)


# --- the baseline.md: source blocks and their units ---------------------------------------------


@dataclass
class Chunk:
    """A source block of the .md: lines [start, end) (0-based) and the units it gives."""

    start: int
    end: int
    first_unit: int = 0
    unit_count: int = 0
    formulas: list[tuple[str, str]] = field(default_factory=list)  # (formula_key, as written)
    images: list[tuple[str, str, dict[str, object]]] = field(default_factory=list)  # (identity, as written, node)
    notes: list[tuple[str, str]] = field(default_factory=list)  # (key of the note, its reference `[^1]`)
    code_lines: list[str] | None = None  # a fenced code block: its non-blank lines
    fence: str = ""  # a fenced code block: its opening line
    metadata: bool = False  # the metadata block at the top: no unit, but an anchor for insertions


def _is_blank(line: str) -> bool:
    return not line.strip(" \t")


def split_chunks(lines: list[str]) -> list[Chunk]:
    """Runs of non-blank lines; a fenced code block or a `:::` block stays whole. The metadata
    block is a chunk of its own, even with no blank line after it, so that a Word edit of the
    first paragraph never rewrites it."""
    chunks: list[Chunk] = []
    index = 0
    end = front_matter.block_end(lines)
    if end is not None:
        chunks.append(Chunk(0, end + 1, metadata=True))
        index = end + 1
    while index < len(lines):
        if _is_blank(lines[index]):
            index += 1
            continue
        start = index
        fence = ""
        div_depth = 0
        while index < len(lines):
            line = lines[index]
            if fence:
                closing = _FENCE_CLOSE_RE.match(line)
                if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= len(fence):
                    fence = ""
            elif _is_blank(line) and div_depth == 0:
                break
            else:
                opening = _FENCE_OPEN_RE.match(line)
                if opening and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
                    fence = opening.group(1)
                elif _DIV_OPEN_RE.match(line):
                    div_depth += 1
                elif _DIV_CLOSE_RE.match(line) and div_depth:
                    div_depth -= 1
            index += 1
        chunks.append(Chunk(start, index))
    return _join_captions(lines, chunks)


_CAPTION_RE = re.compile(r"^ {0,3}(?:Table)?:\s")


def _is_table_line(line: str) -> bool:
    return line.lstrip().startswith(("|", "+"))


def _join_captions(lines: list[str], chunks: list[Chunk]) -> list[Chunk]:
    """A table caption written a blank line away from its table belongs to the table's block:
    Pandoc reads them as one table."""
    joined: list[Chunk] = []
    for chunk in chunks:
        previous = joined[-1] if joined else None
        if previous is not None and (
            _continues_note(lines, previous, chunk)
            or (_CAPTION_RE.match(lines[chunk.start]) and _is_table_line(lines[previous.end - 1]))
            or (_is_table_line(lines[chunk.start]) and _CAPTION_RE.match(lines[previous.start]) and not any(
                _is_table_line(line) for line in lines[previous.start : previous.end]
            ))
        ):
            joined[-1] = Chunk(previous.start, chunk.end)
            continue
        joined.append(chunk)
    return joined


def _continues_note(lines: list[str], previous: Chunk, chunk: Chunk) -> bool:
    """An indented block after a footnote definition is a later paragraph of that note."""
    return bool(_NOTE_DEF_RE.match(lines[previous.start])) and lines[chunk.start].startswith(("    ", "\t"))


def _chunk_units(lines: list[str], chunks: list[Chunk], md_path: Path) -> list[list[Unit]]:
    """The units `build` makes of each source block: the blocks are read in one Pandoc run,
    separated by a boundary paragraph, and given the transform of `build`."""
    from testmation.exam import build

    if not chunks:
        return []
    pieces = ["\n".join(lines[chunk.start : chunk.end]) for chunk in chunks]
    joined = f"\n\n{_BOUNDARY}\n\n".join(pieces) + "\n"
    ast = json.loads(_pandoc(["-f", MD_READ_FORMAT, "-t", "json"], stdin=joined))
    groups: list[list[dict[str, object]]] = [[]]
    for block in ast.get("blocks", []):
        if block.get("t") == "Para" and block.get("c") == [{"t": "Str", "c": _BOUNDARY}]:
            groups.append([])
        else:
            groups[-1].append(block)
    if len(groups) != len(chunks):
        raise SyncError(message("sync.error.cannot_map", path=str(md_path)))
    return [flatten(build._transform_blocks(group)) for group in groups]


def map_baseline(md_text: str, base_units: list[Unit], media: dict[str, str] | None, md_path: Path) -> list[Chunk]:
    """Cut the baseline.md into source blocks and give each its baseline units, formulas,
    images and code lines (as written in the .md)."""
    lines = md_text.split("\n")
    chunks = split_chunks(lines)
    per_chunk = _chunk_units(lines, chunks, md_path)
    if sum(len(units) for units in per_chunk) != len(base_units):
        raise SyncError(message("sync.error.cannot_map", path=str(md_path)))
    position = 0
    for chunk, units in zip(chunks, per_chunk, strict=True):
        chunk.first_unit = position
        chunk.unit_count = len(units)
        position += len(units)
        text = "\n".join(lines[chunk.start : chunk.end])
        mine = base_units[chunk.first_unit : chunk.first_unit + chunk.unit_count]
        # The block read from the .md and the same block read from the .docx have the same
        # tree, so their formulas, images and notes pair by position in tree order. Text
        # order differs in a grid table, and a note's text is written in another block.
        md_nodes = [node for unit in units for node in walk_inlines(unit.block)]
        docx_nodes = [node for unit in mine for node in walk_inlines(unit.block)]
        chunk.formulas = _pair_formulas(md_nodes, docx_nodes, text)
        chunk.images = _pair_images(md_nodes, docx_nodes, text, media)
        chunk.notes = _pair_notes(md_nodes, docx_nodes, text, media)
        if units and all(unit.style == "TM Code" for unit in units) and _FENCE_OPEN_RE.match(lines[chunk.start]):
            code = [line for line in lines[chunk.start + 1 : chunk.end - 1] if line.strip()]
            if len(code) == len(units):
                chunk.code_lines = code
                chunk.fence = lines[chunk.start]
    return chunks


def _of_kind(nodes: list[dict[str, object]], kind: str) -> list[dict[str, object]]:
    return [node for node in nodes if node.get("t") == kind]


def _pair_formulas(md_nodes: list[dict[str, object]], docx_nodes: list[dict[str, object]], text: str) -> list[tuple[str, str]]:
    """(formula_key of the baseline.docx formula, the formula as the .md writes it)."""
    md_maths, docx_maths = _of_kind(md_nodes, "Math"), _of_kind(docx_nodes, "Math")
    if len(md_maths) != len(docx_maths):
        return []
    written: dict[str, list[str]] = {}
    for formula in math_syntax.iter_formulas(text):
        written.setdefault(formula.tex, []).append(formula.raw)
    pairs = []
    for md_math, docx_math in zip(md_maths, docx_maths, strict=True):
        tex = str(md_math["c"][1]).strip()  # type: ignore[index]
        display = md_math["c"][0].get("t") == "DisplayMath"  # type: ignore[index, union-attr]
        spellings = written.get(tex)
        raw = spellings.pop(0) if spellings else (f"$${tex}$$" if display else f"${tex}$")
        pairs.append((formula_key(str(docx_math["c"][1])), raw))  # type: ignore[index]
    return pairs


def _pair_images(
    md_nodes: list[dict[str, object]], docx_nodes: list[dict[str, object]], text: str, media: dict[str, str] | None
) -> list[tuple[str, str, dict[str, object]]]:
    """(identity of the baseline image, the image as the .md writes it, its baseline node).
    The identity is the hash of its bytes, or "?" for a record without image hashes (then
    images pair by position)."""
    md_images, docx_images = _of_kind(md_nodes, "Image"), _of_kind(docx_nodes, "Image")
    if len(md_images) != len(docx_images):
        return []
    written = _IMAGE_RE.findall(_without_code(text))
    pairs = []
    for md_image, docx_image in zip(md_images, docx_images, strict=True):
        target = str(md_image["c"][2][0])  # type: ignore[index]
        raw = next((spelling for spelling in written if f"]({target}" in spelling or f"](<{target}>" in spelling), None)
        if raw is None:
            return []
        written.remove(raw)
        pairs.append((_image_identity(docx_image, media), raw, docx_image))
    return pairs


# A footnote is defined by `[^1]:` at the start of a block; anywhere else `[^1]` is a reference
# (`hàm số[^1]: tăng` too). `^[..]` is a note written in line.
_NOTE_DEF_RE = re.compile(r"^ {0,3}\[\^([^\]\s]+)\]:")
_NOTE_TOKEN_RE = re.compile(r"\[\^([^\]\s]+)\]|(?<!\\)\^\[")
_FORMULA_RE = re.compile(r"(?<!\\)\$\$.+?(?<!\\)\$\$|(?<!\\)\$[^$\n]+?(?<!\\)\$", re.DOTALL)


def _note_tokens(text: str) -> list[str]:
    """The footnotes `text` writes, in order: the reference (`[^1]`) of a note defined
    elsewhere, "" for a note written in line. Definitions, code and formulas are left out."""
    lines = [_NOTE_DEF_RE.sub(lambda found: " " * len(found.group(0)), line) for line in _without_code(text).split("\n")]
    plain = _FORMULA_RE.sub(lambda found: " " * len(found.group(0)), "\n".join(lines))
    return [f"[^{found.group(1)}]" if found.group(1) else "" for found in _NOTE_TOKEN_RE.finditer(plain)]


def _pair_notes(
    md_nodes: list[dict[str, object]], docx_nodes: list[dict[str, object]], text: str, media: dict[str, str] | None
) -> list[tuple[str, str]]:
    """(key of the baseline note, the reference the .md writes for it: `[^1]`, or "" for a
    note written in line)."""
    md_notes, docx_notes = _of_kind(md_nodes, "Note"), _of_kind(docx_nodes, "Note")
    references = _note_tokens(text)
    if not (len(md_notes) == len(docx_notes) == len(references)):
        return []
    return [(_note_key(note, media), reference) for note, reference in zip(docx_notes, references, strict=True)]


def _note_definitions(lines: list[str], chunks: list[Chunk]) -> dict[str, tuple[int, int]]:
    """Lines [start, end) of each footnote definition (`[^1]:..` and its indented paragraphs)
    written as a block of its own, by label."""
    found: dict[str, tuple[int, int]] = {}
    for chunk in chunks:
        if chunk.unit_count or not _NOTE_DEF_RE.match(lines[chunk.start]):
            continue
        starts = [at for at in range(chunk.start, chunk.end) if _NOTE_DEF_RE.match(lines[at])]
        for at, end in zip(starts, [*starts[1:], chunk.end], strict=True):
            label = _NOTE_DEF_RE.match(lines[at]).group(1)  # type: ignore[union-attr]
            found.setdefault(label, (at, end))
    return found


def _note_problems(text: str) -> set[str]:
    """Labels of the footnotes `text` defines without referring to them (Pandoc warns, so
    `build` fails), or refers to without defining them (Pandoc reads `[^1]` as plain text:
    the note is lost)."""
    defined: set[str] = set()
    kept: list[str] = []
    fence = ""
    for line in text.split("\n"):
        if fence:
            closing = _FENCE_CLOSE_RE.match(line)
            if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= len(fence):
                fence = ""
            kept.append("")
            continue
        opening = _FENCE_OPEN_RE.match(line)
        if opening and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
            fence = opening.group(1)
            kept.append("")
            continue
        definition = _NOTE_DEF_RE.match(line)
        if definition:
            defined.add(definition.group(1))
        kept.append(line)
    used = {token[2:-1] for token in _note_tokens("\n".join(kept)) if token}
    return defined ^ used


def _note_key(note: dict[str, object], media: dict[str, str] | None) -> str:
    content = note.get("c")
    blocks = flatten(content) if isinstance(content, list) else []  # type: ignore[arg-type]
    return json.dumps([_norm_block(unit.block, media) for unit in blocks], ensure_ascii=False, sort_keys=True)


def _image_identity(node: dict[str, object], media: dict[str, str] | None) -> str:
    return "?" if media is None else media.get(str(node["c"][2][0]), "")  # type: ignore[index]


def _without_code(text: str) -> str:
    """`text` with code spans blanked, so that an image written as code is not counted."""
    return re.sub(r"(`+)(?!`).+?(?<!`)\1(?!`)", lambda match: " " * len(match.group(0)), text)


# --- comparing: regions of the .md to write again -----------------------------------------------


@dataclass
class Region:
    """Source blocks to write again (none: an insertion after block `after`) and the current
    units that replace them."""

    chunks: list[int]
    after: int
    current: range


def find_regions(chunks: list[Chunk], base_units: list[Unit], current_units: list[Unit]) -> tuple[list[Region], dict[int, int], dict[int, int]]:
    """The regions to write again; also which baseline unit each current unit equals, and
    which baseline unit a changed current unit replaced one for one."""
    matcher = difflib.SequenceMatcher(None, [u.key for u in base_units], [u.key for u in current_units], autojunk=False)
    match_of: dict[int, int] = {}
    replaced: dict[int, int] = {}
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                match_of[i1 + offset] = j1 + offset
        elif tag == "replace" and i2 - i1 == j2 - j1:
            for offset in range(i2 - i1):
                replaced[j1 + offset] = i1 + offset
        elif tag == "replace":
            replaced.update(_pair_similar(base_units, current_units, range(i1, i2), range(j1, j2)))
    equal_to = {j: i for i, j in match_of.items()}

    def clean(chunk: Chunk) -> bool:
        indexes = range(chunk.first_unit, chunk.first_unit + chunk.unit_count)
        if any(i not in match_of for i in indexes):
            return False
        targets = [match_of[i] for i in indexes]
        return targets == list(range(targets[0], targets[0] + len(targets))) if targets else True

    regions: list[Region] = []
    dirty: list[int] = []
    previous_clean = -1
    current_end = 0
    for index, chunk in enumerate(chunks):
        if not clean(chunk):
            dirty.append(index)
            continue
        if chunk.unit_count == 0:
            if chunk.metadata:
                # Paragraphs Word added at the top go below the metadata block, not above it.
                previous_clean = index
            continue
        start = match_of[chunk.first_unit]
        if dirty or start > current_end:
            regions.append(Region(dirty, previous_clean, range(current_end, start)))
        dirty = []
        previous_clean = index
        current_end = match_of[chunk.first_unit + chunk.unit_count - 1] + 1
    if dirty or current_end < len(current_units):
        regions.append(Region(dirty, previous_clean, range(current_end, len(current_units))))
    mapped = {**replaced, **equal_to}
    return [part for region in regions for part in _split_region(region, chunks, mapped)], equal_to, replaced


# A changed paragraph still shares this much of its content with the one it replaced.
_SIMILAR_RATIO = 0.5


def _pair_similar(base_units: list[Unit], current_units: list[Unit], base: range, current: range) -> dict[int, int]:
    """In a run where Word replaced some paragraphs by a different number of paragraphs, which
    current paragraph is an edit of which baseline one (in order, by likeness of content)."""
    pairs: dict[int, int] = {}
    next_current = current.start
    for i in base:
        best, best_ratio = -1, _SIMILAR_RATIO
        for j in range(next_current, current.stop):
            ratio = difflib.SequenceMatcher(None, base_units[i].key, current_units[j].key, autojunk=False).ratio()
            if ratio > best_ratio:
                best, best_ratio = j, ratio
        if best >= 0:
            pairs[best] = i
            next_current = best + 1
    return pairs


def _split_region(region: Region, chunks: list[Chunk], mapped: dict[int, int]) -> list[Region]:
    """Cut a region so that no line outside its changed blocks is written again: units Word
    added before the first changed block become an insertion after the block before it (the
    end of the previous question, not the start of the next), and a block between two changed
    blocks that gives Word no paragraph (`&nbsp;`, a link definition) stays where it is."""
    if not region.chunks:
        return [region]
    groups: list[list[int]] = [[region.chunks[0]]]
    for index in region.chunks[1:]:
        if index == groups[-1][-1] + 1:
            groups[-1].append(index)
        else:
            groups.append([index])

    def group_of(base_unit: int) -> int:
        for number, group in enumerate(groups):
            if chunks[group[0]].first_unit <= base_unit < chunks[group[-1]].first_unit + chunks[group[-1]].unit_count:
                return number
        return -1

    owner: list[int] = []  # the group of each current unit; -1 for units added before all
    for j in region.current:
        number = group_of(mapped[j]) if j in mapped else -1
        owner.append(number if number >= 0 else (owner[-1] if owner else -1))
    if owner and all(number == -1 for number in owner):
        owner = [0] * len(owner)  # nothing to anchor them: they replace the changed blocks
    parts: list[Region] = []
    leading = owner.count(-1)
    if leading:
        parts.append(Region([], region.chunks[0] - 1, range(region.current.start, region.current.start + leading)))
    position = region.current.start + leading
    for number, group in enumerate(groups):
        size = owner.count(number)
        parts.append(Region(group, group[0] - 1, range(position, position + size)))
        position += size
    return parts


def region_lines(region: Region, chunks: list[Chunk]) -> tuple[int, int]:
    """Lines [start, end) of the baseline.md that `region` writes again; start == end for an
    insertion, at the line where it goes."""
    if region.chunks:
        return chunks[region.chunks[0]].start, chunks[region.chunks[-1]].end
    at = chunks[region.after].end if region.after >= 0 else (chunks[0].start if chunks else 0)
    return at, at


# --- writing Markdown ---------------------------------------------------------------------------


@dataclass
class TableSource:
    """A table of the baseline.md that a current table unit replaced: its lines as written,
    and the keys of its rows and caption in the baseline and now, so that rows Word did not
    touch keep their lines."""

    lines: list[str]
    line: int  # 1-based line of the block in the baseline.md
    base_head: int
    base_rows: list[str]
    current_rows: list[str]
    base_aligns: list[object]
    base_caption: str
    current_caption: str


_PIPE_DELIMITER_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


@dataclass
class Writer:
    """Writes the current units of a region as Markdown, reusing what the .md wrote."""

    formulas: dict[int, str]  # id of a Math node -> its Markdown
    images: dict[int, str]  # id of an Image node -> its Markdown
    code_lines: dict[int, str]  # index of a current TM Code unit -> its line as written
    fence: str
    notes: dict[int, str] = field(default_factory=dict)  # id of a Note node -> its reference `[^1]`
    tables: dict[int, TableSource] = field(default_factory=dict)  # index of a current table unit
    md_path: Path = Path()
    line: int = 0  # 1-based line of the region in the baseline.md, for messages

    def units(self, units: list[tuple[int, Unit]]) -> list[str]:
        """The Markdown blocks of `units` (pairs of current index and unit)."""
        blocks: list[str] = []
        index = 0
        while index < len(units):
            position, unit = units[index]
            if unit.style == "TM Code":
                run = [units[index]]
                while index + len(run) < len(units) and units[index + len(run)][1].style == "TM Code":
                    run.append(units[index + len(run)])
                blocks.append(self._code_block(run))
                index += len(run)
                continue
            if unit.style in ("TM Center", "TM Right") and not self._is_image_paragraph(unit):
                run = [units[index]]
                while (
                    index + len(run) < len(units)
                    and units[index + len(run)][1].style == unit.style
                    and not self._is_image_paragraph(units[index + len(run)][1])
                ):
                    run.append(units[index + len(run)])
                inner = "\n\n".join(paragraph for item in run for paragraph in self.block(item[1], item[0]))
                blocks.append(f'::: {{custom-style="{unit.style}"}}\n{inner}\n:::')
                index += len(run)
                continue
            blocks.extend(self.block(unit, position))
            index += 1
        return blocks

    @staticmethod
    def _is_image_paragraph(unit: Unit) -> bool:
        if unit.style != "TM Center" or unit.block.get("t") not in ("Para", "Plain"):
            return False
        inlines = unit.block.get("c")
        kinds = {node.get("t") for node in inlines} if isinstance(inlines, list) else set()  # type: ignore[union-attr]
        return "Image" in kinds and kinds <= {"Image", "Space", "SoftBreak"}

    def _code_block(self, run: list[tuple[int, Unit]]) -> str:
        # A line Word added or changed is written as document.xml holds it (`raw`): Pandoc
        # drops the leading spaces of a paragraph, and they matter in code.
        lines = [self.code_lines.get(position) or unit.raw or _plain_text(unit.block.get("c")) for position, unit in run]
        fence = self.fence or "```"
        ticks = re.match(r"^ {0,3}(`{3,}|~{3,})", fence)
        marker = ticks.group(1) if ticks else "```"
        longest = max((len(found) for line in lines for found in re.findall(re.escape(marker[0]) + "{3,}", line)), default=0)
        if longest >= len(marker):
            marker = marker[0] * (longest + 1)
            fence = marker
        return "\n".join([fence, *lines, marker])

    def block(self, unit: Unit, position: int | None = None) -> list[str]:
        block = unit.block
        tag = block.get("t")
        content = block.get("c")
        if tag == "Header" and isinstance(content, list):
            text = self.inlines(content[2])
            if text.endswith("#"):
                text = text[:-1] + "\\#"
            return ["#" * int(content[0]) + " " + text]
        if tag == "Table" and isinstance(content, list):
            return [self._table(content, self.tables.get(position) if position is not None else None)]
        if tag in ("Para", "Plain") and isinstance(content, list):
            paragraphs = []
            for segment in _split_at_line_breaks(content):
                text = _escape_paragraph_start(self.inlines(segment))
                if text:
                    paragraphs.append(text)
            return paragraphs
        if tag == "LineBlock" and isinstance(content, list):
            return [_escape_paragraph_start(self.inlines(line)) for line in content if not _is_empty_inlines(line)]
        if tag == "CodeBlock" and isinstance(content, list):
            lines = [line for line in str(content[1]).splitlines() if line.strip()]
            return [self._code_block([(-1, Unit("TM Code", {"t": "Plain", "c": [{"t": "Str", "c": line}]})) for line in lines])]
        return [_escape_paragraph_start(_escape_text(_plain_text(content)))]

    def _not_syncable(self, line: int) -> SyncError:
        return SyncError(message("sync.error.table_not_syncable", path=str(self.md_path), line=line))

    def _table(self, content: list[object], source: TableSource | None) -> str:
        """A pipe table. Replacing a table of the .md, only the rows Word changed are written
        again; a table the .md writes otherwise (a grid table) or a cell with more than one
        paragraph cannot hold Word's edit: SyncError, and nothing is written."""
        line = source.line if source is not None else self.line
        rows = _table_rows(content)
        width = max((sum(int(cell[3]) for cell in row) for row in rows), default=0)
        width = max(width, len(content[2]))  # type: ignore[arg-type]

        def row_line(row: list[list[object]]) -> str:
            texts = []
            for cell in row:
                paragraphs = [t for unit in flatten(cell[4]) for t in self.block(unit)]  # type: ignore[arg-type]
                if len(paragraphs) > 1:
                    raise self._not_syncable(line)
                texts.append(_escape_pipes(paragraphs[0] if paragraphs else ""))
                texts.extend("" for _ in range(int(cell[3]) - 1))  # type: ignore[call-overload]
            return "| " + " | ".join(texts + [""] * (width - len(texts))) + " |"

        head_size = _table_head_size(content)
        aligns = []
        for spec in content[2]:  # type: ignore[union-attr]
            kind = spec[0].get("t") if isinstance(spec, list) and spec and isinstance(spec[0], dict) else ""
            aligns.append({"AlignLeft": ":---", "AlignRight": "---:", "AlignCenter": ":---:"}.get(kind, "---"))
        aligns += ["---"] * (width - len(aligns))
        header = row_line(rows[0]) if head_size else "| " + " | ".join([""] * width) + " |"
        delimiter = "|" + "|".join(aligns) + "|"
        body = [row_line(row) for row in (rows[1:] if head_size else rows)] if source is None else []
        caption = content[1]
        caption_text = ""
        if isinstance(caption, list) and len(caption) >= 2 and caption[1]:
            caption_text = ": " + " ".join(t for unit in flatten(caption[1]) for t in self.block(unit))
        if source is None:
            return "\n".join([header, delimiter, *body, *([caption_text] if caption_text else [])])
        return "\n".join(self._splice_table(content, source, rows, head_size, row_line, header, delimiter, caption_text))

    def _splice_table(
        self,
        content: list[object],
        source: TableSource,
        rows: list[list[list[object]]],
        head_size: int,
        row_line: Callable[[list[list[object]]], str],
        header: str,
        delimiter: str,
        caption_text: str,
    ) -> list[str]:
        """The source lines of the table with only the rows Word changed written again."""
        lines = source.lines
        table_at = [index for index, text in enumerate(lines) if text.lstrip().startswith("|")]
        body_count = len(source.base_rows) - source.base_head
        if (
            any(text.lstrip().startswith("+") for text in lines)
            or len(table_at) != 2 + body_count
            or table_at != list(range(table_at[0], table_at[0] + len(table_at)))
            or not _PIPE_DELIMITER_RE.match(lines[table_at[1]])
            or head_size != source.base_head
        ):
            raise self._not_syncable(source.line)
        original = [lines[index] for index in table_at]
        new_table = [original[0] if (not head_size or source.base_rows[0] == source.current_rows[0]) else header]
        new_table.append(original[1] if _norm_aligns(content) == source.base_aligns else delimiter)
        base_body, current_body = source.base_rows[head_size:], source.current_rows[head_size:]
        matcher = difflib.SequenceMatcher(None, base_body, current_body, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                new_table.extend(original[2 + i1 : 2 + i2])
            else:
                new_table.extend(row_line(row) for row in rows[head_size + j1 : head_size + j2])
        before, after = lines[: table_at[0]], lines[table_at[-1] + 1 :]
        if source.base_caption != source.current_caption:
            # The caption changed: the old caption lines go, the new one follows the table.
            before = [] if any(text.strip() for text in before) else before
            after = [caption_text] if caption_text else []
        return [*before, *new_table, *after]

    def inlines(self, inlines: object) -> str:
        parts: list[str] = []
        for node in inlines if isinstance(inlines, list) else []:
            parts.append(self._inline(node))
        return re.sub(r" {2,}", " ", "".join(parts)).strip(" ")

    def _inline(self, node: dict[str, object]) -> str:
        tag = node.get("t")
        content = node.get("c")
        if tag == "Str":
            return _escape_text(str(content).replace("\u200b", ""))
        if tag in ("Space", "SoftBreak", "LineBreak"):
            return " "
        if tag == "Math":
            return self.formulas[id(node)]
        if tag == "Image":
            return self.images[id(node)]
        if tag == "Code" and isinstance(content, list):
            return _code_span(str(content[1]))
        if tag in _CONTAINERS:
            return self._wrapped(_CONTAINERS[tag], content, _CONTAINERS[tag])  # type: ignore[index]
        if tag == "Underline":
            return self._wrapped("[", content, "]{.underline}")
        if tag == "SmallCaps":
            return self._wrapped("[", content, "]{.smallcaps}")
        if tag == "Span" and isinstance(content, list):
            attr = content[0]
            if _custom_style(attr) == "Verbatim Char":
                return _code_span(_plain_text(content[1]))
            if isinstance(attr, list) and "underline" in attr[1]:
                return self._wrapped("[", content[1], "]{.underline}")
            return self.inlines(content[1]) if content[1] else ""
        if tag == "Quoted" and isinstance(content, list):
            quote = '"' if content[0].get("t") == "DoubleQuote" else "'"
            return quote + self.inlines(content[1]) + quote
        if tag == "Link" and isinstance(content, list):
            return "[" + self.inlines(content[1]) + "](" + str(content[2][0]) + ")"
        if tag == "Cite" and isinstance(content, list):
            return self.inlines(content[1])
        if tag == "Note" and self.notes.get(id(node)):
            return self.notes[id(node)]
        if tag == "Note" and isinstance(content, list):
            return "^[" + " ".join(t for unit in flatten(content) for t in self.block(unit)) + "]"
        return _escape_text(_plain_text(content))

    def note_definition(self, reference: str, note: dict[str, object]) -> str:
        """The definition `[^1]:..` of a footnote with the text it has now; later paragraphs
        are indented, as Pandoc reads them."""
        content = note.get("c")
        paragraphs = [text for unit in flatten(content) for text in self.block(unit)] if isinstance(content, list) else []  # type: ignore[arg-type]
        first, *rest = paragraphs or [""]
        lines = [f"{reference}: {first}".rstrip()]
        for paragraph in rest:
            lines.append("")
            lines.extend(f"    {line}" if line else line for line in paragraph.split("\n"))
        return "\n".join(lines)

    def _wrapped(self, opening: str, children: object, closing: str) -> str:
        parts = [self._inline(node) for node in children] if isinstance(children, list) else []
        inner = re.sub(r" {2,}", " ", "".join(parts))
        if not inner.strip(" "):
            return inner
        leading = " " if inner.startswith(" ") else ""
        trailing = " " if inner.endswith(" ") else ""
        return f"{leading}{opening}{inner.strip(' ')}{closing}{trailing}"


def _split_at_line_breaks(inlines: list[dict[str, object]]) -> list[list[dict[str, object]]]:
    """The inlines of each line of a paragraph split at its top-level hard breaks. Unlike
    build's split it never copies a node: the Writer finds formulas, images and notes by
    the identity of their nodes."""
    segments: list[list[dict[str, object]]] = [[]]
    for node in inlines:
        if node.get("t") == "LineBreak":
            segments.append([])
        else:
            segments[-1].append(node)
    return [segment for segment in segments if not _is_empty_inlines(segment)]


def _code_span(text: str) -> str:
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    ticks = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{ticks}{pad}{text}{pad}{ticks}"


def _escape_text(text: str) -> str:
    """Text as Markdown that Pandoc reads back as the same text. Only what would start
    Markdown syntax is escaped, so that tags such as `[[2,5]]`, `[HDG]`, `[DIV]` and blanks
    `______` stay as written."""
    out: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "_":
            run_end = index
            while run_end < len(text) and text[run_end] == "_":
                run_end += 1
            run = text[index:run_end]
            before = text[index - 1] if index > 0 else ""
            after = text[run_end] if run_end < len(text) else ""
            inside_word = before.isalnum() and after.isalnum()
            out.append(run if len(run) >= 4 or inside_word else run.replace("_", "\\_"))
            index = run_end
            continue
        if char in "\\*`$^~":
            out.append("\\" + char)
        elif char == "]" and index + 1 < len(text) and text[index + 1] in "({":
            # `](` makes a link and `]{` a span. `][` is left alone: it only makes a link when
            # the .md defines that reference, and tags such as `[DIV][FIX]` must stay as written.
            out.append("\\]")
        elif char == "&" and re.match(r"&(#\d+|#x[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);", text[index:]):
            out.append("\\&")
        elif char == "@" and (index == 0 or text[index - 1] in "-[(") and index + 1 < len(text) and (text[index + 1].isalnum() or text[index + 1] in "_)"):
            out.append("\\@")
        else:
            out.append(char)
        index += 1
    return "".join(out)


def _escape_pipes(text: str) -> str:
    """`|` in a table cell, except inside formulas (written as they were)."""
    pieces = re.split(r"(\$\$.*?\$\$|\$[^$]*\$)", text)
    return "".join(piece if piece.startswith("$") else piece.replace("|", "\\|") for piece in pieces)


def _escape_paragraph_start(text: str) -> str:
    """Keep a paragraph from starting a heading, list, quote, table or block."""
    if not text:
        return text
    if text[0] in "#>|%":
        return "\\" + text
    if re.match(r"^[-+](\s|$)", text):
        return "\\" + text
    numbered = re.match(r"^(\d+)([.)])(\s|$)", text)
    if numbered:
        return numbered.group(1) + "\\" + text[len(numbered.group(1)) :]
    if text.startswith(":") and (text.startswith(":::") or text[1:2] in (" ", "\t", "")):
        return "\\" + text
    if re.match(r"^\[[^\]]*\]:", text) or text.startswith("(@"):
        return "\\" + text if text.startswith("[") else "(\\" + text[1:]
    if re.fullmatch(r"([-=])(\s*\1){2,}\s*", text):
        return "\\" + text
    return text


# --- the sync -----------------------------------------------------------------------------------


@dataclass
class Exam:
    """The exam whose `.md` is being synced."""

    md: Path
    folder: Path
    platform: str
    docx: Path
    record_path: Path


@dataclass
class Outcome:
    """What a sync did, for the summary."""

    lines: list[str] = field(default_factory=list)  # printed on stdout
    problems: list[str] = field(default_factory=list)  # printed on stderr; exit 1


def _project_data(folder: Path) -> dict[str, object]:
    marker = folder / project.MARKER_DIR / project.MARKER_FILE
    try:
        data = json.loads(_read_text(marker))
    except ValueError as error:
        raise SyncError(message("sync.error.invalid_project_file", path=str(marker))) from error
    if not isinstance(data, dict):
        raise SyncError(message("sync.error.invalid_project_file", path=str(marker)))
    return data


def _counterpart(md: Path, source_platform: str, target_platform: str) -> Path:
    """The name `convert` gives the `target_platform` set made from `md`."""
    from testmation.exam import convert

    return convert._default_output_path(md, source_platform, target_platform)


def _open_exam(md: Path) -> Exam:
    folder = project.find_project(md)
    if folder is None:
        raise SyncError(message("sync.error.not_in_project", path=str(md)))
    data = _project_data(folder)
    project_platform = data.get("platform")
    record_path = record_path_of(folder, md.stem)
    baseline = read_baseline(record_path) if record_path.is_file() else None
    recorded = baseline.record.get("platform") if baseline is not None else None
    platform = recorded if isinstance(recorded, str) and recorded in platforms.SUPPORTED else project_platform
    if not (isinstance(platform, str) and platform in platforms.SUPPORTED):
        raise SyncError(message("sync.error.invalid_project_file", path=str(folder / project.MARKER_DIR / project.MARKER_FILE)))
    if isinstance(project_platform, str) and project_platform in platforms.SUPPORTED and platform != project_platform:
        primary = _counterpart(md, platform, project_platform)
        if primary.is_file():
            raise SyncError(message("sync.error.secondary_set", path=str(md), primary=str(primary)))
    return Exam(md, folder, platform, _docx_of(md, folder, baseline), record_path)


def _run_build(source: Path, output: Path, platform: str | None) -> None:
    from testmation.exam import build

    code = build.run(argparse.Namespace(source=str(source), output=str(output), platform=platform))
    if code != ExitCode.OK:
        raise SyncError(message("sync.error.build_failed", path=str(source)), code)


def _check_not_open(docx: Path) -> None:
    from testmation.exam import preview

    if docx.exists() and preview.is_open_elsewhere(docx):
        raise SyncError(message("sync.error.docx_open", path=str(docx)))


def sync_exam(md: Path) -> Outcome:
    """Sync the exam `.md` at `md` with its `.docx`, then its second platform's set.

    All or nothing: the main set's new `.md` and the second sets made from it are
    worked out in memory first, and any problem with them stops the sync before a file is
    written. Only `build` itself, which runs after the writes, can still fail midway; its
    message says how to recover."""
    exam = _open_exam(md)
    outcome = Outcome()
    _check_not_open(exam.docx)
    main_before = None
    if exam.record_path.is_file():
        built_md = read_baseline(exam.record_path).md_path
        main_before = _decode(_read_bytes(built_md), built_md)[0] if built_md.is_file() else None
    main = _plan_main_set(exam)
    main_now = main.word.text if main.word is not None else _decode(_read_bytes(exam.md), exam.md)[0]
    seconds = _plan_second_sets(exam, outcome, main_now, main_before, main.word is not None)

    changed = _write_main_set(exam, main, outcome)
    for second in seconds:
        _write_second_set(second, outcome)
    if not changed and not outcome.lines and not outcome.problems:
        outcome.lines.append(message("sync.no_change", path=str(exam.md)))
    return outcome


@dataclass
class MainPlan:
    """What a sync does to the main set: nothing, build the `.docx` from the `.md`, or write
    the Word edits (`word`) into the `.md` and then build."""

    build: bool = False
    word: WordEdits | None = None


def _plan_main_set(exam: Exam) -> MainPlan:
    if not exam.docx.exists():
        # Never built, or the .docx was removed: there are no Word edits to bring back.
        return MainPlan(build=True)
    if not exam.record_path.is_file():
        raise SyncError(message("sync.error.no_baseline", path=str(exam.docx)))
    baseline = read_baseline(exam.record_path)
    md_bytes = _read_bytes(exam.md)
    md_changed = sha256_bytes(md_bytes) != baseline.record.get("md_sha256")
    if not docx_differs_from_baseline(exam.docx, exam.record_path):
        return MainPlan(build=md_changed)
    return MainPlan(build=True, word=_plan_word_to_md(exam, baseline, md_bytes, md_changed))


def _write_main_set(exam: Exam, plan: MainPlan, outcome: Outcome) -> bool:
    """Carry out `plan`; True when a file changed."""
    if plan.word is not None:
        _write_word_to_md(exam, plan.word, outcome)
        return True
    if plan.build:
        _run_build(exam.md, exam.docx, None)
        outcome.lines.append(message("sync.done.md_to_word", path=str(exam.docx)))
    return plan.build


def _decode(data: bytes, path: Path) -> tuple[str, str, str]:
    """Text with \\n line ends, the byte order mark and the line end the file used."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise SyncError(message("sync.error.not_utf8", path=str(path))) from error
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    text = text[len(bom) :]
    newline = "\r\n" if "\r\n" in text else "\n"
    return text.replace("\r\n", "\n"), bom, newline


@dataclass
class WordEdits:
    """The Word edits of the main set, worked out but not written yet."""

    baseline: Baseline
    text: str  # the new.md, with \n line ends
    data: bytes  # the new.md as it is written (its byte order mark and line ends kept)
    new_media: dict[Path, bytes]  # images pasted in Word
    docx_sha: str
    regions: int
    reported: list[tuple[str, int]]  # formulas typed in Word without a supported spelling
    zones: list[Zone]
    final_map: dict[int, int]
    lines: list[str]  # the new.md, line by line


def _plan_word_to_md(exam: Exam, baseline: Baseline, md_bytes: bytes, md_changed: bool) -> WordEdits:
    base_text, _, _ = _decode(_read_bytes(baseline.md_path), baseline.md_path)
    current_text, bom, newline = _decode(md_bytes, exam.md)
    base_units, current_units, media = _compared_units(baseline, exam.docx)
    chunks = map_baseline(base_text, base_units, media.base, exam.md)
    regions, equal_to, replaced = find_regions(chunks, base_units, current_units)

    zones = _zones(base_text, exam.platform)
    base_lines = base_text.split("\n")
    target_lines = current_text.split("\n")
    line_map = _line_map(base_lines, target_lines) if md_changed else None
    if md_changed:
        _stop_on_conflict(regions, chunks, base_lines, target_lines, zones)

    docx_sha = sha256_file(exam.docx)
    new_formulas: list[tuple[str, int]] = []
    mapped = {**replaced, **equal_to}
    new_media: dict[Path, bytes] = {}
    prepared: list[tuple[Region, Writer, NoteChanges]] = []
    for region in regions:
        writer, found, note_changes = _writer_for(
            region, chunks, base_units, base_lines, current_units, equal_to, replaced, exam, media, new_media
        )
        prepared.append((region, writer, note_changes))
        lines_of_units = _unit_lines(region, chunks, mapped)
        new_formulas.extend((tex, lines_of_units[index]) for tex, index in found)
    definitions = _plan_note_definitions(prepared, base_text, chunks, media.current, exam.md)
    if line_map is not None:
        _stop_on_definition_conflict(definitions, line_map, zones)

    # The changes are made from the bottom of the .md up, so that the lines above keep their place.
    changes: list[tuple[int, int, Region, list[str], list[Chunk]]] = []
    for order, (region, writer, _) in enumerate(prepared):
        blocks = writer.units([(index, current_units[index]) for index in region.current])
        changes.append((region_lines(region, chunks)[0], order, region, blocks, chunks))
    for definition in definitions:
        blocks = [definition.text] if definition.text is not None else []
        changes.append((definition.start, -1, Region([0], -1, range(0)), blocks, [Chunk(definition.start, definition.end)]))
    for _, _, region, blocks, where in sorted(changes, key=lambda change: (change[0], change[1]), reverse=True):
        _apply(region, blocks, where, target_lines, line_map)
    # Safety net: never write an .md whose footnote lost its definition or its reference.
    broken = _note_problems("\n".join(target_lines)) - _note_problems(current_text)
    if broken:
        raise SyncError(message("sync.error.note_not_syncable", path=str(exam.md), label=sorted(broken)[0]))
    return WordEdits(
        baseline=baseline,
        text="\n".join(target_lines),
        data=(bom + newline.join(target_lines)).encode("utf-8"),
        new_media=new_media,
        docx_sha=docx_sha,
        regions=len(regions),
        reported=[(tex, line) for tex, line in new_formulas if supported_spelling(tex)[1]],
        zones=zones,
        final_map=_line_map(base_lines, target_lines),
        lines=target_lines,
    )


def _write_word_to_md(exam: Exam, edits: WordEdits, outcome: Outcome) -> None:
    for path, data in edits.new_media.items():
        _write_bytes_atomic(path, data)
    _write_bytes_atomic(exam.md, edits.data)

    # The.docx now in place holds edits that are in the .md: build may replace it.
    baseline = edits.baseline
    baseline.record["synced_docx_sha256"] = edits.docx_sha
    _write_bytes_atomic(baseline.record_path, (json.dumps(baseline.record, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    _run_build(exam.md, exam.docx, None)
    outcome.lines.append(message("sync.done.word_to_md", path=str(exam.md), count=edits.regions))

    if edits.reported:
        _write_report(exam, edits.reported, edits.zones, edits.final_map, edits.lines)
        outcome.lines.append(message("sync.formula_reported", count=len(edits.reported), path=str(exam.folder / REPORT_NAME)))


_TEXT_GROUP_RE = re.compile(r"\\(?:text|textrm|mathrm|operatorname|mbox)\s*\{")
_FUNCTION_ALTERNATIVES = "|".join(sorted(_FUNCTION_NAMES, key=len, reverse=True))
_BARE_FUNCTION_RE = re.compile(r"(?<![\\A-Za-z])(" + _FUNCTION_ALTERNATIVES + r")(?![A-Za-z])")
_FUNCTION_SPACE_RE = re.compile(r"(\\(?:" + _FUNCTION_ALTERNATIVES + r"))\s*\\ \s*")


def _outside_text_groups(tex: str, change: Callable[[str], str]) -> str:
    """`tex` with `change` applied to every piece outside `\\text{..}`-like groups."""
    out: list[str] = []
    position = 0
    while (found := _TEXT_GROUP_RE.search(tex, position)) is not None:
        out.append(change(tex[position : found.start()]))
        depth, end = 1, found.end()
        while end < len(tex) and depth:
            depth += {"{": 1, "}": -1}.get(tex[end], 0)
            end += 1
        out.append(tex[found.start() : end])
        position = end
    out.append(change(tex[position:]))
    return "".join(out)


def word_formula_spelling(tex: str) -> str:
    """A formula Pandoc read from Word, in the spelling the .md uses:
    a function name Word saved as plain text (`sin`) takes back its backslash, the decimal
    comma is braced (`2{,}5`), and the space Pandoc puts after `\\,` is dropped."""

    def change(piece: str) -> str:
        piece = _BARE_FUNCTION_RE.sub(r"\\\1", piece)
        # Pandoc writes the space Word keeps after a function as `\ `; the .md uses `\,`.
        piece = _FUNCTION_SPACE_RE.sub(r"\1\\,", piece)
        piece = re.sub(r"(?<=\d),(?=\d)", "{,}", piece)
        return re.sub(r"\\,\s+", r"\\,", piece)

    return _outside_text_groups(tex.strip(), change)


def _unit_lines(region: Region, chunks: list[Chunk], mapped: dict[int, int]) -> dict[int, int]:
    """The baseline line (0-based) each current unit of `region` stands at: the block of the
    baseline unit it equals or replaced; an added unit stands with the unit before it."""
    start, _ = region_lines(region, chunks)
    line = start if region.chunks else max(start - 1, 0)
    lines: dict[int, int] = {}
    for index in region.current:
        if index in mapped:
            line = next(
                (chunk.start for chunk in chunks if chunk.first_unit <= mapped[index] < chunk.first_unit + chunk.unit_count),
                line,
            )
        lines[index] = line
    return lines


def supported_spelling(tex: str) -> tuple[str, list[math_syntax.Finding]]:
    """`tex` with every replacement math.py gives applied, and what is left that
    has no supported spelling: its question goes into report.md.

    A replacement written as a template (`..` for the content) needs the agent and is left too.
    """
    for _ in range(len(tex) + 1):  # each pass fixes one finding; a bound guards against loops
        findings = math_syntax.scan_formula(math_syntax.Formula(1, 1, tex, False, f"${tex}$"))
        fixable = next(
            (
                finding
                for finding in findings
                if finding.replacement is not None and ".." not in finding.replacement and finding.command in tex
            ),
            None,
        )
        if fixable is None:
            return tex, findings
        tex = tex.replace(fixable.command, fixable.replacement or "", 1)
    return tex, math_syntax.scan_formula(math_syntax.Formula(1, 1, tex, False, f"${tex}$"))


def _writer_for(
    region: Region,
    chunks: list[Chunk],
    base_units: list[Unit],
    base_lines: list[str],
    current_units: list[Unit],
    equal_to: dict[int, int],
    replaced: dict[int, int],
    exam: Exam,
    media: Media,
    new_media: dict[Path, bytes],
) -> tuple[Writer, list[tuple[str, int]], NoteChanges]:
    """A Writer for `region`, the TeX of the formulas typed new in Word with their unit, and
    the footnotes defined by reference that Word changed. Images pasted in Word are added to
    `new_media` (written only once the whole.md is)."""
    region_chunks = [chunks[index] for index in region.chunks]
    mapped = {**replaced, **equal_to}
    unit_of_node = {id(node): index for index in region.current for node in walk_inlines(current_units[index].block)}
    nodes = [node for index in region.current for node in walk_inlines(current_units[index].block)]

    formulas, found = _formulas_for(region_chunks, chunks, _of_kind(nodes, "Math"), unit_of_node)
    images = _images_for(region_chunks, chunks, _of_kind(nodes, "Image"), exam, media, new_media)

    notes: dict[int, str] = {}
    note_changes = NoteChanges()
    base_notes = [pair for chunk in region_chunks for pair in chunk.notes]
    current_notes = _of_kind(nodes, "Note")
    matcher = difflib.SequenceMatcher(
        None, [key for key, _ in base_notes], [_note_key(node, media.current) for node in current_notes], autojunk=False
    )
    unmatched_base: list[int] = []
    unmatched_current: list[int] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                notes[id(current_notes[j1 + offset])] = base_notes[i1 + offset][1]
        else:
            unmatched_base.extend(range(i1, i2))
            unmatched_current.extend(range(j1, j2))
    # The notes Word changed pair in order; the rest were removed (or are new: written in line).
    for position, base_index in enumerate(unmatched_base):
        reference = base_notes[base_index][1]
        if not reference:
            continue  # a note written in line: its new text is written in line too
        if position < len(unmatched_current):
            note_changes.edited.append((reference, current_notes[unmatched_current[position]]))
        else:
            note_changes.deleted.append(reference)

    tables: dict[int, TableSource] = {}
    for index in region.current:
        unit = current_units[index]
        if unit.block.get("t") != "Table" or index not in mapped or base_units[mapped[index]].block.get("t") != "Table":
            continue
        chunk = _chunk_of(chunks, mapped[index])
        if chunk is None or chunk.unit_count != 1:
            raise SyncError(message("sync.error.table_not_syncable", path=str(exam.md), line=(chunk.start if chunk else 0) + 1))
        base_content = base_units[mapped[index]].block["c"]
        content = unit.block["c"]
        tables[index] = TableSource(
            lines=base_lines[chunk.start : chunk.end],
            line=chunk.start + 1,
            base_head=_table_head_size(base_content),  # type: ignore[arg-type]
            base_rows=[_key(_norm_row(row, media.base)) for row in _table_rows(base_content)],  # type: ignore[arg-type]
            current_rows=[_key(_norm_row(row, media.current)) for row in _table_rows(content)],  # type: ignore[arg-type]
            base_aligns=_norm_aligns(base_content),  # type: ignore[arg-type]
            base_caption=_key(_norm_caption(base_content, media.base)),  # type: ignore[arg-type]
            current_caption=_key(_norm_caption(content, media.current)),  # type: ignore[arg-type]
        )

    code_lines: dict[int, str] = {}
    fence = next((chunk.fence for chunk in region_chunks if chunk.code_lines is not None), "")
    code_of_unit = {
        chunk.first_unit + offset: line
        for chunk in chunks
        if chunk.code_lines is not None
        for offset, line in enumerate(chunk.code_lines)
    }
    for index in region.current:
        unit = current_units[index]
        if unit.style != "TM Code":
            continue
        if index in equal_to and equal_to[index] in code_of_unit:
            code_lines[index] = code_of_unit[equal_to[index]]
        elif index in replaced and replaced[index] in code_of_unit and unit.raw is None:
            # No raw text of the line (its code lines did not pair with the baseline): keep the old indent.
            original = code_of_unit[replaced[index]]
            indent = original[: len(original) - len(original.lstrip(" \t"))]
            code_lines[index] = indent + _plain_text(unit.block.get("c"))
    start, _ = region_lines(region, chunks)
    writer = Writer(formulas, images, code_lines, fence, notes, tables, exam.md, start + 1)
    return writer, found, note_changes


@dataclass
class NoteChanges:
    """Footnotes of a region that the .md defines by reference (`[^1]`) and Word changed."""

    edited: list[tuple[str, dict[str, object]]] = field(default_factory=list)  # (reference, the note now)
    deleted: list[str] = field(default_factory=list)  # references


@dataclass
class NoteDefinition:
    """A footnote definition of the baseline.md, lines [start, end), to write again as `text`
    or to take away (None); `line` is a line of the region whose note changed."""

    start: int
    end: int
    text: str | None
    line: int


def _plan_note_definitions(
    prepared: list[tuple[Region, Writer, NoteChanges]],
    base_text: str,
    chunks: list[Chunk],
    media: dict[str, str] | None,
    md_path: Path,
) -> list[NoteDefinition]:
    """The definitions to write again for footnotes Word edited, and to take away for those
    whose every reference Word removed. An edit the one definition cannot hold (another
    reference still shows the old text, two references were edited differently, or the
    definition is not a block of its own): SyncError."""
    total: dict[str, int] = {}
    for token in _note_tokens(base_text):
        if token:
            total[token] = total.get(token, 0) + 1
    definitions = _note_definitions(base_text.split("\n"), chunks)
    edited: dict[str, list[tuple[Writer, dict[str, object]]]] = {}
    deleted: dict[str, int] = {}
    line_of: dict[str, int] = {}
    for region, writer, changes in prepared:
        line = region_lines(region, chunks)[0]
        for reference, node in changes.edited:
            edited.setdefault(reference, []).append((writer, node))
            line_of.setdefault(reference, line)
        for reference in changes.deleted:
            deleted[reference] = deleted.get(reference, 0) + 1
            line_of.setdefault(reference, line)
    plans: list[NoteDefinition] = []
    for reference, line in line_of.items():
        label = reference[2:-1]
        notes = edited.get(reference, [])
        removed = deleted.get(reference, 0)
        if not notes and removed < total.get(reference, 0):
            continue  # other references still show the definition
        texts = {_note_key(node, media) for _, node in notes}
        if label not in definitions or len(texts) > 1 or len(notes) + removed != total.get(reference, 0):
            raise SyncError(message("sync.error.note_not_syncable", path=str(md_path), label=label))
        start, end = definitions[label]
        if not notes:
            plans.append(NoteDefinition(start, end, None, line))
            continue
        for writer, node in notes:
            writer.notes[id(node)] = reference
        writer, node = notes[0]
        plans.append(NoteDefinition(start, end, writer.note_definition(reference, node), line))
    return plans


def _key(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _chunk_of(chunks: list[Chunk], base_unit: int) -> Chunk | None:
    return next((chunk for chunk in chunks if chunk.first_unit <= base_unit < chunk.first_unit + chunk.unit_count), None)


def _formulas_for(
    region_chunks: list[Chunk], chunks: list[Chunk], maths: list[dict[str, object]], unit_of_node: dict[int, int]
) -> tuple[dict[int, str], list[tuple[str, int]]]:
    """The Markdown of each formula of a region: a formula Word did not touch is written as
    the .md wrote it; a new one in the supported spelling."""
    base_formulas = [pair for chunk in region_chunks for pair in chunk.formulas]
    all_formulas = {key: raw for chunk in chunks for key, raw in chunk.formulas}
    keys = [formula_key(str(node["c"][1])) for node in maths]  # type: ignore[index]
    formulas: dict[int, str] = {}
    matcher = difflib.SequenceMatcher(None, [key for key, _ in base_formulas], keys, autojunk=False)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            formulas[id(maths[block.b + offset])] = base_formulas[block.a + offset][1]
    found: list[tuple[str, int]] = []
    for node, key in zip(maths, keys, strict=True):
        if id(node) in formulas:
            continue
        if key in all_formulas:
            formulas[id(node)] = all_formulas[key]
            continue
        tex, _ = supported_spelling(word_formula_spelling(str(node["c"][1])))  # type: ignore[index]
        display = node["c"][0].get("t") == "DisplayMath"  # type: ignore[index, union-attr]
        formulas[id(node)] = f"$${tex}$$" if display else f"${tex}$"
        found.append((tex, unit_of_node[id(node)]))
    return formulas, found


def _images_for(
    region_chunks: list[Chunk],
    chunks: list[Chunk],
    pictures: list[dict[str, object]],
    exam: Exam,
    media: Media,
    new_media: dict[Path, bytes],
) -> dict[int, str]:
    """The Markdown of each image of a region. Images pair with the region's baseline images
    in order among those with equal bytes (by position when the record has no image hashes),
    so two copies of one picture keep their own paths; an image moved from another block
    takes that block's spelling; an image pasted in Word is saved into media/."""
    base_images = [item for chunk in region_chunks for item in chunk.images]
    identities = [_image_identity(node, media.current) for node in pictures]
    images: dict[int, str] = {}
    matcher = difflib.SequenceMatcher(None, [identity for identity, _, _ in base_images], identities, autojunk=False)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            _, raw, base_node = base_images[block.a + offset]
            node = pictures[block.b + offset]
            images[id(node)] = _image_spelling(raw, base_node, node)
    elsewhere = {identity: (raw, node) for chunk in chunks for identity, raw, node in chunk.images if identity not in ("", "?")}
    for node, identity in zip(pictures, identities, strict=True):
        if id(node) in images:
            continue
        if identity in elsewhere:
            raw, base_node = elsewhere[identity]
            images[id(node)] = _image_spelling(raw, base_node, node)
        else:
            images[id(node)] = _extract_image(exam, str(node["c"][2][0]), new_media)  # type: ignore[index]
    return images


_IMAGE_PARTS_RE = re.compile(r"^!\[(?P<alt>[^\]\n]*)\](?P<target>\((?:[^()\n]|\([^()\n]*\))*\))(?:\{(?P<attrs>[^}\n]*)\})?$")


def _image_spelling(raw: str, base_node: dict[str, object], node: dict[str, object]) -> str:
    """`raw` (an image as the .md writes it) with the alt text and the size Word gave `node`
    when they differ from the baseline image `base_node`."""
    base_alt, alt = _plain_text(base_node["c"][1]), _plain_text(node["c"][1])  # type: ignore[index]
    base_size, size = image_size(base_node["c"][0]), image_size(node["c"][0])  # type: ignore[index]
    parts = _IMAGE_PARTS_RE.match(raw)
    if (base_alt == alt and base_size == size) or parts is None:
        return raw
    alt_text = parts.group("alt") if base_alt == alt else _escape_text(alt)
    attrs = parts.group("attrs") or ""
    if base_size != size:
        pairs = dict(pair for pair in node["c"][0][2])  # type: ignore[index]
        attrs = re.sub(r"\s*\b(width|height)=\S+", "", attrs).strip()
        for name in ("width", "height"):
            found = re.fullmatch(r"([0-9.]+)in", str(pairs.get(name, "")))
            if found:
                attrs += f' {name}="{float(found.group(1)):.4f}'.rstrip("0").rstrip(".") + 'in"'
        attrs = attrs.strip()
    return f"![{alt_text}]{parts.group('target')}" + (f"{{{attrs}}}" if attrs else "")


def _extract_image(exam: Exam, target: str, new_media: dict[Path, bytes]) -> str:
    """An image pasted in Word: its bytes go into media/ under a name made from their hash."""
    try:
        with zipfile.ZipFile(exam.docx) as archive:
            data = archive.read("word/" + target)
    except (KeyError, zipfile.BadZipFile, OSError) as error:
        raise SyncError(message("sync.error.unreadable_docx", path=str(exam.docx), details=str(error))) from error
    suffix = Path(target).suffix.lower() or ".png"
    name = f"{NEW_IMAGE_PREFIX}{sha256_bytes(data)[:12]}{suffix}"
    path = exam.folder / "media" / name
    if not path.is_file():
        new_media[path] = data
    return f"![](media/{name})"


def _apply(region: Region, blocks: list[str], chunks: list[Chunk], lines: list[str], line_map: dict[int, int] | None) -> None:
    """Write `blocks` in place of the region's source blocks in `lines` (the .md being written)."""

    def where(line: int) -> int:
        if line_map is None:
            return line
        return line_map[line]

    new_lines = "\n\n".join(blocks).split("\n") if blocks else []
    if region.chunks:
        start = where(chunks[region.chunks[0]].start)
        end = where(chunks[region.chunks[-1]].end - 1) + 1
        if new_lines:
            lines[start:end] = new_lines
            return
        following = end
        while following < len(lines) and _is_blank(lines[following]):
            following += 1
        if following < len(lines):
            del lines[start:following]
        else:
            preceding = start
            while preceding > 0 and _is_blank(lines[preceding - 1]):
                preceding -= 1
            del lines[preceding:end]
            if preceding > 0 and (not lines or lines[-1] != ""):
                lines.append("")
        return
    if not new_lines:
        return
    if region.after >= 0:
        at = where(chunks[region.after].end - 1) + 1
        lines[at:at] = ["", *new_lines]
    elif chunks:
        at = where(chunks[0].start)
        lines[at:at] = [*new_lines, ""]
    else:
        lines[0:0] = new_lines


def _line_map(base_lines: list[str], target_lines: list[str]) -> dict[int, int]:
    """Baseline line -> line of the current.md, for the lines the .md did not change."""
    mapping: dict[int, int] = {}
    matcher = difflib.SequenceMatcher(None, base_lines, target_lines, autojunk=False)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            mapping[block.a + offset] = block.b + offset
    return mapping


# --- conflicts and questions --------------------------------------------------------------------


@dataclass(frozen=True)
class Zone:
    """Lines from `start` (1-based) up to the next zone: a question, or a part or group head."""

    start: int
    question: int | None


def _zones(md_text: str, platform: str) -> list[Zone]:
    exam = platforms.read(platform, md_text).exam
    zones: set[Zone] = set()
    for part in exam.parts:
        if part.line:
            zones.add(Zone(part.line, None))
        for item in part.items:
            line = getattr(item, "line", 0)
            number = getattr(item, "number", None)
            questions = getattr(item, "questions", None)
            if questions is not None and not isinstance(number, int):
                if line:
                    zones.add(Zone(line, None))
                for question in questions:
                    if question.line:
                        zones.add(Zone(question.line, question.number))
            elif isinstance(number, int) and line:
                zones.add(Zone(line, number))
    return sorted(zones, key=lambda zone: zone.start)


def _zone_of(line: int, zones: list[Zone]) -> Zone:
    """The zone holding the 0-based `line`."""
    found = Zone(1, None)
    for zone in zones:
        if zone.start <= line + 1:
            found = zone
        else:
            break
    return found


def _zone_label(zone: Zone, zones: list[Zone], line_map: dict[int, int] | None = None) -> str:
    """How a message names a zone: its question number, with the line of its heading when
    the number is used more than once (Azota numbers each part from 1); a zone that is not
    a question by its line. Lines are those of the .md the user has (`line_map` maps the
    baseline's lines to it)."""
    line = (line_map.get(zone.start - 1, zone.start - 1) + 1) if line_map is not None else zone.start
    if zone.question is None:
        return message("sync.zone.line", line=line)
    if sum(1 for other in zones if other.question == zone.question) > 1:
        return message("sync.zone.question_at_line", question=zone.question, line=line)
    return str(zone.question)


def _stop_on_conflict(regions: list[Region], chunks: list[Chunk], base_lines: list[str], target_lines: list[str], zones: list[Zone]) -> None:
    """Raise SyncError when a zone was changed both in Word and in the .md."""
    word_zones: set[Zone] = set()
    for region in regions:
        start, end = region_lines(region, chunks)
        lines = range(start, end) if end > start else [max(start - 1, 0)]
        word_zones.update(_zone_of(line, zones) for line in lines)
    md_zones: set[Zone] = set()
    matcher = difflib.SequenceMatcher(None, base_lines, target_lines, autojunk=False)
    for tag, i1, i2, _, _ in matcher.get_opcodes():
        if tag == "equal":
            continue
        lines = range(i1, i2) if i2 > i1 else [max(i1 - 1, 0)]
        md_zones.update(_zone_of(line, zones) for line in lines)
    both = sorted(word_zones & md_zones, key=lambda zone: zone.start)
    mapped = _line_map(base_lines, target_lines)
    if both:
        raise SyncError(message("sync.error.conflict", questions=", ".join(_zone_label(zone, zones, mapped) for zone in both)))
    # Lines a region rewrites must still be there, unchanged, in the .md.
    for region in regions:
        start, end = region_lines(region, chunks)
        needed = range(start, end) if end > start else ([start - 1] if start > 0 else [])
        if any(line not in mapped for line in needed):
            raise SyncError(message("sync.error.conflict", questions=_zone_label(_zone_of(start, zones), zones, mapped)))


def _stop_on_definition_conflict(definitions: list[NoteDefinition], line_map: dict[int, int], zones: list[Zone]) -> None:
    """Raise SyncError when a footnote definition Word changed was also changed in the .md."""
    for definition in definitions:
        if any(line not in line_map for line in range(definition.start, definition.end)):
            zone = _zone_of(definition.line, zones)
            raise SyncError(message("sync.error.conflict", questions=_zone_label(zone, zones, line_map)))


def _line_holding(lines: list[str], tex: str, start: int) -> int:
    """The first line from `start` that writes the formula `tex`: the unit of a formula
    stands at the line of its block, or of the block before it when Word added it."""
    return next((at for at in range(start, len(lines)) if f"${tex}$" in lines[at]), start)


def _write_report(exam: Exam, reported: list[tuple[str, int]], zones: list[Zone], line_map: dict[int, int], md_lines: list[str]) -> None:
    """Name each formula typed in Word without a supported spelling in report.md: by its
    question, or by its line in the .md (`md_lines`, as written) outside a question."""
    report = exam.folder / REPORT_NAME
    existing = _read_text(report) if report.is_file() else ""
    lines = [message("sync.report.heading", name=exam.md.name, date=date.today().isoformat()), ""]
    for tex, line in reported:
        zone = _zone_of(line, zones)
        if zone.question is not None:
            lines.append("- " + message("sync.report.formula", question=_zone_label(zone, zones, line_map), formula=tex))
        else:
            shown = _line_holding(md_lines, tex, line_map.get(line, line)) + 1
            lines.append("- " + message("sync.report.formula_line", line=shown, formula=tex))
    separator = "" if not existing or existing.endswith("\n\n") else ("\n" if existing.endswith("\n") else "\n\n")
    _write_bytes_atomic(report, (existing + separator + "\n".join(lines) + "\n").encode("utf-8"))


# --- the second platform's set ------------------------------------------------------------


@dataclass
class SecondSet:
    """A second platform's set to make again: its new.md (None: it stays as it is) and the
    .docx to build from it."""

    md: Path
    docx: Path
    platform: str
    text: str | None


def _plan_second_sets(
    exam: Exam, outcome: Outcome, main_now: str, main_before: str | None, from_word: bool
) -> list[SecondSet]:
    """The second platform's sets to make again from the main set, with the options
    each was made with; nothing is written. `main_now` is the main .md as this sync leaves
    it (`from_word`: with Word edits not written yet), `main_before` the main .md as it was
    last built (None when it was never built). A set edited by hand is said, and left alone."""
    plans: list[SecondSet] = []
    for platform in platforms.SUPPORTED:
        if platform == exam.platform:
            continue
        second = _counterpart(exam.md, exam.platform, platform)
        if not second.is_file():
            continue
        record_path = record_path_of(exam.folder, second.stem)
        current, _, _ = _decode(_read_bytes(second), second)
        if not record_path.is_file():
            plan = _plan_unbuilt_second_set(exam, outcome, platform, second, current, main_now, main_before, from_word)
            if plan is not None:
                plans.append(plan)
            continue
        baseline = read_baseline(record_path)
        docx = _docx_of(second, exam.folder, baseline)
        if sha256_bytes(_read_bytes(second)) != baseline.record.get("md_sha256"):
            outcome.problems.append(message("sync.secondary.hand_edited", path=str(second), primary=str(exam.md)))
            continue
        if docx.is_file() and docx_differs_from_baseline(docx, record_path):
            outcome.problems.append(message("sync.secondary.word_edited", path=str(docx), primary=str(exam.md)))
            continue
        _check_word_edits_readable(exam, main_now, from_word)
        options = _options_of(exam, platform, current, main_now, main_before)
        converted = _convert(exam, main_now, platform, options)
        if converted == current and docx.is_file():
            continue
        _check_not_open(docx)
        plans.append(SecondSet(second, docx, platform, converted if converted != current else None))
    return plans


def _plan_unbuilt_second_set(
    exam: Exam,
    outcome: Outcome,
    platform: str,
    second: Path,
    current: str,
    main_now: str,
    main_before: str | None,
    from_word: bool,
) -> SecondSet | None:
    """A second set made with `convert` and never built: made again and built when it is the
    conversion of the main set (now or before this sync); otherwise said, and left alone."""
    _check_word_edits_readable(exam, main_now, from_word)
    for text in (main_now, main_before):
        if text is None:
            continue
        options = _matching_options(exam, platform, current, text)
        if options is None:
            continue
        converted = _convert(exam, main_now, platform, options)
        docx = second.with_suffix(".docx")
        _check_not_open(docx)
        return SecondSet(second, docx, platform, converted if converted != current else None)
    outcome.problems.append(message("sync.secondary.not_built", path=str(second), primary=str(exam.md)))
    return None


def _check_word_edits_readable(exam: Exam, main_now: str, from_word: bool) -> None:
    """Stop, before anything is written, when the Word edits would leave the main .md
    unreadable for its platform: no second set could be made from it."""
    if not from_word:
        return  # a problem of the .md itself: `_convert` names its line in the file
    result = platforms.read(exam.platform, main_now)
    if not result.ok:
        problem = result.problems[0]
        raise SyncError(
            message(
                "sync.error.word_edits_break_second_set",
                docx=str(exam.docx),
                path=str(exam.md),
                line=problem.line,
                text=problem.message,
            )
        )


def _write_second_set(plan: SecondSet, outcome: Outcome) -> None:
    if plan.text is not None:
        _write_bytes_atomic(plan.md, plan.text.encode("utf-8"))
    _run_build(plan.md, plan.docx, plan.platform)
    outcome.lines.append(message("sync.secondary.regenerated", path=str(plan.md)))


def _options_of(exam: Exam, platform: str, current: str, main_now: str, main_before: str | None) -> dict[str, object]:
    """The `convert` options the second set was made with: those that give its .md from the
    main set now (it is in step) or from the main set before this sync; the settings of
    the moment when neither does (the set comes from an older main set)."""
    for text in (main_now, main_before):
        if text is not None and (options := _matching_options(exam, platform, current, text)) is not None:
            return options
    return _option_sets(platform)[0]


def _matching_options(exam: Exam, platform: str, second_text: str, main_text: str) -> dict[str, object] | None:
    for options in _option_sets(platform):
        if _convert(exam, main_text, platform, options) == second_text:
            return options
    return None


def _option_sets(target: str) -> list[dict[str, object]]:
    """Every option set of `convert` for `target`, those of the current settings first."""
    from testmation.exam import convert
    from testmation.core import settings
    from testmation.templates import template_lookup

    try:
        numbering, groups, style = convert._resolve_settings_options(
            argparse.Namespace(numbering=None, groups=None, azota_style=None), target
        )
    except settings.SettingsError as error:
        raise SyncError(error.message) from error
    except convert._ConvertError as error:
        raise SyncError(error.text) from error
    except template_lookup.TemplateProblem as problem:
        raise SyncError(problem.message, problem.exit_code) from problem
    styles: tuple[int | None, ...] = (style, *(s for s in convert._VALID_AZOTA_STYLES if s != style)) if target == "azota" else (None,)
    sets: list[dict[str, object]] = []
    for numbering_choice in (numbering, *(n for n in convert._VALID_NUMBERING if n != numbering)):
        for groups_choice in (groups, *(g for g in convert._VALID_GROUPS if g != groups)):
            for style_choice in styles:
                options: dict[str, object] = {"numbering": numbering_choice, "groups": groups_choice}
                if style_choice is not None:
                    options["answer_style"] = style_choice
                sets.append(options)
    return sets


def _convert(exam: Exam, text: str, target: str, options: dict[str, object]) -> str:
    """The main set's.md `text` converted for `target` with `options`."""
    result = platforms.read(exam.platform, text)
    if not result.ok:
        problem = result.problems[0]
        raise SyncError(message("sync.error.convert", path=str(exam.md), line=problem.line, text=problem.message))
    return platforms.write(target, result.exam, **options)


# --- command line -------------------------------------------------------------------------------


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for `sync`."""
    parser.add_argument("source", help=message("sync.help.source"))


def run(args: argparse.Namespace) -> int:
    """Execute `testmation sync`: 0 when synced or nothing changed, 1 on a conflict or error."""
    source = Path(os.path.abspath(Path(args.source).expanduser()))
    md = source.with_suffix(".md") if source.suffix.lower() == ".docx" else source
    if not md.is_file():
        print(message("sync.error.missing_source", path=str(md)), file=sys.stderr)
        return ExitCode.ERROR
    try:
        outcome = sync_exam(md)
    except SyncError as error:
        print(error.message, file=sys.stderr)
        return int(error.exit_code)
    for line in outcome.lines:
        print(line)
    for problem in outcome.problems:
        print(problem, file=sys.stderr)
    return ExitCode.ERROR if outcome.problems else ExitCode.OK
