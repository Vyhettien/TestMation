"""The shared template store and safe file moves.

Every install of the plugin keeps working copies in its own AgentTemplate/ and shares one
store in the data folder, used by every install on the machine:

    <data folder>/templates/
    |-- manifest.json what is loaded, with the hash of every file
    |-- <name>/ one folder per template
    `-- word/<name>.docx Word reference documents

manifest.json (only the `template` command writes it; every read and write happens under
the data-folder lock that the settings file uses):

    {
      "format": 1,
      "templates": {"<name>": {"name", "platform", "version", "format", "min_plugin", "exams",
                                "official", "source", "added",
                                "files": {"<relative/path>": {"sha256", "size", "mtime_ns"}}}},
      "word": {"<name>": {"name", "source", "added", "sha256", "size", "mtime_ns"}},
      "removed": {"<name>": ["<tree digest>",...]},
      "removed_word": {"<name>": ["<sha256>",...]}
    }

`removed` and `removed_word` remember, by content, what `template remove` took away, so the
next command of another install can clean up a copy that is exactly the removed one.

`size` and `mtime_ns` are the cheap fingerprint: copies keep the modification time of
their source, so an unchanged copy is recognised without reading its files.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import uuid
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

from testmation.core import paths
from testmation.i18n import message

STORE_DIRNAME = "templates"
MANIFEST_FILENAME = "manifest.json"
MANIFEST_FORMAT = 1
WORD_DIRNAME = "word"
WORD_SUFFIX = ".docx"
# Staging and set-aside names start with a dot, which no template or Word name can.
NEW_PREFIX = ".tm-new-"
OLD_PREFIX = ".tm-old-"
# How many removed versions of one name are remembered.
REMOVED_HISTORY = 20
# What manifest.json records of each exam in template.json.
EXAM_KEYS = ("id", "title", "file")

_CHUNK = 1024 * 1024
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
# Name-surrogate reparse points: symbolic links, junctions, and WSL links. Other reparse
# points, such as OneDrive placeholders, are ordinary files to the plugin.
_LINK_TAGS = frozenset({stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT, 0xA000001D})
_FORBIDDEN_NAME_CHARACTERS = frozenset('<>:"/\\|?*')
_LIST_KEYS = ("templates", "word", "removed", "removed_word")


class StoreError(Exception):
    """The store cannot be used; `message` is ready to show to the user."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.message = text


def store_root() -> Path:
    """`<data folder>/templates`, shared by every install on the machine."""
    return paths.data_home() / STORE_DIRNAME


def manifest_path() -> Path:
    return store_root() / MANIFEST_FILENAME


def io_error(path: Path | str, error: OSError) -> StoreError:
    """A StoreError naming the path and the reason, for any failed file operation."""
    failed = error.filename if isinstance(error.filename, str) and error.filename else str(path)
    reason = error.strerror or str(error)
    return StoreError(message("template.error.io", path=failed, reason=reason))


@contextlib.contextmanager
def locked() -> Iterator[None]:
    """Hold the data-folder lock (the settings lock); raises StoreError when it cannot be taken."""
    from testmation.core import settings

    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(settings.shared_lock())
        except settings.SettingsError as error:
            raise StoreError(error.message) from error
        yield


# --- names ---


def is_template_name(name: object) -> bool:
    """True for a valid template or Word name, without raising."""
    from testmation.templates import template_lookup

    return paths.is_safe_folder_name(name) and name not in template_lookup.RESERVED_TEMPLATE_NAMES


def is_safe_part(part: object) -> bool:
    """True if `part` can be one file or folder name inside a template on every system."""
    if not isinstance(part, str) or part in ("", ".", ".."):
        return False
    if any(character in _FORBIDDEN_NAME_CHARACTERS or ord(character) < 32 for character in part):
        return False
    if part.endswith((" ", ".")):  # Windows silently drops them
        return False
    return part.split(".", 1)[0].casefold() not in paths.WINDOWS_DEVICE_NAMES


def is_safe_relative(relative: object) -> bool:
    """True for a relative POSIX path made of safe parts (no `..`, no drive, no root)."""
    return isinstance(relative, str) and all(is_safe_part(part) for part in relative.split("/"))


# --- manifest.json ---


def empty_manifest() -> dict:
    return {"format": MANIFEST_FORMAT, "templates": {}, "word": {}, "removed": {}, "removed_word": {}}


