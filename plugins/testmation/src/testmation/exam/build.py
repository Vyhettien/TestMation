"""`build`: convert an exam Markdown file into a `.docx` through Pandoc."""

from __future__ import annotations

import argparse
import base64
import binascii
import contextlib
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import warnings
import zipfile
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree

from testmation.media import images
from testmation.core import paths, settings
from testmation.exam import docx_properties, front_matter, project
from testmation.templates import reference_docx, template_lookup
from testmation.cli import ExitCode
from testmation.i18n import message

READ_FORMAT = "markdown-fancy_lists-implicit_figures-smart-raw_html"
PANDOC_DPI = 96
_PANDOC_FAIL_ON_WARNING_EXIT = 3  # Pandoc's PandocFailOnWarningError (--fail-if-warnings)
# Generous: a 200-question exam takes seconds; only a hung Pandoc gets near this.
PANDOC_TIMEOUT_SECONDS = 600
DEFAULT_TEXT_WIDTH_TWIPS = 11906 - 2 * 1134  # A4 (11906) minus 2 cm left/right margins (1134 each)

_REMOTE_SCHEMES = frozenset({"http", "https", "ftp", "ftps"})
_TABLE_CELL_MARGINS_IN = 2 * 108 / 1440.0  # Pandoc's Table style: 108 twips left and right

_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_W = f"{{{_W_NS}}}"
_ALIGNED_DIV_STYLES = frozenset({"TM Center", "TM Right"})
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
_RAW_ATTRIBUTE_RE = re.compile(r"^\s*\{\s*=[^}\s]+\s*\}\s*$")
_ATX_HEADING_RE = re.compile(r"^ {0,3}#{1,6}(?:[ \t]|$)")
_SETEXT_UNDERLINE_RE = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
_CODE_SPAN_RE = re.compile(r"(`+).+?\1")
# Markdown reads a backslash and the character after it as one escape, scanning left to right,
# so `\\[4pt]` (a TeX row break with spacing) is an escaped backslash then `[`, never `\[`.
_BACKSLASH_ESCAPE_RE = re.compile(r"\\(.)", re.DOTALL)
_TEX_DELIMITER_PAIRS = (("(", ")"), ("[", "]"))
_TEX_LIKE_RE = re.compile(r"[\\^_{]")
_TEXT_TEX_DELIMITER_RE = re.compile(r"\\[()\[\]]")


def _tex_delimiter_lines(prose: str) -> list[int]:
    """Line numbers where a `\\(..\\)` or `\\[..\\]` whose content looks like TeX (a command,
    ^, _ or braces) opens. Escaped brackets around plain words, such as `\\[TF\\]`, are fine.
    `prose` is the source with code removed, one line per source line.

    The content may span lines (display math with `\\[` and `\\]` on lines of their own). A
    later opener of the same kind replaces an unclosed one, so a lone `\\[` is not paired with
    a later `\\[ONE\\]`; openers of the other kind may sit inside, as in `\\[ f\\(x\\) \\]`.

    An escaped backslash right before the closer character, as in `\\(x^2\\\\)`, also ends the
    formula: Word would show `(x^2\\)`, TeX left as text. Only the closer is read this way; an
    escaped backslash before an opener character is a TeX row break such as `\\\\[4pt]`.
    """
    escapes = [(match.start(), match.group(1)) for match in _BACKSLASH_ESCAPE_RE.finditer(prose)]
    found: list[int] = []
    for opener, closer in _TEX_DELIMITER_PAIRS:
        open_at: int | None = None
        for position, char in escapes:
            if char == opener:
                open_at = position
                continue
            if open_at is None:
                continue
            if char == closer:
                content_end = position
            elif char == "\\" and prose[position + 2 : position + 3] == closer:
                content_end = position + 2  # the escaped backslash is part of the content
            else:
                continue
            if _TEX_LIKE_RE.search(prose[open_at + 2 : content_end]):
                found.append(prose.count("\n", 0, open_at) + 1)
            open_at = None
    return sorted(found)


_WIDTH_VALUE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(in|cm|mm|pt|pc|px|%)?\s*$", re.I)

_CONTAINER_INLINES = frozenset(
    {"Emph", "Underline", "Strong", "Strikeout", "Superscript", "Subscript", "SmallCaps", "Span"}
)


