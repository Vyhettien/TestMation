"""`export-md`: a self-contained exam `.md` with its images embedded as base64.

The working `.md` points at images in `media/`. On request only, this command writes a
copy named `<name>_base64.md` (or the path given with `--out`) in which every image link is a
`data:` URI holding the image in the F25 form, made by the converter `build` uses
(images.convert_file): JPEG quality 90, white background, at most 1600 px wide; PNG only for an
image with transparent pixels; the last frame of an animation.

Only the image links change: every other character of the `.md` is copied as written, so
building the export gives a `.docx` with the content of the original. Candidate links are found
in the text, each one is read by Pandoc to learn the image it names, and only those the document
itself reads as images (each target replaced by a marker, the document read again) are embedded
(an image inside a table becomes a reference of the same length, so the table keeps its layout);
the result is read back by Pandoc and must equal the original with only the image targets
replaced; anything else stops the command rather than writing a wrong file. The source `.md` and `media/`
are only read. A `.docx` holding Word edits not synced into the `.md` yet stops the command with
exit 7 (sync.unsynced_word_edits).
"""

from __future__ import annotations

import argparse
import base64
import binascii
import contextlib
import copy
import json
import os
import re
import string
import subprocess
import sys
import tempfile
import urllib.parse
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from testmation.media import images
from testmation.exam import sync
from testmation.cli import ExitCode
from testmation.i18n import message

READ_FORMAT = "markdown-fancy_lists-implicit_figures-smart-raw_html"  # the reader of `build`
PANDOC_TIMEOUT_SECONDS = 600
SUFFIX = "_base64"

_REMOTE_SCHEMES = frozenset({"http", "https", "ftp", "ftps"})
_MIME_TYPES = {".jpg": "image/jpeg", ".png": "image/png"}
# Separates the image links when they are read in one Pandoc run.
_BOUNDARY = "TMEXPORTBOUNDARY5C1E"
_PROBE_LABEL = "tmexportref"

_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
_BACKTICKS_RE = re.compile(r"`+")
_PARAGRAPH_BREAK_RE = re.compile(r"(\n(?:[ \t]*\r?\n)+)")  # kept by re.split: odd pieces
_ESCAPABLE = frozenset(string.punctuation + " ")
_ESCAPE_RE = re.compile("\\\\[" + re.escape(string.punctuation + " ") + "]")
_STRUCTURAL_CHARS = frozenset("`$|")
_LABEL_DIGITS = string.digits + string.ascii_lowercase
# `![alt](destination "title")` in text whose escapes are blanked: the alt may hold one level of
# brackets, the destination one level of parentheses.
_INLINE_IMAGE_RE = re.compile(
    r"!\[(?:[^\[\]\\\n]|\\.|\[[^\[\]\n]*\])*\]"
    r"(?P<target>\((?:[^()\\\n]|\\.|\([^()\n]*\))*\))"
)
# `[label]: destination "title"` on a line of its own (not a footnote `[^1]:`).
_REFERENCE_RE = re.compile(
    r"^ {0,3}\[(?!\^)(?P<label>(?:[^\[\]\\\r\n]|\\.)+)\]:[ \t]*(?P<target>\S[^\r\n]*?)[ \t]*\r?$", re.MULTILINE
)


class ExportError(Exception):
    """Expected failure of `export-md`, carrying localized text and an exit code."""

    def __init__(self, text: str, exit_code: int = ExitCode.ERROR) -> None:
        super().__init__(text)
        self.message = text
        self.exit_code = exit_code


@dataclass
class _Link:
    """An image link written in the `.md`: where its target is, and what Pandoc reads there."""

    start: int  # offset of the target text: `(...)` of an inline image, or after `]:`
    end: int
    reference: bool
    label: str = ""  # the label of a reference definition, as written
    in_table: bool = False  # an inline image whose target is used inside a table
    url: str = ""
    title: str = ""
    is_image: bool = False


# --- the public entry points --------------------------------------------------------------------


def default_output(md: Path) -> Path:
    """`<name>_base64.md` next to the exam `.md`."""
    return md.with_name(md.stem + SUFFIX + ".md")


