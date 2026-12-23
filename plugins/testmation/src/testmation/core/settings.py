"""Plugin settings, cross-install sync, and `config` commands.

Settings live in two places:
- global keys (language, folders, active template, ...) in `tm_settings.json`;
- exam-writing keys (numbering, solutions, figures, outputs, Word file, ...) in one
  `settings.json` per loaded template, under `config/template/<name>/`, so each template
  keeps its own choices.

Each file has a plugin copy (under `config/`) and a shared copy (in the data folder) that
every install (Claude Code, Antigravity) sees; the newer copy wins at startup.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import ctypes
import errno
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from testmation import i18n
from testmation.core import paths
from testmation.templates import template_lookup
from testmation.cli import ExitCode
from testmation.i18n import message
from testmation.testywhere.theme_names import canonical_spec

SETTINGS_FILENAME = "tm_settings.json"
DEFAULTS_FILENAME = "tm_settings.default.json"
LOCK_FILENAME = "tm_settings.lock"
# Per-template settings: plugin copy `config/template/<name>/settings.json`, defaults in
# `config/template/settings.default.json`, shared copy
# `<data_home>/template-settings/<name>/settings.json` (not under `templates/`, whose
# folders must hold exactly the template's own files).
TEMPLATE_SETTINGS_DIRNAME = "template"
TEMPLATE_SETTINGS_FILENAME = "settings.json"
TEMPLATE_DEFAULTS_FILENAME = "settings.default.json"
SHARED_TEMPLATE_SETTINGS_DIRNAME = "template-settings"
GLOBAL = "global"
TEMPLATE = "template"
# Longest value of a "text" setting (it becomes one line of an exam's metadata block).
TEXT_MAX_CHARS = 200
# Unicode categories, besides the control ones (C*), that break a line: line and paragraph separators.
_NOT_IN_ONE_LINE = frozenset({"Zl", "Zp"})
# utf-8-sig also reads files that Notepad or Windows PowerShell 5.1 saved with a byte-order mark.
_READ_ENCODING = "utf-8-sig"

_FOLDERID_DOCUMENTS = "FDD39AD0-238F-46AF-ADB4-6C85480369C7"
_INT_TEXT_RE = re.compile(r"^-?[0-9]+$")
_MISSING = object()


@dataclass(frozen=True)
class _KeySpec:
    key: str
    kind: str  # "choice", "bool", "non_empty_str", "text", "platform", "extra_platforms", "azota_style", "reference_docx", "theme", "subexam"
    choices: tuple[str, ...] = ()
    scope: str = GLOBAL  # GLOBAL: tm_settings.json; TEMPLATE: the template's settings.json


KEY_SPECS: tuple[_KeySpec, ...] = (
    _KeySpec("language", "choice", ("vi", "en")),
    _KeySpec("projects_root", "non_empty_str"),
    _KeySpec("platform", "platform"),
    _KeySpec("extra_platforms", "extra_platforms"),
    _KeySpec("merge_sources", "choice", ("one", "per_file")),
    _KeySpec("numbering", "choice", ("platform", "continuous", "per_part"), TEMPLATE),
    _KeySpec("groups", "choice", ("platform", "on", "off"), TEMPLATE),
    _KeySpec("solution_detail", "choice", ("full", "brief"), TEMPLATE),
    _KeySpec("equivalent_question", "bool", scope=TEMPLATE),
    _KeySpec("azota_answer_style", "azota_style", scope=TEMPLATE),
    _KeySpec("translation", "bool", scope=TEMPLATE),
    _KeySpec("essay_numeric", "choice", ("short_answer", "skip"), TEMPLATE),
    _KeySpec("outputs.md_base64", "bool", scope=TEMPLATE),
    _KeySpec("outputs.testywhere", "bool", scope=TEMPLATE),
    _KeySpec("figures.solution_figures", "choice", ("auto", "off"), TEMPLATE),
    _KeySpec("figures.animation", "bool", scope=TEMPLATE),
    _KeySpec("figures.animation_format", "choice", ("gif", "mp4"), TEMPLATE),
    _KeySpec("figures.web_images", "bool", scope=TEMPLATE),
    _KeySpec("figures.ai_images", "bool", scope=TEMPLATE),
    _KeySpec("tex_engine", "choice", ("pdflatex", "lualatex")),
    _KeySpec("reference_docx", "reference_docx", scope=TEMPLATE),
    # What the agent writes into the metadata block of a new exam (Word file properties).
    _KeySpec("metadata.author", "text", scope=TEMPLATE),
    _KeySpec("metadata.status", "choice", ("draft", "approved"), TEMPLATE),
    _KeySpec("testywhere.theme", "theme"),
    _KeySpec("testywhere.subexam", "subexam"),
    # The language of the Testywhere page's interface text (the exam itself stays as written).
    _KeySpec("testywhere.language", "choice", ("vi", "en")),
)
_SPEC_BY_KEY: dict[str, _KeySpec] = {spec.key: spec for spec in KEY_SPECS}
TEMPLATE_KEYS: tuple[str, ...] = tuple(spec.key for spec in KEY_SPECS if spec.scope == TEMPLATE)


def is_template_key(key: str) -> bool:
    """True if `key` is stored per template rather than in tm_settings.json."""
    spec = _SPEC_BY_KEY.get(key)
    return spec is not None and spec.scope == TEMPLATE


class SettingsError(Exception):
    """A settings file could not be read, parsed or written; `message` is shown to the user."""

    def __init__(self, path: Path, text: str) -> None:
        super().__init__(text)
        self.path = path
        self.message = text


def _io_error(path: Path, error: OSError) -> SettingsError:
    reason = error.strerror or str(error)
    return SettingsError(path, message("settings.error.io", path=str(path), reason=reason))


def _invalid_file_error(path: Path) -> SettingsError:
    return SettingsError(path, message("settings.error.invalid_file", path=str(path)))


# Several commands, from one or more installs, may run at once (two agents in parallel).
# Every read or write of a settings file happens under one lock in the data folder: on
# Windows, replacing a file fails while another process has it open, even only to read it.
_lock_depth = 0
_LOCK_TIMEOUT_SECONDS = 30.0
# language() runs for every message, so it waits less, then reads without the lock.
_LANGUAGE_LOCK_TIMEOUT_SECONDS = 1.0
_LOCK_POLL_SECONDS = 0.02
# Locks this process failed to take; language() stops waiting for them until the lock is
# taken again.
_unavailable_locks: set[Path] = set()


class _LockUnavailable(Exception):
    """The settings lock could not be taken.

    It carries no user message on purpose: building one calls language(), which takes the
    lock again. `_lock_error()` turns it into a SettingsError once the lock is given up.
    """

    def __init__(self, path: Path, error: OSError | None, timeout: float) -> None:
        super().__init__(str(path))
        self.path = path
        self.error = error  # None: another command held the lock for the whole timeout
        self.timeout = timeout


def _lock_error(problem: _LockUnavailable) -> SettingsError:
    if problem.error is not None:
        return _io_error(problem.path, problem.error)
    text = message("settings.error.lock_timeout", path=str(problem.path), seconds=f"{problem.timeout:g}")
    return SettingsError(problem.path, text)


def _lock_path() -> Path:
    return paths.data_home() / LOCK_FILENAME


def _try_lock(fd: int) -> bool:
    """Take the lock without waiting; False if another command holds it."""
    if os.name == "nt":
        import msvcrt

        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError as error:
            if error.errno in (errno.EACCES, errno.EDEADLOCK):
                return False
            raise
        return True

    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def _acquire_lock(lock_path: Path, timeout: float) -> int:
    """Open and lock the lock file, waiting up to `timeout` seconds; return its descriptor."""
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT)
    except OSError as error:
        raise _LockUnavailable(lock_path, error, timeout) from error
    # Poll rather than use msvcrt's blocking mode, which sleeps a full second between tries.
    deadline = time.monotonic() + timeout
    try:
        while not _try_lock(fd):
            if time.monotonic() >= deadline:
                raise _LockUnavailable(lock_path, None, timeout)
            time.sleep(_LOCK_POLL_SECONDS)
    except OSError as error:
        os.close(fd)
        raise _LockUnavailable(lock_path, error, timeout) from error
    except BaseException:
        os.close(fd)
        raise
    return fd


def _unlock_file_descriptor(fd: int) -> None:
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_UN)


@contextlib.contextmanager
def _settings_lock(timeout: float | None = None) -> Iterator[None]:
    """Hold the settings lock; re-entering from the same process does not wait.

    Raises _LockUnavailable when the lock cannot be taken within `timeout` seconds
    (default `_LOCK_TIMEOUT_SECONDS`).
    """
    global _lock_depth
    if _lock_depth:
        _lock_depth += 1
        try:
            yield
        finally:
            _lock_depth -= 1
        return

    lock_path = _lock_path()
    try:
        fd = _acquire_lock(lock_path, _LOCK_TIMEOUT_SECONDS if timeout is None else timeout)
    except _LockUnavailable:
        _unavailable_locks.add(lock_path)
        raise
    # The holder is gone, so language() may wait for this lock again.
    _unavailable_locks.discard(lock_path)
    _lock_depth = 1
    try:
        yield
    finally:
        _lock_depth = 0
        try:
            _unlock_file_descriptor(fd)
        finally:
            os.close(fd)


@contextlib.contextmanager
def shared_lock() -> Iterator[None]:
    """Hold the data-folder lock that every settings and template-store write goes under.

    The template commands use this same lock for templates/manifest.json, so one
    command never sees the settings and the templates half-changed by another. Re-entering
    from the same process does not wait. Raises SettingsError when the lock cannot be taken.
    """
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(_settings_lock())
        except _LockUnavailable as problem:
            raise _lock_error(problem) from problem
        yield


def write_value(key: str, value: object, template: str | None = None) -> None:
    """Write one known setting to both copies, the shared copy first.

    For commands that remove what a setting names (`template remove` empties
    `platform`, `template remove --word` puts `reference_docx` back to `default`).
    The value is written as given. A per-template key needs `template`, the name of the
    template whose settings change. Raises KeyError for an unknown key, ValueError for a
    per-template key without a valid template name, SettingsError when a file cannot be
    read or written.
    """
    if key not in _SPEC_BY_KEY:
        raise KeyError(key)
    with shared_lock():
        if not is_template_key(key):
            # Bring this copy up to date first, so a change another install made is kept.
            _reconcile_locked()
            data = _load_plugin_or_defaults()
            _set_dotted(data, key, value, _load_defaults())
            _write_json_atomic(_shared_settings_path(), data)
            _write_json_atomic(_plugin_settings_path(), data)
            return
        if template is None or not _is_valid_template_name(template):
            raise ValueError(f"A template name is needed to write {key}")
        _write_template_value(template, key, value)


def _write_template_value(template: str, key: str, value: object) -> None:
    """Set `key` in the settings of `template`, both copies, the shared copy first (locked)."""
    defaults = _load_template_defaults()
    _reconcile_template_locked(template, defaults)
    data = _read_settings_object(_template_plugin_path(template))
    _set_dotted(data, key, value, defaults)
    _write_json_atomic(_template_shared_path(template), data)
    _write_json_atomic(_template_plugin_path(template), data)


def _plugin_settings_path() -> Path:
    return paths.config_dir() / SETTINGS_FILENAME


def _shared_settings_path() -> Path:
    return paths.data_home() / SETTINGS_FILENAME


def _defaults_path() -> Path:
    return paths.config_dir() / DEFAULTS_FILENAME


def _load_defaults() -> dict[str, object]:
    # The defaults file ships with the plugin, so a problem here means a broken install.
    return _read_settings_object(_defaults_path())


def _template_plugin_path(template: str) -> Path:
    return paths.config_dir() / TEMPLATE_SETTINGS_DIRNAME / template / TEMPLATE_SETTINGS_FILENAME


def _template_shared_path(template: str) -> Path:
    return paths.data_home() / SHARED_TEMPLATE_SETTINGS_DIRNAME / template / TEMPLATE_SETTINGS_FILENAME


def _template_defaults_path() -> Path:
    return paths.config_dir() / TEMPLATE_SETTINGS_DIRNAME / TEMPLATE_DEFAULTS_FILENAME


def _load_template_defaults() -> dict[str, object]:
    # Ships with the plugin, like tm_settings.default.json.
    return _read_settings_object(_template_defaults_path())


def _is_valid_template_name(name: object) -> bool:
    # The name becomes a folder name, so only names a template may have are accepted.
    if not isinstance(name, str) or not name:
        return False
    try:
        template_lookup.validate_template_name(name)
    except ValueError:
        return False
    return True


def default_value(key: str) -> object:
    """The shipped default of one known setting (from the defaults file of its scope)."""
    if key not in _SPEC_BY_KEY:
        raise KeyError(key)
    defaults = _load_template_defaults() if is_template_key(key) else _load_defaults()
    value = _lookup_dotted(defaults, key)
    return None if value is _MISSING else copy.deepcopy(value)


def _read_settings_object(path: Path) -> dict[str, object]:
    try:
        text = path.read_text(encoding=_READ_ENCODING)
    except UnicodeDecodeError as error:  # for example UTF-16, written by PowerShell 5.1 `>`
        raise _invalid_file_error(path) from error
    except OSError as error:
        raise _io_error(path, error) from error
    try:
        data = json.loads(text)
    except ValueError as error:
        raise _invalid_file_error(path) from error
    if not isinstance(data, dict):
        raise _invalid_file_error(path)
    return data


def _try_read_settings_object(path: Path) -> dict[str, object] | None:
    try:
        data = json.loads(path.read_text(encoding=_READ_ENCODING))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json_atomic(path: Path, data: dict[str, object]) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
        )
    except OSError as error:
        raise _io_error(path, error) from error
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            # Flush to disk before the rename, so a power cut cannot leave an empty file.
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except OSError as error:
        _remove_leftover(tmp_path)
        raise _io_error(path, error) from error
    except BaseException:
        _remove_leftover(tmp_path)
        raise


def _remove_leftover(tmp_path: Path) -> None:
    # Only called while another error is being raised: a leftover temp file is harmless,
    # and the original error is the one the user needs to see.
    with contextlib.suppress(OSError):
        tmp_path.unlink(missing_ok=True)


def _canonical_json(data: dict[str, object]) -> str:
    # Using canonical JSON distinguishes 1 from True (which compare equal in Python).
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _fill_missing_defaults(target: dict[str, object], defaults: dict[str, object]) -> bool:
    """Recursively fill keys present in defaults but absent in target.

    Existing values (including invalid hand edits) and unknown keys are preserved.
    """
    changed = False
    for key, default_value in defaults.items():
        if key not in target:
            target[key] = copy.deepcopy(default_value)
            changed = True
        elif isinstance(default_value, dict) and default_value and isinstance(target[key], dict):
            if _fill_missing_defaults(target[key], default_value):
                changed = True
    return changed


def reconcile_settings(_args: argparse.Namespace | None) -> int | None:
    """Keep the plugin copy and shared copy of tm_settings.json in step (startup step)."""
    try:
        with _settings_lock():
            return _reconcile_locked()
    except _LockUnavailable as problem:
        print(_lock_error(problem).message, file=sys.stderr)
        return ExitCode.ERROR
    except SettingsError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR


def _reconcile_locked() -> int:
    for path in (_plugin_settings_path(), _shared_settings_path()):
        _migrate_legacy_theme_key(path)
    return _reconcile_pair(_plugin_settings_path(), _shared_settings_path(), _load_defaults())


# Older versions called the Testywhere theme a "pack": `testywhere.pack` became `testywhere.theme`.
_LEGACY_THEME_KEY = "pack"
_THEME_KEY = "theme"


def _migrate_legacy_theme_key(path: Path) -> None:
    """Move `testywhere.pack` of one settings copy to `testywhere.theme`, once, and write an old
    built-in theme name of `testywhere.theme` the new way.

    An existing `testywhere.theme` wins and the old key is dropped. The file keeps its
    modification time, so the newer-copy-wins rule of `_reconcile_pair` is unchanged.
    """
    if not path.exists():
        return
    data = _read_settings_object(path)
    section = data.get("testywhere")
    if not isinstance(section, dict):
        return
    changed = False
    if _LEGACY_THEME_KEY in section:
        legacy = section.pop(_LEGACY_THEME_KEY)
        section.setdefault(_THEME_KEY, legacy)
        changed = True
    if _THEME_KEY in section:
        # Built-in themes renamed by a newer version (minecraft -> the_world, default/xanh_la -> default/leaf)
        renamed = canonical_spec(section[_THEME_KEY])
        if renamed != section[_THEME_KEY]:
            section[_THEME_KEY] = renamed
            changed = True
    if not changed:
        return
    try:
        status = path.stat()
    except OSError as error:
        raise _io_error(path, error) from error
    _write_json_atomic(path, data)
    try:
        os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns))
    except OSError as error:
        raise _io_error(path, error) from error


def _reconcile_pair(
    plugin_path: Path,
    shared_path: Path,
    defaults: dict[str, object],
    first: dict[str, object] | None = None,
) -> int:
    """Bring the plugin copy and the shared copy of one settings file in step.

    When neither copy exists, both are created from `first` (default: `defaults`).
    """
    plugin_exists = plugin_path.exists()
    shared_exists = shared_path.exists()

    # Validate every existing copy before writing anything so a broken file is never overwritten.
    plugin_data = _read_settings_object(plugin_path) if plugin_exists else None
    shared_data = _read_settings_object(shared_path) if shared_exists else None

    if plugin_data is None and shared_data is None:
        created = defaults if first is None else first
        _write_json_atomic(plugin_path, created)
        _write_json_atomic(shared_path, created)
        return ExitCode.OK

    if plugin_data is None and shared_data is not None:
        added = _fill_missing_defaults(shared_data, defaults)
        _write_json_atomic(plugin_path, shared_data)
        if added:
            _write_json_atomic(shared_path, shared_data)
        return ExitCode.OK

    if plugin_data is not None and shared_data is None:
        added = _fill_missing_defaults(plugin_data, defaults)
        _write_json_atomic(shared_path, plugin_data)
        if added:
            _write_json_atomic(plugin_path, plugin_data)
        return ExitCode.OK

    assert plugin_data is not None and shared_data is not None
    if _canonical_json(plugin_data) == _canonical_json(shared_data):
        if _fill_missing_defaults(plugin_data, defaults):
            _write_json_atomic(plugin_path, plugin_data)
            _write_json_atomic(shared_path, plugin_data)
        return ExitCode.OK

    try:
        plugin_mtime = plugin_path.stat().st_mtime_ns
        shared_mtime = shared_path.stat().st_mtime_ns
    except OSError as error:
        raise _io_error(Path(error.filename or plugin_path), error) from error
    # The newer copy wins. On a tie the shared copy wins: it is the one every install sees.
    if plugin_mtime > shared_mtime:
        added = _fill_missing_defaults(plugin_data, defaults)
        _write_json_atomic(shared_path, plugin_data)
        if added:
            _write_json_atomic(plugin_path, plugin_data)
    else:
        added = _fill_missing_defaults(shared_data, defaults)
        _write_json_atomic(plugin_path, shared_data)
        if added:
            _write_json_atomic(shared_path, shared_data)
    return ExitCode.OK


# --- per-template settings ---


def reconcile_template_settings(_args: argparse.Namespace | None) -> int | None:
    """Give every loaded template its settings file and keep both copies in step (startup step).

    Runs after the templates are restored, so it sees every loaded template. Values that an
    older version kept in tm_settings.json are copied into each template, then removed there.
    """
    try:
        with _settings_lock():
            _reconcile_all_templates_locked()
    except _LockUnavailable as problem:
        print(_lock_error(problem).message, file=sys.stderr)
        return ExitCode.ERROR
    except SettingsError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR
    except template_lookup.TemplateProblem:
        # The templates cannot be read: startup step reconcile_templates has already said so
        # and lets the command run; a command that needs a template reports it again itself.
        return None
    return None


def ensure_template_settings(template: str) -> None:
    """Create the settings of a newly loaded template, or bring its two copies in step.

    Raises ValueError for an invalid name, SettingsError when a file cannot be written.
    """
    if not _is_valid_template_name(template):
        raise ValueError(template)
    with shared_lock():
        legacy = _legacy_template_values(_load_plugin_or_defaults())
        _reconcile_template_locked(template, _load_template_defaults(), legacy)


def _reconcile_all_templates_locked() -> None:
    names = [tpl.name for tpl in template_lookup.loaded_templates()]
    if not names:
        # Values of an older version stay in tm_settings.json until a template can take them.
        return
    # Bring tm_settings.json in step first: the lock was released after startup step 1, and
    # another install may have changed a global key since; this function rewrites both copies.
    _reconcile_locked()
    global_data = _load_plugin_or_defaults()
    legacy = _legacy_template_values(global_data)
    defaults = _load_template_defaults()
    for name in names:
        _reconcile_template_locked(name, defaults, legacy)
    if legacy:
        for key in TEMPLATE_KEYS:
            _remove_dotted(global_data, key)
        # Shared copy first, like every other write.
        _write_json_atomic(_shared_settings_path(), global_data)
        _write_json_atomic(_plugin_settings_path(), global_data)


def _reconcile_template_locked(
    template: str,
    defaults: dict[str, object],
    legacy: dict[str, object] | None = None,
) -> None:
    """Bring the two copies of one template's settings in step; create them when missing,
    from the defaults with the `legacy` values (dotted keys) of tm_settings.json on top."""
    first = copy.deepcopy(defaults)
    for key, value in (legacy or {}).items():
        _set_dotted(first, key, copy.deepcopy(value), defaults)
    _reconcile_pair(_template_plugin_path(template), _template_shared_path(template), defaults, first)


def _legacy_template_values(global_data: dict[str, object]) -> dict[str, object]:
    """Per-template values still in tm_settings.json (written by an older version)."""
    found: dict[str, object] = {}
    for key in TEMPLATE_KEYS:
        value = _lookup_dotted(global_data, key)
        if value is not _MISSING:
            found[key] = value
    return found


def _remove_dotted(data: dict[str, object], dotted_key: str) -> None:
    """Remove a dotted key, then its parent sections if that left them empty."""
    parts = dotted_key.split(".")
    chain: list[dict[str, object]] = [data]
    for part in parts[:-1]:
        node = chain[-1].get(part)
        if not isinstance(node, dict):
            return
        chain.append(node)
    chain[-1].pop(parts[-1], None)
    for depth in range(len(parts) - 1, 0, -1):
        if chain[depth]:
            break
        chain[depth - 1].pop(parts[depth - 1], None)


def _active_template_name() -> str:
    """The template that `platform` names, or "" when none is chosen (or it is malformed)."""
    selected = _lookup_dotted(_load_plugin_or_defaults(), "platform")
    return selected if _is_valid_template_name(selected) else ""  # type: ignore[return-value]


def _resolve_template(template: str | None) -> str:
    """`None` means the active template; "" means no template (defaults only)."""
    if template is None:
        return _active_template_name()
    return template if _is_valid_template_name(template) else ""


def _template_data(template: str) -> dict[str, object]:
    """The plugin copy of one template's settings; empty when it has none yet (locked).

    With no template (""), the values an older version left in tm_settings.json: they stay
    the user's choices until a loaded template takes them (`_reconcile_all_templates_locked`).
    """
    if not template:
        return _load_plugin_or_defaults()
    path = _template_plugin_path(template)
    if not path.exists():
        return {}
    return _read_settings_object(path)


def template_settings_names() -> list[str]:
    """Names of the templates that have a settings file (either copy), sorted."""
    names: set[str] = set()
    for folder in (
        paths.config_dir() / TEMPLATE_SETTINGS_DIRNAME,
        paths.data_home() / SHARED_TEMPLATE_SETTINGS_DIRNAME,
    ):
        if not folder.is_dir():
            continue
        try:
            entries = list(folder.iterdir())
        except OSError as error:
            raise _io_error(folder, error) from error
        for entry in entries:
            if _is_valid_template_name(entry.name) and (entry / TEMPLATE_SETTINGS_FILENAME).is_file():
                names.add(entry.name)
    return sorted(names)


def language() -> str:
    """Return the active language without creating or modifying any files."""
    lock_path = _lock_path()
    if not _lock_depth and (lock_path in _unavailable_locks or not lock_path.exists()):
        # No lock file yet (this function must not create one), or this process already
        # failed to take the lock and should not wait for it again.
        return _language_from_files()
    try:
        with _settings_lock(timeout=_LANGUAGE_LOCK_TIMEOUT_SECONDS):
            return _language_from_files()
    except _LockUnavailable:
        # Reading without the lock only risks making a writer running right now fail, and
        # that writer reports it. Waiting longer would hold up every message of the command.
        return _language_from_files()


def _language_from_files() -> str:
    for path in (_plugin_settings_path(), _shared_settings_path()):
        data = _try_read_settings_object(path)
        if data is None or "language" not in data:
            continue
        value = data["language"]
        if isinstance(value, str) and value in i18n.LANGUAGES:
            return value
        return "vi"
    return "vi"


def _load_plugin_or_defaults() -> dict[str, object]:
    plugin_path = _plugin_settings_path()
    if plugin_path.exists():
        return _read_settings_object(plugin_path)
    return _load_defaults()


def _lookup_dotted(data: dict[str, object], dotted_key: str) -> object:
    node: object = data
    for part in dotted_key.split("."):
        if not isinstance(node, dict) or part not in node:
            return _MISSING
        node = node[part]
    return node


def _set_dotted(data: dict[str, object], dotted_key: str, value: object, defaults: dict[str, object]) -> None:
    parts = dotted_key.split(".")
    node: dict[str, object] = data
    default_node: object = defaults
    for part in parts[:-1]:
        next_default = default_node.get(part) if isinstance(default_node, dict) else None
        existing = node.get(part)
        if not isinstance(existing, dict):
            node[part] = copy.deepcopy(next_default) if isinstance(next_default, dict) else {}
        node = node[part]  # type: ignore[assignment]
        default_node = next_default
    node[parts[-1]] = value


def _broken_parent(data: dict[str, object], dotted_key: str) -> str | None:
    """Return the dotted name of a parent section that exists but is not an object."""
    node: object = data
    parts = dotted_key.split(".")
    for depth, part in enumerate(parts[:-1], start=1):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
        if not isinstance(node, dict):
            return ".".join(parts[:depth])
    return None


def get_value(key: str, template: str | None = None) -> object:
    """Read one known setting's value from the plugin copy (falling back to defaults if absent).

    A per-template key is read from the settings of `template`: `None` means the active
    template, "" (or no template chosen) gives the default. Raises SettingsError when a
    settings file cannot be read.
    """
    if key not in _SPEC_BY_KEY:
        raise KeyError(key)
    try:
        with _settings_lock():
            if is_template_key(key):
                data = _template_data(_resolve_template(template))
                defaults = _load_template_defaults()
            else:
                data = _load_plugin_or_defaults()
                defaults = _load_defaults()
    except _LockUnavailable as problem:
        raise _lock_error(problem) from problem
    value = _lookup_dotted(data, key)
    if value is _MISSING:
        value = _lookup_dotted(defaults, key)
    return copy.deepcopy(value)


def current_values(template: str | None = None) -> dict[str, object]:
    """Return every known setting key (dotted keys flat) and its value from the plugin copies.

    Per-template keys come from `template` (`None`: the active template, see get_value).
    Raises SettingsError when a settings file cannot be read.
    """
    try:
        with _settings_lock():
            data = _load_plugin_or_defaults()
            template_data = _template_data(_resolve_template(template))
    except _LockUnavailable as problem:
        raise _lock_error(problem) from problem
    defaults = _load_defaults()
    template_defaults = _load_template_defaults()
    result: dict[str, object] = {}
    for spec in KEY_SPECS:
        source, source_defaults = (
            (template_data, template_defaults) if spec.scope == TEMPLATE else (data, defaults)
        )
        value = _lookup_dotted(source, spec.key)
        if value is _MISSING:
            value = _lookup_dotted(source_defaults, spec.key)
        result[spec.key] = copy.deepcopy(value)
    return result


def active_template_name() -> str:
    """The name of the active template (`platform`), or "" when none is chosen."""
    try:
        with _settings_lock():
            return _active_template_name()
    except _LockUnavailable as problem:
        raise _lock_error(problem) from problem


def template_settings_path(template: str) -> Path:
    """The plugin copy of one template's settings file (it may not exist yet)."""
    return _template_plugin_path(template)


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _windows_documents_dir() -> Path:
    guid = _GUID.from_buffer_copy(uuid.UUID(_FOLDERID_DOCUMENTS).bytes_le)
    shell32 = ctypes.windll.shell32  # type: ignore[attr-defined]
    ole32 = ctypes.windll.ole32  # type: ignore[attr-defined]
    shell32.SHGetKnownFolderPath.argtypes = [
        ctypes.POINTER(_GUID),
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    shell32.SHGetKnownFolderPath.restype = ctypes.c_long
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.restype = None

    ptr = ctypes.c_void_p()
    hr = shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(ptr))
    try:
        if hr == 0 and ptr.value:
            return Path(ctypes.wstring_at(ptr.value))
    finally:
        if ptr.value:
            ole32.CoTaskMemFree(ptr)
    return Path.home() / "Documents"


