"""`intake`: ingest PDF,.docx, and image exam sources."""

from __future__ import annotations

import argparse
import glob
import hashlib
import math
import os
import re
import sys
import tempfile
import unicodedata
import urllib.parse
from pathlib import Path
from typing import TYPE_CHECKING

from testmation.media import images
from testmation.core import paths
from testmation.exam import project
from testmation.cli import ExitCode
from testmation.i18n import message

if TYPE_CHECKING:
    from PIL import Image

DEFAULT_DPI = 150.0
MAX_DPI = 600.0
_FORBIDDEN_NAME_CHARS = frozenset('<>:"/\\|?*')
_MAX_FILE_NAME_LENGTH = 255
# Room for the ".jpg" or ".png" added to the stem.
_MAX_STEM_LENGTH = _MAX_FILE_NAME_LENGTH - len(".jpg")
_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png")
_PAGE_TOKEN_RE = re.compile(r"^(\d+)(?:-(\d+))?$")


def register(parser: argparse.ArgumentParser) -> None:
    """Register subcommands and options for `intake`."""
    actions = parser.add_subparsers(
        dest="subcommand",
        metavar=message("cli.metavar.subcommand"),
        required=True,
    )

    pages = actions.add_parser(
        "pages",
        help=message("intake.help.pages"),
        description=message("intake.description.pages"),
    )
    pages.add_argument("sources", nargs="+", help=message("intake.help.pdf_sources"))
    pages.add_argument("--pages", default=None, help=message("intake.help.page_range"))
    pages.add_argument("--dpi", type=float, default=DEFAULT_DPI, help=message("intake.help.dpi"))
    pages.add_argument("--out", default=None, help=message("intake.help.out"))

    crop = actions.add_parser(
        "crop",
        help=message("intake.help.crop"),
        description=message("intake.description.crop"),
    )
    crop.add_argument("source", help=message("intake.help.crop_source"))
    crop.add_argument("--box", required=True, help=message("intake.help.box"))
    crop.add_argument("--name", required=True, help=message("intake.help.crop_name"))
    crop.add_argument("--page", type=int, default=None, help=message("intake.help.page"))
    crop.add_argument("--dpi", type=float, default=None, help=message("intake.help.crop_dpi"))
    crop.add_argument("--out", default=None, help=message("intake.help.out"))

    docx = actions.add_parser(
        "docx",
        help=message("intake.help.docx"),
        description=message("intake.description.docx"),
    )
    docx.add_argument("sources", nargs="+", help=message("intake.help.docx_sources"))
    docx.add_argument("--out", default=None, help=message("intake.help.out"))

    image = actions.add_parser(
        "image",
        help=message("intake.help.image"),
        description=message("intake.description.image"),
    )
    image.add_argument("sources", nargs="+", help=message("intake.help.image_sources"))
    image.add_argument("--name", default=None, help=message("intake.help.image_name"))
    image.add_argument("--out", default=None, help=message("intake.help.out"))

    text = actions.add_parser(
        "text",
        help=message("intake.help.text"),
        description=message("intake.description.text"),
    )
    text.add_argument("sources", nargs="+", help=message("intake.help.text_sources"))
    text.add_argument("--pages", default=None, help=message("intake.help.page_range"))
    text.add_argument("--out", default=None, help=message("intake.help.out"))


def run(args: argparse.Namespace) -> int:
    """Dispatch `intake` subcommands."""
    subcommand = args.subcommand
    if subcommand == "pages":
        return _run_pages(args)
    if subcommand == "crop":
        return _run_crop(args)
    if subcommand == "docx":
        return _run_docx(args)
    if subcommand == "image":
        return _run_image(args)
    if subcommand == "text":
        return _run_text(args)
    return ExitCode.USAGE


def _abs_path(raw: str) -> Path:
    return Path(os.path.abspath(Path(raw).expanduser()))


def _output_dirs(source: Path, out: str | None) -> tuple[Path, Path, bool]:
    """Return `(media_dir, work_dir, in_project)` decided by the source path."""
    project_root = project.find_project(source)
    if project_root is not None:
        return project_root / "media", project_root / project.MARKER_DIR, True
    base = _abs_path(out) if out is not None else Path.cwd()
    return base, base, False


class _RunNames:
    """Output stems already used in this run.

    Outputs are named after the source's file stem, so `de.pdf` and `de.docx`, or
    `raw/a/hinh.png` and `raw/b/hinh.png`, would overwrite each other; a later source
    gets `_2`, `_3`,... instead. The done line prints the name actually written."""

    def __init__(self) -> None:
        self._used: set[tuple[str, str]] = set()

    def claim(self, folder: Path, stem: str) -> str:
        folder_key = os.path.normcase(str(folder))
        candidate = stem
        suffix = 2
        while (folder_key, candidate.casefold()) in self._used:
            candidate = f"{stem}_{suffix}"
            suffix += 1
        self._used.add((folder_key, candidate.casefold()))
        return candidate


