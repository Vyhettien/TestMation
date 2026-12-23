---
name: tm-testywhere
description: Make a Testywhere page - one offline .html file where students take an exam on a phone or a computer, in test or practice mode - from an exam .md made by TestMation. Also sets the page theme, the page language and the size of random sub-exams. Use for "tạo trang làm bài từ file này", "làm trang thi offline cho học sinh", "make an offline test page from this exam". tm-create uses it when an exam needs a Testywhere page.
argument-hint: '<exam .md path or options, e.g. "tạo trang làm bài offline từ đề này">'
---

# tm-testywhere: an offline test page from an exam `.md`

This skill makes a Testywhere page: one `.html` file that holds the whole exam, its images
(a `.gif` moves), its formulas and the chosen look. Students open it in any browser, with no
network and no server, and do the exam in test mode (timed, graded when they submit) or
practice mode (each answer checked at once). They can save their result as a page of its own.
The page is made by a command from the exam's `.md` file; nothing is loaded or exported in the
page itself. The skill works alone, in any folder. `tm-create` follows it when an exam needs a
Testywhere page.

Talk to the user in the language they write in.

## 1. Find the plugin and check that it is set up

1. The plugin folder is the folder two levels above this skill's own folder; it contains
   `tm.py`. Below, `<plugin folder>` means its full path, written with forward slashes `/`
   and kept inside double quotes.
2. Always run this first, before any other command:

   ```
   python "<plugin folder>/tm.py" config get language
   ```

3. Read the result:
   - Exit code 0: the plugin is ready. Continue with section 2.
   - Exit code 3, exit code 9009, the message "Python was not found", or no `python`
     command at all: TestMation is not set up on this machine yet. Follow the `tm-setup`
     skill of this plugin. If you cannot load that skill, read
     `<plugin folder>/skills/tm-setup/SKILL.md` and follow it. When setup is finished,
     come back here and do what the user asked.
   - Any other exit code: show the message to the user and stop.

The page is made by `python "<plugin folder>/tm.py" testywhere build ...`. Before you use a
command for the first time, read its `--help`
(`python "<plugin folder>/tm.py" testywhere build --help`). Never guess an option.

## 2. Which file the page is made from

The page is made from an exam `.md` file that the plugin wrote (with `tm-create`, `convert`,
`sync` or `testywhere export`), in the OLM or the Azota syntax.

- **The user gives a `.md` file** ("tạo trang làm bài từ file này"): use it, wherever it is.
  It does not have to be inside an exam folder.
- **The user names an exam** (a folder with `.testmation/project.json`): use the exam's `.md`
  file. If the exam has two (an OLM and an Azota set), make the page from the one the user
  names, else from the main set: the `.md` of the platform recorded as `platform` in the
  exam's `.testmation/project.json`. The platform is a part of the file name, for example
  `_OLM_` in `Toan_OLM_GiuaKy1_12.md` and `_Azota_` in `Toan_Azota_GiuaKy1_12.md`. If several
  `.md` files of that platform remain, ask the user which one.
- **The user gives a `.docx` file**: if a `.md` of the same name lies next to it, use that
  `.md`. A `.docx` alone (made by the web version of TestMation) is not supported yet: tell
  the user and ask for the `.md`.

The platform (OLM or Azota) is found by the command: from the exam folder, from the record
`build` left, or from the file itself. Add `--platform olm` or `--platform azota` only when
the command says it cannot tell (section 8).

## 3. Where the page goes

- In an exam folder the page goes to `<exam>/testywhere/<name>.html`.
- Outside an exam folder it goes next to the `.md`: `<name>.md` gives `<name>.html` in the
  same folder. Never create `testywhere/`, `media/` or `report.md` there.
- `--out` puts it elsewhere: a folder, or a path ending in `.html`. Use it only when the user
  names a place.

Running the command again replaces the page it made before. It never replaces another `.html`
file of the same name: then it stops and says so (section 8).

## 4. Choose the look: a theme