def read_manifest() -> dict:
    """Read manifest.json; a missing file is an empty store. Raises StoreError."""
    path = manifest_path()
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return empty_manifest()
    except UnicodeDecodeError as error:
        raise _invalid_manifest(path, "utf-8") from error
    except OSError as error:
        raise io_error(path, error) from error
    try:
        data = json.loads(text)
    except ValueError as error:
        raise _invalid_manifest(path, "json") from error
    problem = _manifest_problem(data)
    if problem is not None:
        raise _invalid_manifest(path, problem)
    for key in _LIST_KEYS:
        data.setdefault(key, {})
    data.setdefault("format", MANIFEST_FORMAT)
    return data


def write_manifest(data: dict) -> None:
    """Write manifest.json atomically (temp file, then os.replace). Call it under `locked()`."""
    path = manifest_path()
    text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    except OSError as error:
        raise io_error(path, error) from error
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())  # a power cut must not leave an empty manifest
        os.replace(tmp_path, path)
    except OSError as error:
        discard(tmp_path)
        raise io_error(path, error) from error
    except BaseException:
        discard(tmp_path)
        raise


def _invalid_manifest(path: Path, detail: str) -> StoreError:
    return StoreError(message("template.error.manifest_invalid", path=str(path), detail=detail))


def _manifest_problem(data: object) -> str | None:
    """Where manifest.json breaks its shape, or None. Names and paths in it become file
    operations, so each one is checked like a name typed by the user."""
    if not isinstance(data, dict):
        return "root"
    for key in _LIST_KEYS:
        if key in data and not isinstance(data[key], dict):
            return key
    for name, entry in data.get("templates", {}).items():
        if not is_template_name(name) or not isinstance(entry, dict) or not isinstance(entry.get("files"), dict):
            return f"templates.{name}"
        for relative, record in entry["files"].items():
            if not is_safe_relative(relative) or not _is_file_record(record):
                return f"templates.{name}.files.{relative}"
    for name, entry in data.get("word", {}).items():
        if not is_template_name(name) or not _is_file_record(entry):
            return f"word.{name}"
    for key in ("removed", "removed_word"):
        for name, digests in data.get(key, {}).items():
            if not is_template_name(name) or not isinstance(digests, list):
                return f"{key}.{name}"
            if not all(isinstance(digest, str) and _SHA256_RE.fullmatch(digest) for digest in digests):
                return f"{key}.{name}"
    return None


def _is_file_record(record: object) -> bool:
    if not isinstance(record, dict):
        return False
    digest, size, mtime = record.get("sha256"), record.get("size"), record.get("mtime_ns")
    return (
        isinstance(digest, str)
        and _SHA256_RE.fullmatch(digest) is not None
        and _is_plain_int(size)
        and _is_plain_int(mtime)
    )


def _is_plain_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def template_entry(data: dict, files: dict, *, official: bool, source: dict, added: str) -> dict:
    """The manifest record of a template whose template.json is `data`."""
    entry: dict[str, object] = {"official": official, "source": source, "added": added, "files": files}
    for key in ("name", "platform", "version", "min_plugin"):
        if isinstance(data.get(key), str):
            entry[key] = data[key]
    if _is_plain_int(data.get("format")):
        entry["format"] = data["format"]
    if isinstance(data.get("exams"), list):
        # Only the fields of the template specification: anything else in template.json would make the
        # manifest, which every command reads at startup, as large as the template allows.
        entry["exams"] = [
            {key: exam[key] for key in EXAM_KEYS if key in exam} for exam in data["exams"] if isinstance(exam, dict)
        ]
    return entry


def remember_removed(manifest: dict, key: str, name: str, digest: str) -> None:
    """Record that content `digest` of `name` was removed (key: "removed" or "removed_word")."""
    digests = [item for item in manifest[key].get(name, []) if item != digest]
    digests.append(digest)
    manifest[key][name] = digests[-REMOVED_HISTORY:]


def entry_problem(name: str, entry: dict) -> str | None:
    """Why a recorded template cannot be used by this plugin version (format, min_plugin), or None."""
    from testmation.templates import template_lookup

    return template_lookup.compatibility_problem(name, entry.get("format"), entry.get("min_plugin"))