def _is_valid_dpi(dpi: float) -> bool:
    # The cap keeps one rendered page within a few hundred MB (A4 at 600 DPI is about
    # 5000 x 7000 px); a figure crop needs no more, since F25 caps images at 1600 px wide.
    return math.isfinite(dpi) and 0.0 < dpi <= MAX_DPI


PageRanges = list[tuple[int, int]]


def _parse_page_range(spec: str) -> PageRanges:
    """Parse 1-based page numbers/ranges such as `1-3` or `1,3,5-7` into `(first, last)`
    pairs. The ranges are not expanded here: `1-2000000000` must stay cheap until it is
    checked against the page count."""
    tokens = [part.strip() for part in spec.split(",")]
    if not tokens or any(not token for token in tokens):
        raise ValueError(spec)
    ranges: PageRanges = []
    for token in tokens:
        match = _PAGE_TOKEN_RE.fullmatch(token)
        if match is None:
            raise ValueError(spec)
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) is not None else start
        if start < 1 or end < start:
            raise ValueError(spec)
        ranges.append((start, end))
    return ranges


def _page_spec(pages: list[int]) -> str:
    """Write sorted page numbers compactly, e.g. [1, 2, 3, 5] -> `1-3,5`."""
    parts: list[str] = []
    run_start = previous = pages[0]
    for page in [*pages[1:], None]:
        if page is not None and page == previous + 1:
            previous = page
            continue
        parts.append(str(run_start) if run_start == previous else f"{run_start}-{previous}")
        if page is not None:
            run_start = previous = page
    return ",".join(parts)


# Longest compact page list kept as it is in a `text --pages` file name. A longer one
# (a scattered list such as 1,3,5,...,95) would push the path past the Windows limit.
_MAX_PAGE_SPEC_IN_NAME = 20


def _page_name_part(pages: list[int]) -> str:
    """The page part of a `text --pages` file name: the compact list when it is short,
    else first-last page, the page count and a short hash of the list, so that two
    different selections still get different files."""
    spec = _page_spec(pages)
    if len(spec) <= _MAX_PAGE_SPEC_IN_NAME:
        return spec
    digest = hashlib.sha1(spec.encode("ascii")).hexdigest()[:8]
    return f"{pages[0]}-{pages[-1]}_{len(pages)}pages_{digest}"


def _parse_box(raw: str) -> tuple[float, float, float, float]:
    """Parse normalized crop coordinates `left,top,right,bottom` in `[0, 1]`."""
    parts = [part.strip() for part in raw.split(",")]
    if len(parts) != 4:
        raise ValueError("invalid")
    try:
        left, top, right, bottom = (float(part) for part in parts)
    except ValueError as error:
        raise ValueError("invalid") from error
    if not all(math.isfinite(value) for value in (left, top, right, bottom)):
        raise ValueError("invalid")
    if not (0.0 <= left < right <= 1.0 and 0.0 <= top < bottom <= 1.0):
        raise ValueError("bounds")
    return left, top, right, bottom


def _clean_output_stem(raw: str) -> str | None:
    """Validate and normalize a single output filename stem (no directory components).

    A trailing image extension is dropped, so `--name hinh.png` and `--name hinh.jpg`
    both mean `hinh`: the F25 rule, not the name, decides between .jpg and.png."""
    if not isinstance(raw, str):
        return None
    stem = unicodedata.normalize("NFC", raw)
    if stem.lower().endswith(_IMAGE_SUFFIXES):
        stem = stem.rsplit(".", 1)[0]
    if not stem or len(stem) > _MAX_STEM_LENGTH or stem in (".", ".."):
        return None
    if stem != stem.strip() or stem.endswith("."):
        return None
    for ch in stem:
        if ch in _FORBIDDEN_NAME_CHARS or unicodedata.category(ch) == "Cc":
            return None
    base = stem.split(".", 1)[0].rstrip(" ").casefold()
    if base in paths.WINDOWS_DEVICE_NAMES:
        return None
    return stem


def _open_pdf(source: Path):
    """Open a PDF from bytes so Windows paths with Vietnamese letters work reliably."""
    import pypdfium2 as pdfium

    data = source.read_bytes()
    return pdfium.PdfDocument(data)


def _render_pdf_page(page, dpi: float) -> Image.Image:
    """Render a page at `dpi`, recording that resolution on the image.

    PDFium returns bare pixels; without the record, images.save_for_document falls back
    to 72 dpi, and a crop rendered at 300 dpi prints about four times too large in Word."""
    bitmap = page.render(scale=dpi / 72.0)
    try:
        rendered = bitmap.to_pil().copy()
    finally:
        bitmap.close()
    rendered.info["dpi"] = (dpi, dpi)
    return rendered


