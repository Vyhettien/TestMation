"""`fetch-image`: download one image from the web into the exam's `media/`.

The agent finds the image with its own search tool; this command only downloads the
address it is given, brings the image into the F25 form with the shared function of
`images.py` (JPEG, or PNG when it has transparent pixels) and records the address in
`media/sources.md`.

A bad address, a server that fails, or a file that is not an image is reported with a
clear message and exit code 1; nothing is written to `media/`, so the workflow goes on
with another image or a drawn one.

The command module of `fetch-image` is `fetch_image.py` (the name `cli.py` gives it);
it only re-exports `register` and `run` from here.
"""

from __future__ import annotations

import argparse
import codecs
import datetime
import http.client
import os
import re
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import warnings
from pathlib import Path, PurePosixPath

from testmation import __version__
from testmation.media import images
from testmation.core import paths
from testmation.exam import project
from testmation.cli import ExitCode
from testmation.i18n import message

SOURCES_FILE = "sources.md"
DEFAULT_STEM = "anh_web"
# Web images used in exams are photos and drawings; anything larger is not one of them.
MAX_DOWNLOAD_BYTES = 30 * 1024 * 1024
# One socket read; DEADLINE_SECONDS bounds the whole download (see _download).
TIMEOUT_SECONDS = 30
DEADLINE_SECONDS = 120

USER_AGENT = f"testmation/{__version__}"
_CHUNK = 64 * 1024
_WAIT_STEP_SECONDS = 0.25
_ALLOWED_SCHEMES = ("http", "https")
_MAX_FILE_NAME_LENGTH = 255
# Room for the ".jpg" or ".png" added to the stem, and for a "_<n>" against name clashes.
_MAX_STEM_LENGTH = _MAX_FILE_NAME_LENGTH - len(".jpg") - len("_999")
_MAX_DEFAULT_STEM_LENGTH = 60
# The temporary download is <exam>/.testmation/fetch-image-<8 random characters>.download.
_TEMP_PREFIX = "fetch-image-"
_TEMP_SUFFIX = ".download"
_TEMP_RANDOM_LENGTH = 8
# The byte order marks an editor may write, and the encoding the rest of the file is in.
# UTF-32-LE comes before UTF-16-LE: its mark starts with the UTF-16-LE one.
_BYTE_ORDER_MARKS = (
    (codecs.BOM_UTF32_LE, "utf-32-le"),
    (codecs.BOM_UTF32_BE, "utf-32-be"),
    (codecs.BOM_UTF8, "utf-8"),
    (codecs.BOM_UTF16_LE, "utf-16-le"),
    (codecs.BOM_UTF16_BE, "utf-16-be"),
)
# Windows refuses a longer path while long paths are off, which is its default; the
# exam is opened on Windows, so the limit applies on every system.
_MAX_PATH_LENGTH = 259
_FORBIDDEN_NAME_CHARS = frozenset('<>:"/\\|?*')
# A backtick would end the `name` code span of the sources.md line and of the messages.
_MARKDOWN_NAME_CHARS = frozenset("`")
_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".gif", ".webp")
_NOT_ASCII_NAME_RE = re.compile(r"[^A-Za-z0-9_-]+")
# Characters a URL may already carry: everything else (spaces, Vietnamese letters) is
# percent-encoded, and an existing %XX escape is kept as it is.
_PATH_SAFE = "/%;:@&=+$,!~*'()-._"
_QUERY_SAFE = "/?%;:@&=+$,!~*'()-._"


class FetchError(Exception):
    """A download that failed; str(error) is the translated message for the user."""


def register(parser: argparse.ArgumentParser) -> None:
    """Register the arguments of `fetch-image`."""
    parser.add_argument("url", help=message("media.help.url"))
    parser.add_argument("--name", default=None, help=message("media.help.name"))
    parser.add_argument("--project", default=None, help=message("media.help.project"))


