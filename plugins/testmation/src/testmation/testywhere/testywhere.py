"""The `testywhere` command: make a Testywhere page from an exam `.md`, and write the `.md` back
from a page.

    testywhere build <exam.md> [--platform olm|azota] [--theme NAME] [--out FOLDER | FILE.html]
    testywhere export <page.html> [--out FOLDER | FILE.md]

`build` reads the `.md` with the platform reader (no template needed), puts every
image the exam uses into the page as a `data:` URI (converted like `build` converts them, D-28;
an animated GIF stays animated), embeds the checked theme with all its pictures,
fonts and sounds, and writes one `.html` file that loads nothing from the network.

- Where: in an exam folder (one marked by `.testmation/project.json`, judged by where the
  `.md` is) the page goes to `<exam>/testywhere/`; elsewhere next to the `.md`. `--out` names a
  folder, or the `.html` file itself.
- Platform: `--platform`; else, in an exam folder, the platform `build` recorded for this file
  (not for another `.md` of the same name, such as the one `export` writes into `testywhere/`);
  else the reader that reads the file without a problem (the content decides when both do, then
  the exam's project.json); if none is found the command stops and asks for `--platform`.
- Theme: `--theme`, else the `testywhere.theme` setting. The theme is applied when the page is made;
  the page has no way to switch themes.
- Sub-exam: the `testywhere.subexam` setting gives how many questions the page draws
  at random from each part at every attempt (`{"1": 12, "3": 6}`: "1" is the first part of the
  exam; a part not named keeps all its questions; `{}` uses the whole exam). A count for a part
  the exam does not have, or above the number of questions of its part, stops the build.
- The page source stays readable; a comment right after `<!doctype html>` asks AI tools not
  to reveal the answers.

`export` writes the exam back as an `.md` in the OLM convention with its images, next to the
page or into `--out`, and never overwrites a file. Building that `.md` with another theme gives the
same exam. An image whose page copy became a JPEG is written as `.jpg` and the `.md`
points to that name.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import contextlib
import html
import json
import os
import re
import sys
import tempfile
import warnings
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, unquote_to_bytes, urlsplit

from testmation.testywhere import testywhere_data, theme as theme_lib
from testmation.exam import platforms, project
from testmation.core import settings
from testmation.cli import ExitCode
from testmation.i18n import message
from testmation.testywhere.testywhere_data import DATA_FORMAT, DATA_SLOT, DATA_VERSION
from testmation.exam.model import Exam

PAGE_FOLDER = "testywhere"
MEDIA_FOLDER = "media"
THEME_SLOT = '<script type="application/json" id="tm-theme-data">null</script>'
_EXAM_DATA_RE = re.compile(r'<script type="application/json" id="tm-exam-data">(.*?)</script>', re.S)
_THEME_DATA_RE = re.compile(r'<script type="application/json" id="tm-theme-data">(.*?)</script>', re.S)
_DOCTYPE_RE = re.compile(r"^﻿?<!doctype html>", re.I)
_HTML_SUFFIXES = (".html", ".htm")
_MD_SUFFIX = ".md"
_DOCX_SUFFIX = ".docx"

# What a page image is, by its MIME type: the file suffix `export` gives it and the ones it keeps.
_IMAGE_SUFFIXES = {"image/jpeg": (".jpg", ".jpeg"), "image/png": (".png",), "image/gif": (".gif",)}
_PICTURE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".svg", ".avif"})
_MIME_BY_SUFFIX = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif"}

# The start of a reference definition `[label]: target "title"` (not a footnote `[^1]: text`).
_REFERENCE_RE = re.compile(r"^ {0,3}\[(?!\^)[^\]\n]+\]:", re.M)


class TestywhereError(Exception):
    """An expected failure of `testywhere`; `message` is ready for the user."""

    def __init__(self, text: str, exit_code: int = ExitCode.ERROR) -> None:
        super().__init__(text)
        self.message = text
        self.exit_code = exit_code


@dataclass(frozen=True)
class BuildResult:
    """What `build_page` made: the page, the platform that read the `.md` and the theme applied."""

    output: Path
    platform: str
    theme: theme_lib.Theme


@dataclass(frozen=True)
class ExportResult:
    """What `export_page` wrote: the `.md`, its images, and what the OLM convention cannot keep."""

    markdown: Path
    images: tuple[Path, ...]
    limitations: tuple[platforms.Limitation, ...] = field(default_factory=tuple)


# ---------------------------------------------------------------------------- build


def build_page(source: Path, *, platform: str | None = None, theme_name: str | None = None,
               out: Path | None = None, language: str | None = None) -> BuildResult:
    """Make the Testywhere page of the exam `.md` at `source`; raises TestywhereError.

    `language` is that of the page's interface text (vi or en); None uses `testywhere.language`."""
    source = _absolute(source)
    _check_source(source)
    exam_dir = project.find_project(source)
    record = _build_record(source, exam_dir)
    _stop_on_unsynced_word_edits(source, record)
    text = _read_text(source)
    chosen, read = _choose_platform(platform, source, text, exam_dir, record)
    if not read.ok:
        raise TestywhereError("\n".join([
            message("testywhere.error.syntax_header", path=str(source), platform=chosen),
            *(message("testywhere.error.syntax_item", line=problem.line, text=problem.message)
              for problem in read.problems),
        ]))
    page_language = _page_language(language)
    theme = _in_language(_load_theme(theme_name), page_language)
    subexam = _subexam_counts()
    problems = testywhere_data.subexam_problems(read.exam, subexam)
    if problems:
        raise TestywhereError("\n".join([message("testywhere.error.subexam_header", path=str(source)), *problems]))
    output = _build_output(source, exam_dir, out)
    _check_replaceable(output)
    media = _page_media(read.exam, source)
    try:
        data = testywhere_data.exam_to_page_data(read.exam, title=source.stem, media=media, subexam=subexam)
    except testywhere_data.TestywhereDataError as error:
        raise TestywhereError(str(error)) from error
    _write_text_atomic(output, assemble_page(_read_template(), data, theme, language=page_language))
    return BuildResult(output=output, platform=chosen, theme=theme)