def export_md(md: Path, output: Path | None = None) -> tuple[Path, int]:
    """Write the self-contained copy of the exam `md` to `output` (default: default_output)
    and return its path and the number of image links embedded. Raises ExportError (exit 7
    when the `.docx` has Word edits not synced yet)."""
    md = Path(os.path.abspath(md))
    output = Path(os.path.abspath(output)) if output is not None else default_output(md)
    if not md.is_file():
        raise ExportError(message("export_md.error.missing_source", path=str(md)))
    if _same_file(md, output):
        raise ExportError(message("export_md.error.same_file", path=str(md)))
    if output.suffix.lower() != ".md":
        # Never overwrite the exam's `.docx` (or any other kind of file) with Markdown.
        raise ExportError(message("export_md.error.out_not_md", path=str(output)))
    _stop_on_unsynced_word_edits(md)

    text = _read_text(md)
    original_ast = _pandoc(text)
    links = _find_links(text)
    _read_links(links, text, md, original_ast)
    image_links = [link for link in links if link.is_image]

    with tempfile.TemporaryDirectory(prefix="tm-export-") as scratch:
        uris = _embed_images(image_links, md, Path(scratch))

    exported = _replace_links(text, image_links, uris)
    _verify(original_ast, _pandoc(exported), uris)
    _write_text_atomic(output, exported)
    return output, len(image_links)


def data_uri(image: Path) -> str:
    """A `data:` URI holding the bytes of `image`, an F25 file (`.jpg` or `.png`)."""
    mime = _MIME_TYPES[image.suffix.lower()]
    return f"data:{mime};base64,{base64.b64encode(image.read_bytes()).decode('ascii')}"


# --- checks -------------------------------------------------------------------------------------


def _same_file(first: Path, second: Path) -> bool:
    if os.path.normcase(first) == os.path.normcase(second):
        return True
    return second.exists() and os.path.samefile(first, second)


def _stop_on_unsynced_word_edits(md: Path) -> None:
    try:
        edited = sync.unsynced_word_edits(md)
    except sync.SyncError as error:
        raise ExportError(error.message, error.exit_code) from error
    if edited:
        raise ExportError(
            message("export_md.error.unsynced_word_edits", docx=str(md.with_suffix(".docx"))),
            ExitCode.UNSYNCED_WORD_EDITS,
        )


# --- reading ------------------------------------------------------------------------------------