def run(args: argparse.Namespace) -> int:
    """Download `args.url` into the exam's `media/`; print the file written."""
    where = Path(os.path.abspath(Path(args.project).expanduser())) if args.project else Path.cwd()
    exam_dir = project.find_project(where)
    if exam_dir is None:
        print(message("media.error.not_in_project", path=str(where)), file=sys.stderr)
        return ExitCode.ERROR
    problem = _exam_problem(exam_dir)
    if problem is not None:
        # Not a download failure: another address would fail the same way, so the
        # "try another image" line of media.error.continue does not apply.
        print(problem, file=sys.stderr)
        return ExitCode.ERROR
    if args.name is not None and not _usable_name(exam_dir, args.name):
        print(message("media.error.invalid_name", name=args.name), file=sys.stderr)
        return ExitCode.USAGE

    try:
        written = fetch_image(args.url, exam_dir, args.name)
    except FetchError as error:
        print(str(error), file=sys.stderr)
        print(message("media.error.continue"), file=sys.stderr)
        return ExitCode.ERROR
    print(message("media.done", file=f"media/{written.name}", sources=f"media/{SOURCES_FILE}"))
    return ExitCode.OK


def fetch_image(url: str, exam_dir: Path, name: str | None = None) -> Path:
    """Download the image at `url` into `<exam_dir>/media/` and record the address in
    `media/sources.md`. Returns the path written (`.jpg`, or `.png` for an image with
    transparent pixels).

    `name` is the file name without extension; by default it comes from the address.
    An existing file is never replaced: a taken name gets `_2`, `_3`,...

    Raises FetchError for an exam folder whose path is too long for the files written,
    a `media/sources.md` that cannot be appended to readably, a bad address, a failed
    download or a file that is not an image; nothing is written then. Raises ValueError
    for an invalid `name`.
    """
    problem = _exam_problem(exam_dir)
    if problem is not None:
        raise FetchError(problem)
    request_url = ascii_url(url)
    if request_url is None:
        raise FetchError(message("media.error.bad_address", url=_without_password(url)))
    if name is None:
        stem = default_stem(request_url, min(_MAX_DEFAULT_STEM_LENGTH, _stem_room(exam_dir)))
    else:
        if not _usable_name(exam_dir, name):
            raise ValueError(f"Invalid image name: {name!r}")
        stem = clean_image_name(name)

    data, content_type = _download(request_url, url)

    media_dir = exam_dir / "media"
    work_dir = exam_dir / project.MARKER_DIR
    work_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=work_dir, prefix=_TEMP_PREFIX, suffix=_TEMP_SUFFIX, delete=False) as handle:
        handle.write(data)
        downloaded = Path(handle.name)
    try:
        try:
            _decode_in_full(downloaded)
            written = images.convert_file(downloaded, media_dir / free_stem(media_dir, stem))
        except images.NotAnImage as error:
            shown_type = content_type or message("media.error.no_content_type")
            raise FetchError(message("media.error.not_image", url=url, content_type=shown_type)) from error
    finally:
        downloaded.unlink(missing_ok=True)

    record_source(media_dir, written.name, request_url)
    return written


def _decode_in_full(path: Path) -> None:
    """Raise images.NotAnImage unless every pixel of `path` decodes.

    images.convert_file copies a JPEG that already fits after reading only its header, so
    a JPEG cut short (a dropped connection, a broken file on the server) or with garbage
    after its header would otherwise be accepted. For an animated image the frames up to
    the last one, which F25 keeps, are decoded."""
    from PIL import Image as pillow
    from PIL import UnidentifiedImageError

    with warnings.catch_warnings():
        # As in images.convert_file: between one and two times its pixel limit Pillow only
        # warns; above that it raises DecompressionBombError.
        warnings.simplefilter("ignore", pillow.DecompressionBombWarning)
        try:
            with pillow.open(path) as image:
                if getattr(image, "is_animated", False):
                    image.seek(image.n_frames - 1)
                image.load()
        except (UnidentifiedImageError, pillow.DecompressionBombError, OSError) as error:
            raise images.NotAnImage(f"{path}: {error}") from error


