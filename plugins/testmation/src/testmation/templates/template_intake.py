"""Taking in a template or a Word reference document from the user's disk.

Everything given to `template check` or `template add` is first copied into a temporary
folder outside the plugin folder and checked there; nothing reaches AgentTemplate/ or the
shared store before that copy has passed every check.

A copy is refused, with nothing extracted or copied, when the source holds a link or a
shortcut, an entry whose path would leave the target folder, a name Windows cannot use,
or a file outside the accepted list. The limits (200 files, 20 MB) are checked from the
listing first and enforced again on every byte while copying.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import stat
import tempfile
import unicodedata
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import testmation
from testmation.core import paths
from testmation.templates import template_lookup, template_store
from testmation.i18n import message

MAX_FILES = 200
MAX_BYTES = 20 * 1024 * 1024
EXAM_IDS = ("mixed", "mixed_en", "hsa", "vact")
# A valid template.json is three levels deep (object, `exams` list, exam object). Deeper
# data is refused: near the parser's limit it parses in one call stack and not in another.
MAX_JSON_DEPTH = 32
IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png"})
# Files and folders that operating systems add on their own: skipped, never copied.
JUNK_FILES = frozenset({"thumbs.db", "desktop.ini", ".ds_store"})
JUNK_FOLDERS = frozenset({"__macosx"})
SHORTCUT_SUFFIXES = frozenset({".lnk", ".url"})
WORD_SUFFIX = ".docx"
# How many refused file names one message lists.
_LISTED_FILES = 10
_CHUNK = 1024 * 1024
_TITLE_BYTES = 4096
_VERSION_RE = re.compile(r"^[0-9]+(\.[0-9]+)*$")
# Cloud_Template prompts: OLMation*.md, AzotaMation*.md, K12Mation*.md, OLMatic, AzotaMatic.
_CLOUD_NAME_RE = re.compile(r"^(olm|azota|k12)m?a(?:tion|tic)(?:_[a-z0-9]+)?$", re.IGNORECASE)
_CLOUD_TITLE_RE = re.compile(r"^#\s*(olm|azota|k12)m?a(?:tion|tic)\b", re.IGNORECASE)
_UTF8_NAME_FLAG = 0x800
_ENCRYPTED_FLAG = 0x1


class Refused(Exception):
    """The source cannot be taken in at all; `message` says why. Nothing was copied."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.message = text


@dataclass
class TemplateCheck:
    """The result of checking a template copy (see `check_template`)."""

    root: Path
    data: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    sample_problems: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return str(self.data.get("name", ""))

    @property
    def platform(self) -> str:
        return str(self.data.get("platform", ""))

    @property
    def version(self) -> str:
        return str(self.data.get("version", ""))


@dataclass
class WordCheck:
    """The result of checking a Word reference document copy (see `check_word`)."""

    path: Path
    name: str
    errors: list[str] = field(default_factory=list)


@contextlib.contextmanager
def work_folder() -> Iterator[Path]:
    """A new empty temporary folder outside the plugin folder, removed afterwards."""
    folder = Path(tempfile.mkdtemp(prefix="testmation-"))
    try:
        resolved = folder.resolve()
        for protected in (paths.plugin_dir(), template_store.store_root()):
            if resolved.is_relative_to(protected.resolve()):
                raise Refused(message("template.error.temp_inside_plugin", path=str(folder)))
        yield folder
    finally:
        # A temporary folder that cannot be removed (a virus scanner holding a file) is
        # harmless, and the error that ended the command is the one to show.
        with contextlib.suppress(OSError):
            shutil.rmtree(folder)


# --- what kind of source ---


def source_kind(source: Path) -> str:
    """"folder", "zip", "docx" or "other"; raises Refused when `source` does not exist."""
    if not source.exists():
        raise Refused(message("template.error.source_missing", path=str(source)))
    if source.is_dir():
        return "folder"
    suffix = source.suffix.lower()
    if suffix == ".zip":
        return "zip"
    if suffix == WORD_SUFFIX:
        return "docx"
    return "other"