def _read_text(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ExportError(message("export_md.error.io", path=str(path), reason=error.strerror or str(error))) from error
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ExportError(message("export_md.error.not_utf8", path=str(path))) from error


def _pandoc(stdin: str) -> dict[str, object]:
    """The Pandoc AST of Markdown `stdin`, read the way `build` reads an exam."""
    import pypandoc

    try:
        proc = subprocess.run(
            [pypandoc.get_pandoc_path(), "-f", READ_FORMAT, "-t", "json"],
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=PANDOC_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise ExportError(message("export_md.error.pandoc", details=f"timeout {PANDOC_TIMEOUT_SECONDS} s")) from error
    if proc.returncode != 0:
        raise ExportError(message("export_md.error.pandoc", details=proc.stderr.strip() or f"exit {proc.returncode}"))
    return json.loads(proc.stdout)


def _walk_images(node: object):
    """Every Image node of a Pandoc AST, in document order."""
    return _walk_nodes(node, "Image")


def _walk_nodes(node: object, kind: str):
    """Every node of type `kind` (`Image`, `Link`) of a Pandoc AST, in document order."""
    if isinstance(node, dict):
        if node.get("t") == kind:
            yield node
        for value in node.values():
            yield from _walk_nodes(value, kind)
    elif isinstance(node, list):
        for item in node:
            yield from _walk_nodes(item, kind)


# --- finding the image links --------------------------------------------------------------------


def _mask_verbatim(text: str) -> str:
    """`text` with fenced code blocks, code spans, math and backslash escapes blanked (same
    length, same line breaks), so that image-like text Pandoc does not read as an image is never
    found."""
    lines = text.split("\n")
    masked: list[str] = []
    fence = ""
    for line in lines:
        bare = line.removesuffix("\r")  # a file with Windows line endings
        if fence:
            closing = _FENCE_CLOSE_RE.match(bare)
            if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= len(fence):
                fence = ""
            masked.append(_blank(line))
            continue
        opening = _FENCE_OPEN_RE.match(bare)
        if opening and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
            fence = opening.group(1)
            masked.append(_blank(line))
            continue
        masked.append(line)
    # Inline code and math never run across a blank line, so each paragraph is scanned alone.
    pieces = _PARAGRAPH_BREAK_RE.split("\n".join(masked))
    return "".join(piece if index % 2 else _mask_inline_verbatim(piece) for index, piece in enumerate(pieces))


def _mask_inline_verbatim(paragraph: str) -> str:
    """`paragraph` with its code spans, math and backslash escapes blanked, read left to right
    the way Pandoc reads them: an escaped character is literal, a backtick run opens a code span
    only when the same run closes it, `$...$` follows the tex_math_dollars rules, and inside code
    or math a backslash is literal."""
    out = list(paragraph)
    position = 0
    while position < len(paragraph):
        char = paragraph[position]
        if char == "\\" and position + 1 < len(paragraph) and paragraph[position + 1] in _ESCAPABLE:
            end = position + 2
        elif char == "`":
            end = _code_span_end(paragraph, position)
        elif char == "$":
            end = _math_end(paragraph, position)
        else:
            position += 1
            continue
        if end <= position:  # not code or math after all: the characters are literal
            position += len(_BACKTICKS_RE.match(paragraph, position).group(0)) if char == "`" else 1
            continue
        out[position:end] = _blank(paragraph[position:end])
        position = end
    return "".join(out)


def _code_span_end(paragraph: str, start: int) -> int:
    """The end of the code span opened by the backtick run at `start`, or `start` when no run of
    the same length closes it."""
    opening = _BACKTICKS_RE.match(paragraph, start).group(0)
    for closing in _BACKTICKS_RE.finditer(paragraph, start + len(opening)):
        if len(closing.group(0)) == len(opening):
            return closing.end()
    return start


def _math_end(paragraph: str, start: int) -> int:
    """The end of the math opened by the `$` at `start`, or `start` when it opens none: `$$...$$`
    is display math; `$...$` needs a non-space after the opening `$`, a non-space before the
    closing one, and no digit right after it (so `$20 and $30` is not math)."""
    if paragraph.startswith("$$", start):
        closing = paragraph.find("$$", start + 2)
        return start if closing < 0 else closing + 2
    if start + 1 >= len(paragraph) or paragraph[start + 1].isspace():
        return start
    position = start + 1
    while position < len(paragraph):
        char = paragraph[position]
        if char == "$" and position > start + 1:  # the first `$` after the math closes it
            return start if paragraph[position + 1 : position + 2].isdigit() else position + 1
        if char == "\\":
            position += 2
        elif char.isspace():
            while position < len(paragraph) and paragraph[position].isspace():
                position += 1
            if paragraph.startswith("$", position):  # a space before the closing `$`: no math
                return start
        else:
            position += 1
    return start


def _blank(text: str) -> str:
    return re.sub(r"[^\r\n]", " ", text)


def _mask_escapes(text: str) -> str:
    """`text` with its backslash escapes blanked (an escaped `!` never starts an image)."""
    return _ESCAPE_RE.sub(lambda match: _blank(match.group(0)), text)


def _find_links(text: str) -> list[_Link]:
    """Every place that may hold an image link. A candidate is only a guess: _read_links keeps
    the ones the document, read by Pandoc, holds as images."""
    masked = _mask_verbatim(text)
    taken: list[tuple[int, int]] = []  # spans of the candidates kept, which never overlap

    def free(start: int, end: int) -> bool:
        return all(end <= first or start >= last for first, last in taken)

    links: list[_Link] = []
    # Definitions are matched in the text itself, so that an escape at the end of the target
    # stays in it, and kept only where they are not code.
    for match in _REFERENCE_RE.finditer(text):
        if masked[match.start("label") - 1] == "[":
            taken.append(match.span())
            links.append(_Link(match.start("target"), match.end("target"), reference=True, label=match.group("label")))
    for match in _INLINE_IMAGE_RE.finditer(masked):
        if free(*match.span()):
            taken.append(match.span())
            links.append(_Link(match.start("target"), match.end("target"), reference=False))
    # The masking reads code and math a paragraph at a time, but Pandoc may end them sooner (a
    # line read as a block of its own), so an image the masking hides is a candidate too. Only
    # one whose target holds no character that opens or closes code, math or a table cell: the
    # probe of _read_links replaces the target, which must leave the rest of the document as is.
    for match in _INLINE_IMAGE_RE.finditer(_mask_escapes(text)):
        if free(*match.span()) and not _STRUCTURAL_CHARS.intersection(match.group("target")):
            taken.append(match.span())
            links.append(_Link(match.start("target"), match.end("target"), reference=False))
    return sorted(links, key=lambda link: link.start)


def _table_image_targets(document: object, in_table: bool = False) -> set[str]:
    """The target of every image inside a table of the Pandoc AST `document`."""
    targets: set[str] = set()
    if isinstance(document, dict):
        if document.get("t") == "Image" and in_table:
            targets.add(str(document["c"][2][0]))  # type: ignore[index]
        in_table = in_table or document.get("t") == "Table"
        for value in document.values():
            targets |= _table_image_targets(value, in_table)
    elif isinstance(document, list):
        for item in document:
            targets |= _table_image_targets(item, in_table)
    return targets


def _read_links(links: list[_Link], text: str, md: Path, document: dict[str, object]) -> None:
    """Learn from Pandoc the target and title of each link, in one run (each inline link is
    read alone, each reference definition with an image that uses it), and whether it is an
    image of the document `text` (whose AST is `document`): an inline link Pandoc reads there as
    an image, or a definition that images use. A definition used only by plain links is left as
    it is; one shared by an image and a link stops the command, as embedding the image would
    change the link."""
    if not links:
        return
    probes = []
    for index, link in enumerate(links):
        written = text[link.start : link.end]
        if link.reference:
            label = f"{_PROBE_LABEL}{index}"
            probes.append(f"![x][{label}]\n\n[{label}]: {written}")
        else:
            probes.append(f"![x]{written}")
    ast = _pandoc(f"\n\n{_BOUNDARY}\n\n".join(probes) + "\n")
    groups: list[list[object]] = [[]]
    for block in ast.get("blocks", []):  # type: ignore[union-attr]
        if isinstance(block, dict) and block.get("t") == "Para" and block.get("c") == [{"t": "Str", "c": _BOUNDARY}]:
            groups.append([])
        else:
            groups[-1].append(block)
    if len(groups) != len(links):
        raise ExportError(message("export_md.error.cannot_read", path=str(md)))
    users = _document_users(links, text, document)
    for link, group, (images_using, links_using, in_table) in zip(links, groups, users, strict=True):
        found = list(_walk_images(group))
        if len(found) != 1:
            continue  # not an image link after all; the final check catches an image missed
        url, title = found[0]["c"][2]  # type: ignore[index]
        link.url, link.title = str(url), str(title)
        if not link.reference:
            # Read alone it is an image; it is one only where the document reads it so too
            # (text cut by the columns of a narrow simple table, for one, is not).
            link.is_image = images_using == 1
            link.in_table = in_table
            continue
        if images_using and links_using:
            raise ExportError(message("export_md.error.shared_reference", label=link.label))
        link.is_image = images_using > 0


def _document_users(links: list[_Link], text: str, document: dict[str, object]) -> list[tuple[int, int, bool]]:
    """For each of `links`: how many images and how many plain links of the document use it, and
    whether such an image is inside a table. Every target is replaced by a marker of its own, as
    long as the target where one fits (so a table keeps its layout), and the document is read
    again: an image marker that Pandoc reads as an image is an image of the document."""
    taken = set(_document_urls(document))
    pieces: list[str] = []
    markers: list[str] = []
    position = 0
    number = 0
    for link in links:
        # An inline target keeps its parentheses; a definition's target is replaced whole.
        start, end = (link.start, link.end) if link.reference else (link.start + 1, link.end - 1)
        marker, number = _probe_marker(end - start, number, text, taken)
        taken.add(marker)
        markers.append(marker)
        pieces += [text[position:start], marker]
        position = end
    pieces.append(text[position:])
    probe = _pandoc("".join(pieces))
    images_by_target = _count_targets(_walk_nodes(probe, "Image"))
    links_by_target = _count_targets(_walk_nodes(probe, "Link"))
    in_tables = _table_image_targets(probe)
    return [(images_by_target.get(marker, 0), links_by_target.get(marker, 0), marker in in_tables) for marker in markers]


def _document_urls(document: object) -> Iterable[str]:
    """The target of every image and link of the Pandoc AST `document`."""
    for kind in ("Image", "Link"):
        for node in _walk_nodes(document, kind):
            yield str(node["c"][2][0])


def _padded_label(width: int, number: int) -> str | None:
    """`tm<number>` (base 36) padded with `-` to `width` characters, or only the number when the
    width is too small for `tm`; None when not even the number fits."""
    tail = _base36(number)
    if len(tail) > width:
        return None
    return (f"tm{tail}" if len(tail) + 2 <= width else tail).ljust(width, "-")


def _probe_marker(width: int, number: int, text: str, taken: set[str]) -> tuple[str, int]:
    """A marker `width` characters long (longer when none of that width is free) that neither
    `text` nor `taken` holds, and the next number to try."""
    while True:
        marker = _padded_label(width, number) or f"tm{_base36(number)}"
        number += 1
        if marker not in text and marker not in taken:
            return marker, number


def _count_targets(nodes: Iterable[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for node in nodes:
        target = str(node["c"][2][0])
        counts[target] = counts.get(target, 0) + 1
    return counts


# --- embedding ----------------------------------------------------------------------------------


def _embed_images(links: list[_Link], md: Path, scratch: Path) -> dict[str, str]:
    """Convert each image named by `links` to the F25 form and return its data URI by target."""
    uris: dict[str, str] = {}
    by_file: dict[Path, str] = {}
    for link in links:
        if link.url in uris:
            continue
        source = _image_source(link.url, md, scratch / "decoded", len(uris))
        if source not in by_file:
            stem = scratch / "converted" / f"image_{len(by_file) + 1}"
            try:
                converted = images.convert_file(source, stem)
            except images.NotAnImage as error:
                raise ExportError(
                    message("export_md.error.invalid_image", image=_shown(link.url), path=str(source), reason=str(error))
                ) from error
            by_file[source] = data_uri(converted)
        uris[link.url] = by_file[source]
    return uris


def _shown(url: str) -> str:
    """`url` as the `.md` spells it (Pandoc writes a space as `%20`), cut to 80 characters."""
    text = url if url[:5].lower() == "data:" else urllib.parse.unquote(url)
    return text if len(text) <= 80 else text[:77] + "..."


def _is_network_path(text: str) -> bool:
    """A UNC path (`//host/share`, `\\\\host\\share`): reading it makes Windows connect to the
    host, possibly sending the user's credentials (the same rule as `build`)."""
    return len(text) >= 2 and text[0] in "/\\" and text[1] in "/\\"


def _image_source(url: str, md: Path, decoded_dir: Path, index: int) -> Path:
    """The file holding the image `url` names: a file next to the `.md`, or the bytes of a
    `data:` URI written to `decoded_dir`. A web address or a network share is refused."""
    if url[:5].lower() == "data:":
        return _decode_data_uri(url, decoded_dir / f"data_{index}.src")
    if urllib.parse.urlsplit(url).scheme.lower() in _REMOTE_SCHEMES:
        raise ExportError(message("export_md.error.remote_image", image=_shown(url)))
    if _is_network_path(url) or _is_network_path(urllib.parse.unquote(url)):
        raise ExportError(message("export_md.error.network_image", image=_shown(url)))
    candidates = []
    for written in (urllib.parse.unquote(url), url):
        candidate = Path(written)
        candidates.append(Path(os.path.abspath(candidate if candidate.is_absolute() else md.parent / candidate)))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise ExportError(
        message("export_md.error.missing_image", image=_shown(url), path=str(candidates[0]), source=str(md))
    )


def _decode_data_uri(url: str, target: Path) -> Path:
    header, separator, payload = url.partition(",")
    try:
        if not separator:
            raise ValueError("no ',' in data URI")
        if header.lower().endswith(";base64"):
            data = base64.b64decode("".join(urllib.parse.unquote(payload).split()), validate=True)
        else:
            data = urllib.parse.unquote_to_bytes(payload)
    except (ValueError, binascii.Error) as error:
        raise ExportError(
            message("export_md.error.invalid_image", image=_shown(url), path=_shown(url), reason=str(error))
        ) from error
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return target


# --- writing ------------------------------------------------------------------------------------


def _target_text(uri: str, title: str) -> str:
    """The data URI, then the title written so that Pandoc reads it back unchanged."""
    if not title:
        return uri
    escaped = title.replace("\\", "\\\\").replace('"', '\\"')
    return f'{uri} "{escaped}"'


def _base36(number: int) -> str:
    digits = ""
    while True:
        number, remainder = divmod(number, 36)
        digits = _LABEL_DIGITS[remainder] + digits
        if not number:
            return digits


def _table_label(width: int, number: int, text: str, url: str) -> str:
    """A reference label exactly `width` characters long that `text` does not use yet:
    `tm<number>` padded with `-`, or only the number (base 36) when the width is too small for
    `tm`. Raises ExportError when no such label fits."""
    lowered = text.lower()
    while True:
        label = _padded_label(width, number)
        if label is None:
            raise ExportError(message("export_md.error.short_table_image", image=_shown(url)))
        if f"[{label}]" not in lowered:
            return label
        number += 1


def _replace_links(text: str, links: list[_Link], uris: dict[str, str]) -> str:
    """`text` with each image target replaced by its data URI.

    An image in a table (of any kind: pipe, simple, multiline, grid) is written as a reference
    (`![alt][label]`, defined at the end of the file) whose `[label]` is as long as the target it
    replaces: Pandoc lays out a table by the length and position of its lines (column widths
    from the dashes once a line passes 72 characters, cells by column in simple, multiline and
    grid tables), so a long data URI in the row would change the table."""
    pieces: list[str] = []
    definitions: list[str] = []
    position = 0
    for link in links:
        pieces.append(text[position : link.start])
        target = _target_text(uris[link.url], link.title)
        if link.reference:
            pieces.append(target)
        elif link.in_table:
            label = _table_label(
                link.end - link.start - 2, len(definitions) + 1, text + "".join(definitions), link.url
            )
            pieces.append(f"[{label}]")
            definitions.append(f"[{label}]: {target}")
        else:
            pieces.append(f"({target})")
        position = link.end
    pieces.append(text[position:])
    exported = "".join(pieces)
    if definitions:
        newline = "\r\n" if "\r\n" in text else "\n"
        if exported and not exported.endswith("\n"):
            exported += newline
        exported += newline + newline.join(definitions) + newline
    return exported


def _verify(original: dict[str, object], exported: dict[str, object], uris: dict[str, str]) -> None:
    """The export must read as the original with only its image targets replaced."""
    expected = copy.deepcopy(original)
    for node in _walk_images(expected):
        target = node["c"][2]  # type: ignore[index]
        if target[0] not in uris:
            raise ExportError(message("export_md.error.unsupported_link", image=_shown(str(target[0]))))
        target[0] = uris[target[0]]
    if expected != exported:
        raise ExportError(message("export_md.error.content_changed"))


def _write_text_atomic(path: Path, text: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(text.encode("utf-8"))
            os.replace(tmp_name, path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp_name)
            raise
    except OSError as error:
        raise ExportError(message("export_md.error.io", path=str(path), reason=error.strerror or str(error))) from error


# --- command line -------------------------------------------------------------------------------


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for `export-md`."""
    parser.add_argument("source", help=message("export_md.help.source"))
    parser.add_argument("-o", "--out", "--output", dest="out", default=None, help=message("export_md.help.out"))


def run(args: argparse.Namespace) -> int:
    """Execute `testmation export-md`: 0 when written, 7 on Word edits not synced, 1 on an error."""
    source = Path(os.path.abspath(Path(args.source).expanduser()))
    md = source.with_suffix(".md") if source.suffix.lower() == ".docx" else source
    output = Path(os.path.abspath(Path(args.out).expanduser())) if args.out else None
    try:
        written, count = export_md(md, output)
    except ExportError as error:
        print(error.message, file=sys.stderr)
        return int(error.exit_code)
    print(message("export_md.done", path=str(written), count=count))
    return ExitCode.OK