def documents_dir() -> Path:
    """Return the real Documents folder (resolving OneDrive redirection on Windows)."""
    if os.name == "nt":
        return _windows_documents_dir()
    return Path.home() / "Documents"


def _same_folder_name(first: str, second: str) -> bool:
    # Windows folder names ignore case; other systems do not.
    if os.name == "nt":
        return first.casefold() == second.casefold()
    return first == second


def projects_root() -> Path:
    """Expand `projects_root`, routing `~/Documents` through `documents_dir()`.

    An empty or non-text value (a bad hand edit) falls back to the default.
    """
    raw = get_value("projects_root")
    if not isinstance(raw, str) or not raw.strip():
        raw = str(_lookup_dotted(_load_defaults(), "projects_root"))
    parts = re.split(r"[/\\]+", raw)
    if len(parts) >= 2 and parts[0] == "~" and _same_folder_name(parts[1], "Documents"):
        rest = [part for part in parts[2:] if part]
        return documents_dir().joinpath(*rest)
    return Path(raw).expanduser()


def _accepted_text(spec: _KeySpec) -> str:
    if spec.kind == "choice":
        return message("settings.accepted.choices", choices=", ".join(spec.choices))
    if spec.kind == "bool":
        return message("settings.accepted.bool")
    if spec.kind == "non_empty_str":
        return message("settings.accepted.non_empty_string")
    if spec.kind == "text":
        return message("settings.accepted.text", limit=TEXT_MAX_CHARS)
    if spec.kind == "platform":
        return message("settings.accepted.platform")
    if spec.kind == "extra_platforms":
        return message("settings.accepted.extra_platforms")
    if spec.kind == "azota_style":
        return message("settings.accepted.azota_answer_style")
    if spec.kind == "reference_docx":
        return message("settings.accepted.reference_docx")
    if spec.kind == "theme":
        return message("settings.accepted.testywhere_theme")
    if spec.kind == "subexam":
        return message("settings.accepted.testywhere_subexam")
    raise ValueError(f"Unhandled setting kind: {spec.kind}")


