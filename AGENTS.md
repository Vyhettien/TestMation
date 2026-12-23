# AGENTS.md — TestMation Repository

Repository-level guide for coding agents (Claude Code, Antigravity/`agy`, Cursor, Codex, ...) working in **TestMation**.

TestMation converts existing exam sources (PDFs, scans, photos, Word documents) into standardized **OLM** and **Azota** `.docx` files with native Word equations (OMML), figures, worked solutions, and offline HTML test pages.

> **Working on a plugin?** Read `plugins/<plugin-name>/AGENTS.md` before making changes inside `plugins/`. Each plugin maintains its own detailed architecture, file map, and coding rules.

## Root Directory & Files

| Path | Purpose | Edit Policy |
|---|---|---|
| `.claude-plugin/marketplace.json` | Claude Code marketplace manifest pointing to `./plugins/*`. | Edit only when adding/updating marketplace entries. |
| `plugins/` | AI coding agent plugins. Currently contains `plugins/testmation/` (see [`plugins/testmation/AGENTS.md`](plugins/testmation/AGENTS.md)). | Active development (follow each plugin's `AGENTS.md`). |
| `agent-template/` | Official exam templates fetched by `/tm-template`, text and images only. Each platform folder (`olm/`, `azota/`) holds `template.json`, `platform.md`, `sample.md` and `exams/` named `<platform>_<exam id>.md` (`olm_mixed.md`, `olm_mixed_en.md`, `olm_hsa.md`, `olm_vact.md`; `azota_*` likewise). | Edit only for template tasks. After any change, regenerate the SHA-256 index `plugins/testmation/config/official_templates.json` with `plugins/testmation/dev-tests/dev/official_index.py` (`plugins/testmation/dev-tests/tests/test_official.py` fails when it is stale). |
| `cloud-template/` | Legacy standalone web-chat prompts (`Azota/`, `OLM/`: regular VI/EN, `_HSA`, `_VACT`). Frozen; no longer updated alongside the plugin. | **Read-only. Never edit.** |
| `dev-tests/` | Project test suite (`tests/`: root READMEs and the official templates in `agent-template/`), evaluation exams (`evals/`: source PDF and Word of every reference exam, including HSA/VACT and the finished `reference/` exams), marketing pictures with their `.vectorcraft` sources (`marketing/`), the sources of the README pictures (`image/`), and local scratch folders. Each of `evals/`, `marketing/`, `image/` has a README. The plugin's own tests and maintainer scripts live in `plugins/testmation/dev-tests/`. Both are local only: gitignored, never pushed to GitHub. | Project tests live in `dev-tests/tests/`; run them from `plugins/testmation/` (see Repository Rules). |
| `test-exams/` | Sample exams for trying out the tool: the 2025 GDPT reference exams in `.pdf/` and `.docx/` (12 subjects plus a combined `Tong_Hop_*` exam). | Test material; edit only when a task targets evaluations. |
| `tutorial/` | Illustrated Vietnamese user guides (`HuongDan_Azota.*`, `HuongDan_OLM.*` as `.md`, `.docx`, `.pdf`; screenshots in `img/`). | Edit only for documentation tasks; keep the `.md`, `.docx` and `.pdf` of a guide in sync. |
| `img/` | Repository logos and branding assets (`.svg` + `.png`), plus README step illustrations in `img/README/vi/` and `img/README/en/`. | Static assets. Keep the `vi/` and `en/` illustration sets matched file for file. `plugins/testmation/img/` is a copy for the plugin README: update both together. |
| `testywhere-themes/` | Reference Testywhere theme packs (copy of `plugins/testmation/testywhere/themes/default/`). | Edit when publishing or updating standalone Testywhere theme packs. |
| `vercel/` | Multi-page static TestMation website (`index.html`, `features.html`, `guide.html`, `supportme.html`, `vercel.json`) styled with the Dashboard palette and bundled OFL fonts. | Edit only for web deployment tasks. |
| `README.md`, `README_en.md` | Root overview documentation (Vietnamese default and English): Way A (`cloud-template/`), Way B (plugin), project structure, licenses. | Keep both languages in strict section parity (each links its own `img/README/<lang>/` images); preserve the required `cloud-template/` freeze notice. |
| `LICENSE` | GNU AGPLv3 license for the whole repository. Fonts in the Testywhere themes (`plugins/testmation/testywhere/themes/`) are under SIL OFL 1.1 instead, with an `OFL.txt` in each `fonts/` folder. | Do not modify. Keep each font's `OFL.txt` next to it. |
| `.gitignore` | Git ignore rules: `__pycache__/`, `.venv/`, `dev-tests/` (root and `plugins/testmation/dev-tests/`), runtime settings (`plugins/testmation/config/tm_settings.json`, `config/template/*/`), loaded templates under `plugins/testmation/template-to-test/` (only `.gitkeep` is tracked), `*.zip`, the dashboard launcher `plugins/testmation/dashboard/TestMationDashboard.exe` and its fallback `TestMationDashboard.lnk` (built on each machine) and signing keys (`*.pfx`), and agent scratch files (`BRIEF.md`, `FINDINGS.md`, `REVIEW.md`, `STATUS.md` in any folder). | Edit only when repo-wide ignore rules change. Never name a tracked file after a scratch file. |
| `.gitattributes` | Marks binary files (`*.exe`, `*.ico`, images, PDF, Word, fonts) so git never converts their line endings. | Add a line when a new binary file type is committed. |

## Repository Rules

- **Language:** Write all code, comments, technical docs, and commit messages in **English**.
- **Branches:**
  - Task branches: `claude/<task>` (Claude Code) or `agy/<task>` (Antigravity worktree), cut from `main` and merged back into it.
  - Never commit directly to `main`.
- **Tests:** Two local suites, both run from `plugins/testmation/` in its uv environment. Plugin suite: `uv run pytest` (its `pyproject.toml` points pytest at `dev-tests/tests`); single file: `uv run pytest dev-tests/tests/test_<area>.py`. Project suite: `uv run pytest ../../dev-tests/tests`.
- **Commits:** Small, focused commits using conventional prefixes (`feat:`, `fix:`, `chore:`, `test:`, `docs:`). All tests must pass before committing.
- **Never commit:** `.venv/`, `__pycache__/`, build outputs, large binaries, `*.zip`, runtime config (`tm_settings.json`, `config/template/<name>/`), loaded templates under `template-to-test/`, or agent scratch files (`BRIEF.md`, `FINDINGS.md`, `REVIEW.md`, `STATUS.md`). `.gitignore` covers all of these except build outputs and large binaries, so check `git status` before staging.
- **Line endings:** Windows checkouts may use `core.autocrlf=true`; always normalize `\r\n` to `\n` before hashing or comparing repository text content.