def _extract_pdf_page_text(page) -> str:
    textpage = page.get_textpage()
    try:
        raw = textpage.get_text_bounded()
        if any(_is_private_use(ch) for ch in raw):
            raw = _replace_private_use_chars(raw, _private_use_fonts(textpage))
    finally:
        textpage.close()
    return raw.replace("\r\n", "\n").replace("\r", "\n").strip()


# Word documents typed with the Symbol font (signs such as > ≥ ∞ Δ) reach PDFium as
# private-use code points U+F020-U+F0FF: U+F000 plus the Adobe Symbol encoding byte.
# Bytes 0x20-0x7E and 0xA0-0xFE, in order; a NUL marks a byte with no character.
_SYMBOL_LOW = (
    " !∀#∃%&∋()∗+,−./0123456789:;<=>?"
    "≅ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟ"
    "ΠΘΡΣΤΥςΩΞΨΖ[∴]⊥_"
    "‾αβχδεφγηιϕκλμνο"
    "πθρστυϖωξψζ{|}∼"
)
_SYMBOL_HIGH = (
    "€ϒ′≤⁄∞ƒ♣♦♥♠↔←↑→↓"
    "°±″≥×∝∂•÷≠≡≈…⏐⎯↵"
    "ℵℑℜ℘⊗⊕∅∩∪⊃⊇⊄⊂⊆∈∉"
    "∠∇®©™∏√⋅¬∧∨⇔⇐⇑⇒⇓"
    "◊⟨®©™∑⎛⎜⎝⎡⎢⎣⎧⎨⎩⎪"
    "\x00⟩∫⌠⎮⌡⎞⎟⎠⎤⎥⎦⎫⎬⎭"
)
_SYMBOL_ENCODING = {
    **{0xF020 + offset: ch for offset, ch in enumerate(_SYMBOL_LOW)},
    **{0xF0A0 + offset: ch for offset, ch in enumerate(_SYMBOL_HIGH) if ch != "\x00"},
}
# a character that cannot be read is marked for the agent to check on the page image.
_UNREADABLE_MARK = "[???]"


def _is_private_use(ch: str) -> bool:
    return 0xE000 <= ord(ch) <= 0xF8FF


def _private_use_fonts(textpage) -> dict[str, set[str]]:
    """Font names used by each private-use character of a PDFium text page."""
    import ctypes

    import pypdfium2.raw as pdfium_c

    fonts: dict[str, set[str]] = {}
    buffer = ctypes.create_string_buffer(256)
    flags = ctypes.c_int()
    for index in range(textpage.count_chars()):
        code = pdfium_c.FPDFText_GetUnicode(textpage.raw, index)
        if not 0xE000 <= code <= 0xF8FF:
            continue
        length = pdfium_c.FPDFText_GetFontInfo(textpage.raw, index, buffer, len(buffer), ctypes.byref(flags))
        name = buffer.value.decode("utf-8", "replace") if length else ""
        fonts.setdefault(chr(code), set()).add(name)
    return fonts


def _replace_private_use_chars(text: str, fonts: dict[str, set[str]]) -> str:
    """Map Symbol-font private-use characters to Unicode; mark any other one `[???]`.

    A character is mapped only when every font it appears in is a Symbol font: the same
    code point means something else in Wingdings or MT Extra."""

    def readable(ch: str) -> str:
        if not _is_private_use(ch):
            return ch
        used_fonts = fonts.get(ch, set())
        from_symbol = bool(used_fonts) and all("symbol" in name.casefold() for name in used_fonts)
        if from_symbol and ord(ch) in _SYMBOL_ENCODING:
            return _SYMBOL_ENCODING[ord(ch)]
        return _UNREADABLE_MARK

    return "".join(readable(ch) for ch in text)


class _PageSelectionError(Exception):
    """The requested pages do not exist in the document; the message is for the user."""


def _select_pages(requested: PageRanges | None, total: int, source: Path) -> list[int]:
    """Expand the requested ranges into sorted page numbers after checking them against
    the page count, so the expansion is bounded by the document length."""
    if total <= 0:
        raise _PageSelectionError(message("intake.error.empty_pdf", path=str(source)))
    if requested is None:
        return list(range(1, total + 1))
    for start, end in requested:
        if end > total:
            first_missing = max(start, total + 1)
            raise _PageSelectionError(
                message("intake.error.page_out_of_range", page=first_missing, path=str(source), total=total)
            )
    return sorted({page for start, end in requested for page in range(start, end + 1)})


def _pandoc_convert_docx(source: Path, to: str, extra_args: list[str]) -> str:
    """Run Pandoc on exactly `source`.

    pypandoc passes the input path through `glob.glob`, so a name such as `De[1].docx`
    would match `De1.docx` instead; escaping keeps the path literal."""
    import pypandoc

    return pypandoc.convert_file(glob.escape(str(source)), to, format="docx", extra_args=extra_args)