def record_source(media_dir: Path, image_name: str, url: str) -> None:
    """Append `- `<image_name>`: <url> (date)` to `media/sources.md`, creating it with a
    title. An existing file is appended to in its own encoding (UTF-8, or the one its
    byte order mark names); raises FetchError when it is in no such encoding."""
    sources = media_dir / SOURCES_FILE
    entry = f"- `{image_name}`: <{url}> ({datetime.date.today().isoformat()})\n"
    if sources.exists():
        existing = _read_sources(sources)
        if existing is None:
            raise FetchError(_sources_unreadable())
        old_text, encoding = existing
        text = entry if old_text == "" or old_text.endswith("\n") else "\n" + entry
    else:
        encoding = "utf-8"
        text = f"{message('media.sources.title')}\n\n{message('media.sources.intro')}\n\n{entry}"
    media_dir.mkdir(parents=True, exist_ok=True)
    # newline="": the file keeps "\n" line endings on every system. The encodings used
    # here write no byte order mark of their own, so the file keeps only its first one.
    with open(sources, "a", encoding=encoding, newline="") as handle:
        handle.write(text)


def _read_sources(sources: Path) -> tuple[str, str] | None:
    """The text of an existing sources.md and the encoding to append to it in; None
    when it is neither UTF-8 nor in the encoding its byte order mark names. A file
    without a mark that is not UTF-8 could be in any code page, so it is not guessed."""
    data = sources.read_bytes()
    body, encoding = data, "utf-8"
    for mark, marked_encoding in _BYTE_ORDER_MARKS:
        if data.startswith(mark):
            body, encoding = data[len(mark):], marked_encoding
            break
    try:
        return body.decode(encoding), encoding
    except UnicodeDecodeError:
        return None


def _sources_unreadable() -> str:
    return message("media.error.sources_encoding", file=f"media/{SOURCES_FILE}")


# --- addresses and names ---


def ascii_url(url: str) -> str | None:
    """The http(s) address to request, with spaces and non-ASCII letters percent-encoded
    and the host in IDNA form; None when `url` is not a usable http(s) address."""
    try:
        parts = urllib.parse.urlsplit(url.strip())
        port = parts.port  # raises ValueError for a port that is not a number
    except ValueError:
        return None
    if parts.scheme.lower() not in _ALLOWED_SCHEMES or not parts.hostname:
        return None
    if parts.username is not None:
        # urllib does not log in with a user and password written in the address; it
        # would fail later with a misleading "host not found".
        return None
    try:
        host = parts.hostname.encode("idna").decode("ascii")
    except UnicodeError:
        return None
    if ":" in host:  # an IPv6 address
        host = f"[{host}]"
    netloc = host if port is None else f"{host}:{port}"
    path = urllib.parse.quote(parts.path, safe=_PATH_SAFE) or "/"
    query = urllib.parse.quote(parts.query, safe=_QUERY_SAFE)
    # The fragment is never sent to the server, so it is left out.
    return urllib.parse.urlunsplit((parts.scheme.lower(), netloc, path, query, ""))


def _without_password(url: str) -> str:
    """`url` as given, with a password written in it replaced by ***: messages are
    copied into reports.

    The address is cut by hand, as urlsplit cuts it, rather than with urlsplit: that
    raises ValueError for some addresses (an unclosed "[" of an IPv6 host) that still
    carry a password."""
    double_slash = url.find("//")
    if double_slash < 0:
        return url
    start = double_slash + 2
    # The authority ends where the path, the query or the fragment starts.
    end = min((index for index in (url.find(ch, start) for ch in "/?#") if index >= 0), default=len(url))
    userinfo, at_sign, host_and_port = url[start:end].rpartition("@")
    if not at_sign or ":" not in userinfo:
        return url
    user = userinfo.partition(":")[0]
    return f"{url[:start]}{user}:***@{host_and_port}{url[end:]}"


