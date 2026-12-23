"""Template name validation, discovery, and active template lookup.

A template is loaded when its folder is in AgentTemplate/ and the shared store's
manifest.json records it; other folders there are not used. It is usable only
while its folder holds exactly the recorded content.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import testmation
from testmation.core import paths
from testmation.cli import ExitCode
from testmation.i18n import message

RESERVED_TEMPLATE_NAMES = frozenset({"word", "default"})
VALID_PLATFORMS = frozenset({"olm", "azota"})
# Testywhere has no exam syntax or template of its own yet: its exam is an OLM `.md` and its
# deliverable is the Testywhere page `testywhere build` makes, not a `.docx`.
TESTYWHERE = "testywhere"
TESTYWHERE_SYNTAX = "olm"
# Codes `extra_platforms` accepts: a second set of another syntax, or a Testywhere page.
EXTRA_PLATFORM_CODES = VALID_PLATFORMS | {TESTYWHERE}
SUPPORTED_TEMPLATE_FORMAT = 1


@dataclass(frozen=True)
class Template:
    """Metadata and location of one loaded template in AgentTemplate/."""

    name: str
    platform: str
    version: str
    path: Path


class TemplateProblem(Exception):
    """Raised when no usable active template is available; carries the CLI exit code."""

    def __init__(self, exit_code: ExitCode, text: str) -> None:
        super().__init__(text)
        self.exit_code = exit_code
        self.message = text


def validate_template_name(name: str) -> None:
    """Raise ValueError with a localized message if `name` is reserved or malformed."""
    if not isinstance(name, str):
        raise ValueError(message("template.error.invalid_name", name=str(name)))
    if name in RESERVED_TEMPLATE_NAMES:
        raise ValueError(message("template.error.reserved_name", name=name))
    if not paths.is_safe_folder_name(name):
        raise ValueError(message("template.error.invalid_name", name=name))


def template_root() -> Path:
    """Return `<plugin_dir>/AgentTemplate`."""
    return paths.template_to_test_dir()


def loaded_templates() -> list[Template]:
    """Return every valid template folder in AgentTemplate/ (excluding word/), sorted by name.

    Only folders that the shared store's manifest.json records count: any other
    folder is not used. Whether a listed template suits this plugin version is for
    usable_template() to say. Raises TemplateProblem (exit code 1) when the store or
    AgentTemplate/ cannot be read.
    """
    recorded = _recorded_templates()
    root = template_root()
    if not recorded or not root.is_dir():
        return []
    root_resolved = root.resolve()
    found: list[Template] = []

    for entry in _list_folder(root):
        if entry.name == "word" or not entry.is_dir():
            continue
        if not _is_valid_name(entry.name):
            continue
        if entry.name not in recorded:
            continue
        resolved = entry.resolve()
        # Reject junctions or symlinks that escape AgentTemplate/.
        if resolved == root_resolved or not resolved.is_relative_to(root_resolved):
            continue
        data = _read_manifest(entry, resolved)
        if data is None or data.get("name") != entry.name:
            continue
        platform = data.get("platform") if isinstance(data.get("platform"), str) else ""
        version = data.get("version") if isinstance(data.get("version"), str) else ""
        found.append(Template(name=entry.name, platform=platform, version=version, path=entry))

    found.sort(key=lambda item: item.name)
    return found


def usable_template(name: str) -> Template:
    """Return the validated template named `name`, or raise TemplateProblem."""
    if not isinstance(name, str) or not _is_valid_name(name):
        raise TemplateProblem(
            ExitCode.TEMPLATE_UNAVAILABLE,
            message("template.error.unavailable_missing", name=str(name)),
        )

    root = template_root()
    # A folder that the shared store does not record is not used.
    record = _recorded_templates().get(name)
    if record is None:
        folder = root / name
        if root.is_dir() and name in _entry_names(root):
            text = message("template.error.unavailable_unrecorded", name=name, path=str(folder))
        else:
            text = message("template.error.unavailable_missing", name=name)
        raise TemplateProblem(ExitCode.TEMPLATE_UNAVAILABLE, text)
    problem = _record_problem(name, record)
    if problem is not None:
        raise TemplateProblem(ExitCode.TEMPLATE_UNAVAILABLE, problem)

    folder = root / name
    # Compare against the real folder names: Windows would also open `OLM` as `olm`,
    # which loaded_templates() does not list.
    if not root.is_dir() or name not in _entry_names(root) or not folder.is_dir():
        raise TemplateProblem(
            ExitCode.TEMPLATE_UNAVAILABLE,
            message("template.error.unavailable_missing", name=name),
        )

    root_resolved = root.resolve()
    folder_resolved = folder.resolve()
    if folder_resolved == root_resolved or not folder_resolved.is_relative_to(root_resolved):
        raise TemplateProblem(
            ExitCode.TEMPLATE_UNAVAILABLE,
            message("template.error.unavailable_missing", name=name),
        )

    # The content in use is what manifest.json records: a copy changed in place, that
    # the startup step could not restore, is not used.
    if not _matches_record(folder, record):
        raise TemplateProblem(
            ExitCode.TEMPLATE_UNAVAILABLE,
            message("template.error.unavailable_changed", name=name, path=str(folder)),
        )

    data = _read_manifest(folder, folder_resolved)
    if data is None or data.get("name") != name:
        raise TemplateProblem(
            ExitCode.TEMPLATE_UNAVAILABLE,
            message("template.error.unavailable_invalid", name=name),
        )

    tpl_platform = data.get("platform")
    if not isinstance(tpl_platform, str) or tpl_platform not in VALID_PLATFORMS:
        raise TemplateProblem(
            ExitCode.TEMPLATE_UNAVAILABLE,
            message(
                "template.error.unavailable_platform",
                name=name,
                platform=str(tpl_platform),
            ),
        )

    fmt = data.get("format")
    if not isinstance(fmt, int) or isinstance(fmt, bool) or fmt != SUPPORTED_TEMPLATE_FORMAT:
        raise TemplateProblem(
            ExitCode.TEMPLATE_UNAVAILABLE,
            message("template.error.unavailable_format", name=name, format=str(fmt)),
        )

    if "min_plugin" in data:
        min_plugin = data["min_plugin"]
        min_parts = _parse_version(min_plugin)
        if min_parts is None:
            raise TemplateProblem(
                ExitCode.TEMPLATE_UNAVAILABLE,
                message("template.error.unavailable_invalid", name=name),
            )
        current_parts = _parse_version(testmation.__version__)
        if current_parts is None or _version_is_higher(min_parts, current_parts):
            raise TemplateProblem(
                ExitCode.TEMPLATE_UNAVAILABLE,
                message(
                    "template.error.unavailable_min_plugin",
                    name=name,
                    min_plugin=str(min_plugin),
                    current=testmation.__version__,
                ),
            )

    version = data.get("version") if isinstance(data.get("version"), str) else ""
    return Template(name=name, platform=tpl_platform, version=version, path=folder)


def _matches_record(folder: Path, record: dict) -> bool:
    """True if `folder` holds exactly the files manifest.json records (sizes and times are
    compared first, so an unchanged copy is not read)."""
    from testmation.templates import template_store

    try:
        return template_store.tree_matches(folder, record["files"])
    except OSError as error:
        raise TemplateProblem(
            ExitCode.ERROR,
            message("template.error.folder_unreadable", path=str(folder), reason=error.strerror or str(error)),
        ) from error


def compatibility_problem(name: str, fmt: object, min_plugin: object) -> str | None:
    """Why a template with this `format` and `min_plugin` cannot be used by this plugin
    version, or None. A value that is None was not recorded and is not checked."""
    if fmt is not None and (not isinstance(fmt, int) or isinstance(fmt, bool) or fmt != SUPPORTED_TEMPLATE_FORMAT):
        return message("template.error.unavailable_format", name=name, format=str(fmt))
    if min_plugin is None:
        return None
    min_parts = _parse_version(min_plugin)
    if min_parts is None:
        return message("template.error.unavailable_invalid", name=name)
    current_parts = _parse_version(testmation.__version__)
    if current_parts is None or _version_is_higher(min_parts, current_parts):
        return message(
            "template.error.unavailable_min_plugin",
            name=name,
            min_plugin=str(min_plugin),
            current=testmation.__version__,
        )
    return None


def recorded_problem(name: str) -> str | None:
    """Why the template manifest.json records as `name` cannot be used by this plugin version
    (format, min_plugin), or None, also when it is not recorded. The startup step empties
    `platform` when it names such a template, so it is never accepted as the choice."""
    record = _recorded_templates().get(name)
    return None if record is None else _record_problem(name, record)


def active_template() -> Template:
    """Return the active template selected by `platform`, or raise TemplateProblem."""
    from testmation.core import settings

    selected = settings.get_value("platform")
    if selected == "":
        loaded = loaded_templates()
        if not loaded:
            raise TemplateProblem(ExitCode.NO_TEMPLATE, message("template.error.none_loaded"))
        names = ", ".join(item.name for item in loaded)
        raise TemplateProblem(
            ExitCode.NO_TEMPLATE_CHOSEN,
            message("template.error.none_chosen", templates=names),
        )

    return usable_template(selected)


def read_template_json(folder: Path) -> dict[str, object]:
    """template.json of a loaded template folder; raises TemplateProblem (6) if unreadable."""
    data = _read_manifest(folder, folder.resolve())
    if data is None:
        raise TemplateProblem(
            ExitCode.TEMPLATE_UNAVAILABLE,
            message("template.error.unavailable_invalid", name=folder.name),
        )
    return data


def _recorded_templates() -> dict[str, dict]:
    """The templates recorded in the shared store's manifest.json."""
    from testmation.templates import template_store

    try:
        if not template_store.manifest_path().exists():
            return {}
        with template_store.locked():
            return template_store.read_manifest()["templates"]
    except template_store.StoreError as error:
        raise TemplateProblem(ExitCode.ERROR, error.message) from error


