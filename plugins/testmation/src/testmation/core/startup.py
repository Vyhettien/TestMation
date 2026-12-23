"""The startup step that reconciles AgentTemplate/ with the shared template store.

cli.py runs `reconcile_templates` before every command except `setup`, right after the
settings step. For every template and Word reference document that
templates/manifest.json records, this install's copy in AgentTemplate/ must match the
recorded hashes:

- a missing or changed copy is copied again from the store; a damaged store copy is
  repaired from a copy here that still matches; a copy that failed half way is simply
  copied again at the next command;
- a template whose `format` or `min_plugin` does not suit this plugin version stays in
  the store, is not copied here, and is reported; if it is the active template, the
  `platform` setting is emptied;
- a folder or file that manifest.json does not record is not used and not copied, and is
  reported, unless it is exactly a template or Word file that another install removed
  (manifest.json keeps their hashes): then it is cleaned up, so a removal in one install
  takes effect in the others;
- staging and set-aside copies left by an interrupted command are removed, and a store
  copy set aside by an interrupted `--replace` is put back when it is the recorded one;
- a link or junction in place of AgentTemplate/, AgentTemplate/word/ or the store's word/
  is removed (never what it points to) and a real folder is filled again.

The step is cheap when nothing changed: copies keep the modification time recorded in
manifest.json, so sizes and times are compared and no file is read. It never stops the
command: every problem is reported on stderr through the message catalog, and the
command runs. Only the `template` command writes manifest.json; this step never does.
"""

from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path

from testmation.templates import template_intake, template_lookup, template_store
from testmation.i18n import message

GITKEEP = ".gitkeep"
# Temporary files of template_store.write_manifest: `.manifest.json.<random>.tmp`.
_MANIFEST_TEMP_PREFIX = f".{template_store.MANIFEST_FILENAME}."
_MANIFEST_TEMP_SUFFIX = ".tmp"


def reconcile_templates(_args: argparse.Namespace | None) -> None:
    """Startup step (cli.STARTUP_STEPS); always lets the command run."""
    try:
        _reconcile()
    except template_store.StoreError as error:
        _report(message("startup.not_checked", problem=error.message))
    except OSError as error:
        problem = template_store.io_error(error.filename or "", error).message
        _report(message("startup.not_checked", problem=problem))


def _report(text: str) -> None:
    print(text, file=sys.stderr)


def _reconcile() -> None:
    agent_root = template_lookup.template_root()
    store_root = template_store.store_root()
    # Nothing was ever loaded and nothing stray sits here: the common case of a new install.
    if not store_root.exists() and not _is_link(agent_root):
        if all(_is_ignored(name) for name in _names_or_report(agent_root) or []):
            return
    with template_store.locked():
        manifest = template_store.read_manifest()
        agent_word = agent_root / template_store.WORD_DIRNAME
        for folder in (agent_root, agent_word, store_root / template_store.WORD_DIRNAME):
            _replace_link(folder)
        _Reconciler(manifest, agent_root, _names_or_report(agent_root), store_root).run()


def _is_link(path: Path) -> bool:
    try:
        return template_store.is_link(os.lstat(path))
    except (FileNotFoundError, NotADirectoryError):
        return False


def _replace_link(folder: Path) -> None:
    """A link or junction in place of a folder the plugin owns is not a folder it made:
    the link itself is removed (never what it points to), and the checks below fill a
    real folder again from the store."""
    if not _is_link(folder):
        return
    try:
        template_store.remove_path(folder)
    except OSError as error:
        _report(template_store.io_error(folder, error).message)
        return
    _report(message("startup.linked_folder", path=str(folder)))


def _names_or_report(folder: Path) -> list[str] | None:
    """The entry names of `folder`; [] when it does not exist; None (reported) when it
    cannot be read (permissions, a lost network drive)."""
    try:
        with os.scandir(folder) as entries:
            return sorted(entry.name for entry in entries)
    except (FileNotFoundError, NotADirectoryError):
        return []
    except OSError as error:
        reason = error.strerror or str(error)
        _report(message("template.error.folder_unreadable", path=str(folder), reason=reason))
        return None


def _is_ignored(name: str) -> bool:
    """.gitkeep and files the operating system adds on its own are never reported."""
    return name == GITKEEP or name.casefold() in template_intake.JUNK_FILES


