# AGENTS.md — `testmation` Plugin

Detailed guide for coding agents working in `plugins/testmation/` (part of the **TestMation** repository; read the root [`../../AGENTS.md`](../../AGENTS.md) first for repo-wide rules).

## 1. How the Plugin Works

`testmation` is a Windows-first (v.0.12.23) plugin for **Claude Code** and **Antigravity** (`agy`). Users interact in natural language; agent skills orchestrate CLI commands through a zero-dependency launcher:

1. **Host Discovery & Session Hook:**
   - Claude Code reads `.claude-plugin/plugin.json` and `hooks/hooks.json`; Antigravity reads `.antigravity-plugin/plugin.json` and root `hooks.json`. Neither manifest overrides component paths, so both hosts auto-discover `skills/*/SKILL.md`.
   - On session start, `hooks/session-start.ps1` checks `<TESTMATION_HOME>/setup.json`. If setup has not been completed or declined, it injects a prompt telling the agent to run `tm-setup` first.
2. **Launcher (`tm.py` — stdlib only):**
   - Skills call `python "<plugin_dir>/tm.py" <command> [args]`.
   - `--version` and `setup` run directly with the host Python (before any packages exist).
   - Every other command checks `<TESTMATION_HOME>/setup.json` and verifies the isolated environment `<TESTMATION_HOME>/venv/<sha256(uv.lock)[:12]>`. If missing, `tm.py` exits with code `3` (`NOT_SET_UP`), prompting the calling skill to hand over to `tm-setup`.
   - Ready commands execute offline via `uv run --frozen --no-sync --offline --no-python-downloads` with `src/` on `PYTHONPATH` and UTF-8 stdio enforced.
3. **CLI Dispatch & Startup Reconciliation (`src/testmation/cli.py`):**
   - Before every command except `setup`, `STARTUP_STEPS` run in order:
     1. `core.settings:reconcile_settings` — syncs `config/tm_settings.json` with `<TESTMATION_HOME>/tm_settings.json` (and moves the `testywhere.pack` key of an older version to `testywhere.theme`).
     2. `testywhere.theme_migration:migrate_user_themes` — moves `<TESTMATION_HOME>/packs/` (themes of an older version) to `themes/`, never overwriting a file.
     3. `core.startup:reconcile_templates` — syncs `template-to-test/` (and `word/`) with `<TESTMATION_HOME>/templates/manifest.json`, restoring templates across plugin updates or dual Claude/Antigravity installs.
     4. `core.settings:reconcile_template_settings` — gives every loaded template its own exam-writing settings (`config/template/<name>/settings.json` ↔ `<TESTMATION_HOME>/template-settings/<name>/settings.json`) and moves per-template keys an older version left in `tm_settings.json` into each loaded template.
   - `cli.py` imports **only** the selected command's module (`register(parser)` + `run(args) -> int`) and returns an `ExitCode` (`0` OK, `1` ERROR, `2` USAGE, `3` NOT_SET_UP, `4` NO_TEMPLATE, `5` NO_TEMPLATE_CHOSEN, `6` TEMPLATE_UNAVAILABLE, `7` UNSYNCED_WORD_EDITS). Skills branch on numeric exit codes, never stderr text.
4. **Data Separation:**
   - **Plugin folder (`plugins/testmation/`):** immutable code, default config, skills, UI assets, and runtime mirrors (`config/tm_settings.json`, `config/template/<name>/settings.json`, `template-to-test/`, all gitignored).
   - **Data folder (`TESTMATION_HOME`, default `~/.testmation`):** persistent `venv/`, `python/`, `cache/`, `bin/`, `setup.json`, `tm_settings.json`, `template-settings/`, `templates/`, and installed `themes/` (a `packs/` folder of an older version is moved there at startup).
   - **Settings scope:** general keys (language, folders, `platform`, `extra_platforms`, `merge_sources`, `tex_engine`, `testywhere.*`) live in `tm_settings.json`; exam-writing keys (`settings.TEMPLATE_KEYS`) live per template. `config get|set|list` use the active template unless `--template <name>` is given.
   - **Child processes:** the dashboard sets `TESTMATION_PLUGIN_DIR` for the commands it starts, so they use the dashboard's plugin folder (`paths.plugin_dir()` honors it).
   - **User exams (`projects_root`, default `~/Documents/TestMation`):** one folder per exam containing `<exam>.md` (working source), `<exam>.docx`, `media/`, and `report.md`.

## 2. Directory & File Structure

