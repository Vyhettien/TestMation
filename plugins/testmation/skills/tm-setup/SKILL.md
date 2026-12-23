---
name: tm-setup
description: Install or repair what TestMation needs on this machine (uv, the Python environment, Matplotlib, TinyTeX, ffmpeg) - check first, ask, then install. Use for "cài đặt TestMation", "set up TestMation", when a session reminder says setup is not done, when tm.py ends with exit code 3, exit code 9009 or "Python was not found", to add one optional tool later, or to clean up environments of old plugin versions.
argument-hint: '<optional: "cài thêm TinyTeX" | "cài thêm ffmpeg">'
---

# tm-setup: install TestMation

This skill checks the machine, tells the user what is already there and what would be
installed, asks once, and installs only after the user agrees. It never installs
anything before that. Talk to the user in the language they write in, in plain words.

The plugin folder is the folder two levels above this skill's own folder; it contains
`tm.py`. Below, `<plugin folder>` means its full path, written with forward slashes `/`
and kept inside double quotes. `<data folder>` is the folder named by the environment
variable `TESTMATION_HOME`, or `~/.testmation` when it is not set.

## 1. Check the machine

Run:

```
python "<plugin folder>/tm.py" setup --json
```

- Exit code 0: read the JSON report and go to section 2.
- Exit code 9009, the message "Python was not found", no `python` command at all, or
  exit code 3 with a message that Python 3.11 or newer is needed: the machine has no
  usable Python. Go to section 5.
- Any other exit code: show the message to the user and stop.

The report is a JSON object (it writes nothing on the machine):

| Field | Meaning |
|---|---|
| `mode` | `"ready"`: set up for this plugin version; `"update"`: set up before, but this plugin version needs a new package list (the short version); `"full"`: not set up yet |
| `tools` | what the machine already has: for each of `python`, `uv`, `pandoc`, `tex`, `docx_viewer`, `ffmpeg`, whether it was `found`, its `path` and `version`. Not found and not in `plan`: not installed now (ffmpeg, or a Word viewer, which the plugin never installs) |
| `plan` | what `setup install` would do, one step per item (`uv`, `core`, `figures`, `tex`), with the folder (`target`) or the `packages` |
| `declined` | optional items the user said no to before |
| `other_environments` | Python environments of other plugin versions in `<data folder>/venv` |

## 2. Ask once, then install

1. `mode` is `"ready"`: tell the user in one or two lines that
   TestMation is ready and what it found. Go to step 6.
2. Otherwise show the user a short table: what is already here, and what will be
   installed, with the folder each item goes to. Say which items are optional
   (Matplotlib for plots, TinyTeX for TikZ figures) and that nothing else on the machine
   is changed: everything goes into the folders the report shows (`<data folder>`, or for TinyTeX
   a private folder in ProgramData when that path has accented letters), and PATH is not edited.
3. `mode` is `"update"`: this plugin version uses a new package list. This is the short
   version: list only the packages it will download and ask one question. Do not repeat
   the full machine check.
4. Ask one question, for example: "Cài tất cả, cài nhưng bỏ <mục không bắt buộc>, hay để
   sau?" Then:
   - Yes to everything: `python "<plugin folder>/tm.py" setup install`
   - Yes without some optional items: add `--skip figures` and/or `--skip tex`.
   - "Để sau", "không", "not now" or any other no: `python "<plugin folder>/tm.py" setup decline`.
     Tell the user that TestMation commands stay unavailable until they agree, and that
     you will ask again the next time they use TestMation.
   - The user ignores the question and asks something else: write nothing. Say that this
     request needs TestMation to be set up first, and ask again next time.
5. `setup install` can take several minutes (downloads). When it ends:
   - Exit code 0: tell the user setup is done, and which optional items were left out.
   - Exit code 1: show the message. If it says a file cannot be written
     ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
     agents run commands in a sandbox that cannot write to `<data folder>`. Ask the user
     to allow the command to run outside the sandbox, then run it again. Never work
     around the block. For network errors, offer to try again later.
6. Templates: right after a successful install (not when setup was already done), ask
   whether to load an exam template now (OLM, Azota). If yes, follow the `tm-template`
   skill of this plugin; if you cannot load that skill, read
   `<plugin folder>/skills/tm-template/SKILL.md` and follow it. This skill never copies
   templates itself.
7. Environments of other plugin versions: if the report lists some, say that another
   install on this machine (for example in another agent) may still use them, and ask
   before deleting. Delete only the codes the user agrees to:
   `python "<plugin folder>/tm.py" setup remove-env <code> ...`
8. Then go back to what the user asked for in the first place, whatever the answers
   were.

## 3. Install one item later

Another TestMation skill may need an item the user left out. Ask the user one question
naming the item and its size, then run one of:

| Needed for | Command |
|---|---|
| TikZ, PGFPlots, tkz-tab figures (TinyTeX, about 70 MB to download, 310 MB on disk) | `python "<plugin folder>/tm.py" setup install --only tex` |
| Matplotlib plots | `python "<plugin folder>/tm.py" setup install --only figures` |
| `.mp4` animations (ffmpeg, about 40 MB) | `python "<plugin folder>/tm.py" setup install --only ffmpeg` |

If the user says no, the other skill continues without that item and notes it in its
report.

## 4. Rules

- Never install, download or delete anything before the user agrees in this session.
- Never edit PATH, the registry or other programs' settings, except in section 5 and
  only with the user's consent.
- Never edit `setup.json` yourself; only `tm.py setup` (or the hook script in section 5)
  writes it.
- Do not install a Word viewer; Word or LibreOffice is only needed to look at pages.

## 5. No usable Python on the machine

`tm.py` needs Python 3.11 or newer. Without it, set up uv and Python first, all inside
`<data folder>`. Use PowerShell (in another shell, run each line through
`powershell -NoProfile -Command "..."`).

1. Look for uv: `uv --version`, then `& "<data folder>/bin/uv.exe" --version`.
2. Also look for a Python that an earlier run of this section installed:
   `& "<data folder>/bin/python.exe" --version`. If it works, use
   `"<data folder>/bin/python.exe"` in place of `python` for the rest of this session,
   go back to section 1, and offer step 5 below.
3. Ask the user one question: TestMation needs uv and Python; both go into
   `<data folder>` (about 50 MB to download). If they say no, record it and stop:
   `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<plugin folder>/hooks/session-start.ps1" -Decline`
4. If they agree, run (skip the first line if uv is already there):

   ```
   $env:UV_INSTALL_DIR = "<data folder>/bin"; $env:UV_NO_MODIFY_PATH = "1"; irm https://astral.sh/uv/0.13.10/install.ps1 | iex
   $env:UV_PYTHON_INSTALL_DIR = "<data folder>/python"; $env:UV_PYTHON_BIN_DIR = "<data folder>/bin"; & "<data folder>/bin/uv.exe" python install 3.13 --default
   ```

   Then use `"<data folder>/bin/python.exe"` in place of `python` for the rest of this
   session and go back to section 1.
5. Other TestMation skills call `python`. So that they work in the next sessions, ask
   whether to add `<data folder>/bin` to the user's PATH. Only if the user agrees:

   ```
   $bin = "<data folder>/bin"; $old = [Environment]::GetEnvironmentVariable("Path", "User"); if (($old -split ";") -notcontains $bin) { [Environment]::SetEnvironmentVariable("Path", "$old;$bin", "User") }
   ```

   Tell the user that new sessions of the agent will find `python`. If they say no, this
   section runs again in a later session and step 2 finds the Python already installed.