def _is_valid_reference_docx(value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    if value == "default":
        return True
    if ".." in value or "/" in value or "\\" in value:
        return False
    if not value.lower().endswith(".docx") or len(value) <= len(".docx"):
        return False
    root = template_lookup.template_root()
    word_dir = root / "word"
    if not root.is_dir() or not word_dir.is_dir():
        return False
    word_resolved = word_dir.resolve()
    if not word_resolved.is_relative_to(root.resolve()):
        return False
    candidate = word_dir / value
    if candidate.name != value or not candidate.is_file():
        return False
    if candidate.resolve().parent != word_resolved:
        return False
    return value in template_lookup.recorded_word_files()


def _is_valid_subexam(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    for part_key, count in value.items():
        if not isinstance(part_key, str) or not part_key.isascii() or not part_key.isdigit():
            return False
        part_num = int(part_key)
        if part_num < 1 or part_key != str(part_num):
            return False
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            return False
    return True


def _breaks_a_line(char: str) -> bool:
    """A control character (tab, line break, ...) or a line or paragraph separator."""
    category = unicodedata.category(char)
    return category.startswith("C") or category in _NOT_IN_ONE_LINE


def _is_valid_value(spec: _KeySpec, value: object) -> bool:
    if spec.kind == "choice":
        return isinstance(value, str) and value in spec.choices
    if spec.kind == "bool":
        return isinstance(value, bool)
    if spec.kind == "non_empty_str":
        return isinstance(value, str) and bool(value.strip())
    if spec.kind == "text":
        # One line without control characters: the value goes into the metadata block, one
        # `key: value` per line, which a tab or a line separator would break.
        return (
            isinstance(value, str)
            and len(value) <= TEXT_MAX_CHARS
            and not any(_breaks_a_line(char) for char in value)
        )
    if spec.kind == "platform":
        if not isinstance(value, str):
            return False
        if value == "":
            return True
        try:
            template_lookup.validate_template_name(value)
        except ValueError:
            return False
        return value in {tpl.name for tpl in template_lookup.loaded_templates()}
    if spec.kind == "extra_platforms":
        if not isinstance(value, list):
            return False
        if not all(isinstance(item, str) and item in template_lookup.EXTRA_PLATFORM_CODES for item in value):
            return False
        return len(value) == len(set(value))
    if spec.kind == "azota_style":
        return isinstance(value, int) and not isinstance(value, bool) and value in (1, 2)
    if spec.kind == "reference_docx":
        return _is_valid_reference_docx(value)
    if spec.kind == "theme":
        # The theme name becomes a file name, so it follows the same rule as template names; a
        # sub-theme is written <theme>/<sub-theme>, its id with lowercase letters, digits, - or _.
        if not isinstance(value, str):
            return False
        name, separator, sub = value.partition("/")
        if not paths.is_safe_folder_name(name):
            return False
        return not separator or bool(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", sub))
    if spec.kind == "subexam":
        return _is_valid_subexam(value)
    return False


def _parse_text_value(spec: _KeySpec, raw: str) -> tuple[bool, object]:
    if spec.kind == "bool":
        if raw == "true":
            return True, True
        if raw == "false":
            return True, False
        return False, raw
    if spec.kind == "azota_style":
        stripped = raw.strip()
        if not _INT_TEXT_RE.fullmatch(stripped):
            return False, raw
        return True, int(stripped)
    if spec.kind == "extra_platforms":
        stripped = raw.strip()
        if not stripped:
            return True, []
        if stripped.startswith("["):
            try:
                parsed = json.loads(stripped)
            except ValueError:
                return False, raw
            return isinstance(parsed, list), parsed
        return True, [item.strip() for item in stripped.split(",")]
    if spec.kind == "subexam":
        try:
            parsed = json.loads(raw)
        except ValueError:
            return False, raw
        return isinstance(parsed, dict), parsed
    return True, raw


def _format_compact_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def register(parser: argparse.ArgumentParser) -> None:
    """Register `config list|get|set` subcommands."""
    actions = parser.add_subparsers(
        dest="subcommand",
        metavar=message("cli.metavar.subcommand"),
        required=True,
    )
    list_parser = actions.add_parser("list", help=message("config.help.list"), description=message("config.help.list"))
    list_parser.add_argument("--template", help=message("config.help.template"))

    get_parser = actions.add_parser("get", help=message("config.help.get"), description=message("config.help.get"))
    get_parser.add_argument("key", help=message("config.help.key"))
    get_parser.add_argument("--template", help=message("config.help.template"))

    set_parser = actions.add_parser("set", help=message("config.help.set"), description=message("config.help.set"))
    set_parser.add_argument("key", help=message("config.help.key"))
    set_parser.add_argument("value", help=message("config.help.value"))
    set_parser.add_argument("--template", help=message("config.help.template"))


def run(args: argparse.Namespace) -> int:
    """Execute one `config` subcommand."""
    try:
        with _settings_lock():
            named = getattr(args, "template", None)
            if named is not None:
                problem = _named_template_problem(named)
                if problem is not None:
                    return problem
            if args.subcommand == "list":
                return _run_list(named)
            if args.subcommand == "get":
                return _run_get(args.key, named)
            if args.subcommand == "set":
                return _run_set(args.key, args.value, named)
    except _LockUnavailable as problem:
        print(_lock_error(problem).message, file=sys.stderr)
        return ExitCode.ERROR
    except SettingsError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR
    except template_lookup.TemplateProblem as problem:
        # The template store or AgentTemplate/ could not be read.
        print(problem.message, file=sys.stderr)
        return problem.exit_code
    return ExitCode.USAGE


def _named_template_problem(named: str) -> int | None:
    """Check a `--template` name: well formed and loaded. Returns an exit code on a problem."""
    if not _is_valid_template_name(named):
        print(message("settings.error.template_name", name=named), file=sys.stderr)
        return ExitCode.USAGE
    if named not in {tpl.name for tpl in template_lookup.loaded_templates()}:
        print(message("settings.error.template_not_loaded", name=named), file=sys.stderr)
        return ExitCode.ERROR
    return None


def _global_key_with_template(key: str, named: str | None) -> bool:
    """`--template` given for a key that is not per template: print why and return True."""
    if named is None or is_template_key(key):
        return False
    print(message("settings.error.not_template_key", key=key), file=sys.stderr)
    return True


def _run_list(named: str | None = None) -> int:
    template = _resolve_template(named)
    data = _load_plugin_or_defaults()
    template_data = _template_data(template)
    values = current_values(template)
    for scope in (GLOBAL, TEMPLATE):
        if scope == TEMPLATE:
            header = (
                message("settings.list.template_header", name=template)
                if template
                else message("settings.list.template_header_none")
            )
            print(header)
        for spec in KEY_SPECS:
            if spec.scope != scope:
                continue
            value = values[spec.key]
            meaning = message(f"settings.key.{spec.key}")
            print(f"{spec.key} = {json.dumps(value, ensure_ascii=False)}  # {meaning}")
            broken_parent = _broken_parent(template_data if scope == TEMPLATE else data, spec.key)
            if broken_parent is not None:
                print(f"  ! {message('settings.list.parent_not_object', parent=broken_parent)}")
            elif not _is_valid_value(spec, value):
                print(f"  ! {message('settings.list.invalid', accepted=_accepted_text(spec))}")
    return ExitCode.OK


def _run_get(key: str, named: str | None = None) -> int:
    if key not in _SPEC_BY_KEY:
        print(
            message("settings.error.unknown_key", key=key, keys=", ".join(_SPEC_BY_KEY)),
            file=sys.stderr,
        )
        return ExitCode.USAGE
    if _global_key_with_template(key, named):
        return ExitCode.USAGE
    value = get_value(key, named)
    if isinstance(value, str):
        print(value)
    else:
        print(_format_compact_json(value))
    return ExitCode.OK


def _template_to_set(key: str, named: str | None) -> tuple[str, int]:
    """The template whose settings `config set` changes for a per-template key.

    Returns (name, ExitCode.OK), or ("", exit code) after printing why there is none.
    """
    if named is not None:
        return named, ExitCode.OK
    active = _active_template_name()
    if active:
        return active, ExitCode.OK
    loaded = template_lookup.loaded_templates()
    if not loaded:
        print(message("settings.error.template_key_no_template", key=key), file=sys.stderr)
        return "", ExitCode.NO_TEMPLATE
    names = ", ".join(tpl.name for tpl in loaded)
    print(message("settings.error.template_key_none_chosen", key=key, templates=names), file=sys.stderr)
    return "", ExitCode.NO_TEMPLATE_CHOSEN


def _run_set(key: str, raw_value: str, named: str | None = None) -> int:
    spec = _SPEC_BY_KEY.get(key)
    if spec is None:
        print(
            message("settings.error.unknown_key", key=key, keys=", ".join(_SPEC_BY_KEY)),
            file=sys.stderr,
        )
        return ExitCode.USAGE
    if _global_key_with_template(key, named):
        return ExitCode.USAGE

    if spec.kind == "platform" and raw_value != "":
        try:
            template_lookup.validate_template_name(raw_value)
        except ValueError:
            print(
                message(
                    "settings.error.invalid_value",
                    key=key,
                    value=raw_value,
                    accepted=_accepted_text(spec),
                ),
                file=sys.stderr,
            )
            return ExitCode.USAGE
        if raw_value not in {tpl.name for tpl in template_lookup.loaded_templates()}:
            print(message("settings.error.platform_not_loaded", name=raw_value), file=sys.stderr)
            return ExitCode.ERROR
        problem = template_lookup.recorded_problem(raw_value)
        if problem is not None:
            print(problem, file=sys.stderr)
            return ExitCode.TEMPLATE_UNAVAILABLE

    parsed_ok, parsed_value = _parse_text_value(spec, raw_value)
    if not parsed_ok or not _is_valid_value(spec, parsed_value):
        print(
            message(
                "settings.error.invalid_value",
                key=key,
                value=raw_value,
                accepted=_accepted_text(spec),
            ),
            file=sys.stderr,
        )
        return ExitCode.USAGE

    # Another install may have changed a setting since this command's startup step: bring
    # this copy up to date under the same lock, or that change would be overwritten.
    _reconcile_locked()
    if spec.scope == TEMPLATE:
        template, code = _template_to_set(key, named)
        if not template:
            return code
        defaults = _load_template_defaults()
        _reconcile_template_locked(template, defaults)
        plugin_path = _template_plugin_path(template)
        shared_path = _template_shared_path(template)
        data = _read_settings_object(plugin_path)
    else:
        template = ""
        defaults = _load_defaults()
        plugin_path = _plugin_settings_path()
        shared_path = _shared_settings_path()
        data = _load_plugin_or_defaults()
    old_value = _lookup_dotted(data, key)
    if old_value is _MISSING:
        old_value = _lookup_dotted(defaults, key)

    _set_dotted(data, key, parsed_value, defaults)
    # Shared copy first: if that write fails, the new value is in neither copy.
    _write_json_atomic(shared_path, data)
    try:
        _write_json_atomic(plugin_path, data)
    except SettingsError as error:
        # The shared copy is newer now, so the next command copies the value here.
        text = message("settings.error.saved_shared_only", reason=error.message, shared=str(shared_path))
        raise SettingsError(error.path, text) from error

    print(
        message(
            "settings.set.updated",
            key=key,
            old=_format_compact_json(old_value),
            new=_format_compact_json(parsed_value),
        )
    )
    if template:
        print(message("settings.set.template", name=template, path=str(plugin_path)))
    return ExitCode.OK