def _rewrite_markdown_links(markdown: str, replacements: list[tuple[str, str]]) -> str:
    ordered = sorted(
        ((old, new) for old, new in replacements if old and old != new),
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
    updated = markdown
    for old, new in ordered:
        updated = updated.replace(old, new)
    return updated


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    from PIL import Image as pillow

    if image.mode == "RGB":
        return image
    rgba = image.convert("RGBA")
    flat = pillow.new("RGB", rgba.size, "white")
    flat.paste(rgba, mask=rgba.getchannel("A"))
    # A new image records no resolution: carry the source's over, so that a crop of a
    # greyscale or black-and-white scan keeps its printed size.
    if "dpi" in image.info:
        flat.info["dpi"] = image.info["dpi"]
    return flat


class _UnreadableImage(Exception):
    """An image file that Pillow cannot open or decode; the message says why."""


def _image_read_errors() -> tuple[type[BaseException], ...]:
    from PIL import Image as pillow

    # Pillow reports damaged data through several types: OSError (unknown or truncated
    # file), SyntaxError (corrupt PNG chunk), ValueError and EOFError (bad frame data),
    # DecompressionBombError (too many pixels to decode safely).
    return (OSError, SyntaxError, ValueError, EOFError, pillow.DecompressionBombError)


_EXIF_ORIENTATION = 0x0112
# Formats whose frames are pages of a scan, not steps of an animation.
_MULTIPAGE_FORMATS = frozenset({"TIFF"})
# A multi-picture JPEG (camera MPO) holds the photo first, then previews or a second view.
_PRIMARY_FRAME_FORMATS = frozenset({"MPO"})


class _DecodedImage:
    """The pages of an image file, upright, plus whether the file may be kept as is."""

    def __init__(self, pages: list[Image.Image], plain_jpeg: bool) -> None:
        self.pages = pages
        self.plain_jpeg = plain_jpeg


def _decode_image(source: Path) -> _DecodedImage:
    """Open and fully decode an image file.

    A multi-page TIFF scan gives every page; an animated image gives its last frame; anything else gives one image. EXIF orientation is applied so that a phone
    photo comes out the way it displays. `plain_jpeg` is True for a JPEG that already
    meets F25, which images.convert_file keeps unchanged. Raises _UnreadableImage."""
    from PIL import Image as pillow
    from PIL import ImageOps

    try:
        with pillow.open(source) as opened:
            frame_count = getattr(opened, "n_frames", 1)
            plain_jpeg = (
                opened.format == "JPEG"
                and opened.mode in ("RGB", "L")
                and opened.width <= images.MAX_WIDTH
                and frame_count == 1
                and opened.getexif().get(_EXIF_ORIENTATION, 1) == 1
            )
            if opened.format in _MULTIPAGE_FORMATS:
                frame_indexes = list(range(frame_count))
            elif opened.format in _PRIMARY_FRAME_FORMATS:
                frame_indexes = [0]
            else:
                frame_indexes = [frame_count - 1]
            pages = []
            for index in frame_indexes:
                opened.seek(index)
                opened.load()
                pages.append(ImageOps.exif_transpose(opened))
            return _DecodedImage(pages, plain_jpeg)
    except _image_read_errors() as error:
        raise _UnreadableImage(str(error)) from error


class _TargetIsSource(Exception):
    """Writing the output would replace the source file itself."""


def _page_stem(stem: str, page_num: int, total: int) -> str:
    return f"{stem}_page_{page_num:0{max(3, len(str(total)))}d}"


def _fit_document_width(page: Image.Image) -> Image.Image:
    """Shrink a page to the F25 width exactly as images.save_for_document would, so the
    suffix chosen below is decided on the same pixels save_for_document then sees (a
    downscale can blend away a lone transparent pixel).

    The recorded resolution is scaled with the pixels, as save_for_document does: a
    resized image keeps the old dpi, and save_for_document no longer scales an image
    that already fits, so the picture would print smaller than its source."""
    if page.width <= images.MAX_WIDTH:
        return page
    from PIL import Image as pillow

    scale = images.MAX_WIDTH / page.width
    dpi_x, dpi_y = images.dpi_of(page)
    height = max(1, round(page.height * scale))
    resized = page.resize((images.MAX_WIDTH, height), pillow.LANCZOS)
    resized.info["dpi"] = (dpi_x * scale, dpi_y * scale)
    return resized


def _document_suffix(page: Image.Image) -> str:
    """The suffix images.save_for_document gives a page that already fits the width."""
    return ".png" if images.has_transparency(page) else ".jpg"


def _convert_image_file(source: Path, target_stem: Path) -> list[tuple[int | None, Path]]:
    """Write `source` by the F25 rule as `<target_stem>.jpg` or `.png`; a multi-page scan
    gives `<target_stem>_page_NNN.jpg` per page. Returns `(page number or None, path)`.

    Raises _UnreadableImage when the source cannot be decoded, _TargetIsSource when an
    output would replace the source, and OSError when an output cannot be written."""
    decoded = _decode_image(source)
    total = len(decoded.pages)
    pages = [_fit_document_width(page) for page in decoded.pages]
    if total == 1:
        planned: list[tuple[int | None, Path, Image.Image]] = [(None, target_stem, pages[0])]
    else:
        planned = [
            (number, target_stem.with_name(_page_stem(target_stem.name, number, total)), page)
            for number, page in enumerate(pages, start=1)
        ]
    for _, stem_path, page in planned:
        # Only the file that will really be written matters: an opaque `hinh.png`
        # becomes `hinh.jpg` next to it and leaves the source alone.
        suffix = ".jpg" if decoded.plain_jpeg else _document_suffix(page)
        candidate = stem_path.with_name(stem_path.name + suffix)
        if candidate.exists() and os.path.samefile(candidate, source):
            raise _TargetIsSource(str(candidate))

    target_stem.parent.mkdir(parents=True, exist_ok=True)
    if decoded.plain_jpeg:
        try:
            return [(None, images.convert_file(source, target_stem))]
        except images.NotAnImage as error:
            # The source was fully decoded just above, so what failed is the copy.
            raise OSError(str(error.__cause__ or error)) from error
    return [(number, images.save_for_document(page, stem_path)) for number, stem_path, page in planned]


def _reason(error: BaseException) -> str:
    """The error text for a catalog message that ends its own sentence with a period."""
    return str(error).rstrip().rstrip(".")


def _report_error(msg: str) -> None:
    print(msg, file=sys.stderr)


def _run_pages(args: argparse.Namespace) -> int:
    if not _is_valid_dpi(args.dpi):
        _report_error(message("intake.error.invalid_dpi", dpi=args.dpi, maximum=int(MAX_DPI)))
        return ExitCode.USAGE

    requested_pages: PageRanges | None = None
    if args.pages is not None:
        try:
            requested_pages = _parse_page_range(args.pages)
        except ValueError:
            _report_error(message("intake.error.invalid_pages", spec=args.pages))
            return ExitCode.USAGE

    import pypdfium2 as pdfium

    failed = False
    names = _RunNames()
    for raw_source in args.sources:
        source = _abs_path(raw_source)
        if not source.is_file():
            _report_error(message("intake.error.missing", path=str(source)))
            failed = True
            continue
        if source.suffix.lower() != ".pdf":
            _report_error(message("intake.error.expected_pdf", path=str(source)))
            failed = True
            continue

        try:
            doc = _open_pdf(source)
        except (pdfium.PdfiumError, OSError, ValueError) as error:
            _report_error(message("intake.error.broken_file", path=str(source), reason=_reason(error)))
            failed = True
            continue

        try:
            total = len(doc)
            try:
                page_numbers = _select_pages(requested_pages, total, source)
            except _PageSelectionError as error:
                _report_error(str(error))
                failed = True
                continue

            _, work_dir, in_project = _output_dirs(source, args.out)
            target_dir = work_dir / "pages" if in_project else work_dir
            stem = names.claim(target_dir, source.stem)
            written: list[Path] = []
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
                for page_num in page_numbers:
                    page = doc[page_num - 1]
                    try:
                        rendered = _render_pdf_page(page, args.dpi)
                    finally:
                        page.close()
                    out_path = target_dir / f"{_page_stem(stem, page_num, total)}.png"
                    # Recorded so that a crop of this page image keeps its printed size.
                    rendered.save(out_path, format="PNG", dpi=rendered.info["dpi"])
                    written.append(out_path)
            except (pdfium.PdfiumError, OSError) as error:
                _report_error(message("intake.error.io", path=str(source), reason=_reason(error)))
                failed = True
                continue

            # The agent opens these files next: print each one rather than make it
            # guess the naming rule.
            print(message("intake.done.pages", count=len(written), source=str(source)))
            for out_path in written:
                print(out_path)
        finally:
            doc.close()

    return ExitCode.ERROR if failed else ExitCode.OK


def _load_crop_source_image(
    source: Path, page_num: int | None, dpi: float | None
) -> tuple[Image.Image | None, int]:
    """Load either a rendered PDF page or a raster image for cropping."""
    if source.suffix.lower() == ".pdf":
        if page_num is None:
            _report_error(message("intake.error.page_required", path=str(source)))
            return None, ExitCode.USAGE
        if page_num < 1:
            _report_error(message("intake.error.invalid_page", page=page_num))
            return None, ExitCode.USAGE

        import pypdfium2 as pdfium

        try:
            doc = _open_pdf(source)
        except (pdfium.PdfiumError, OSError, ValueError) as error:
            _report_error(message("intake.error.broken_file", path=str(source), reason=_reason(error)))
            return None, ExitCode.ERROR

        try:
            total = len(doc)
            if total <= 0:
                _report_error(message("intake.error.empty_pdf", path=str(source)))
                return None, ExitCode.ERROR
            if page_num > total:
                _report_error(
                    message("intake.error.page_out_of_range", page=page_num, path=str(source), total=total)
                )
                return None, ExitCode.ERROR
            page = doc[page_num - 1]
            try:
                return _render_pdf_page(page, DEFAULT_DPI if dpi is None else dpi), ExitCode.OK
            finally:
                page.close()
        except (pdfium.PdfiumError, OSError) as error:
            _report_error(message("intake.error.broken_file", path=str(source), reason=_reason(error)))
            return None, ExitCode.ERROR
        finally:
            doc.close()

    if dpi is not None:
        # An image file has its own resolution; silently ignoring --dpi would mislead.
        _report_error(message("intake.error.dpi_not_for_image", path=str(source)))
        return None, ExitCode.USAGE
    if page_num is not None and page_num < 1:
        _report_error(message("intake.error.invalid_page", page=page_num))
        return None, ExitCode.USAGE
    try:
        decoded = _decode_image(source)
    except _UnreadableImage as error:
        _report_error(message("intake.error.broken_file", path=str(source), reason=_reason(error)))
        return None, ExitCode.ERROR

    total = len(decoded.pages)
    if total == 1:
        if page_num is not None:
            _report_error(message("intake.error.page_not_for_image", path=str(source)))
            return None, ExitCode.USAGE
        return decoded.pages[0], ExitCode.OK
    if page_num is None:
        _report_error(message("intake.error.page_required_multipage", path=str(source), total=total))
        return None, ExitCode.USAGE
    if page_num > total:
        _report_error(message("intake.error.page_out_of_range", page=page_num, path=str(source), total=total))
        return None, ExitCode.ERROR
    return decoded.pages[page_num - 1], ExitCode.OK


def _run_crop(args: argparse.Namespace) -> int:
    if args.dpi is not None and not _is_valid_dpi(args.dpi):
        _report_error(message("intake.error.invalid_dpi", dpi=args.dpi, maximum=int(MAX_DPI)))
        return ExitCode.USAGE

    try:
        left, top, right, bottom = _parse_box(args.box)
    except ValueError as error:
        key = "intake.error.box_out_of_bounds" if str(error) == "bounds" else "intake.error.invalid_box"
        _report_error(message(key, box=args.box))
        return ExitCode.USAGE

    stem = _clean_output_stem(args.name)
    if stem is None:
        _report_error(message("intake.error.invalid_name", name=args.name, maximum=_MAX_FILE_NAME_LENGTH))
        return ExitCode.USAGE

    source = _abs_path(args.source)
    if not source.is_file():
        _report_error(message("intake.error.missing", path=str(source)))
        return ExitCode.ERROR

    page_image, status = _load_crop_source_image(source, args.page, args.dpi)
    if page_image is None:
        return status

    width, height = page_image.size
    px_left = round(left * width)
    px_top = round(top * height)
    px_right = round(right * width)
    px_bottom = round(bottom * height)
    if px_right <= px_left or px_bottom <= px_top:
        _report_error(message("intake.error.box_too_small", box=args.box, path=str(source)))
        return ExitCode.ERROR

    cropped = _flatten_to_rgb(page_image.crop((px_left, px_top, px_right, px_bottom)))
    media_dir, _, _ = _output_dirs(source, args.out)
    try:
        written = images.save_for_document(cropped, media_dir / stem)
    except OSError as error:
        _report_error(message("intake.error.io", path=str(source), reason=_reason(error)))
        return ExitCode.ERROR

    print(message("intake.done.crop", source=str(source), target=str(written)))
    return ExitCode.OK


def _unique_stem(base_stem: str, used: set[str]) -> str:
    candidate = base_stem
    suffix = 2
    while candidate.casefold() in used:
        candidate = f"{base_stem}_{suffix}"
        suffix += 1
    used.add(candidate.casefold())
    return candidate


def _link_candidates(extracted: Path, extract_dir: Path) -> list[str]:
    rel_posix = extracted.relative_to(extract_dir).as_posix()
    posix_full = extracted.as_posix()
    raw_full = str(extracted)
    return [
        raw_full,
        posix_full,
        f"{extract_dir.as_posix()}/{rel_posix}",
        urllib.parse.quote(posix_full, safe="/:"),
        urllib.parse.quote(raw_full, safe="/:\\"),
        rel_posix,
        urllib.parse.quote(rel_posix, safe="/"),
    ]


_UNREADABLE_SENTINEL = "\x00tm-unreadable-image-"


def _mark_unreadable_images(markdown: str, unreadable: dict[str, str]) -> str:
    """Replace each image whose link was set to a sentinel with a visible note."""
    for sentinel, image_name in unreadable.items():
        note = message("intake.text.unreadable_image", image=image_name)
        # `![alt](target "title"){attributes}` as Pandoc writes it; alt may hold `\]`.
        image_syntax = re.compile(
            r"!\[(?:\\.|[^\]\\])*\]\(" + re.escape(sentinel) + r'(?:\s+"[^"]*")?\)(?:\{[^}]*\})?'
        )
        markdown = image_syntax.sub(lambda _match: note, markdown)
        markdown = markdown.replace(sentinel, note)
    return markdown


def _extract_docx(
    source: Path,
    stem: str,
    media_dir: Path,
    work_dir: Path,
    in_project: bool,
) -> tuple[Path, list[Path], bool]:
    """Write `<stem>.md` and the embedded images of one .docx.

    Returns the Markdown path, the image files written and whether an embedded
    image was skipped. Raises RuntimeError when Pandoc cannot read the file and OSError
    when an output cannot be written."""
    skipped_image = False
    with tempfile.TemporaryDirectory(prefix="tm_intake_") as tmp:
        extract_dir = Path(tmp) / "media_extract"
        extract_dir.mkdir()
        raw_markdown = _pandoc_convert_docx(
            source,
            "markdown",
            [f"--extract-media={extract_dir.as_posix()}", "--wrap=none"],
        )

        extracted_files = sorted(
            (path for path in extract_dir.rglob("*") if path.is_file()),
            key=lambda path: path.relative_to(extract_dir).as_posix(),
        )
        replacements: list[tuple[str, str]] = []
        used_stems: set[str] = set()
        unreadable: dict[str, str] = {}
        image_paths: list[Path] = []

        for extracted in extracted_files:
            image_stem = _unique_stem(f"{stem}_{extracted.stem}", used_stems)
            try:
                written = _convert_image_file(extracted, media_dir / image_stem)
            except _UnreadableImage as error:
                _report_error(
                    message(
                        "intake.error.broken_embedded_image",
                        image=extracted.name,
                        path=str(source),
                        reason=_reason(error),
                    )
                )
                skipped_image = True
                # The extracted file goes away with the temporary folder: point the
                # link at a marker that _mark_unreadable_images turns into a note.
                sentinel = f"{_UNREADABLE_SENTINEL}{len(unreadable)}\x00"
                unreadable[sentinel] = extracted.name
                for candidate in _link_candidates(extracted, extract_dir):
                    replacements.append((candidate, sentinel))
                continue

            # Word shows the first page of a multi-page TIFF; the other pages stay in media/.
            converted = written[0][1]
            image_paths.extend(path for _, path in written)
            link_target = f"media/{converted.name}" if in_project else converted.name
            for candidate in _link_candidates(extracted, extract_dir):
                replacements.append((candidate, link_target))

        markdown = _mark_unreadable_images(_rewrite_markdown_links(raw_markdown, replacements), unreadable)
    md_path = work_dir / f"{stem}.md"
    _write_text_file(md_path, markdown)
    return md_path, image_paths, skipped_image


def _run_docx(args: argparse.Namespace) -> int:
    failed = False
    names = _RunNames()
    for raw_source in args.sources:
        source = _abs_path(raw_source)
        if not source.is_file():
            _report_error(message("intake.error.missing", path=str(source)))
            failed = True
            continue
        if source.suffix.lower() != ".docx":
            _report_error(message("intake.error.expected_docx", path=str(source)))
            failed = True
            continue

        media_dir, work_dir, in_project = _output_dirs(source, args.out)
        stem = names.claim(work_dir, source.stem)
        try:
            md_path, image_paths, skipped_image = _extract_docx(
                source, stem, media_dir, work_dir, in_project
            )
        except RuntimeError as error:
            _report_error(message("intake.error.broken_file", path=str(source), reason=_reason(error)))
            failed = True
            continue
        except OSError as error:
            _report_error(message("intake.error.io", path=str(source), reason=_reason(error)))
            failed = True
            continue
        failed = failed or skipped_image

        print(message("intake.done.docx", source=str(source), markdown=str(md_path)))
        if image_paths:
            # Inside an exam folder the links are `media/<file>`, relative to the exam
            # folder, so the content can be pasted into the exam.md as it is (6.3).
            images_key = "intake.done.docx_images_project" if in_project else "intake.done.docx_images_loose"
            print(message(images_key, count=len(image_paths)))
            for image_path in image_paths:
                print(image_path)

    return ExitCode.ERROR if failed else ExitCode.OK


def _run_image(args: argparse.Namespace) -> int:
    override_stem: str | None = None
    if args.name is not None:
        if len(args.sources) > 1:
            _report_error(message("intake.error.name_multiple_sources"))
            return ExitCode.USAGE
        override_stem = _clean_output_stem(args.name)
        if override_stem is None:
            _report_error(message("intake.error.invalid_name", name=args.name, maximum=_MAX_FILE_NAME_LENGTH))
            return ExitCode.USAGE

    failed = False
    names = _RunNames()
    for raw_source in args.sources:
        source = _abs_path(raw_source)
        if not source.is_file():
            _report_error(message("intake.error.missing", path=str(source)))
            failed = True
            continue

        media_dir, _, in_project = _output_dirs(source, args.out)
        target_stem = override_stem if override_stem is not None else names.claim(media_dir, source.stem)
        try:
            written = _convert_image_file(source, media_dir / target_stem)
        except _UnreadableImage as error:
            _report_error(message("intake.error.broken_file", path=str(source), reason=_reason(error)))
            failed = True
            continue
        except _TargetIsSource:
            # --out is ignored inside an exam folder, so only --name can help there.
            key = "intake.error.target_is_source_project" if in_project else "intake.error.target_is_source"
            _report_error(message(key, path=str(source)))
            failed = True
            continue
        except OSError as error:
            _report_error(message("intake.error.io", path=str(source), reason=_reason(error)))
            failed = True
            continue

        for page_num, target in written:
            if page_num is None:
                print(message("intake.done.image", source=str(source), target=str(target)))
            else:
                print(message("intake.done.image_page", page=page_num, source=str(source), target=str(target)))

    return ExitCode.ERROR if failed else ExitCode.OK


def _write_text_file(path: Path, text: str) -> None:
    """Write UTF-8 text with `\\n` line ends (Pandoc and PDFium give `\\r\\n` on Windows)."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if normalized and not normalized.endswith("\n"):
        normalized += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(normalized, encoding="utf-8", newline="\n")


def _extract_pdf_text(source: Path, requested_pages: PageRanges | None) -> tuple[str, list[int], int]:
    """Return the text of the selected pages with page markers, the selected page numbers
    and the number of image-only pages. Raises PdfiumError, OSError or ValueError for an
    unreadable file and _PageSelectionError for a page outside the document."""
    doc = _open_pdf(source)
    try:
        page_numbers = _select_pages(requested_pages, len(doc), source)
        sections: list[str] = []
        image_only_count = 0
        for page_num in page_numbers:
            page = doc[page_num - 1]
            try:
                page_text = _extract_pdf_page_text(page)
            finally:
                page.close()
            if page_text:
                sections.append(f"{message('intake.text.page_header', page=page_num)}\n{page_text}")
            else:
                image_only_count += 1
                sections.append(message("intake.text.page_image_only", page=page_num))
        return "\n\n".join(sections), page_numbers, image_only_count
    finally:
        doc.close()


def _run_text(args: argparse.Namespace) -> int:
    requested_pages: PageRanges | None = None
    if args.pages is not None:
        try:
            requested_pages = _parse_page_range(args.pages)
        except ValueError:
            _report_error(message("intake.error.invalid_pages", spec=args.pages))
            return ExitCode.USAGE
        # A page option on a non-PDF is a calling mistake (code 2), as for `crop --page`.
        for raw_source in args.sources:
            if Path(raw_source).suffix.lower() == ".docx":
                _report_error(message("intake.error.pages_only_for_pdf", path=str(_abs_path(raw_source))))
                return ExitCode.USAGE

    import pypdfium2 as pdfium

    failed = False
    names = _RunNames()
    for raw_source in args.sources:
        source = _abs_path(raw_source)
        if not source.is_file():
            _report_error(message("intake.error.missing", path=str(source)))
            failed = True
            continue

        suffix = source.suffix.lower()
        if suffix not in (".pdf", ".docx"):
            _report_error(message("intake.error.unsupported_text_source", path=str(source)))
            failed = True
            continue
        output_stem = source.stem
        try:
            if suffix == ".pdf":
                text, page_numbers, image_only = _extract_pdf_text(source, requested_pages)
                if requested_pages is not None:
                    # A page subset gets its own file, so text extracted in chunks
                    # (1-48, then 49-96) is not replaced by the next chunk.
                    output_stem = f"{source.stem}_p{_page_name_part(page_numbers)}"
            else:
                # Math as `$...$` TeX, the way `intake docx` writes it; the plain writer
                # alone renders some formulas as Unicode with U+2004 spaces and leaves
                # the others as TeX, warning about each one.
                text = _pandoc_convert_docx(source, "plain+tex_math_dollars", ["--wrap=none"])
        except _PageSelectionError as error:
            _report_error(str(error))
            failed = True
            continue
        except (pdfium.PdfiumError, OSError, ValueError, RuntimeError) as error:
            _report_error(message("intake.error.broken_file", path=str(source), reason=_reason(error)))
            failed = True
            continue

        _, work_dir, _ = _output_dirs(source, args.out)
        out_path = work_dir / f"{names.claim(work_dir, output_stem)}.txt"
        try:
            _write_text_file(out_path, text)
        except OSError as error:
            _report_error(message("intake.error.io", path=str(source), reason=_reason(error)))
            failed = True
            continue

        if suffix == ".pdf":
            done = message(
                "intake.done.text_pdf",
                source=str(source),
                target=str(out_path),
                total=len(page_numbers),
                image_only=image_only,
            )
        else:
            done = message("intake.done.text_docx", source=str(source), target=str(out_path))
        print(done)

    return ExitCode.ERROR if failed else ExitCode.OK