def refuse_other_file(source: Path) -> Refused:
    """The refusal for a file that is neither a folder, a .zip nor a .docx."""
    platform = _cloud_prompt_platform(source)
    if platform is not None:
        return _cloud_refusal(source, {platform})
    return Refused(message("template.error.not_a_template", path=str(source)))


def _cloud_prompt_platform(path: Path) -> str | None:
    """"olm", "azota" or "k12" if `path` is a Cloud_Template prompt, else None."""
    match = _CLOUD_NAME_RE.match(path.stem)
    if match:
        return match.group(1).lower()
    if path.suffix.lower() != ".md":
        return None
    try:
        with open(path, "rb") as handle:
            head = handle.read(_TITLE_BYTES)
    except OSError as error:
        raise Refused(template_store.io_error(path, error).message) from error
    return _title_platform(head)


def _title_platform(head: bytes) -> str | None:
    """"olm", "azota" or "k12" if the first line of text in `head` is a Cloud_Template title."""
    for line in head.decode("utf-8", errors="replace").lstrip("﻿").splitlines():
        if line.strip():
            title = _CLOUD_TITLE_RE.match(line.strip())
            return title.group(1).lower() if title else None
    return None


def _cloud_refusal(path: Path, platforms: set[str]) -> Refused:
    official = platforms & template_lookup.VALID_PLATFORMS
    if len(official) == 1 and official == platforms:
        return Refused(message("template.error.cloud_prompt", path=str(path), official=next(iter(official))))
    return Refused(message("template.error.cloud_prompt_other", path=str(path)))


# --- copying a folder or a .zip into the work folder ---


def copy_source(source: Path, work: Path) -> Path:
    """Copy a template folder or.zip into `work`/template and return that folder.

    Every entry is checked before the first file is written; raises Refused.
    """
    kind = source_kind(source)
    if kind == "folder":
        return _copy_folder(source, work)
    if kind == "zip":
        return _extract_zip(source, work)
    raise refuse_other_file(source)


def _is_junk(parts: list[str]) -> bool:
    return any(part.casefold() in JUNK_FOLDERS for part in parts[:-1]) or parts[-1].casefold() in JUNK_FILES


def _is_junk_folder(name: str) -> bool:
    return name.casefold() in JUNK_FOLDERS


def is_accepted(parts: list[str]) -> bool:
    """True if a file at this relative path may be part of a template."""
    name = parts[-1]
    top = parts[0] if len(parts) > 1 else ""
    if parts == ["template.json"]:
        return True
    suffix = Path(name).suffix.lower()
    if suffix == ".md":
        return top in ("", "exams")
    if suffix in IMAGE_SUFFIXES:
        return top in ("", "exams", "images")
    return False


def _refuse_not_accepted(source: Path, refused: list[str]) -> None:
    if not refused:
        return
    listed = ", ".join(refused[:_LISTED_FILES])
    if len(refused) > _LISTED_FILES:
        listed += message("template.error.more_files", count=len(refused) - _LISTED_FILES)
    raise Refused(message("template.error.files_not_accepted", path=str(source), files=listed))


def _too_many(source: Path) -> Refused:
    return Refused(message("template.error.too_many_files", path=str(source), limit=MAX_FILES))