def default_stem(request_url: str, max_length: int = _MAX_DEFAULT_STEM_LENGTH) -> str:
    """A plain-ASCII file name of at most `max_length` characters from the last part of
    the address, or DEFAULT_STEM. `max_length` is at least len(DEFAULT_STEM)."""
    last_part = PurePosixPath(urllib.parse.unquote(urllib.parse.urlsplit(request_url).path)).name
    stem = last_part.rsplit(".", 1)[0] if "." in last_part else last_part
    plain = unicodedata.normalize("NFKD", stem.replace("đ", "d").replace("Đ", "D"))
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    plain = _NOT_ASCII_NAME_RE.sub("_", plain).strip("_-")[:max_length].rstrip("_-")
    if not plain:
        return DEFAULT_STEM
    if plain.casefold() in paths.WINDOWS_DEVICE_NAMES:
        not_a_device = f"{plain}_{DEFAULT_STEM}"
        return not_a_device if len(not_a_device) <= max_length else DEFAULT_STEM
    return plain


def clean_image_name(raw: str) -> str | None:
    """A valid file name stem from `--name`, or None. A trailing image extension is
    dropped: the F25 rule, not the name, decides between .jpg and.png."""
    stem = unicodedata.normalize("NFC", raw)
    if stem.lower().endswith(_IMAGE_SUFFIXES):
        stem = stem.rsplit(".", 1)[0]
    if not stem or len(stem) > _MAX_STEM_LENGTH or stem in (".", ".."):
        return None
    if stem != stem.strip() or stem.endswith("."):
        return None
    if any(ch in _FORBIDDEN_NAME_CHARS or ch in _MARKDOWN_NAME_CHARS or unicodedata.category(ch) == "Cc"
           for ch in stem):
        return None
    if stem.split(".", 1)[0].rstrip(" ").casefold() in paths.WINDOWS_DEVICE_NAMES:
        return None
    return stem


def _usable_name(exam_dir: Path, raw: str) -> bool:
    """`raw` is a valid name (clean_image_name) that fits in _stem_room."""
    stem = clean_image_name(raw)
    return stem is not None and len(stem) <= _stem_room(exam_dir)


def _stem_room(exam_dir: Path) -> int:
    """The longest stem whose file in media/, numbered against a clash, keeps the full
    path within _MAX_PATH_LENGTH."""
    return _MAX_PATH_LENGTH - len(str(Path(os.path.abspath(exam_dir)) / "media" / "_999.jpg"))


def _folder_fits(exam_dir: Path) -> bool:
    """The exam path leaves room for the temporary download and for a file in media/
    named at least DEFAULT_STEM; otherwise Windows refuses to create them."""
    longest_temp = (Path(os.path.abspath(exam_dir)) / project.MARKER_DIR
                    / f"{_TEMP_PREFIX}{'x' * _TEMP_RANDOM_LENGTH}{_TEMP_SUFFIX}")
    return len(str(longest_temp)) <= _MAX_PATH_LENGTH and _stem_room(exam_dir) >= len(DEFAULT_STEM)


def _folder_too_deep(exam_dir: Path) -> str:
    return message("media.error.folder_too_deep", path=str(exam_dir), limit=_MAX_PATH_LENGTH)


def _exam_problem(exam_dir: Path) -> str | None:
    """The message for an exam folder that fetch-image cannot write to, checked before
    anything is downloaded; None when it can."""
    if not _folder_fits(exam_dir):
        return _folder_too_deep(exam_dir)
    sources = exam_dir / "media" / SOURCES_FILE
    if sources.exists() and _read_sources(sources) is None:
        return _sources_unreadable()
    return None