def _is_junk_path(relative: str) -> bool:
    """True for a system file (template_intake.JUNK_FILES) or anything in a junk folder."""
    parts = [part.casefold() for part in relative.split("/")]
    return parts[-1] in template_intake.JUNK_FILES or any(part in template_intake.JUNK_FOLDERS for part in parts[:-1])


def _is_manifest_temp(name: str) -> bool:
    return name.startswith(_MANIFEST_TEMP_PREFIX) and name.endswith(_MANIFEST_TEMP_SUFFIX)


class _Reconciler:
    """One pass over the manifest, AgentTemplate/ and the store, under the data-folder lock."""

    def __init__(self, manifest: dict, agent_root: Path, agent_names: list[str] | None, store_root: Path) -> None:
        self.manifest = manifest
        self.agent_root = agent_root
        self.agent_names = agent_names  # None: AgentTemplate/ cannot be read (already reported)
        self.store_root = store_root
        self.agent_word = agent_root / template_store.WORD_DIRNAME
        self.store_word = store_root / template_store.WORD_DIRNAME
        self._platform: object = None

    def run(self) -> None:
        store_names = _names_or_report(self.store_root)
        store_word_names = _names_or_report(self.store_word)
        agent_word_names = _names_or_report(self.agent_word) if self.agent_names is not None else None

        # Leftovers first: putting back a set-aside store copy lets the checks below use it.
        self._clean_leftovers(self.store_root, store_names)
        self._clean_leftovers(self.store_word, store_word_names)
        self._clean_leftovers(self.agent_root, self.agent_names)
        self._clean_leftovers(self.agent_word, agent_word_names)

        for name in sorted(self.manifest["templates"]):
            self._guarded(name, self._sync_template, name, self.manifest["templates"][name])
        for name in sorted(self.manifest["word"]):
            self._guarded(name, self._sync_word, name, self.manifest["word"][name])

        # Listed again: the steps above added and removed entries.
        if self.agent_names is not None:
            self._sweep_templates(self.agent_root, _names_or_report(self.agent_root))
            self._sweep_word(self.agent_word, _names_or_report(self.agent_word))
        if store_names is not None:
            self._sweep_templates(self.store_root, _names_or_report(self.store_root))
        if store_word_names is not None:
            self._sweep_word(self.store_word, _names_or_report(self.store_word))

    def _guarded(self, name: str, action, *args: object) -> None:
        """Run one repair; a failure is reported and the next command tries again."""
        try:
            action(*args)
        except template_store.StoreError as error:
            _report(message("startup.repair_failed", name=name, problem=error.message))
        except OSError as error:
            problem = template_store.io_error(error.filename or "", error).message
            _report(message("startup.repair_failed", name=name, problem=problem))

    def _active_platform(self) -> object:
        if self._platform is None:
            self._platform = template_store.setting("platform")
        return self._platform

    # --- leftovers of interrupted commands ---

    def _clean_leftovers(self, folder: Path, names: list[str] | None) -> None:
        for name in names or []:
            if not (template_store.is_leftover(name) or (folder == self.store_root and _is_manifest_temp(name))):
                continue
            path = folder / name
            owner = template_store.set_aside_owner(name)
            try:
                if owner is None or not template_store.is_safe_part(owner):
                    template_store.remove_path(path)
                elif not os.path.lexists(folder / owner):
                    # A replace stopped between its two renames: the old copy goes back. If it
                    # does not match manifest.json, the checks below treat it like any copy.
                    os.rename(path, folder / owner)
                elif self._matches_record(folder, owner, path) and not self._matches_record(folder, owner, folder / owner):
                    # A replace stopped after its swap, before manifest.json recorded the new
                    # copy: the set-aside copy is the recorded one, so it goes back.
                    template_store.retire(folder / owner)
                    os.rename(path, folder / owner)
                else:
                    template_store.remove_path(path)
            except OSError as error:
                _report(template_store.io_error(path, error).message)

    def _matches_record(self, folder: Path, owner: str, path: Path) -> bool:
        """True if `path` holds what manifest.json records for `owner` in `folder`."""
        if folder in (self.store_word, self.agent_word):
            if not owner.endswith(template_store.WORD_SUFFIX):
                return False
            entry = self.manifest["word"].get(owner[: -len(template_store.WORD_SUFFIX)])
            return entry is not None and template_store.file_matches(path, entry)
        entry = self.manifest["templates"].get(owner)
        return entry is not None and template_store.tree_matches(path, entry["files"])

    # --- what manifest.json records ---

    def _sync_template(self, name: str, entry: dict) -> None:
        agent_dir = self.agent_root / name
        store_dir = self.store_root / name
        problem = template_store.entry_problem(name, entry)
        if problem is not None:
            _report(message("startup.incompatible", problem=problem, path=str(store_dir)))
            if self._active_platform() == name:
                template_store.write_setting("platform", "")
                self._platform = ""
                _report(message("startup.platform_cleared", name=name))
            return
        files = entry["files"]
        store_ok = template_store.tree_matches(store_dir, files)
        agent_ok = template_store.tree_matches(agent_dir, files)
        if store_ok and agent_ok:
            return
        if store_ok:
            template_store.install_tree(store_dir, agent_dir, files)
            _report(message("startup.restored", name=name, path=str(agent_dir)))
        elif agent_ok:
            template_store.install_tree(agent_dir, store_dir, files)
            _report(message("startup.store_repaired", name=name, path=str(store_dir)))
        else:
            _report(message("startup.lost", name=name, agent=str(agent_dir), store=str(store_dir)))

    def _sync_word(self, name: str, entry: dict) -> None:
        file_name = f"{name}{template_store.WORD_SUFFIX}"
        agent_file = self.agent_word / file_name
        store_file = self.store_word / file_name
        store_ok = template_store.file_matches(store_file, entry)
        agent_ok = template_store.file_matches(agent_file, entry)
        if store_ok and agent_ok:
            return
        if store_ok:
            template_store.install_file(store_file, agent_file, entry["sha256"])
            _report(message("startup.word_restored", name=name, path=str(agent_file)))
        elif agent_ok:
            template_store.install_file(agent_file, store_file, entry["sha256"])
            _report(message("startup.word_store_repaired", name=name, path=str(store_file)))
        else:
            _report(message("startup.word_lost", name=name, agent=str(agent_file), store=str(store_file)))

    # --- what manifest.json does not record ---

    def _sweep_templates(self, root: Path, names: list[str] | None) -> None:
        for name in names or []:
            if name == template_store.WORD_DIRNAME or _is_ignored(name) or template_store.is_leftover(name):
                continue
            if root == self.store_root and (name == template_store.MANIFEST_FILENAME or _is_manifest_temp(name)):
                continue
            if name in self.manifest["templates"]:
                continue
            path = root / name
            self._guarded(name, self._unrecorded, path, name, self.manifest["removed"], self._tree_digest)

    def _sweep_word(self, folder: Path, names: list[str] | None) -> None:
        for file_name in names or []:
            if _is_ignored(file_name) or template_store.is_leftover(file_name):
                continue
            name = file_name[: -len(template_store.WORD_SUFFIX)] if file_name.endswith(template_store.WORD_SUFFIX) else ""
            if name in self.manifest["word"]:
                continue
            path = folder / file_name
            self._guarded(name or file_name, self._unrecorded, path, name, self.manifest["removed_word"], self._file_digest)

    def _unrecorded(self, path: Path, name: str, removed: dict, digest_of) -> None:
        """A folder or file manifest.json does not record: cleaned up when it is exactly what
        another install removed, otherwise not used and reported."""
        digests = removed.get(name) if name else None
        if not digests:
            _report(message("startup.unknown", path=str(path)))
            return
        if digest_of(path) in digests:
            template_store.retire(path)
            _report(message("startup.removed_cleaned", name=name, path=str(path)))
        else:
            _report(message("startup.removed_changed", name=name, path=str(path)))

    @staticmethod
    def _tree_digest(path: Path) -> str | None:
        """The digest of a folder; None for a link, a file, or a folder holding a link."""
        if not _is_plain(path, stat.S_ISDIR):
            return None
        try:
            files = template_store.describe_tree(path)
        except template_store.StoreError:  # a link inside: never what the plugin wrote
            return None
        # Files the operating system adds on its own (desktop.ini, Thumbs.db) are not edits.
        kept = {relative: record for relative, record in files.items() if not _is_junk_path(relative)}
        return template_store.tree_digest(kept)

    @staticmethod
    def _file_digest(path: Path) -> str | None:
        if not _is_plain(path, stat.S_ISREG):
            return None
        return template_store.file_sha256(path)


def _is_plain(path: Path, kind) -> bool:
    """True if `path` is of `kind` (stat.S_ISDIR or stat.S_ISREG) and not a link."""
    status = os.lstat(path)
    return kind(status.st_mode) and not template_store.is_link(status)