class _BuildError(Exception):
    """Expected failure during `build`, carrying a CLI exit code and localized text."""

    def __init__(self, exit_code: ExitCode, text: str) -> None:
        super().__init__(text)
        self.exit_code = exit_code
        self.message = text


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for `build`."""
    parser.add_argument("source", help=message("build.help.source"))
    parser.add_argument("-o", "--output", default=None, help=message("build.help.output"))
    parser.add_argument(
        "--platform",
        choices=sorted(template_lookup.VALID_PLATFORMS),
        default=None,
        help=message("build.help.platform"),
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def _write_bytes_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise


def _write_json_atomic(path: Path, payload: object) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    _write_bytes_atomic(path, text.encode("utf-8"))


def _read_project_json(marker_path: Path) -> dict[str, object]:
    if not marker_path.is_file():
        return {}
    try:
        data = json.loads(marker_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.invalid_project_json", path=str(marker_path)),
        ) from error
    if not isinstance(data, dict):
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.invalid_project_json", path=str(marker_path)),
        )
    return data


def _resolve_reference_name(project_data: dict[str, object]) -> str:
    recorded = project_data.get("reference_docx")
    if isinstance(recorded, str) and recorded.strip():
        return recorded.strip()
    # The Word file chosen in the settings of the template the exam was made with; an exam
    # without a recorded template uses the active template's choice.
    recorded_template = project_data.get("template")
    template_name = recorded_template.get("name") if isinstance(recorded_template, dict) else None
    configured = settings.get_value("reference_docx", template_name if isinstance(template_name, str) else None)
    if isinstance(configured, str) and configured.strip():
        return configured.strip()
    return "default"


def _resolve_reference_path(ref_name: str) -> Path:
    if ref_name == "default":
        ref_path = paths.default_reference_docx()
    else:
        if (
            not ref_name
            or ".." in ref_name
            or "/" in ref_name
            or "\\" in ref_name
            or ":" in ref_name
            or Path(ref_name).is_absolute()
        ):
            raise _BuildError(
                ExitCode.ERROR,
                message("build.error.invalid_reference_name", name=ref_name),
            )
        filename = ref_name if ref_name.lower().endswith(".docx") else f"{ref_name}.docx"
        word_dir = paths.template_to_test_dir() / "word"
        ref_path = word_dir / filename
        if word_dir.is_dir():
            word_resolved = word_dir.resolve()
            if ref_path.exists() and ref_path.resolve().parent != word_resolved:
                raise _BuildError(
                    ExitCode.ERROR,
                    message("build.error.invalid_reference_name", name=ref_name),
                )

    if not ref_path.is_file():
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.missing_reference", name=ref_name, path=str(ref_path)),
        )

    try:
        missing = reference_docx.missing_styles(ref_path)
    except reference_docx.NotAWordDocument as error:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.invalid_reference", path=str(ref_path)),
        ) from error
    if missing:
        raise _BuildError(
            ExitCode.ERROR,
            message(
                "build.error.missing_styles",
                path=str(ref_path),
                styles=", ".join(missing),
            ),
        )
    return ref_path


def _resolve_platform(
    cli_platform: str | None,
    project_data: dict[str, object],
    *,
    is_primary: bool,
    marker_path: Path,
) -> str:
    recorded = project_data.get("platform")
    has_recorded = isinstance(recorded, str) and recorded in template_lookup.VALID_PLATFORMS
    if is_primary and has_recorded:
        # the primary set keeps the platform recorded in project.json; a contradicting
        # --platform would make the baseline and project.json disagree.
        if cli_platform and cli_platform != recorded:
            raise _BuildError(
                ExitCode.ERROR,
                message(
                    "build.error.platform_conflict",
                    platform=cli_platform,
                    recorded=str(recorded),
                    path=str(marker_path),
                ),
            )
        return str(recorded)
    if cli_platform:
        # A secondary set, or an exam with no recorded platform.
        return cli_platform
    if has_recorded:
        return str(recorded)
    configured = settings.get_value("platform")
    if isinstance(configured, str) and configured:
        for tpl in template_lookup.loaded_templates():
            if tpl.name == configured and tpl.platform in template_lookup.VALID_PLATFORMS:
                return tpl.platform
        if configured in template_lookup.VALID_PLATFORMS:
            return configured
    return ""


def _read_text_width_twips(ref_path: Path) -> int:
    try:
        with zipfile.ZipFile(ref_path) as archive:
            doc_bytes = archive.read("word/document.xml")
        root = ElementTree.fromstring(doc_bytes)
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
        return DEFAULT_TEXT_WIDTH_TWIPS

    sect_pr = root.find(f".//{_W}sectPr")
    if sect_pr is None:
        return DEFAULT_TEXT_WIDTH_TWIPS
    pg_sz = sect_pr.find(f"{_W}pgSz")
    pg_mar = sect_pr.find(f"{_W}pgMar")
    if pg_sz is None or pg_mar is None:
        return DEFAULT_TEXT_WIDTH_TWIPS
    try:
        page_w = int(pg_sz.get(f"{_W}w") or "0")
        left = int(pg_mar.get(f"{_W}left") or "0")
        right = int(pg_mar.get(f"{_W}right") or "0")
    except ValueError:
        return DEFAULT_TEXT_WIDTH_TWIPS
    usable = page_w - left - right
    return usable if usable > 0 else DEFAULT_TEXT_WIDTH_TWIPS


def _accepted_docx_hashes(meta: dict[str, object]) -> set[str]:
    """The.docx hashes a baseline record vouches for.

    `pending_docx_sha256` is the hash of the file a build was about to move into place; it is
    written before the move and dropped after the record is final, so an interrupted build is
    never mistaken for a Word edit.
    """
    hashes: set[str] = set()
    for key in ("docx_sha256", "pending_docx_sha256"):
        value = meta.get(key)
        if isinstance(value, str) and value:
            hashes.add(value)
    return hashes


def _read_baseline_meta(baseline_meta_path: Path, output: Path) -> dict[str, object]:
    try:
        text = baseline_meta_path.read_text(encoding="utf-8-sig")
    except OSError as error:
        reason = error.strerror or str(error)
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.io", path=str(baseline_meta_path), reason=reason),
        ) from error
    invalid = _BuildError(
        ExitCode.ERROR,
        message("build.error.invalid_baseline", path=str(baseline_meta_path), output=str(output)),
    )
    try:
        meta = json.loads(text)
    except ValueError as error:
        raise invalid from error
    if not isinstance(meta, dict) or not _accepted_docx_hashes(meta):
        raise invalid
    return meta


def _output_key(output: Path, exam_dir: Path) -> str:
    """How a baseline record names its .docx: relative to the exam folder when inside it."""
    try:
        return output.relative_to(exam_dir).as_posix()
    except ValueError:
        return str(output)


def _check_baseline_owner(
    meta: dict[str, object], output: Path, exam_dir: Path, baseline_meta_path: Path
) -> None:
    """Records are named by the output's stem, so `-o` to another folder and the default output
    share one. Stop when the record belongs to another.docx that still exists: replacing it
    would make that file look Word-edited (exit 7) at its next build."""
    recorded = meta.get("docx")
    if not isinstance(recorded, str) or not recorded or recorded == _output_key(output, exam_dir):
        return
    other = Path(recorded) if Path(recorded).is_absolute() else exam_dir / recorded
    if other.exists():
        raise _BuildError(
            ExitCode.ERROR,
            message(
                "build.error.baseline_shared",
                output=str(output),
                other=str(other),
                path=str(baseline_meta_path),
            ),
        )


def _read_record_of_missing_output(baseline_meta_path: Path) -> dict[str, object] | None:
    """The record left for an output that is no longer there, or None when there is none.

    A damaged record is not an error here: the user is told to move the .docx away to rebuild
    after a damaged record (build.error.invalid_baseline), and this build replaces the record.
    """
    if not baseline_meta_path.is_file():
        return None
    try:
        meta = json.loads(baseline_meta_path.read_text(encoding="utf-8-sig"))
    except ValueError:
        return None
    except OSError as error:
        reason = error.strerror or str(error)
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.io", path=str(baseline_meta_path), reason=reason),
        ) from error
    return meta if isinstance(meta, dict) else None


def _check_existing_output(
    output: Path, baseline_meta_path: Path, exam_dir: Path
) -> tuple[dict[str, object], str | None]:
    """Stop unless the existing output (if any) is exactly what an earlier build wrote.

    Returns the baseline record (empty when there is no output) and the hash of the
    existing output (None when there is none).
    """
    if not output.exists():
        recorded_meta = _read_record_of_missing_output(baseline_meta_path)
        if recorded_meta is not None:
            _check_baseline_owner(recorded_meta, output, exam_dir, baseline_meta_path)
        return {}, None

    if not baseline_meta_path.is_file():
        # Nothing proves the file is unchanged: it may hold Word edits, so never overwrite it.
        raise _BuildError(
            ExitCode.ERROR,
            message(
                "build.error.output_without_baseline",
                path=str(baseline_meta_path),
                output=str(output),
            ),
        )
    meta = _read_baseline_meta(baseline_meta_path, output)
    _check_baseline_owner(meta, output, exam_dir, baseline_meta_path)
    try:
        current_sha = _sha256_file(output)
    except OSError as error:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.output_locked", path=str(output)),
        ) from error
    if current_sha not in _accepted_docx_hashes(meta) and _has_unsynced_word_edits(output, baseline_meta_path):
        raise _BuildError(
            ExitCode.UNSYNCED_WORD_EDITS,
            message("build.error.unsynced_edits", path=str(output)),
        )

    try:
        with open(output, "r+b"):
            pass
    except OSError as error:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.output_locked", path=str(output)),
        ) from error
    return meta, current_sha


def _has_unsynced_word_edits(output: Path, baseline_meta_path: Path) -> bool:
    """The shared test of `sync`: a .docx Word only saved again is not edited."""
    from testmation.exam import sync

    try:
        return sync.docx_differs_from_baseline(output, baseline_meta_path)
    except sync.SyncError as error:
        raise _BuildError(ExitCode.ERROR, error.message) from error


class _SourceScan(NamedTuple):
    """What a line scan of the Markdown source finds, to cross-check Pandoc's AST."""

    fenced_count: int  # fenced code blocks (raw-attribute fences excluded)
    indented_lines: list[int]  # start lines of candidate indented code blocks
    atx_count: int  # `#` heading lines that Pandoc reads as headings
    setext_lines: list[int]  # `===`/`---` lines that underline the line above (setext heading)
    tex_delimiter_lines: list[int]  # lines opening `\(..\)` or `\[..\]` around TeX
    unescaped_dollars: int  # `$` characters not escaped as `\$`, anywhere in the source