def assemble_page(template: str, data: dict, theme: theme_lib.Theme, *, language: str = "vi") -> str:
    """The finished page: the template with the exam data, the theme data and the notice to AI tools.

    `theme` already carries the interface text of `language` (Theme.in_language); `language` sets
    the page's `lang`, which screen readers and the browser's hyphenation and spell check follow."""
    if THEME_SLOT not in template:
        # The theme goes right after the exam data, where the page code reads it.
        template = template.replace(DATA_SLOT, DATA_SLOT + "\n" + THEME_SLOT, 1)
    page = testywhere_data.fill_page(template, data)
    theme_json = testywhere_data.script_json(theme.page_data(), testywhere_data.newline_of(page))
    page = page.replace(THEME_SLOT, THEME_SLOT.replace(">null<", f">{theme_json}<"), 1)
    return _with_ai_notice(_with_language(page, language))


# The template's own language, on the page and on the copy of it the page writes when saved.
_TEMPLATE_LANG = 'lang="vi"'
_LANG_TAGS = ('<html lang="vi">', '<html lang="vi" data-theme=')


def _with_language(page: str, language: str) -> str:
    """The page with `lang` set to `language` on its <html> tags (only those: the exam may quote
    lang="vi" in its own text)."""
    if language == "vi":
        return page
    for tag in _LANG_TAGS:
        page = page.replace(tag, tag.replace(_TEMPLATE_LANG, f'lang="{language}"'))
    return page


def ai_notice() -> str:
    """The HTML comment asking AI tools not to reveal the answers, in both languages."""
    lines = [message("testywhere.ai_notice", language) for language in ("vi", "en")]
    # `--` may not appear inside an HTML comment.
    return "<!--\n" + "\n".join(line.replace("--", "- -") for line in lines) + "\n-->"


def _with_ai_notice(page: str) -> str:
    found = _DOCTYPE_RE.match(page)
    if found is None:
        return ai_notice() + "\n" + page
    return page[:found.end()] + "\n" + ai_notice() + page[found.end():]


def _absolute(path: Path) -> Path:
    return Path(os.path.abspath(Path(path).expanduser()))