```text
plugins/testmation/
├── .antigravity-plugin/plugin.json # Antigravity manifest (keep shared fields synced with Claude's)
├── .claude-plugin/plugin.json      # Claude Code manifest
├── hooks.json                      # Antigravity SessionStart hook entry (must stay at plugin root)
├── hooks/
│   ├── hooks.json                  # Claude Code SessionStart hook entry
│   └── session-start.ps1           # Shared Windows PowerShell startup hook script
├── setup/bootstrap-env.ps1         # Bootstrap helper for uv/Python environment provisioning
├── tm.py                           # Stdlib-only CLI launcher invoked by all skills
├── pyproject.toml                  # Package metadata & single source of plugin version
├── uv.lock                         # Locked dependency graph (hash determines venv folder name)
├── README.md                       # Bilingual user install & usage guide (VI / EN; strict section parity + language TOC)
├── config/
│   ├── tm_settings.default.json    # Default values of the general settings
│   ├── template/settings.default.json # Default values of the per-template (exam-writing) settings
│   ├── official_templates.json     # SHA-256 index for official `olm` and `azota` templates
│   ├── reference.docx              # Default Pandoc Word reference document
│   └── third_party.md              # Third-party license notices
├── template-to-test/               # Runtime mirror of loaded templates & word/*.docx (ships with .gitkeep only)
├── dev-tests/                      # Local test suite (`tests/`, `fixtures/`) and maintainer scripts (`dev/`); gitignored
├── testywhere/                     # Testywhere offline HTML template (`testywhere.html`), built-in `themes/`, `docs/`
├── dashboard/                      # Static frontend (`index.html`, `app.js`, `i18n.js`, `style.css`, `icons.js`, `favicon.svg`: the central gear of the TestMation icon) for `tm-dashboard`; `launcher/`: source of the Windows launcher `TestMationDashboard.exe` that `core/launcher.py` builds locally
├── img/                            # README logo and illustrations (a copy of the repo-root `img/`; keep both in sync)
├── skills/                         # 11 agent skills (`tm-*/SKILL.md`):
│   │                               #   tm-setup, tm-setting, tm-create, tm-doc-scan, tm-template,
│   │                               #   tm-tex-img, tm-plot, tm-animate, tm-testywhere, tm-testywhere-theme, tm-dashboard
└── src/testmation/
    ├── __init__.py / __main__.py   # Package version lookup and `python -m testmation` entry
    ├── cli.py                      # Central command registry (`COMMANDS`), `ExitCode`, `STARTUP_STEPS`
    ├── core/                       # `paths.py`, `setup.py`, `setup_state.py`, `settings.py`, `startup.py`, `machine.py`, `winsec.py`, `launcher.py`
    ├── i18n/                       # Bilingual message catalog (`__init__.py`, `en.json`, `vi.json`)
    ├── templates/                  # `template` command, store/manifest locking, intake validation, official fetcher, `reference_docx.py`
    ├── exam/                       # Exam lifecycle (`project`, `delete_project`, `intake`, `model`, `front_matter`, `math`, `build`, `docx_properties`, `check`, `convert`, `sync`, `preview`, `export_md`, `export_tex`, `batch`) + `platforms/` (`olm.py`, `azota.py`, `_common.py`)
    ├── media/                      # `figure`, `fetch_image`, `images`, `media`, `tex_img/` (TikZ/TinyTeX), `plot/` (Matplotlib), `img_animate/` (GIF/MP4)
    ├── testywhere/                 # `testywhere` HTML builder/exporter (`testywhere.py`, `testywhere_data.py`), the `theme` manager (`theme.py`) and `theme_migration.py`
    └── dashboard/                  # Local HTTP server & API (`server.py`, `dashboard_prompts.py`)
```

## 3. Commands

Run all commands from `plugins/testmation/`:

| Task | Command |
|---|---|
| Run test suite (required before every commit) | `uv run pytest` |
| Run single test file | `uv run pytest dev-tests/tests/test_<area>.py` |
| Run the project suite (root README, `agent-template/`) | `uv run pytest ../../dev-tests/tests` |
| Run CLI directly during development | `uv run testmation <command>` |
| Run CLI via agent launcher | `python tm.py <command>` |