def _scan_markdown_code_blocks(md_text: str) -> _SourceScan:
    """Count fenced code blocks and `#` headings; locate indented code and setext underlines."""
    lines = md_text.splitlines()
    fenced_count = 0
    indented_lines: list[int] = []
    atx_count = 0
    setext_lines: list[int] = []
    # The source with fenced code and code spans blanked, one entry per line, so that TeX
    # delimiters are paired across lines without looking into code.
    prose_lines = [""] * len(lines)
    fence_char = ""
    fence_len = 0
    # Kind of the previous two lines outside code blocks: "blank", "text", or "block" (a
    # `#` heading or a closing fence, after which Pandoc starts a new block without a blank).
    prev_kind = "blank"
    prev_prev_kind = "blank"
    in_indented = False

    for lineno, line in enumerate(lines, start=1):
        if fence_char:
            # Closing fence (as Pandoc reads it): up to 3 spaces, at least as many fence
            # characters as the opening fence, then only whitespace.
            close = _FENCE_CLOSE_RE.match(line)
            if close is not None and close.group(1)[0] == fence_char and len(close.group(1)) >= fence_len:
                fence_char = ""
                fence_len = 0
                prev_prev_kind, prev_kind = prev_kind, "block"
            continue

        match = _FENCE_OPEN_RE.match(line)
        if match is not None and not (match.group(1)[0] == "`" and "`" in match.group(2)):
            fence_char = match.group(1)[0]
            fence_len = len(match.group(1))
            # A raw-attribute fence (```{=openxml}) becomes a RawBlock, not a CodeBlock.
            if _RAW_ATTRIBUTE_RE.match(match.group(2)) is None:
                fenced_count += 1
            in_indented = False
            prev_prev_kind, prev_kind = prev_kind, "text"
            continue

        if not line.strip():
            in_indented = False
            prev_prev_kind, prev_kind = prev_kind, "blank"
            continue

        # Pandoc wants a blank line (or the end of a heading or code block) before any heading,
        # so a setext heading is such a text line underlined by `===` or `---`.
        if (
            prev_kind == "text"
            and prev_prev_kind in ("blank", "block")
            and _SETEXT_UNDERLINE_RE.match(line)
        ):
            setext_lines.append(lineno)
        is_atx = _ATX_HEADING_RE.match(line) is not None
        if is_atx and prev_kind in ("blank", "block"):
            atx_count += 1
        prose_lines[lineno - 1] = _CODE_SPAN_RE.sub("", line)

        is_indented = line.startswith("    ") or line.startswith("\t")
        if is_indented and (prev_kind == "blank" or in_indented):
            if not in_indented:
                indented_lines.append(lineno)
            in_indented = True
        else:
            in_indented = False
        prev_prev_kind, prev_kind = prev_kind, ("block" if is_atx else "text")

    return _SourceScan(
        fenced_count,
        indented_lines,
        atx_count,
        setext_lines,
        _tex_delimiter_lines("\n".join(prose_lines)),
        _count_unescaped_dollars(md_text),
    )


def _count_unescaped_dollars(text: str) -> int:
    count = 0
    backslashes = 0
    for char in text:
        if char == "\\":
            backslashes += 1
            continue
        if char == "$" and backslashes % 2 == 0:
            count += 1
        backslashes = 0
    return count


def _dollars_accounted_for(node: object) -> int:
    """`$` characters of the source that the AST explains: math delimiters, and `$` inside
    code or link and image targets (counted the same way as in the source)."""
    if isinstance(node, list):
        return sum(_dollars_accounted_for(item) for item in node)
    if not isinstance(node, dict):
        return 0
    tag = node.get("t")
    content = node.get("c")
    if tag == "Math" and isinstance(content, list) and content and isinstance(content[0], dict):
        return 4 if content[0].get("t") == "DisplayMath" else 2
    if tag in ("Code", "CodeBlock") and isinstance(content, list) and len(content) >= 2:
        return _count_unescaped_dollars(str(content[1]))
    if tag in ("Link", "Image") and isinstance(content, list) and len(content) >= 3:
        target = content[2]
        target_dollars = sum(_count_unescaped_dollars(str(part)) for part in target) if isinstance(target, list) else 0
        return target_dollars + _dollars_accounted_for(content[1])
    return sum(_dollars_accounted_for(value) for value in node.values())


def _run_pandoc(args: list[str], *, cwd: Path | None = None) -> str:
    """Run Pandoc; every path in `args` must be absolute or relative to `cwd`."""
    import pypandoc

    pandoc_path = pypandoc.get_pandoc_path()
    try:
        proc = subprocess.run(
            [pandoc_path, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            cwd=cwd,
            timeout=PANDOC_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.pandoc_timeout", seconds=PANDOC_TIMEOUT_SECONDS),
        ) from error
    stderr_text = proc.stderr.strip()
    if proc.returncode == _PANDOC_FAIL_ON_WARNING_EXIT:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.pandoc_warning", details=stderr_text),
        )
    if proc.returncode != 0:
        details = stderr_text or proc.stdout.strip() or f"exit {proc.returncode}"
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.pandoc_failed", returned=proc.returncode, details=details),
        )
    if stderr_text:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.pandoc_warning", details=stderr_text),
        )
    return proc.stdout


class _TableCell(NamedTuple):
    blocks: list[dict[str, object]]
    first_column: int  # -1 for the caption, which spans the whole table
    column_span: int
    row_span: int


def _iter_table_cell_blocks(table_content: list[object]) -> list[list[dict[str, object]]]:
    return [cell.blocks for cell in _iter_table_cells(table_content)]


def _iter_table_cells(table_content: list[object]) -> list[_TableCell]:
    cells: list[_TableCell] = []
    # Table: [attr, caption, colspecs, head, bodies, foot]
    caption = table_content[1]
    if isinstance(caption, list) and len(caption) >= 2 and isinstance(caption[1], list):
        cells.append(_TableCell(caption[1], -1, 0, 1))

    def _collect_rows(rows: object) -> None:
        if not isinstance(rows, list):
            return
        for row in rows:
            if not isinstance(row, list) or len(row) < 2 or not isinstance(row[1], list):
                continue
            column = 0
            for cell in row[1]:
                # Cell: [attr, alignment, row span, column span, blocks]
                if isinstance(cell, list) and len(cell) >= 5 and isinstance(cell[4], list):
                    row_span = cell[2] if isinstance(cell[2], int) and cell[2] > 0 else 1
                    column_span = cell[3] if isinstance(cell[3], int) and cell[3] > 0 else 1
                    cells.append(_TableCell(cell[4], column, column_span, row_span))
                    column += column_span

    head = table_content[3]
    if isinstance(head, list) and len(head) >= 2:
        _collect_rows(head[1])

    bodies = table_content[4]
    if isinstance(bodies, list):
        for body in bodies:
            if isinstance(body, list) and len(body) >= 4:
                _collect_rows(body[2])
                _collect_rows(body[3])

    foot = table_content[5]
    if isinstance(foot, list) and len(foot) >= 2:
        _collect_rows(foot[1])

    return cells