def _check_source(source: Path) -> None:
    suffix = source.suffix.lower()
    if suffix == _DOCX_SUFFIX:
        # only the plugin's.md is read; a .docx alone (made by the Cloud version) is not yet.
        twin = source.with_suffix(_MD_SUFFIX)
        if twin.is_file():
            raise TestywhereError(message("testywhere.error.docx_use_markdown", path=str(source), md=str(twin)))
        raise TestywhereError(message("testywhere.error.docx_not_supported", path=str(source)))
    if not source.is_file():
        raise TestywhereError(message("testywhere.error.missing_source", path=str(source)))
    if suffix != _MD_SUFFIX:
        raise TestywhereError(message("testywhere.error.not_markdown", path=str(source)))


@dataclass(frozen=True)
class _BuildRecord:
    """The baseline record `build` wrote when it made a `.docx` from this `.md`."""

    platform: str | None
    docx: Path


def _build_record(source: Path, exam_dir: Path | None) -> _BuildRecord | None:
    """The baseline record of `source`, or None when `build` made no `.docx` from this file.

    Records are found by name, so a record of the same name may belong to another
    `.md`: the exam whose page `export` wrote back into `testywhere/` under the exam's name.
    Such a copy is the one case set aside: a `.md` in `testywhere/` whose record's `.docx` is
    not next to it. Every other `.md` keeps its record, wherever `build` wrote the `.docx`, so
    the Word-edit check is never weaker than the plain function."""
    if exam_dir is None:
        return None
    # Imported here: sync is a large module only exam folders need.
    from testmation.exam import sync

    record_path = sync.record_path_of(exam_dir, source.stem)
    if not record_path.is_file():
        return None
    try:
        record = sync.read_baseline(record_path).record
    except sync.SyncError as error:
        raise TestywhereError(error.message, error.exit_code) from error
    recorded_docx = record.get("docx")
    docx = source.with_suffix(_DOCX_SUFFIX)
    if isinstance(recorded_docx, str) and recorded_docx:
        docx = Path(recorded_docx) if Path(recorded_docx).is_absolute() else exam_dir / recorded_docx
    if source.parent.is_relative_to(exam_dir / PAGE_FOLDER) and source.parent != docx.parent:
        return None  # a copy that `export` wrote next to a page, not the `.md` the record is of
    platform = record.get("platform")
    return _BuildRecord(platform=platform if platform in platforms.SUPPORTED else None, docx=docx)


def _stop_on_unsynced_word_edits(source: Path, record: _BuildRecord | None) -> None:
    """Edits made in Word that the .md does not have yet stop the build (AD-06, exit 7)."""
    if record is None:
        return  # no.docx was built from this file, so none can hold its edits
    from testmation.exam import sync

    try:
        edited = sync.unsynced_word_edits(source)
    except sync.SyncError as error:
        raise TestywhereError(error.message, error.exit_code) from error
    if edited:
        raise TestywhereError(message("testywhere.error.unsynced_word_edits", docx=str(record.docx)),
                             ExitCode.UNSYNCED_WORD_EDITS)