def now_text() -> str:
    """The local date and time, as written in manifest.json."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


# --- hashes and fingerprints ---


def is_link(status: os.stat_result) -> bool:
    """True for a symbolic link or a junction (from os.lstat)."""
    return stat.S_ISLNK(status.st_mode) or getattr(status, "st_reparse_tag", 0) in _LINK_TAGS


class _LinkFound(Exception):
    def __init__(self, path: str) -> None:
        super().__init__(path)
        self.path = path


def walk_files(root: Path) -> dict[str, os.stat_result]:
    """Every regular file under `root`, by POSIX relative path, without following links.

    Raises _LinkFound for a link, a junction or anything that is not a file or folder,
    and OSError when a folder cannot be listed.
    """
    found: dict[str, os.stat_result] = {}
    pending: list[tuple[str, str]] = [(str(root), "")]
    while pending:
        folder, prefix = pending.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                status = os.lstat(entry.path)
                relative = prefix + entry.name
                if is_link(status):
                    raise _LinkFound(entry.path)
                if stat.S_ISDIR(status.st_mode):
                    pending.append((entry.path, relative + "/"))
                elif stat.S_ISREG(status.st_mode):
                    found[relative] = status
                else:
                    raise _LinkFound(entry.path)
    return found


def file_sha256(path: Path | str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def describe_file(path: Path) -> dict:
    """The manifest record of one file: hash, size and modification time."""
    status = os.stat(path)
    return {"sha256": file_sha256(path), "size": status.st_size, "mtime_ns": status.st_mtime_ns}


def describe_tree(root: Path) -> dict[str, dict]:
    """The manifest records of every file under `root`. Raises StoreError, OSError."""
    try:
        found = walk_files(root)
    except _LinkFound as link:
        raise StoreError(message("template.error.link", path=link.path)) from link
    return {relative: describe_file(root.joinpath(*relative.split("/"))) for relative in sorted(found)}


def tree_digest(files: dict) -> str:
    """One hash for a whole template: its file names and contents."""
    lines = "\n".join(f"{relative}\t{files[relative]['sha256']}" for relative in sorted(files))
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def tree_matches(root: Path, files: dict, *, cheap: bool = True) -> bool:
    """True if `root` holds exactly `files`. With `cheap`, sizes and times are compared
    first and the files are read only when a time differs. Raises OSError for a folder
    that exists but cannot be read. A link or junction in place of `root` never matches:
    what it points to is not a copy the plugin made."""
    try:
        if is_link(os.lstat(root)):
            return False
        found = walk_files(root)
    except (FileNotFoundError, NotADirectoryError, _LinkFound):
        return False
    if set(found) != set(files):
        return False
    if any(found[relative].st_size != record["size"] for relative, record in files.items()):
        return False
    if cheap and all(found[relative].st_mtime_ns == record["mtime_ns"] for relative, record in files.items()):
        return True
    return all(
        file_sha256(root.joinpath(*relative.split("/"))) == record["sha256"] for relative, record in files.items()
    )


def file_matches(path: Path, record: dict, *, cheap: bool = True) -> bool:
    """True if `path` is a regular file with the content `record` describes."""
    try:
        status = os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    if is_link(status) or not stat.S_ISREG(status.st_mode) or status.st_size != record["size"]:
        return False
    if cheap and status.st_mtime_ns == record["mtime_ns"]:
        return True
    return file_sha256(path) == record["sha256"]


# --- copies and moves ---


def copy_file(source: Path, target: Path) -> None:
    """Copy content and modification time only: a read-only source must not make the copy
    read-only, or removing it later would fail on Windows."""
    shutil.copyfile(source, target)
    status = os.stat(source)
    os.utime(target, ns=(status.st_atime_ns, status.st_mtime_ns))


def copy_tree(source: Path, target: Path) -> None:
    """Copy a tree the plugin made itself into the new folder `target`."""
    try:
        found = walk_files(source)
    except _LinkFound as link:
        raise StoreError(message("template.error.link", path=link.path)) from link
    target.mkdir()
    for relative in sorted(found):
        destination = target.joinpath(*relative.split("/"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        copy_file(source.joinpath(*relative.split("/")), destination)


def staging_path(final: Path) -> Path:
    return final.parent / f"{NEW_PREFIX}{final.name}-{uuid.uuid4().hex}"


def stage_tree(source: Path, final: Path, expected: dict) -> Path:
    """Copy `source` into a new staging folder next to `final` and check every hash."""
    final.parent.mkdir(parents=True, exist_ok=True)
    staging = staging_path(final)
    try:
        copy_tree(source, staging)
        if not tree_matches(staging, expected, cheap=False):
            raise StoreError(message("template.error.copy_mismatch", path=str(final)))
    except BaseException:
        discard(staging)
        raise
    return staging


def stage_file(source: Path, final: Path, sha256: str) -> Path:
    """Copy one file to a staging name next to `final` and check its hash."""
    final.parent.mkdir(parents=True, exist_ok=True)
    staging = staging_path(final)
    try:
        copy_file(source, staging)
        if file_sha256(staging) != sha256:
            raise StoreError(message("template.error.copy_mismatch", path=str(final)))
    except BaseException:
        discard(staging)
        raise
    return staging


def swap_into_place(staging: Path, final: Path) -> Path | None:
    """Move `staging` to `final`. An existing `final` is first moved aside and its new path
    returned; if the move fails, it is put back, so the old copy stays whole."""
    aside = None
    if os.path.lexists(final):
        aside = final.parent / f"{OLD_PREFIX}{final.name}-{uuid.uuid4().hex}"
        os.rename(final, aside)
    try:
        os.rename(staging, final)
    except BaseException:
        if aside is not None:
            os.rename(aside, final)
        raise
    return aside


def undo_swap(final: Path, aside: Path | None) -> None:
    """Take back a swap whose change could not be recorded: the old copy returns to `final`."""
    discard_path = final.parent / f"{NEW_PREFIX}{final.name}-{uuid.uuid4().hex}"
    os.rename(final, discard_path)
    if aside is not None:
        os.rename(aside, final)
    discard(discard_path)


def install_tree(source: Path, final: Path, expected: dict) -> None:
    """Replace `final` with a verified copy of `source`; a failure leaves the old copy whole."""
    staging = stage_tree(source, final, expected)
    try:
        aside = swap_into_place(staging, final)
    except BaseException:
        discard(staging)
        raise
    discard(aside)


def install_file(source: Path, final: Path, sha256: str) -> None:
    """Replace the file `final` with a verified copy of `source`."""
    staging = stage_file(source, final, sha256)
    try:
        aside = swap_into_place(staging, final)
    except BaseException:
        discard(staging)
        raise
    discard(aside)


def remove_path(path: Path) -> None:
    """Remove a file, a folder tree, or a link. A link or junction is removed itself:
    what it points to is never touched. A missing path is not an error."""
    try:
        status = os.lstat(path)
    except FileNotFoundError:
        return
    if is_link(status):
        directory_like = os.name == "nt" and status.st_file_attributes & stat.FILE_ATTRIBUTE_DIRECTORY
        if directory_like:
            os.rmdir(path)
        else:
            os.unlink(path)
    elif stat.S_ISDIR(status.st_mode):
        shutil.rmtree(path)
    else:
        os.unlink(path)


def retire(path: Path) -> None:
    """Take `path` out of its place at once (one rename), then delete it. What cannot be
    deleted now stays under a staging name, which the startup step removes later, so a
    half-deleted template never sits under its own name."""
    if not os.path.lexists(path):
        return
    hidden = staging_path(path)
    os.rename(path, hidden)
    discard(hidden)


def discard(path: Path | None) -> None:
    """Remove a staging or set-aside copy. Only used while finishing or undoing a change:
    a copy that cannot be removed now (a virus scanner holding a file) is harmless, and
    the startup step removes it under the lock at a later command."""
    if path is None:
        return
    with contextlib.suppress(OSError):
        remove_path(path)


def is_leftover(name: str) -> bool:
    """True for a staging or set-aside name (see NEW_PREFIX, OLD_PREFIX)."""
    return name.startswith((NEW_PREFIX, OLD_PREFIX))


def set_aside_owner(name: str) -> str | None:
    """For a set-aside copy `.tm-old-<final name>-<hex>`, the final name it came from."""
    if not name.startswith(OLD_PREFIX):
        return None
    owner, separator, _ = name[len(OLD_PREFIX):].rpartition("-")
    return owner if separator else None


# --- settings that name templates ---


def setting(key: str, template: str | None = None) -> object:
    """Read one setting (a per-template key from `template`, default the active one);
    raises StoreError."""
    from testmation.core import settings

    try:
        return settings.get_value(key, template)
    except settings.SettingsError as error:
        raise StoreError(error.message) from error


def write_setting(key: str, value: object, template: str | None = None) -> None:
    """Write one setting to both copies (a per-template key to `template`); raises StoreError."""
    from testmation.core import settings

    try:
        settings.write_value(key, value, template)
    except settings.SettingsError as error:
        raise StoreError(error.message) from error


def templates_with_setting(key: str, matches: Callable[[object], bool]) -> dict[str, object]:
    """Templates whose own value of the per-template `key` matches: {name: value}.
    Raises StoreError."""
    from testmation.core import settings

    try:
        found: dict[str, object] = {}
        for name in settings.template_settings_names():
            value = settings.get_value(key, name)
            if matches(value):
                found[name] = value
        return found
    except settings.SettingsError as error:
        raise StoreError(error.message) from error


def ensure_template_settings(name: str) -> None:
    """Create the settings file of a newly loaded template; raises StoreError."""
    from testmation.core import settings

    try:
        settings.ensure_template_settings(name)
    except settings.SettingsError as error:
        raise StoreError(error.message) from error


def names_reference_docx(value: object, name: str) -> bool:
    """True if the `reference_docx` value names the Word file `name` (`<name>.docx`)."""
    return value in (name, f"{name}{WORD_SUFFIX}")