def _table_cell_image_widths(table_content: list[object], text_width_in: float) -> list[float]:
    """Widest image (inches) for each cell of `_iter_table_cells`, so the table stays inside
    the text area: the cell's columns (relative widths from Pandoc, else an equal share) minus
    the cell margins of the Table style."""
    colspecs = table_content[2] if isinstance(table_content[2], list) else []
    column_count = max(1, len(colspecs))
    column_widths: list[float] = []
    for spec in colspecs:
        width = spec[1] if isinstance(spec, list) and len(spec) >= 2 else None
        if isinstance(width, dict) and width.get("t") == "ColWidth" and isinstance(width.get("c"), (int, float)):
            column_widths.append(float(width["c"]) * text_width_in)
        else:
            column_widths.append(text_width_in / column_count)
    if not column_widths:
        column_widths = [text_width_in]

    cells = _iter_table_cells(table_content)
    # A row span moves later cells of the rows below to the right of where they are listed;
    # rather than track that, every cell then gets the narrowest column.
    has_row_span = any(cell.row_span > 1 for cell in cells)
    widths: list[float] = []
    for cell in cells:
        if cell.first_column < 0:
            available = text_width_in
        elif has_row_span or cell.first_column + cell.column_span > len(column_widths):
            available = min(column_widths)
        else:
            available = sum(column_widths[cell.first_column : cell.first_column + cell.column_span])
        widths.append(max(0.1, available - _TABLE_CELL_MARGINS_IN))
    return widths


def _raise_for_raw(content: object) -> None:
    """Refuse a RawInline/RawBlock: the docx writer drops raw TeX without a warning, and
    hand-written Word code is not allowed in v1."""
    raw_format, raw_text = "", ""
    if isinstance(content, list) and len(content) >= 2:
        raw_format, raw_text = str(content[0]), str(content[1])
    excerpt = " ".join(raw_text.split())
    if len(excerpt) > 80:
        excerpt = excerpt[:77] + "..."
    if raw_format.lower() in ("tex", "latex"):
        raise _BuildError(ExitCode.ERROR, message("build.error.raw_tex", text=excerpt))
    raise _BuildError(
        ExitCode.ERROR,
        message("build.error.raw_block", format=raw_format, text=excerpt),
    )


def _inspect_inlines_for_forbidden(inlines: object, stats: dict[str, object]) -> None:
    if not isinstance(inlines, list):
        return
    for inline in inlines:
        if not isinstance(inline, dict):
            continue
        tag = inline.get("t")
        content = inline.get("c")
        if tag == "RawInline":
            _raise_for_raw(content)
        if tag in _CONTAINER_INLINES and isinstance(content, list):
            if tag == "Span":
                _inspect_inlines_for_forbidden(content[1], stats)
            else:
                _inspect_inlines_for_forbidden(content, stats)
        elif tag == "Quoted" and isinstance(content, list) and len(content) >= 2:
            _inspect_inlines_for_forbidden(content[1], stats)
        elif tag == "Cite" and isinstance(content, list) and len(content) >= 2:
            _inspect_inlines_for_forbidden(content[1], stats)
        elif tag in ("Link", "Image") and isinstance(content, list) and len(content) >= 2:
            _inspect_inlines_for_forbidden(content[1], stats)
        elif tag == "Note" and isinstance(content, list):
            _inspect_blocks_for_forbidden(content, stats)


def _inspect_blocks_for_forbidden(blocks: object, stats: dict[str, object]) -> None:
    if not isinstance(blocks, list):
        return
    for block in blocks:
        if not isinstance(block, dict):
            continue
        tag = block.get("t")
        content = block.get("c")
        if tag in ("BulletList", "OrderedList"):
            raise _BuildError(ExitCode.ERROR, message("build.error.forbidden_list", kind=tag))
        if tag == "DefinitionList":
            raise _BuildError(ExitCode.ERROR, message("build.error.forbidden_definition_list"))
        if tag == "BlockQuote":
            raise _BuildError(ExitCode.ERROR, message("build.error.forbidden_blockquote"))
        if tag == "HorizontalRule":
            # `***`, `---`, `- - -`, `___` lose their characters and leave a textless paragraph.
            raise _BuildError(ExitCode.ERROR, message("build.error.forbidden_rule"))
        if tag == "RawBlock":
            _raise_for_raw(content)
        if tag == "CodeBlock":
            stats["code_blocks"] = int(stats["code_blocks"]) + 1
        elif tag in ("Para", "Plain"):
            _inspect_inlines_for_forbidden(content, stats)
        elif tag == "LineBlock" and isinstance(content, list):
            for line_inlines in content:
                _inspect_inlines_for_forbidden(line_inlines, stats)
        elif tag == "Header":
            stats["headers"] = int(stats["headers"]) + 1
            if isinstance(content, list) and len(content) >= 3:
                _inspect_inlines_for_forbidden(content[2], stats)
        elif tag == "Div" and isinstance(content, list) and len(content) >= 2:
            _inspect_blocks_for_forbidden(content[1], stats)
        elif tag == "Figure" and isinstance(content, list) and len(content) >= 3:
            caption = content[1]
            if isinstance(caption, list) and len(caption) >= 2:
                _inspect_blocks_for_forbidden(caption[1], stats)
            _inspect_blocks_for_forbidden(content[2], stats)
        elif tag == "Table" and isinstance(content, list) and len(content) >= 6:
            for cell_blocks in _iter_table_cell_blocks(content):
                _inspect_blocks_for_forbidden(cell_blocks, stats)


def _first_text_with_tex_delimiter(node: object) -> str | None:
    """The first word of text (outside math and code) that holds `\\(`, `\\)`, `\\[` or `\\]`,
    such as `\\(x^2\\)` written in the source as `\\\\(x^2\\\\)`: Word would show it as is.
    Pandoc keeps a word without spaces in one Str node, so each Str is checked on its own."""
    if isinstance(node, list):
        for item in node:
            found = _first_text_with_tex_delimiter(item)
            if found is not None:
                return found
        return None
    if not isinstance(node, dict):
        return None
    tag = node.get("t")
    content = node.get("c")
    if tag == "Str":
        text = str(content)
        return text if _TEXT_TEX_DELIMITER_RE.search(text) else None
    if tag in ("Math", "Code", "CodeBlock", "RawInline", "RawBlock"):
        return None
    return _first_text_with_tex_delimiter(list(node.values()))


def _validate_forbidden_constructs(ast: dict[str, object], scan: _SourceScan) -> None:
    # these delimiter mistakes leave raw TeX as plain text with no Pandoc warning.
    if scan.tex_delimiter_lines:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.math_tex_delimiters", line=str(scan.tex_delimiter_lines[0])),
        )
    tex_text = _first_text_with_tex_delimiter(ast)
    if tex_text is not None:
        raise _BuildError(ExitCode.ERROR, message("build.error.math_tex_text", text=tex_text))
    if scan.unescaped_dollars > _dollars_accounted_for(ast):
        raise _BuildError(ExitCode.ERROR, message("build.error.math_dollar"))

    stats: dict[str, object] = {"code_blocks": 0, "headers": 0}
    _inspect_blocks_for_forbidden(ast.get("blocks"), stats)
    if int(stats["code_blocks"]) > scan.fenced_count:
        line_str = str(scan.indented_lines[0]) if scan.indented_lines else "?"
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.forbidden_indented_code", line=line_str),
        )
    # Heading 1/2 only for `#`/`##` lines: a text line underlined by `===`/`---` would become a
    # fake part or question heading. Both checks must agree so that neither alone misfires.
    if int(stats["headers"]) > scan.atx_count and scan.setext_lines:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.forbidden_setext_heading", line=str(scan.setext_lines[0])),
        )