def _too_large(source: Path) -> Refused:
    return Refused(message("template.error.too_large", path=str(source), megabytes=MAX_BYTES // (1024 * 1024)))


def _copy_stream(reader, target: Path, total: int, source: Path) -> int:
    """Copy `reader` into the new file `target`; return the running total of bytes."""
    with open(target, "xb") as writer:
        while chunk := reader.read(_CHUNK):
            total += len(chunk)
            if total > MAX_BYTES:
                raise _too_large(source)
            writer.write(chunk)
    return total


def _folder_cloud_platforms(source: Path) -> set[str]:
    """Cloud_Template prompts at the root of `source` or one folder down."""
    found: set[str] = set()
    subfolders = [entry for entry in _list(source) if entry.is_dir() and not template_store.is_link(os.lstat(entry))]
    for folder in (source, *subfolders):
        for entry in _list(folder):
            if entry.is_file():
                platform = _cloud_prompt_platform(entry)
                if platform is not None:
                    found.add(platform)
    return found


def _list(folder: Path) -> list[Path]:
    try:
        return sorted(folder.iterdir())
    except OSError as error:
        raise Refused(template_store.io_error(folder, error).message) from error


def _copy_folder(source: Path, work: Path) -> Path:
    source = source.resolve()
    if not (source / "template.json").is_file():
        platforms = _folder_cloud_platforms(source)
        if platforms:
            raise _cloud_refusal(source, platforms)
    planned = _plan_folder(source)
    root = work / "template"
    try:
        root.mkdir(parents=True)
        total = 0
        for relative_parts, path, listed in planned:
            if template_store.is_link(os.lstat(path)):  # changed since the listing
                raise _changed_since_listing(source, relative_parts)
            with open(path, "rb") as reader:
                # A folder above the file may have been swapped for a link since the
                # listing: the file opened must be the very file that was listed.
                opened = os.fstat(reader.fileno())
                if (opened.st_dev, opened.st_ino) != (listed.st_dev, listed.st_ino):
                    raise _changed_since_listing(source, relative_parts)
                target = root.joinpath(*relative_parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                total = _copy_stream(reader, target, total, source)
    except OSError as error:
        template_store.discard(root)
        raise Refused(template_store.io_error(source, error).message) from error
    except BaseException:
        template_store.discard(root)
        raise
    return root


def _changed_since_listing(source: Path, relative_parts: list[str]) -> Refused:
    return Refused(message("template.error.link_entry", path=str(source), entry="/".join(relative_parts)))


def _plan_folder(source: Path) -> list[tuple[list[str], Path, os.stat_result]]:
    """Every file to copy (relative parts, path, status when listed), after checking links,
    names, accepted files and limits."""
    planned: list[tuple[list[str], Path, os.stat_result]] = []
    refused: list[str] = []
    total = 0
    pending: list[tuple[Path, list[str]]] = [(source, [])]
    while pending:
        folder, prefix = pending.pop()
        for entry in _list(folder):
            parts = [*prefix, unicodedata.normalize("NFC", entry.name)]
            relative = "/".join(parts)
            try:
                status = os.lstat(entry)
            except OSError as error:
                raise Refused(template_store.io_error(entry, error).message) from error
            if template_store.is_link(status):
                raise Refused(message("template.error.link_entry", path=str(source), entry=relative))
            if not template_store.is_safe_part(parts[-1]):
                raise Refused(message("template.error.unsafe_name", path=str(source), entry=relative))
            if stat.S_ISDIR(status.st_mode):
                if not _is_junk_folder(parts[-1]):
                    pending.append((entry, parts))
                continue
            if _is_junk(parts):
                continue
            if not stat.S_ISREG(status.st_mode) or entry.suffix.lower() in SHORTCUT_SUFFIXES:
                raise Refused(message("template.error.link_entry", path=str(source), entry=relative))
            # Stop at once on a huge folder (someone pointed at Documents): no need to list it all.
            if len(planned) + len(refused) >= MAX_FILES:
                raise _too_many(source)
            total += status.st_size
            if total > MAX_BYTES:
                raise _too_large(source)
            if is_accepted(parts):
                planned.append((parts, entry, status))
            else:
                refused.append(relative)
    _refuse_not_accepted(source, sorted(refused))
    _refuse_duplicates(source, [parts for parts, _, _ in planned])
    planned.sort(key=lambda item: item[0])
    return planned


def _refuse_duplicates(source: Path, files: list[list[str]]) -> None:
    seen: set[str] = set()
    for parts in files:
        key = "/".join(parts).casefold()
        if key in seen:
            raise Refused(message("template.error.duplicate_entry", path=str(source), entry="/".join(parts)))
        seen.add(key)


def _zip_entry_name(info: zipfile.ZipInfo) -> str:
    """The entry name, also for zip tools that write UTF-8 names without saying so."""
    name = info.filename
    if info.flag_bits & _UTF8_NAME_FLAG or name.isascii():
        return name
    try:
        return name.encode("cp437").decode("utf-8")
    except UnicodeError:
        return name


def _escapes(parts: list[str]) -> bool:
    """True for a path that would leave the target folder: `..`, a root, or a drive."""
    return not parts or parts[0] == "" or ".." in parts or (len(parts[0]) >= 2 and parts[0][1] == ":")


def _plan_zip(source: Path, archive: zipfile.ZipFile) -> list[tuple[zipfile.ZipInfo, list[str]]]:
    files: list[tuple[zipfile.ZipInfo, list[str]]] = []
    folders: list[list[str]] = []
    for info in archive.infolist():
        name = _zip_entry_name(info)
        parts = name.replace("\\", "/").split("/")
        is_folder = parts[-1] == "" and len(parts) > 1
        if is_folder:
            parts = parts[:-1]
        if _escapes(parts):
            raise Refused(message("template.error.unsafe_path", path=str(source), entry=name))
        if not all(template_store.is_safe_part(part) for part in parts):
            raise Refused(message("template.error.unsafe_name", path=str(source), entry=name))
        parts = [unicodedata.normalize("NFC", part) for part in parts]
        if _is_junk(parts) or (is_folder and _is_junk_folder(parts[-1])):
            continue
        if stat.S_ISLNK(info.external_attr >> 16) or Path(parts[-1]).suffix.lower() in SHORTCUT_SUFFIXES:
            raise Refused(message("template.error.link_entry", path=str(source), entry=name))
        if info.flag_bits & _ENCRYPTED_FLAG:
            raise Refused(message("template.error.encrypted", path=str(source), entry=name))
        if is_folder or info.is_dir():
            folders.append(parts)
        else:
            files.append((info, parts))

    # One folder at the root of the .zip is the root of the template.
    tops = {parts[0] for _, parts in files} | {parts[0] for parts in folders}
    if len(tops) == 1 and all(len(parts) > 1 for _, parts in files):
        files = [(info, parts[1:]) for info, parts in files]

    if not any(parts == ["template.json"] for _, parts in files):
        platforms = {_cloud_name_platform(parts[-1]) for _, parts in files} - {None}
        if len(files) <= MAX_FILES:  # a longer list is refused below without reading it
            platforms |= _zip_title_platforms(source, archive, files)
        if platforms:
            raise _cloud_refusal(source, platforms)
    _refuse_not_accepted(source, sorted("/".join(parts) for _, parts in files if not is_accepted(parts)))
    _refuse_duplicates(source, [parts for _, parts in files])
    if len(files) > MAX_FILES:
        raise _too_many(source)
    if sum(info.file_size for info, _ in files) > MAX_BYTES:
        raise _too_large(source)
    return files


def _zip_title_platforms(source: Path, archive: zipfile.ZipFile,
                         files: list[tuple[zipfile.ZipInfo, list[str]]]) -> set[str]:
    """Cloud_Template prompts recognised by their title, among the .md files at the root of
    the template or one folder down (as for a folder: a prompt may have been renamed)."""
    found: set[str] = set()
    for info, parts in files:
        if len(parts) > 2 or Path(parts[-1]).suffix.lower() != ".md":
            continue
        try:
            with archive.open(info) as reader:
                head = reader.read(_TITLE_BYTES)
        except (zipfile.BadZipFile, NotImplementedError, zlib.error, EOFError) as error:
            raise Refused(message("template.error.zip_corrupt", path=str(source), reason=str(error))) from error
        platform = _title_platform(head)
        if platform is not None:
            found.add(platform)
    return found


def _cloud_name_platform(name: str) -> str | None:
    match = _CLOUD_NAME_RE.match(Path(name).stem)
    return match.group(1).lower() if match else None


def _extract_zip(source: Path, work: Path) -> Path:
    try:
        archive = zipfile.ZipFile(source)
    except zipfile.BadZipFile as error:
        raise Refused(message("template.error.zip_invalid", path=str(source), reason=str(error))) from error
    except OSError as error:
        raise Refused(template_store.io_error(source, error).message) from error
    with archive:
        planned = _plan_zip(source, archive)
        root = work / "template"
        try:
            root.mkdir(parents=True)
            root_resolved = root.resolve()
            total = 0
            for count, (info, parts) in enumerate(planned, start=1):
                if count > MAX_FILES:
                    raise _too_many(source)
                target = root.joinpath(*parts)
                # The names were checked part by part; compare the resolved path as well.
                if not target.resolve().is_relative_to(root_resolved):
                    raise Refused(message("template.error.unsafe_path", path=str(source), entry=info.filename))
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as reader:
                    total = _copy_stream(reader, target, total, source)
        except (zipfile.BadZipFile, NotImplementedError, zlib.error, EOFError) as error:
            template_store.discard(root)
            raise Refused(message("template.error.zip_corrupt", path=str(source), reason=str(error))) from error
        except OSError as error:
            template_store.discard(root)
            raise Refused(template_store.io_error(source, error).message) from error
        except BaseException:
            template_store.discard(root)
            raise
    return root


# --- checking the copy ---


def check_template(root: Path) -> TemplateCheck:
    """Check a template copy: the four parts of D-33, template.json of 6.7, sample.md."""
    result = TemplateCheck(root=root)
    data = _read_template_json(root, result.errors)
    for part in ("platform.md", "sample.md"):
        if not (root / part).is_file():
            result.errors.append(message("template.check.missing_part", part=part))
    if not (root / "exams").is_dir():
        result.errors.append(message("template.check.missing_part", part="exams/"))
    if data is None:
        return result
    result.data = data
    _check_fields(data, root, result.errors)
    platform = data.get("platform")
    if platform in template_lookup.VALID_PLATFORMS and (root / "sample.md").is_file():
        result.sample_problems = _sample_problems(root / "sample.md", platform)
    return result


def _read_template_json(root: Path, errors: list[str]) -> dict | None:
    path = root / "template.json"
    if not path.is_file():
        errors.append(message("template.check.missing_part", part="template.json"))
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as error:
        errors.append(message("template.check.json_invalid", detail=str(error)))
        return None
    except RecursionError:
        errors.append(message("template.check.json_too_deep", limit=MAX_JSON_DEPTH))
        return None
    if _json_depth(data) > MAX_JSON_DEPTH:
        errors.append(message("template.check.json_too_deep", limit=MAX_JSON_DEPTH))
        return None
    if not isinstance(data, dict):
        errors.append(message("template.check.json_invalid", detail=type(data).__name__))
        return None
    return data


def _json_depth(value: object) -> int:
    """How deeply lists and objects nest in a parsed JSON value (iterative: no recursion)."""
    deepest = 0
    pending: list[tuple[object, int]] = [(value, 1)]
    while pending:
        item, depth = pending.pop()
        if isinstance(item, dict):
            children = item.values()
        elif isinstance(item, list):
            children = item
        else:
            continue
        deepest = max(deepest, depth)
        if depth > MAX_JSON_DEPTH:
            return depth  # no need to walk the rest
        pending.extend((child, depth + 1) for child in children)
    return deepest


def _check_fields(data: dict, root: Path, errors: list[str]) -> None:
    name = data.get("name")
    if not isinstance(name, str):
        errors.append(message("template.check.field_text", field="name"))
    else:
        try:
            template_lookup.validate_template_name(name)
        except ValueError as error:
            errors.append(message("template.check.name", name=name, reason=str(error)))

    platform = data.get("platform")
    if platform not in template_lookup.VALID_PLATFORMS:
        errors.append(message("template.check.platform", platform=str(platform)))

    for key in ("version", "min_plugin"):
        value = data.get(key)
        if not isinstance(value, str) or not _VERSION_RE.fullmatch(value):
            errors.append(message("template.check.version", field=key, value=json.dumps(value, ensure_ascii=False)))

    fmt = data.get("format")
    if not isinstance(fmt, int) or isinstance(fmt, bool):
        errors.append(message("template.check.field_number", field="format"))
    elif fmt != template_lookup.SUPPORTED_TEMPLATE_FORMAT:
        errors.append(
            message("template.check.format", value=fmt, supported=template_lookup.SUPPORTED_TEMPLATE_FORMAT)
        )

    min_plugin = data.get("min_plugin")
    if isinstance(min_plugin, str) and _VERSION_RE.fullmatch(min_plugin):
        problem = template_lookup.compatibility_problem(str(name), None, min_plugin)
        if problem is not None:
            errors.append(message("template.check.min_plugin", min_plugin=min_plugin, current=testmation.__version__))

    _check_exams(data.get("exams"), root, errors)


def _check_exams(exams: object, root: Path, errors: list[str]) -> None:
    if not isinstance(exams, list) or not exams:
        errors.append(message("template.check.exams_empty"))
        return
    # Each exam type may appear once, so a longer list cannot be valid; refusing it at once
    # keeps a hostile file from producing one message per entry.
    if len(exams) > len(EXAM_IDS):
        errors.append(message("template.check.exams_too_many", count=len(exams), limit=len(EXAM_IDS)))
        return
    seen: set[str] = set()
    for index, exam in enumerate(exams, start=1):
        if not isinstance(exam, dict):
            errors.append(message("template.check.exam_invalid", index=index))
            continue
        exam_id = exam.get("id")
        label = str(exam_id)
        if exam_id not in EXAM_IDS:
            errors.append(message("template.check.exam_id", exam_id=label, ids=", ".join(EXAM_IDS)))
        elif exam_id in seen:
            errors.append(message("template.check.exam_duplicate", exam_id=label))
        else:
            seen.add(exam_id)
        title = exam.get("title")
        if not isinstance(title, str) or not title.strip():
            errors.append(message("template.check.exam_title", exam_id=label))
        _check_exam_file(exam.get("file"), label, root, errors)


def _check_exam_file(file: object, label: str, root: Path, errors: list[str]) -> None:
    text = str(file)
    if not isinstance(file, str) or not template_store.is_safe_relative(file):
        errors.append(message("template.check.exam_file", file=text, exam_id=label))
        return
    parts = file.split("/")
    if parts[0] != "exams" or len(parts) < 2 or Path(parts[-1]).suffix.lower() != ".md":
        errors.append(message("template.check.exam_file", file=text, exam_id=label))
        return
    target = root.joinpath(*[unicodedata.normalize("NFC", part) for part in parts])
    if not target.is_file() or not target.resolve().is_relative_to(root.resolve()):
        errors.append(message("template.check.exam_file_missing", file=text, exam_id=label))


def _sample_problems(path: Path, platform: str) -> list[str]:
    from testmation.exam import platforms

    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return [message("template.check.sample_not_utf8")]
    result = platforms.read(platform, text.lstrip("﻿").replace("\r\n", "\n"))
    return [message("template.check.sample_line", line=problem.line, text=problem.message) for problem in result.problems]


# --- Word reference documents ---


def check_word(source: Path, work: Path) -> WordCheck:
    """Copy a Word reference document into `work` and check its name and five styles."""
    from testmation.templates import reference_docx

    name = source.stem
    if _CLOUD_NAME_RE.match(name):
        raise _cloud_refusal(source, {_CLOUD_NAME_RE.match(name).group(1).lower()})
    try:
        if template_store.is_link(os.lstat(source)):
            raise Refused(message("template.error.link_entry", path=str(source), entry=source.name))
        work.mkdir(parents=True, exist_ok=True)
        copy = work / f"reference{WORD_SUFFIX}"
        with open(source, "rb") as reader:
            _copy_stream(reader, copy, 0, source)
    except OSError as error:
        raise Refused(template_store.io_error(source, error).message) from error

    result = WordCheck(path=copy, name=name)
    try:
        template_lookup.validate_template_name(name)
    except ValueError as error:
        result.errors.append(message("template.check.word_name", name=name, reason=str(error)))
    if not _styles_fit(copy):
        result.errors.append(message("template.check.word_invalid", path=str(source)))
        return result
    try:
        missing = reference_docx.missing_styles(copy)
    except reference_docx.NotAWordDocument:
        result.errors.append(message("template.check.word_invalid", path=str(source)))
        return result
    if missing:
        result.errors.append(message("template.check.word_missing_styles", styles=", ".join(missing)))
    return result


def _styles_fit(path: Path) -> bool:
    """False for a .docx whose style list claims more than the size limit (a zip bomb)."""
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo("word/styles.xml")
    except (zipfile.BadZipFile, KeyError):
        return True  # reference_docx reports it as not a Word document
    return info.file_size <= MAX_BYTES