- **Dashboard launcher:** `dashboard/TestMationDashboard.exe` is never committed (gitignored). `core/launcher.py` compiles it on the user's machine from `dashboard/launcher/` with the .NET Framework `csc`, quietly (no output; failures go to `<data folder>/logs/launcher.log`), during `setup install` and every `dashboard` command, when it is missing or older than its source. A locally built file carries no Mark of the Web, so SmartScreen never asks about it. When it cannot be built (no `csc`, a failed compile), the fallback `dashboard/TestMationDashboard.lnk` runs `pythonw tm.py dashboard --detach` instead; it is made through `Shell.Application` (Unicode paths), never `WScript.Shell` (ANSI only), and removed once the `.exe` builds. Keep `TestMationDashboard.cs` C# 5 (that `csc` is old). `dashboard/launcher/build.ps1` builds and signs a copy for maintainers only.
- **Dependencies:** Never add, remove, or upgrade packages in `pyproject.toml` or `uv.lock` unless explicitly instructed. Never run `uv lock --upgrade`. (`pypandoc_binary` bundles Pandoc; never add plain `pypandoc` alongside it.)

## 4. Coding & Maintenance Conventions

- **Python 3.11+ & Types:** Start every Python file with `from __future__ import annotations` and use type hints. Keep functions small, readable, and well-named; comments explain *why*, not *what*.
- **Stdlib Boundaries:** `tm.py` and `core/setup.py` (and `core/launcher.py`, which it calls) run before dependencies exist — they must use the Python standard library only.
- **Command Modules:** Each CLI command maps to an entry in `cli.COMMANDS` and exposes `register(parser)` and `run(args) -> int` returning `cli.ExitCode`. Import heavy libraries (`pypandoc`, `panflute`, `PIL`, `pypdfium2`, `matplotlib`) lazily **inside functions** so CLI startup stays fast.
- **Dynamic Paths:** Always call `testmation.core.paths` functions (`paths.plugin_dir()`, `paths.data_home()`, ...) at execution time — never cache them at module import time — so `pytest` fixtures can redirect them with `monkeypatch` and never touch the real `~/.testmation`.
- **Unicode & Windows Paths:** Use `pathlib.Path`, pass `encoding="utf-8"` on every text read/write, and ensure every path operation works with spaces and Vietnamese characters. Normalize `\r\n` to `\n` before hashing text from git.
- **User-Facing Text (`i18n`):** Code and comments are in English. All CLI messages shown to users go through `testmation.i18n.message()` with matching keys in both `i18n/en.json` and `i18n/vi.json`.
- **Error Handling:** Never swallow errors (`except:` or `except Exception: pass`) or mask failures with silent retries.
- **Manifests, Skills & Docs Parity:**
  - Version numbers in `pyproject.toml`, `.claude-plugin/plugin.json`, and `.antigravity-plugin/plugin.json` must always match, and shared manifest fields must stay identical.
  - Keep each `SKILL.md` to what every run of the skill needs. Parts that only some runs need (a template of the user's own, Word files, troubleshooting, redrawing, samples, the stops of a new exam, ...) live in topic files in the skill's own folder; the `## N.` heading stays in `SKILL.md` with one or two lines saying when to read which file, and the skill lists its files in a table. Each topic file starts with a `# ` title and a "Read this file when..." line. Tests read a moved section from its file.
  - Antigravity truncates `SKILL.md` bodies past 24,000 CRLF bytes; any skill exceeding that limit must include an early note before `## 1.` instructing the agent to read the full file. Keep every body well under it (the longest, `tm-create`, is about 21.5 KB).
  - Every skill except `tm-setup` must start by checking `config get language` and handing over to `tm-setup` on exit code `3`.
  - `README.md` (bilingual Vietnamese & English with a language TOC) is validated by `test_readme.py` and `test_antigravity_plugin.py` — keep section headings, skill tables, and Antigravity permission rules synchronized between both language sections.
- **Testing (TDD):**
  - Tests live in `dev-tests/tests/test_<area>.py` (local only: `dev-tests/` is gitignored); maintainer scripts in `dev-tests/dev/`. Write the failing test first, then the implementation.
  - Tests must run offline (no external network calls; use a local test HTTP server when needed).
  - Because `.gitignore` excludes `*.zip`, build any test `.zip` archive dynamically at test runtime.

## Dashboard Desktop Shortcut

- `python tm.py dashboard --shortcut` creates `TestMation Dashboard.lnk` on the real Windows Desktop (handles OneDrive redirection; `TESTMATION_DESKTOP_DIR` overrides in tests); `--remove-shortcut` removes it.
- Dashboard System tab also exposes `POST /api/dashboard/shortcut`.