def _parse_width_inches(raw: str, max_width_in: float, natural_w_in: float) -> float | None:
    match = _WIDTH_VALUE_RE.match(raw)
    if match is None:
        return None
    val = float(match.group(1))
    unit = (match.group(2) or "px").lower()
    if unit == "in":
        return val
    if unit == "cm":
        return val / 2.54
    if unit == "mm":
        return val / 25.4
    if unit == "pt":
        return val / 72.0
    if unit == "pc":
        return val / 6.0
    if unit == "px":
        return val / float(PANDOC_DPI)
    if unit == "%":
        base = min(max_width_in, natural_w_in) if natural_w_in > 0 else max_width_in
        return (val / 100.0) * base
    return None


def _is_network_path(text: str) -> bool:
    """True for a UNC path: two leading separators, `/` or `\\` in any mix (Windows accepts
    both), which also covers the `\\\\?\\` and `\\\\.\\` device forms."""
    return len(text) >= 2 and text[0] in "/\\" and text[1] in "/\\"


def _locate_image_file(raw_src: str, source: Path) -> Path:
    unquoted = urllib.parse.unquote(raw_src)
    candidates: list[Path] = []
    for text in (unquoted, raw_src):
        candidate = Path(text)
        if candidate.is_absolute():
            candidates.append(Path(os.path.abspath(candidate)))
        else:
            candidates.append(Path(os.path.abspath(source.parent / candidate)))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise _BuildError(
        ExitCode.ERROR,
        message(
            "build.error.missing_image",
            image=raw_src,
            path=str(candidates[0]),
            source=str(source),
        ),
    )


def _decode_data_uri(raw_src: str, shown_src: str, converted_dir: Path) -> Path:
    """Write the bytes of a `data:` image under.testmation/ so it is converted like a file."""
    header, separator, payload = raw_src.partition(",")
    try:
        if not separator:
            raise ValueError("no ',' in data URI")
        if header.lower().endswith(";base64"):
            data = base64.b64decode("".join(urllib.parse.unquote(payload).split()), validate=True)
        else:
            data = urllib.parse.unquote_to_bytes(payload)
    except (ValueError, binascii.Error) as error:
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.invalid_image", image=shown_src, path=shown_src, reason=str(error)),
        ) from error
    decoded = converted_dir / "_data" / f"{_sha256_bytes(data)[:16]}.src"
    if not decoded.is_file():
        decoded.parent.mkdir(parents=True, exist_ok=True)
        decoded.write_bytes(data)
    return decoded


def _choose_target_stem(
    img_path: Path,
    source_dir: Path,
    converted_dir: Path,
    used_stems: set[Path],
    external_index: int,
) -> Path:
    try:
        rel = img_path.relative_to(Path(os.path.abspath(source_dir)))
        base_stem = converted_dir / rel.parent / img_path.stem
    except ValueError:
        base_stem = converted_dir / f"_ext_{external_index}" / img_path.stem

    candidate = base_stem
    suffix_num = 2
    while candidate in used_stems:
        candidate = base_stem.with_name(f"{base_stem.name}_{suffix_num}")
        suffix_num += 1
    used_stems.add(candidate)
    return candidate


def _convert_and_clamp_image(
    inline: dict[str, object],
    *,
    source: Path,
    converted_dir: Path,
    max_width_in: float,
    cache: dict[Path, tuple[Path, float]],
    used_stems: set[Path],
    images_hashes: dict[str, str],
) -> None:
    from PIL import Image as pillow

    content = inline.get("c")
    if not isinstance(content, list) or len(content) < 3:
        return
    attr, _alt, target = content[0], content[1], content[2]
    if not isinstance(target, list) or len(target) < 1 or not isinstance(target[0], str):
        return
    raw_src = target[0]
    shown_src = raw_src if len(raw_src) <= 80 else raw_src[:77] + "..."
    if urllib.parse.urlsplit(raw_src).scheme.lower() in _REMOTE_SCHEMES:
        # Builds never touch the network; web images come in through `fetch-image`.
        raise _BuildError(ExitCode.ERROR, message("build.error.remote_image", image=shown_src))
    if _is_network_path(raw_src) or _is_network_path(urllib.parse.unquote(raw_src)):
        # A UNC path (//host/share, \\host\share) makes Windows connect to the host over SMB,
        # possibly sending the user's credentials; refuse it before touching the file system.
        raise _BuildError(ExitCode.ERROR, message("build.error.network_image", image=shown_src))

    if raw_src[:5].lower() == "data:":
        # A self-contained .md (export-md): the image bytes are part of the .md, which
        # md_sha256 already covers, so no separate image hash is recorded.
        img_path = _decode_data_uri(raw_src, shown_src, converted_dir)
        target_stem = img_path.with_suffix("")
    else:
        img_path = _locate_image_file(raw_src, source)
        if raw_src not in images_hashes:
            images_hashes[raw_src] = _sha256_file(img_path)
        target_stem = None

    if img_path in cache:
        converted_path, natural_w_in = cache[img_path]
    else:
        if target_stem is None:
            target_stem = _choose_target_stem(
                img_path,
                source.parent,
                converted_dir,
                used_stems,
                len(cache) + 1,
            )
        try:
            converted_path = images.convert_file(img_path, target_stem)
        except images.NotAnImage as error:
            raise _BuildError(
                ExitCode.ERROR,
                message(
                    "build.error.invalid_image",
                    image=shown_src,
                    path=str(img_path),
                    reason=str(error),
                ),
            ) from error
        except OSError as error:
            reason = error.strerror or str(error)
            raise _BuildError(
                ExitCode.ERROR,
                message("build.error.io", path=str(target_stem.parent), reason=reason),
            ) from error
        with warnings.catch_warnings():
            # The converted image passed convert_file, which already accepted its size; Pillow's
            # raw English DecompressionBombWarning must not reach the user (see convert_file).
            warnings.simplefilter("ignore", pillow.DecompressionBombWarning)
            with pillow.open(converted_path) as converted_img:
                # The printed width Pandoc will use: the recorded dpi, else Pandoc's 72 dpi.
                natural_w_in = converted_img.width / images.dpi_of(converted_img)[0]
        cache[img_path] = (converted_path, natural_w_in)

    target[0] = urllib.parse.quote(converted_path.relative_to(converted_dir).as_posix(), safe="/")

    if isinstance(attr, list) and len(attr) >= 3 and isinstance(attr[2], list):
        kv_pairs: list[list[str]] = attr[2]
        explicit_width: float | None = None
        for pair in kv_pairs:
            if isinstance(pair, list) and len(pair) == 2 and pair[0] == "width":
                explicit_width = _parse_width_inches(str(pair[1]), max_width_in, natural_w_in)
                break
        if (explicit_width is not None and explicit_width > max_width_in) or (
            explicit_width is None and natural_w_in > max_width_in
        ):
            new_pairs = [
                pair
                for pair in kv_pairs
                if not (isinstance(pair, list) and len(pair) == 2 and pair[0] in ("width", "height"))
            ]
            new_pairs.append(["width", f"{max_width_in:.4f}in"])
            attr[2] = new_pairs


def _process_images_in_inlines(inlines: object, **ctx: object) -> None:
    if not isinstance(inlines, list):
        return
    for inline in inlines:
        if not isinstance(inline, dict):
            continue
        tag = inline.get("t")
        content = inline.get("c")
        if tag == "Image":
            _convert_and_clamp_image(inline, **ctx)  # type: ignore[arg-type]
            if isinstance(content, list) and len(content) >= 2:
                _process_images_in_inlines(content[1], **ctx)
        elif tag in _CONTAINER_INLINES and isinstance(content, list):
            if tag == "Span":
                _process_images_in_inlines(content[1], **ctx)
            else:
                _process_images_in_inlines(content, **ctx)
        elif tag in ("Quoted", "Cite", "Link") and isinstance(content, list) and len(content) >= 2:
            _process_images_in_inlines(content[1], **ctx)
        elif tag == "Note" and isinstance(content, list):
            _process_images_in_blocks(content, **ctx)