def free_stem(media_dir: Path, stem: str) -> str:
    """`stem`, or `stem_2`, `stem_3`,... when a `.jpg` or `.png` of that name exists."""
    candidate = stem
    number = 2
    while any((media_dir / f"{candidate}{suffix}").exists() for suffix in (".jpg", ".png")):
        candidate = f"{stem}_{number}"
        number += 1
    return candidate


# --- the download ---


def _download(request_url: str, shown_url: str) -> tuple[bytes, str]:
    """The body and Content-Type of `request_url` within DEADLINE_SECONDS; FetchError otherwise.

    The download runs in a worker thread that this thread waits for. TIMEOUT_SECONDS
    bounds only one socket read, so a server sending a byte now and then could keep a
    download open for hours. A worker still busy at the deadline is left behind: it is a
    daemon thread holding only bytes in memory (capped by MAX_DOWNLOAD_BYTES).
    """
    outcome: dict[str, object] = {}

    def work() -> None:
        try:
            outcome["result"] = _download_now(request_url, shown_url)
        except BaseException as error:  # handed over to the waiting thread, which raises it
            outcome["error"] = error

    worker = threading.Thread(target=work, name="testmation-fetch-image", daemon=True)
    worker.start()
    deadline = time.monotonic() + DEADLINE_SECONDS
    # Short waits, so that Ctrl+C is noticed while the worker is busy.
    while worker.is_alive() and time.monotonic() < deadline:
        worker.join(min(_WAIT_STEP_SECONDS, max(0.0, deadline - time.monotonic())))
    if worker.is_alive():
        raise FetchError(message("media.error.timeout", url=shown_url, seconds=DEADLINE_SECONDS))
    if "error" in outcome:
        raise outcome["error"]
    return outcome["result"]


def _download_now(request_url: str, shown_url: str) -> tuple[bytes, str]:
    request = urllib.request.Request(
        request_url, headers={"User-Agent": USER_AGENT, "Accept": "image/*,*/*;q=0.8"}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            content_type = response.headers.get("Content-Type", "")
            return _read_capped(response, shown_url), content_type
    except urllib.error.HTTPError as error:
        error.close()  # the error page is not read
        raise FetchError(message("media.error.http", url=shown_url, status=error.code)) from error
    except TimeoutError as error:
        raise _timeout(shown_url) from error
    except urllib.error.URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise _timeout(shown_url) from error
        raise _connection_error(shown_url, str(error.reason)) from error
    except http.client.InvalidURL as error:
        raise FetchError(message("media.error.bad_address", url=shown_url)) from error
    except (OSError, http.client.HTTPException) as error:
        # A connection reset or a body cut short after the answer began.
        raise _connection_error(shown_url, repr(error)) from error


def _read_capped(response, shown_url: str) -> bytes:  # noqa: ANN001 (an http.client response)
    length = response.headers.get("Content-Length")
    if length is not None and length.isdigit() and int(length) > MAX_DOWNLOAD_BYTES:
        raise _too_large(shown_url)
    chunks: list[bytes] = []
    size = 0
    while chunk := response.read(_CHUNK):
        size += len(chunk)
        if size > MAX_DOWNLOAD_BYTES:
            raise _too_large(shown_url)
        chunks.append(chunk)
    # http.client's read(amt) returns b"" when the server closes the connection early,
    # without raising IncompleteRead: compare with the announced length here.
    if length is not None and length.isdigit() and size != int(length):
        raise _connection_error(shown_url, f"{size}/{length} bytes")
    return b"".join(chunks)


def _timeout(shown_url: str) -> FetchError:
    return FetchError(message("media.error.timeout", url=shown_url, seconds=TIMEOUT_SECONDS))


def _too_large(shown_url: str) -> FetchError:
    return FetchError(message("media.error.too_large", url=shown_url, limit=MAX_DOWNLOAD_BYTES))


def _connection_error(shown_url: str, detail: str) -> FetchError:
    return FetchError(message("media.error.connection", url=shown_url, detail=detail.rstrip(".")))