def _read_text(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise TestywhereError(message("testywhere.error.io", path=str(path), reason=error.strerror or str(error))) from error
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise TestywhereError(message("testywhere.error.not_utf8", path=str(path))) from error


# ---------------------------------------------------------------------------- platform


def _choose_platform(explicit: str | None, source: Path, text: str, exam_dir: Path | None,
                     record: _BuildRecord | None) -> tuple[str, platforms.ReadResult]:
    """The platform whose reader reads `text`, and what it read (see the module docstring)."""
    if explicit is not None:
        return explicit, platforms.read(explicit, text)
    if record is not None and record.platform is not None:
        return record.platform, platforms.read(record.platform, text)
    results = {name: platforms.read(name, text) for name in platforms.SUPPORTED}
    accepted = [name for name, result in results.items() if result.ok]
    if len(accepted) == 1:
        return accepted[0], results[accepted[0]]
    if exam_dir is not None:
        recorded = _project_platform(exam_dir)
        if recorded is not None:
            return recorded, results[recorded]
    # Both readers read the file, or neither does: the content tells which syntax it is written
    # in, so a file in the wrong syntax is reported with the lines of the reader it was meant for.
    guessed = platforms.detect_platform(text)
    if guessed is not None:
        return guessed, results[guessed]
    raise TestywhereError(message("testywhere.error.cannot_detect_platform", path=str(source)), ExitCode.USAGE)


def _project_platform(exam_dir: Path) -> str | None:
    """The platform of the exam in its project.json; a damaged file is an error."""
    marker = exam_dir / project.MARKER_DIR / project.MARKER_FILE
    invalid = TestywhereError(message("testywhere.error.invalid_project_file", path=str(marker)))
    try:
        data = json.loads(marker.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise invalid from error
    if not isinstance(data, dict):
        raise invalid
    recorded = data.get("platform")
    return recorded if recorded in platforms.SUPPORTED else None


# ---------------------------------------------------------------------------- theme, output, template


def _page_language(language: str | None) -> str:
    """The language of the page's interface text: the option, else the testywhere.language setting.
    `config set` only stores vi or en, but the file can be edited by hand, so it is checked again."""
    if language is None:
        language = settings.get_value("testywhere.language")
    if language not in theme_lib.PAGE_LANGUAGES:
        raise TestywhereError(message("theme.error.bad_language", language=json.dumps(language, ensure_ascii=False),
                                      languages=", ".join(theme_lib.PAGE_LANGUAGES)))
    return language


def _in_language(theme: theme_lib.Theme, language: str) -> theme_lib.Theme:
    try:
        return theme.in_language(language)
    except theme_lib.ThemeError as error:
        raise TestywhereError(error.message) from error


def _load_theme(name: str | None) -> theme_lib.Theme:
    if name is None:
        name = settings.get_value("testywhere.theme")
        if not isinstance(name, str) or not name:
            raise TestywhereError(message("testywhere.error.bad_theme_setting", value=json.dumps(name, ensure_ascii=False)))
    try:
        return theme_lib.load_theme(name)
    except theme_lib.ThemeError as error:
        raise TestywhereError(error.message) from error


def _subexam_counts() -> dict[str, int]:
    """The `testywhere.subexam` setting: questions to draw by part number ("1" is the first part).

    `config set` only stores a valid value, but the settings file can be edited by hand, so the
    value is checked again with the same rule before the page relies on it."""
    value = settings.get_value("testywhere.subexam")
    if not _is_subexam(value):
        raise TestywhereError(message("testywhere.error.bad_subexam_setting", value=json.dumps(value, ensure_ascii=False)))
    return dict(value)


def _is_subexam(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    for part, count in value.items():
        if not (isinstance(part, str) and part.isascii() and part.isdigit() and part == str(int(part)) and int(part) >= 1):
            return False
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            return False
    return True


def _build_output(source: Path, exam_dir: Path | None, out: Path | None) -> Path:
    file_name = source.stem + ".html"
    if out is not None:
        out = _absolute(out)
        return out if out.suffix.lower() in _HTML_SUFFIXES else out / file_name
    if exam_dir is not None:
        return exam_dir / PAGE_FOLDER / file_name
    return source.with_name(file_name)


def _check_replaceable(output: Path) -> None:
    """A page made earlier is made again; any other file in its place is never overwritten."""
    if not output.exists():
        return
    if output.is_dir():
        raise TestywhereError(message("testywhere.error.output_not_a_page", path=str(output)))
    try:
        content = output.read_bytes()
    except OSError as error:
        raise TestywhereError(message("testywhere.error.io", path=str(output), reason=error.strerror or str(error))) from error
    # Only a probe for the exam data: a file that is not UTF-8 text is simply not a page.
    if read_page_data_or_none(content.decode("utf-8", errors="replace")) is None:
        raise TestywhereError(message("testywhere.error.output_not_a_page", path=str(output)))


def _read_template() -> str:
    path = testywhere_data.template_path()
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise TestywhereError(message("testywhere.error.template_missing", path=str(path))) from error


# ---------------------------------------------------------------------------- images


def _page_media(exam: Exam, source: Path) -> dict[str, str]:
    """Every image the exam uses as a `data:` URI, by the path written in the `.md`."""
    try:
        targets = testywhere_data.referenced_images(exam)
    except testywhere_data.TestywhereDataError as error:
        raise TestywhereError(str(error)) from error
    found: dict[str, Path | str] = {}
    missing: list[str] = []
    for target in targets:
        located = _locate_image(target, source)
        if located is None:
            missing.append(target)
        else:
            found[target] = located
    if missing:
        raise TestywhereError(message("testywhere.error.missing_images", path=str(source),
                                     images="\n".join(f"  - {target}" for target in missing)))
    with tempfile.TemporaryDirectory(prefix="tm-testywhere-") as scratch:
        return {target: _image_data_uri(target, located, Path(scratch), index)
                for index, (target, located) in enumerate(found.items())}


def _locate_image(target: str, source: Path) -> Path | str | None:
    """The image file `target` names (relative to the `.md`), a `data:` URI, or None when the
    image is not on this computer (missing, or an address on the network)."""
    if target.startswith("data:"):
        return target
    if target.startswith(("//", "\\\\")) or len(urlsplit(target).scheme) > 1:
        return None  # a network address; the page loads nothing from the network
    path = Path(target)
    if not path.is_absolute():
        path = source.parent / path
    return path if path.is_file() else None


def _image_data_uri(target: str, located: Path | str, scratch: Path, index: int) -> str:
    from testmation.media import images

    if isinstance(located, str):
        located = _decode_data_uri_to_file(target, located, scratch / f"embedded_{index}")
    try:
        if _is_animated_gif(located):
            # the page shows the animation; only a .docx gets the last frame.
            return _data_uri("image/gif", located.read_bytes())
        converted = images.convert_file(located, scratch / f"image_{index}")
    except images.NotAnImage as error:
        raise TestywhereError(message("testywhere.error.not_an_image", image=target, reason=str(error))) from error
    except OSError as error:
        raise TestywhereError(message("testywhere.error.io", path=str(located), reason=error.strerror or str(error))) from error
    return _data_uri(_MIME_BY_SUFFIX[converted.suffix.lower()], converted.read_bytes())


def _is_animated_gif(path: Path) -> bool:
    from PIL import Image, UnidentifiedImageError

    try:
        with warnings.catch_warnings():
            # Pillow's warning for a very large image is in English, outside the message
            # catalog; images.convert_file ignores it the same way.
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                return image.format == "GIF" and bool(getattr(image, "is_animated", False))
    except (UnidentifiedImageError, Image.DecompressionBombError):
        return False  # images.convert_file reports the file as not an image


def _decode_data_uri_to_file(target: str, uri: str, path: Path) -> Path:
    header, _, payload = uri.partition(",")
    try:
        data = base64.b64decode(payload, validate=True) if header.endswith(";base64") else unquote_to_bytes(payload)
    except binascii.Error as error:
        raise TestywhereError(message("testywhere.error.not_an_image", image=target[:60], reason=str(error))) from error
    path.write_bytes(data)
    return path


def _data_uri(mime: str, data: bytes) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


# ---------------------------------------------------------------------------- reading a page


def read_page_data_or_none(page_html: str) -> dict | None:
    """The exam data of a page `testywhere build` made, or None when `page_html` is not one."""
    found = _EXAM_DATA_RE.search(page_html)
    if found is None:
        return None
    try:
        data = json.loads(found.group(1))
    except ValueError:
        return None
    if not isinstance(data, dict) or data.get("format") != DATA_FORMAT:
        return None
    return data


def read_page_data(page_html: str) -> dict:
    """The exam data of a page `testywhere build` made; raises ValueError for any other HTML."""
    data = read_page_data_or_none(page_html)
    if data is None:
        raise ValueError("not a TestMation Testywhere page")
    return data


def read_theme_data(page_html: str) -> dict:
    """The theme data embedded in a page `testywhere build` made; raises ValueError when absent."""
    found = _THEME_DATA_RE.search(page_html)
    if found is None:
        raise ValueError("the page holds no theme data")
    return json.loads(found.group(1))


# ---------------------------------------------------------------------------- export


def export_page(page: Path, *, out: Path | None = None) -> ExportResult:
    """Write the exam of the page at `page` back as an OLM `.md` with its images."""
    page = _absolute(page)
    if not page.is_file():
        raise TestywhereError(message("testywhere.error.missing_source", path=str(page)))
    data = read_page_data_or_none(_read_text(page))
    source = data.get("source") if data is not None else None
    if data is None or data.get("version") != DATA_VERSION or not isinstance(source, dict) \
            or source.get("platform") not in platforms.SUPPORTED or not isinstance(source.get("markdown"), str) \
            or not isinstance(data.get("media"), dict):
        raise TestywhereError(message("testywhere.error.not_a_page", path=str(page)))

    read = platforms.read(source["platform"], source["markdown"])
    if not read.ok:
        details = "\n".join(message("testywhere.error.syntax_item", line=problem.line, text=problem.message)
                            for problem in read.problems)
        raise TestywhereError(message("testywhere.error.page_damaged", path=str(page), details=details))
    limitations: tuple[platforms.Limitation, ...] = ()
    if source["platform"] == "olm":
        olm_text = source["markdown"]
    else:
        olm_text = platforms.write("olm", read.exam)
        limitations = tuple(platforms.conversion_limitations(source["platform"], "olm", read.exam))

    markdown = _export_output(page, out)
    files = _export_images(page, data["media"])
    olm_text = _rename_image_targets(olm_text, {target: relative for target, (relative, _) in files.items()})
    _check_image_targets(page, olm_text, {relative for relative, _ in files.values()})
    images = [(markdown.parent / relative, content) for relative, content in files.values()]
    existing = [path for path in (markdown, *(path for path, _ in images)) if path.exists()]
    if existing:
        raise TestywhereError(message("testywhere.error.export_exists",
                                     files="\n".join(f"  - {path}" for path in existing)))
    for path, content in images:
        _write_new_file(path, content)
    _write_new_file(markdown, olm_text.encode("utf-8"))
    return ExportResult(markdown=markdown, images=tuple(path for path, _ in images), limitations=limitations)


def _export_output(page: Path, out: Path | None) -> Path:
    file_name = page.stem + _MD_SUFFIX
    if out is None:
        return page.with_name(file_name)
    out = _absolute(out)
    return out if out.suffix.lower() == _MD_SUFFIX else out / file_name


def _export_images(page: Path, media: dict) -> dict[str, tuple[str, bytes]]:
    """Each image of the page: its target in the `.md` -> (relative path to write, content)."""
    files: dict[str, tuple[str, bytes]] = {}
    taken: set[str] = set()
    for index, (target, uri) in enumerate(media.items(), start=1):
        if not isinstance(target, str) or not isinstance(uri, str):
            raise TestywhereError(message("testywhere.error.not_a_page", path=str(page)))
        mime, content = _decode_page_image(page, uri)
        relative = _unique(_export_name(target, mime, index), taken)
        taken.add(relative.casefold())
        files[target] = (relative, content)
    return files


def _decode_page_image(page: Path, uri: str) -> tuple[str, bytes]:
    header, _, payload = uri.partition(",")
    mime = header[len("data:"):-len(";base64")] if header.startswith("data:") and header.endswith(";base64") else ""
    if mime not in _IMAGE_SUFFIXES:
        raise TestywhereError(message("testywhere.error.not_a_page", path=str(page)))
    try:
        return mime, base64.b64decode(payload, validate=True)
    except binascii.Error as error:
        raise TestywhereError(message("testywhere.error.not_a_page", path=str(page))) from error


def _export_name(target: str, mime: str, index: int) -> str:
    """Where an image is written, relative to the `.md`: the path the `.md` uses when it stays
    inside the folder, else `media/<name>`; the suffix always matches the content."""
    path = PurePosixPath(target.replace("\\", "/"))
    inside = (not target.startswith("data:") and not path.is_absolute() and ".." not in path.parts
              and not urlsplit(target).scheme and path.name not in ("", "."))
    if not inside:
        name = path.name if not target.startswith("data:") and path.name not in ("", ".", "..") else f"image_{index}"
        path = PurePosixPath(MEDIA_FOLDER) / name
    suffixes = _IMAGE_SUFFIXES[mime]
    if path.suffix.lower() not in suffixes:
        # Replace a picture suffix; keep any other dot in the name ("hình 1.2" -> "hình 1.2.jpg").
        stem = path.stem if path.suffix.lower() in _PICTURE_SUFFIXES else path.name
        path = path.with_name(stem + suffixes[0])
    return path.as_posix()


def _unique(relative: str, taken: set[str]) -> str:
    """`relative`, or `<stem>_2<suffix>`, `_3`,.. when two images would get the same file."""
    candidate, number = relative, 2
    path = PurePosixPath(relative)
    while candidate.casefold() in taken:
        candidate = path.with_name(f"{path.stem}_{number}{path.suffix}").as_posix()
        number += 1
    return candidate


@dataclass(frozen=True)
class _Destination:
    """Where a link or image target is written in the text, and the target Pandoc reads there."""

    start: int
    end: int
    target: str
    bracketed: bool


def _rename_image_targets(text: str, renames: dict[str, str]) -> str:
    """Point every image of `text` whose target is renamed to its new file.

    Targets are found the way Pandoc reads them (`_read_destination`), not by the shape of the
    alt text, so any alt text, title, escape or `<...>` spelling is renamed. The new name keeps
    the original's form: in `<...>` when it was, percent-encoded when it was."""
    changes = {target: new for target, new in renames.items() if new != target}
    if not changes:
        return text
    edits: list[tuple[int, int, str]] = []
    for destination in _destinations(text):
        new = changes.get(unquote(destination.target))
        if new is not None:
            raw = text[destination.start:destination.end]
            edits.append((destination.start, destination.end, _spell_target(new, raw, destination.bracketed)))
    for start, end, spelled in reversed(edits):
        text = text[:start] + spelled + text[end:]
    return text


def _destinations(text: str) -> list[_Destination]:
    """Every inline link or image target `](target...)` and every reference definition target
    `[label]: target...` of `text`, in order and never overlapping."""
    found: list[_Destination] = []
    starts = [(match.end(), False) for match in re.finditer(r"\]\(", text)]
    starts += [(match.end(), True) for match in _REFERENCE_RE.finditer(text)]
    last_end = 0
    for start, reference in sorted(starts):
        if start < last_end:
            continue
        destination = _read_destination(text, start, reference=reference)
        if destination is not None:
            found.append(destination)
            last_end = destination.end
    return found


def _read_destination(text: str, start: int, *, reference: bool) -> _Destination | None:
    """The target written at `text[start:]` (after `](`, or after `[label]:`), read like
    Pandoc's markdown reader: `<...>`, or words separated by spaces up to a title (a quote
    after a space, or `(` in a reference), with balanced parentheses, backslash escapes and
    character references. None when no target is written there."""
    position = _skip_spaces(text, start)
    if reference and text.startswith("\n", position):
        position = _skip_spaces(text, position + 1)  # a reference target may start on the next line
    if text.startswith("<", position):
        decoded, end = _read_literal(text, position + 1, stop=">")
        if end is None:
            return None
        return _Destination(position, end + 1, decoded.rstrip(), True)
    begin, words, end = position, [], position
    while position < len(text) and text[position] not in "\n)":
        if text[position] in " \t":
            after = _skip_spaces(text, position)
            if after >= len(text) or text[after] in "\n)\"'" or (reference and text[after] in "({"):
                break
            words.append(" ")
            position = after
            continue
        if text[position] == "(":
            decoded, close = _read_literal(text, position + 1, stop=")", nested="(")
            if close is None:
                return None
            words.append("(" + decoded + ")")
            position = end = close + 1
            continue
        decoded, position = _read_char(text, position)
        words.append(decoded)
        end = position
    target = " ".join("".join(words).split())
    return _Destination(begin, end, target, False) if target else None


def _skip_spaces(text: str, position: int) -> int:
    while position < len(text) and text[position] in " \t":
        position += 1
    return position


def _read_literal(text: str, position: int, *, stop: str, nested: str = "") -> tuple[str, int | None]:
    """Characters up to the unmatched `stop` on this line: (what they read as, index of `stop`)."""
    decoded, depth = [], 0
    while position < len(text) and text[position] != "\n":
        char = text[position]
        if char == stop and depth == 0:
            return "".join(decoded), position
        if char == stop:
            depth -= 1
        elif nested and char == nested:
            depth += 1
        piece, position = _read_char(text, position)
        decoded.append(piece)
    return "".join(decoded), None


_CHARACTER_REFERENCE_RE = re.compile(r"&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")


def _read_char(text: str, position: int) -> tuple[str, int]:
    """One character of a target as Pandoc reads it, and where the next one starts."""
    char = text[position]
    if char == "\\" and position + 1 < len(text) and not text[position + 1].isalnum() and text[position + 1] != "\n":
        return text[position + 1], position + 2
    if char == "&":
        found = _CHARACTER_REFERENCE_RE.match(text, position)
        if found is not None and html.unescape(found.group(0)) != found.group(0):
            return html.unescape(found.group(0)), found.end()
    return char, position + 1


def _spell_target(new: str, raw: str, bracketed: bool) -> str:
    """How to write the target `new` in place of `raw` so that Pandoc reads exactly `new`."""
    inner = raw[1:-1] if bracketed else raw
    encoded = quote(new, safe="/")
    plain = encoded if unquote(inner) != inner else new
    candidate = f"<{plain}>" if bracketed else plain
    read = _read_destination(candidate + ")", 0, reference=False)
    if read is not None and read.end == len(candidate) and unquote(read.target) == new:
        return candidate
    return f"<{encoded}>" if bracketed else encoded  # percent-encoded text always reads back


def _check_image_targets(page: Path, olm_text: str, written: set[str]) -> None:
    """The exported `.md` must point at exactly the image files written next to it; a target the
    renaming missed would leave a `.md` whose picture is missing."""
    read = platforms.read("olm", olm_text)
    try:
        used = set(testywhere_data.referenced_images(read.exam))
    except testywhere_data.TestywhereDataError as error:
        raise TestywhereError(str(error)) from error
    if used != written:
        unmatched = sorted(used ^ written)
        raise TestywhereError(message("testywhere.error.export_images_unmatched", path=str(page),
                                     images="\n".join(f"  - {target}" for target in unmatched)))


def _write_new_file(path: Path, content: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "xb") as handle:  # "x": never overwrite a file made meanwhile
            handle.write(content)
    except OSError as error:
        raise TestywhereError(message("testywhere.error.io", path=str(path), reason=error.strerror or str(error))) from error


def _write_text_atomic(path: Path, text: str) -> None:
    """Write the page in one step, so a stopped build never leaves half a page."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(text)
            os.replace(temporary, path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(temporary)
            raise
    except OSError as error:
        raise TestywhereError(message("testywhere.error.io", path=str(path), reason=error.strerror or str(error))) from error


# ---------------------------------------------------------------------------- the command


def register(parser: argparse.ArgumentParser) -> None:
    actions = parser.add_subparsers(dest="subcommand", metavar=message("cli.metavar.subcommand"), required=True)
    build = actions.add_parser("build", help=message("testywhere.help.build"), description=message("testywhere.help.build"))
    build.add_argument("source", help=message("testywhere.help.source"))
    build.add_argument("--platform", choices=platforms.SUPPORTED, default=None, help=message("testywhere.help.platform"))
    build.add_argument("--theme", default=None, help=message("testywhere.help.theme"))
    build.add_argument("--language", choices=theme_lib.PAGE_LANGUAGES, default=None,
                       help=message("testywhere.help.language"))
    build.add_argument("--out", "-o", default=None, help=message("testywhere.help.build_out"))
    export = actions.add_parser("export", help=message("testywhere.help.export"), description=message("testywhere.help.export"))
    export.add_argument("page", help=message("testywhere.help.page"))
    export.add_argument("--out", "-o", default=None, help=message("testywhere.help.export_out"))


def run(args: argparse.Namespace) -> int:
    try:
        if args.subcommand == "build":
            return _run_build(args)
        return _run_export(args)
    except TestywhereError as error:
        print(error.message, file=sys.stderr)
        return int(error.exit_code)
    except settings.SettingsError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR


def _run_build(args: argparse.Namespace) -> int:
    out = Path(args.out) if args.out else None
    result = build_page(Path(args.source), platform=args.platform, theme_name=args.theme, out=out,
                        language=args.language)
    for note in result.theme.warnings:
        print(message("testywhere.build.theme_note", note=note))
    print(message("testywhere.build.done", output=str(result.output), platform=result.platform, theme=result.theme.name))
    return ExitCode.OK


def _run_export(args: argparse.Namespace) -> int:
    out = Path(args.out) if args.out else None
    result = export_page(Path(args.page), out=out)
    print(message("testywhere.export.done", output=str(result.markdown), images=len(result.images)))
    if result.limitations:
        print(message("testywhere.export.limitations_header"))
        for limitation in result.limitations:
            print(message("testywhere.export.limitation_item", line=limitation.line, text=limitation.message))
    return ExitCode.OK


__all__ = [
    "THEME_SLOT",
    "BuildResult",
    "ExportResult",
    "TestywhereError",
    "ai_notice",
    "assemble_page",
    "build_page",
    "export_page",
    "read_theme_data",
    "read_page_data",
    "read_page_data_or_none",
]