def _process_images_in_blocks(blocks: object, **ctx: object) -> None:
    if not isinstance(blocks, list):
        return
    for block in blocks:
        if not isinstance(block, dict):
            continue
        tag = block.get("t")
        content = block.get("c")
        if tag in ("Para", "Plain"):
            _process_images_in_inlines(content, **ctx)
        elif tag == "LineBlock" and isinstance(content, list):
            for line_inlines in content:
                _process_images_in_inlines(line_inlines, **ctx)
        elif tag == "Header" and isinstance(content, list) and len(content) >= 3:
            _process_images_in_inlines(content[2], **ctx)
        elif tag == "Div" and isinstance(content, list) and len(content) >= 2:
            _process_images_in_blocks(content[1], **ctx)
        elif tag == "Figure" and isinstance(content, list) and len(content) >= 3:
            caption = content[1]
            if isinstance(caption, list) and len(caption) >= 2:
                _process_images_in_blocks(caption[1], **ctx)
            _process_images_in_blocks(content[2], **ctx)
        elif tag == "Table" and isinstance(content, list) and len(content) >= 6:
            # Pandoc fits images to the page width only, so a wide image in a cell would
            # push the table past the margins: clamp each to its own column.
            outer_width = float(ctx["max_width_in"])  # type: ignore[arg-type]
            cells = _iter_table_cells(content)
            widths = _table_cell_image_widths(content, outer_width)
            for cell, cell_width in zip(cells, widths, strict=True):
                _process_images_in_blocks(cell.blocks, **{**ctx, "max_width_in": min(outer_width, cell_width)})


def _rewrap(inline: dict[str, object], children: list[dict[str, object]]) -> dict[str, object]:
    """A copy of the container `inline` holding `children` instead of its own inlines."""
    tag = inline.get("t")
    content = inline.get("c")
    assert isinstance(content, list)
    if tag == "Span" or tag == "Quoted" or tag == "Cite":
        return {"t": tag, "c": [content[0], children]}
    if tag == "Link":
        return {"t": "Link", "c": [content[0], children, content[2]]}
    return {"t": tag, "c": children}


def _container_children(inline: dict[str, object]) -> list[dict[str, object]] | None:
    """The inlines inside a container inline (Strong, Emph, Span, Link,...), else None."""
    tag = inline.get("t")
    content = inline.get("c")
    if not isinstance(content, list):
        return None
    if tag in _CONTAINER_INLINES:
        children = content[1] if tag == "Span" and len(content) >= 2 else content
    elif tag in ("Quoted", "Cite") and len(content) >= 2:
        children = content[1]
    elif tag == "Link" and len(content) >= 3:
        children = content[1]
    else:
        return None
    return children if isinstance(children, list) else None


def _trim_spaces(segment: list[dict[str, object]], *, start: bool, end: bool) -> list[dict[str, object]]:
    first, last = 0, len(segment)
    while start and first < last and segment[first].get("t") in ("Space", "SoftBreak"):
        first += 1
    while end and last > first and segment[last - 1].get("t") in ("Space", "SoftBreak"):
        last -= 1
    return segment[first:last]


def _split_at_linebreaks(inlines: list[dict[str, object]]) -> list[list[dict[str, object]]]:
    """Split inlines at every hard line break, nested ones included.

    A break inside bold, italic, a link and so on closes the container at the break and
    reopens it on the next line, so `**a\\` + `b**` gives the same two paragraphs as `a\\` + `b`
    (one component line per `<w:p>`, no `<w:br>`).
    """
    segments: list[list[dict[str, object]]] = [[]]
    for inline in inlines:
        tag = inline.get("t")
        if tag == "LineBreak":
            segments.append([])
            continue
        if tag == "Note" and isinstance(inline.get("c"), list):
            segments[-1].append({"t": "Note", "c": _transform_blocks(inline["c"])})  # type: ignore[arg-type]
            continue
        children = _container_children(inline)
        if children is None:
            segments[-1].append(inline)
            continue
        child_segments = _split_at_linebreaks(children)
        last_index = len(child_segments) - 1
        for index, child_segment in enumerate(child_segments):
            if index > 0:
                segments.append([])
            trimmed = _trim_spaces(child_segment, start=index > 0, end=index < last_index)
            if trimmed or last_index == 0:
                segments[-1].append(_rewrap(inline, trimmed))
    return segments


def _split_top_level_linebreaks(inlines: list[dict[str, object]]) -> list[list[dict[str, object]]]:
    """One list of inlines per output paragraph: split at hard breaks, edges trimmed, empty
    lines dropped (no empty paragraphs)."""
    trimmed: list[list[dict[str, object]]] = []
    for segment in _split_at_linebreaks(inlines):
        kept = _trim_spaces(segment, start=True, end=True)
        if kept:
            trimmed.append(kept)
    return trimmed


def _is_standalone_image_para(inlines: list[dict[str, object]]) -> bool:
    has_image = False
    for inline in inlines:
        tag = inline.get("t")
        if tag == "Image":
            has_image = True
        elif tag not in ("Space", "SoftBreak"):
            return False
    return has_image


def _transform_code_block(block: dict[str, object]) -> dict[str, object] | None:
    content = block.get("c")
    if not isinstance(content, list) or len(content) < 2 or not isinstance(content[1], str):
        return None
    raw_code = content[1].replace("\r\n", "\n").replace("\r", "\n")
    if raw_code.endswith("\n"):
        raw_code = raw_code[:-1]
    lines = [line.expandtabs(4) for line in raw_code.split("\n") if line.strip()]
    if not lines:
        return None
    paras = [{"t": "Para", "c": [{"t": "Str", "c": line}]} for line in lines]
    return {"t": "Div", "c": [["", [], [["custom-style", "TM Code"]]], paras]}


def _custom_style_of_div(attr: object) -> str | None:
    if not isinstance(attr, list) or len(attr) < 3 or not isinstance(attr[2], list):
        return None
    for pair in attr[2]:
        if isinstance(pair, list) and len(pair) == 2 and pair[0] == "custom-style":
            return str(pair[1])
    return None