def recorded_word_files() -> set[str]:
    """File names (`<name>.docx`) of the Word reference documents manifest.json records.

    Only `template add` loads a Word file; startup ignores one placed in
    AgentTemplate/word/ by hand, so the settings must not accept it either.
    """
    from testmation.templates import template_store

    try:
        if not template_store.manifest_path().exists():
            return set()
        with template_store.locked():
            names = template_store.read_manifest()["word"]
    except template_store.StoreError as error:
        raise TemplateProblem(ExitCode.ERROR, error.message) from error
    return {name + template_store.WORD_SUFFIX for name in names}


def _record_problem(name: str, record: dict) -> str | None:
    return compatibility_problem(name, record.get("format"), record.get("min_plugin"))


def _list_folder(folder: Path) -> list[Path]:
    """The entries of `folder`; an unreadable folder (permissions, lost network drive)
    becomes a TemplateProblem naming the path and the reason, not a traceback."""
    try:
        with os.scandir(folder) as entries:
            return [Path(entry.path) for entry in entries]
    except OSError as error:
        raise TemplateProblem(
            ExitCode.ERROR,
            message("template.error.folder_unreadable", path=str(folder), reason=error.strerror or str(error)),
        ) from error


def _is_valid_name(name: str) -> bool:
    return name not in RESERVED_TEMPLATE_NAMES and paths.is_safe_folder_name(name)


def _entry_names(folder: Path) -> set[str]:
    return {entry.name for entry in _list_folder(folder)}


def _read_manifest(folder: Path, folder_resolved: Path) -> dict[str, object] | None:
    manifest_path = folder / "template.json"
    if not manifest_path.is_file():
        return None
    if not manifest_path.resolve().is_relative_to(folder_resolved):
        return None
    try:
        # utf-8-sig also accepts files that an editor saved with a byte-order mark.
        data = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _parse_version(value: object) -> tuple[int, ...] | None:
    if not isinstance(value, str) or not value:
        return None
    parts = value.split(".")
    numbers: list[int] = []
    for part in parts:
        if not part or not part.isascii() or not part.isdigit():
            return None
        numbers.append(int(part))
    return tuple(numbers)


def _version_is_higher(required: tuple[int, ...], current: tuple[int, ...]) -> bool:
    length = max(len(required), len(current))
    padded_required = required + (0,) * (length - len(required))
    padded_current = current + (0,) * (length - len(current))
    return padded_required > padded_current