The look of the page (colours, light and dark scheme, background picture, logo, icons,
fonts, sounds, the score marks of the result pictures, the words on the page) comes from a
theme chosen when the page is made. The page has no button to change it.

1. Without `--theme` the command uses the theme of the setting `testywhere.theme` (`default`
   until the user changes it).
2. For one page only, add `--theme <name>`:

   ```
   python "<plugin folder>/tm.py" testywhere build "<folder>/<name>.md" --theme the_world
   ```

3. When the user wants that theme for every page from now on, store it:
   `python "<plugin folder>/tm.py" config set testywhere.theme the_world`.
4. `python "<plugin folder>/tm.py" theme list` lists the themes on this machine and says which
   ones have a dark scheme. The page shows its light/dark button only when the theme has a
   dark scheme; with a light-only theme the page stays light and has no such button.
5. To install a theme the user has (a folder or a `.zip`), or to make a new one, follow the
   `tm-testywhere-theme` skill; if you cannot load it, read
   `<plugin folder>/skills/tm-testywhere-theme/SKILL.md`. Then come back and make the page.

If the command prints notes about the theme ("Ghi chú về theme"), tell the user what
they say; the page is made all the same.

The page's buttons and messages are in Vietnamese. When the user wants them in English (an
English exam, for example), add `--language en` for one page, or store it for every page:
`python "<plugin folder>/tm.py" config set testywhere.language en`. The exam text itself is never
translated.

## 5. The question counts of a sub-exam

When the user gives question counts for a random sub-exam, read
`<plugin folder>/skills/tm-testywhere/sub-exam.md` and follow it before section 6. Without counts,
each student chooses them on the page.

## 6. Make the page

1. Run:

   ```
   python "<plugin folder>/tm.py" testywhere build "<folder>/<name>.md"
   ```

   with `--theme <name>` or `--out <place>` when sections 3 and 4 ask for them. Making the
   page converts every question with Pandoc and puts every image in the page: allow the
   command up to a few minutes for a long exam with many images.
2. Exit code 0: the command prints the path of the page, the platform and the theme
   ("Đã tạo trang Testywhere: ..."). Go to section 9.
3. Any other exit code: section 8.

## 7. Change a page that already exists

When the user wants a page changed, read `<plugin folder>/skills/tm-testywhere/change-page.md`.

## 8. When the command stops

No page is written. Read `<plugin folder>/skills/tm-testywhere/troubleshooting.md` and
follow it for the exit code the command gave.

## 9. Finish

- If `tm-create` sent you here, go back to it.
- Otherwise tell the user:
  - the path of the page, and the theme it uses;
  - that it opens in any browser on a phone or a computer, with no network, and can be sent
    to students as one file;
  - that it has test mode and practice mode, a random sub-exam, and a button that saves the
    result as a page ("Lưu kết quả");
  - that the page holds the answers and solutions: anyone who gets the file can read them.

## 10. Sample job

For a worked run, read `<plugin folder>/skills/tm-testywhere/example.md`.

## 11. Where the other rules are

Files in `<plugin folder>/skills/tm-testywhere/`, each read only when its case comes up:

| Read | For |
|---|---|
| `sub-exam.md` | Fixed question counts of a random sub-exam (`testywhere.subexam`) |
| `change-page.md` | Another theme or a changed exam for a page; a page whose `.md` is lost |
| `troubleshooting.md` | What to do for each exit code of `testywhere build` |
| `example.md` | A sample job, from the user's words to the page |

## Rules

- The page is always made by `testywhere build`, never written or edited by hand, and never
  from a `.docx` alone: the command is what checks the exam, embeds the images and the theme,
  and keeps the page working offline.
- Make the page from the file the user named; never change the `.md` to make the command pass.
- Never change or delete a `.html` file the plugin did not make.
- If a `tm.py` command says it cannot write a file
  ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
  agents run commands in a sandbox that cannot write to `~/.testmation/`, the plugin
  folder or the output folder. Ask the user to allow the command to run outside the
  sandbox, then run it again. Never work around the block.