def _transform_blocks(
    blocks: list[dict[str, object]],
    *,
    in_aligned_div: bool = False,
    in_table_cell: bool = False,
) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for block in blocks:
        tag = block.get("t")
        content = block.get("c")

        if tag == "CodeBlock":
            converted = _transform_code_block(block)
            if converted is not None:
                out.append(converted)
            continue

        if tag in ("Para", "Plain") and isinstance(content, list):
            segments = _split_top_level_linebreaks(content)
            for seg in segments:
                para: dict[str, object] = {"t": tag, "c": seg}
                if (
                    tag == "Para"
                    and not in_aligned_div
                    and not in_table_cell
                    and _is_standalone_image_para(seg)
                ):
                    out.append({"t": "Div", "c": [["", [], [["custom-style", "TM Center"]]], [para]]})
                else:
                    out.append(para)
            continue

        if tag == "LineBlock" and isinstance(content, list):
            for line_inlines in content:
                if not isinstance(line_inlines, list):
                    continue
                for seg in _split_top_level_linebreaks(line_inlines):
                    para = {"t": "Para", "c": seg}
                    if not in_aligned_div and not in_table_cell and _is_standalone_image_para(seg):
                        out.append({"t": "Div", "c": [["", [], [["custom-style", "TM Center"]]], [para]]})
                    else:
                        out.append(para)
            continue

        if tag == "Header" and isinstance(content, list) and len(content) >= 3 and isinstance(content[2], list):
            segs = _split_top_level_linebreaks(content[2])
            if segs:
                merged: list[dict[str, object]] = []
                for idx, seg in enumerate(segs):
                    if idx > 0:
                        merged.append({"t": "Space"})
                    merged.extend(seg)
                out.append({"t": "Header", "c": [content[0], content[1], merged]})
            continue

        if tag == "Div" and isinstance(content, list) and len(content) >= 2 and isinstance(content[1], list):
            div_style = _custom_style_of_div(content[0])
            child_aligned = in_aligned_div or (div_style in _ALIGNED_DIV_STYLES)
            transformed_children = _transform_blocks(
                content[1],
                in_aligned_div=child_aligned,
                in_table_cell=in_table_cell,
            )
            out.append({"t": "Div", "c": [content[0], transformed_children]})
            continue

        if tag == "Table" and isinstance(content, list) and len(content) >= 6:
            for cell_blocks in _iter_table_cell_blocks(content):
                transformed_cell = _transform_blocks(
                    cell_blocks,
                    in_aligned_div=in_aligned_div,
                    in_table_cell=True,
                )
                cell_blocks[:] = transformed_cell
            out.append(block)
            continue

        out.append(block)
    return out


def _render_docx(
    ast: dict[str, object],
    *,
    tmp_docx: Path,
    ref_path: Path,
    converted_dir: Path,
    has_images: bool,
    metadata: dict[str, str],
) -> None:
    """Have Pandoc write the exam into `tmp_docx` (next to the output, not yet in place), then
    give it the Author and Status of the exam's metadata block (docx_properties)."""
    with tempfile.TemporaryDirectory() as tmp_dir_str:
        ast_path = Path(tmp_dir_str) / "exam.ast.json"
        ast_path.write_text(json.dumps(ast, ensure_ascii=False), encoding="utf-8")

        pandoc_args = [
            str(ast_path),
            "-f",
            "json",
            "-t",
            "docx",
            f"--reference-doc={ref_path}",
            f"--dpi={PANDOC_DPI}",
            # highlighting would add coloured *Tok character styles to inline code.
            "--syntax-highlighting=none",
            "--fail-if-warnings",
            "-o",
            str(tmp_docx),
        ]
        # Image targets are relative to the converted-image folder. Pandoc runs inside it
        # instead of getting --resource-path, which it would split at ';' (':' on POSIX), a
        # character that exam folder names may contain.
        _run_pandoc(pandoc_args, cwd=converted_dir if has_images else None)
    try:
        docx_properties.write_core(tmp_docx, metadata)
    except (OSError, zipfile.BadZipFile) as error:
        reason = getattr(error, "strerror", None) or str(error)
        raise _BuildError(ExitCode.ERROR, message("build.error.io", path=str(tmp_docx), reason=reason)) from error


def _write_baseline_files(
    baseline_dir: Path,
    files: list[tuple[Path, bytes]],
) -> None:
    try:
        for path, data in files:
            _write_bytes_atomic(path, data)
    except OSError as error:
        reason = error.strerror or str(error)
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.io", path=str(baseline_dir), reason=reason),
        ) from error


def _json_bytes(payload: object) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _remove_stale_temp_docx(output: Path) -> None:
    """Remove temp files that an earlier, killed build of `output` left next to it."""
    prefix = f".{output.name}."
    for leftover in output.parent.iterdir():
        name = leftover.name
        if name.startswith(prefix) and (name.endswith(".tmp") or name.endswith(".tmp.docx")):
            try:
                leftover.unlink()
            except OSError as error:
                reason = error.strerror or str(error)
                raise _BuildError(
                    ExitCode.ERROR,
                    message("build.error.io", path=str(leftover), reason=reason),
                ) from error


def _write_docx_and_baseline(
    ast: dict[str, object],
    *,
    output: Path,
    ref_path: Path,
    converted_dir: Path,
    has_images: bool,
    baseline_dir: Path,
    baseline_meta_path: Path,
    previous_meta: dict[str, object],
    existing_docx_sha: str | None,
    md_bytes: bytes,
    final_meta: dict[str, object],
    metadata: dict[str, str],
) -> None:
    """Write the .docx and its baseline so that the record always says which baseline.md and
    AST go with which.docx, and no failure (or kill) leaves a state that the next build reads
    as unsynced Word edits.

    Order: render to a temp file and read it back; write the new baseline.md and AST under
    staging names; record their hashes and the new.docx hash as pending, next to the hashes of
    the files still in place; move the .docx into place; move the staged files into place; then
    write the final record. If the .docx cannot be moved, the staged files go and the previous
    record comes back, so the old.docx and its old baseline stay together. After the move,
    every file can be matched to its .docx by hash (`md_sha256`/`ast_sha256` for
    `docx_sha256`, the `pending_*` hashes for `pending_docx_sha256`).
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    _remove_stale_temp_docx(output)
    result_name = baseline_meta_path.stem
    baseline_md = baseline_dir / f"{result_name}.md"
    baseline_ast = baseline_dir / f"{result_name}.ast.json"
    # Outside baseline/, so that nothing reading baseline/ ever sees a half-finished build.
    staging_dir = baseline_dir.parent / "build_staging"
    staged_md = staging_dir / baseline_md.name
    staged_ast = staging_dir / baseline_ast.name
    previous_record = _read_previous_record(baseline_meta_path)
    record_replaced = False
    # The suffix must not be.docx: a temp file left by a killed build would otherwise look
    # like an exam.docx to every command that lists `*.docx`.
    fd, tmp_docx_name = tempfile.mkstemp(
        dir=output.parent,
        prefix=f".{output.name}.",
        suffix=".tmp",
    )
    os.close(fd)
    tmp_docx = Path(tmp_docx_name)

    try:
        _render_docx(
            ast,
            tmp_docx=tmp_docx,
            ref_path=ref_path,
            converted_dir=converted_dir,
            has_images=has_images,
            metadata=metadata,
        )
        built_ast = json.loads(_run_pandoc([str(tmp_docx), "-f", "docx+styles", "-t", "json"]))
        built_ast_bytes = (json.dumps(built_ast, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
        new_docx_sha = _sha256_file(tmp_docx)
        docx_media = _docx_media_hashes(tmp_docx)
        _write_baseline_files(staging_dir, [(staged_md, md_bytes), (staged_ast, built_ast_bytes)])

        pending_meta = {
            key: value
            for key, value in previous_meta.items()
            if key != "docx_sha256" and not key.startswith("pending_")
        }
        if existing_docx_sha is not None:
            pending_meta["docx_sha256"] = existing_docx_sha
            if existing_docx_sha == previous_meta.get("pending_docx_sha256"):
                # An earlier build was cut off after its .docx moved: the .docx in place goes
                # with that build's pending.md and AST, not with the older ones.
                for key in ("md_sha256", "ast_sha256"):
                    pending_meta[key] = previous_meta.get(f"pending_{key}")
        pending_meta["pending_docx_sha256"] = new_docx_sha
        pending_meta["pending_md_sha256"] = _sha256_bytes(md_bytes)
        pending_meta["pending_ast_sha256"] = _sha256_bytes(built_ast_bytes)
        record_replaced = True
        _write_baseline_files(baseline_dir, [(baseline_meta_path, _json_bytes(pending_meta))])

        try:
            os.replace(tmp_docx, output)
        except OSError as error:
            raise _BuildError(
                ExitCode.ERROR,
                message("build.error.output_locked", path=str(output)),
            ) from error
    except BaseException:
        for leftover in (tmp_docx, staged_md, staged_ast):
            with contextlib.suppress(OSError):
                leftover.unlink(missing_ok=True)
        if record_replaced:
            _restore_previous_record(baseline_meta_path, previous_record)
        raise

    _move_into_place(baseline_dir, [(staged_md, baseline_md), (staged_ast, baseline_ast)])
    _write_baseline_files(
        baseline_dir,
        [
            (
                baseline_meta_path,
                _json_bytes(
                    {
                        "docx_sha256": new_docx_sha,
                        **final_meta,
                        "ast_sha256": _sha256_bytes(built_ast_bytes),
                        # Word renames the images of a .docx it saves but keeps their bytes
                        #: sync compares images by these hashes.
                        "docx_media": docx_media,
                    }
                ),
            )
        ],
    )


def _docx_media_hashes(docx: Path) -> dict[str, str]:
    from testmation.exam import sync

    try:
        return sync.docx_media_hashes(docx)
    except sync.SyncError as error:
        raise _BuildError(ExitCode.ERROR, error.message) from error


def _read_previous_record(baseline_meta_path: Path) -> bytes | None:
    """The record's bytes as they are before this build, or None when there is none."""
    try:
        return baseline_meta_path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as error:
        reason = error.strerror or str(error)
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.io", path=str(baseline_meta_path), reason=reason),
        ) from error


def _restore_previous_record(baseline_meta_path: Path, previous_record: bytes | None) -> None:
    """Put back the record as it was before this build (none if there was none)."""
    if previous_record is not None:
        _write_baseline_files(baseline_meta_path.parent, [(baseline_meta_path, previous_record)])
        return
    try:
        baseline_meta_path.unlink(missing_ok=True)
    except OSError as error:
        reason = error.strerror or str(error)
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.io", path=str(baseline_meta_path), reason=reason),
        ) from error


def _move_into_place(baseline_dir: Path, moves: list[tuple[Path, Path]]) -> None:
    try:
        for staged, target in moves:
            os.replace(staged, target)
    except OSError as error:
        reason = error.strerror or str(error)
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.io", path=str(baseline_dir), reason=reason),
        ) from error


def _build_exam(
    source: Path,
    output: Path,
    cli_platform: str | None,
) -> None:
    exam_dir = project.find_project(source)
    if exam_dir is None:
        # an exam folder is one that `new` marked with.testmation/project.json. Building
        # elsewhere would create that marker and turn any folder (even the one holding the
        # plugin data folder ~/.testmation) into an exam folder for every later command.
        raise _BuildError(ExitCode.ERROR, message("build.error.not_in_project", path=str(source)))
    marker_path = exam_dir / project.MARKER_DIR / project.MARKER_FILE
    project_data = _read_project_json(marker_path)

    ref_name = _resolve_reference_name(project_data)
    ref_path = _resolve_reference_path(ref_name)
    result_name = output.stem
    recorded_primary = project_data.get("primary")
    is_primary = not recorded_primary or recorded_primary == result_name
    exam_platform = _resolve_platform(
        cli_platform, project_data, is_primary=is_primary, marker_path=marker_path
    )

    text_width_twips = _read_text_width_twips(ref_path)
    max_width_in = math.floor((text_width_twips / 1440.0) * 10000) / 10000.0

    baseline_dir = exam_dir / project.MARKER_DIR / "baseline"
    baseline_meta_path = baseline_dir / f"{result_name}.json"

    previous_meta, existing_docx_sha = _check_existing_output(output, baseline_meta_path, exam_dir)

    try:
        md_bytes = source.read_bytes()
    except OSError as error:
        reason = error.strerror or str(error)
        raise _BuildError(
            ExitCode.ERROR,
            message("build.error.io", path=str(source), reason=reason),
        ) from error

    try:
        md_text = md_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise _BuildError(
            ExitCode.ERROR, message("build.error.not_utf8", path=str(source))
        ) from error
    source_scan = _scan_markdown_code_blocks(md_text)

    ast_raw = _run_pandoc([str(source), "-f", READ_FORMAT, "-t", "json", "--fail-if-warnings"])
    ast = json.loads(ast_raw)
    # The metadata block becomes the properties of the Word file, never text on its pages.
    front, _ = front_matter.split(md_text)
    metadata = dict(front.fields) if front is not None else {}
    ast["meta"] = docx_properties.pandoc_meta(metadata)

    _validate_forbidden_constructs(ast, source_scan)

    converted_dir = exam_dir / project.MARKER_DIR / "build_media" / result_name
    if converted_dir.exists():
        # Every build converts its images afresh; a leftover that cannot be removed
        # must stop the build rather than be built on.
        try:
            shutil.rmtree(converted_dir)
        except OSError as error:
            reason = error.strerror or str(error)
            raise _BuildError(
                ExitCode.ERROR,
                message("build.error.io", path=str(converted_dir), reason=reason),
            ) from error

    images_hashes: dict[str, str] = {}
    converted_images: dict[Path, tuple[Path, float]] = {}
    _process_images_in_blocks(
        ast.get("blocks"),
        source=source,
        converted_dir=converted_dir,
        max_width_in=max_width_in,
        cache=converted_images,
        used_stems=set(),
        images_hashes=images_hashes,
    )

    ast["blocks"] = _transform_blocks(ast.get("blocks", []))

    _write_docx_and_baseline(
        ast,
        output=output,
        ref_path=ref_path,
        converted_dir=converted_dir,
        has_images=bool(converted_images),
        baseline_dir=baseline_dir,
        baseline_meta_path=baseline_meta_path,
        previous_meta=previous_meta,
        existing_docx_sha=existing_docx_sha,
        md_bytes=md_bytes,
        final_meta={
            "docx": _output_key(output, exam_dir),
            "md_sha256": _sha256_bytes(md_bytes),
            "images": images_hashes,
            "reference_docx": ref_name,
            "platform": exam_platform,
        },
        metadata=metadata,
    )

    updated_project = dict(project_data)
    changed = False
    if not updated_project.get("platform") and exam_platform:
        updated_project["platform"] = exam_platform
        changed = True
    if not updated_project.get("reference_docx"):
        updated_project["reference_docx"] = ref_name
        changed = True
    if not updated_project.get("primary"):
        updated_project["primary"] = result_name
        changed = True
    if changed:
        try:
            _write_json_atomic(marker_path, updated_project)
        except OSError as error:
            reason = error.strerror or str(error)
            raise _BuildError(
                ExitCode.ERROR,
                message("build.error.io", path=str(marker_path), reason=reason),
            ) from error


def run(args: argparse.Namespace) -> int:
    """Execute `testmation build`."""
    source = Path(os.path.abspath(Path(args.source).expanduser()))
    if not source.is_file():
        print(message("build.error.missing_source", path=str(source)), file=sys.stderr)
        return ExitCode.ERROR

    output = (
        Path(os.path.abspath(Path(args.output).expanduser()))
        if args.output
        else source.with_suffix(".docx")
    )

    try:
        _build_exam(source, output, args.platform)
    except _BuildError as error:
        print(error.message, file=sys.stderr)
        return int(error.exit_code)
    except settings.SettingsError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR

    print(message("build.done", output=str(output)))
    return ExitCode.OK
