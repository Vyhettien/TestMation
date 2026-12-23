---
name: tm-testywhere-theme
description: Manage the themes of the Testywhere page - list them, make one from the default theme, change its colors, dark scheme, fonts, pictures, icons, sounds and text, then check, install or remove it. Use for any request about how the page looks, for example "làm một chủ đề màu xanh lá, có nền tối", "tạo gói giao diện mới cho trang làm bài", "cài theme này", "make a dark blue theme". Needs no exam template.
argument-hint: '<theme request, e.g. "tạo theme xanh dương có nền tối">'
---

# tm-testywhere-theme: themes of the Testywhere page

A theme changes the colors, fonts, background picture, pictures, icons, sounds and interface
text of the Testywhere page. The theme is put inside the `.html` file when the page is built and is
the page's own look; on top of it, a student can add theme `.zip` files in the page's **Gói giao
diện** window, kept in their browser for every Testywhere page. This skill works in any folder, inside or outside an exam folder, and needs no exam template.
It uses only the `theme` command.

The full format of a theme, with every key, file name and limit, is in
`<plugin folder>/testywhere/docs/themes.md`. Read the part you need before you edit a theme; this skill says
how to work, not every key.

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
   - Exit code 0: the plugin is ready. Continue with the section the request needs.
   - Exit code 3, exit code 9009, the message "Python was not found", or no `python`
     command at all: TestMation is not set up on this machine yet. Follow the `tm-setup`
     skill of this plugin. If you cannot load that skill, read
     `<plugin folder>/skills/tm-setup/SKILL.md` and follow it. When setup is finished,
     come back here and do what the user asked.
   - Any other exit code: show the message to the user and stop.

Every command below runs through the launcher: `theme list` means
`python "<plugin folder>/tm.py" theme list`. Exact arguments of an action:
`python "<plugin folder>/tm.py" theme <action> --help`.

## 2. List the themes

Run `theme list`. Before you explain what it prints or use a sub-theme, read
`<plugin folder>/skills/tm-testywhere-theme/list.md`.

## 3. Make a new theme

1. Choose the theme name from the user's words. A theme name has lowercase letters without
   accents, digits, `_` and `-`, starts with a letter or digit and has at most 32 characters
   (`^[a-z0-9][a-z0-9_-]{0,31}$`): "Xanh lá" becomes `xanh-la`. The names of the built-in themes,
   `default` and `the_world` (and the older names of `the_world`), cannot be used, nor the name of an installed theme (see `theme list`).
2. Run `theme new <name>`. It makes the folder `<name>` in the working folder, a copy of the
   built-in sub-theme `default/leaf` (teal, every picture, icon and sound) with every interface
   text in `strings.json` and `<name>` written into its `theme.json`. When the user names
   another place, add `--out <folder>`: `theme new <name> --out <folder>`. Tell the user where
   the folder is: it is the theme's source, to edit now and later.
3. Edit it (section 4), check it (section 5) and install it (section 6).

Never edit the built-in themes in the plugin's `themes/` folder, and never edit or delete the
`.zip` files in `~/.testmation/themes/` yourself. To change an installed theme, edit its folder
(or extract a copy of its `.zip` into a new folder), then install it again.

## 4. Edit the theme

To change colors, the dark scheme, fonts, pictures, icons, sounds or text, read
`<plugin folder>/skills/tm-testywhere-theme/edit-theme.md` and follow it.

## 5. Check the theme

Run `theme check <folder>` (a folder, a `.zip` file, or the name of a built-in or installed
theme). Exit code 0: the last line is "The theme is valid: <name> (dark scheme: yes) — <folder>"
(with Vietnamese messages: "Theme hợp lệ: <name> (hỗ trợ nền tối: có) — <folder>"); "no"
(`không`) means the theme has no `colors.dark`. Lines before it are notes about files and values
that will not be used (a wrong file name, a color that is not valid, a number out of range):
fix those that concern what the user asked for. Exit code 1 lists every reason the theme is
refused. Fix every reason in the theme folder and run `theme check` again until it passes.

## 6. Install the theme

1. Run `theme install <folder>` (or a `.zip` file the user gives you). `theme install` runs
   `theme check` first and installs nothing when the theme is refused. The theme is installed as
   `~/.testmation/themes/<name>.zip`, `<name>` being the folder or `.zip` name. To install it
   under another name, add `--name <name>`: `theme install <folder> --name <name>`, for example
   when a `.zip` name is not a valid theme name (the message suggests one). A theme made for
   Template-To-Test names its files `pack.json`, `pack.png` and `icons/packs.svg`: it installs as
   it is, with no renaming.
2. A theme of the same name is already installed: the command refuses. Add `--replace` only when
   the user asked to replace or update that theme (for example after editing the theme you made
   for them): `theme install <folder> --replace`. Otherwise ask the user whether to replace it or
   to use another name.
3. The name of a built-in theme is always refused: choose another name.
4. Tell the user the name to use for the theme.

## 7. Remove a theme

Run `theme remove <name>`. Only installed themes can be removed.
Built-in themes cannot be removed: the command refuses, and so should you. When the removed theme
was the one selected in `testywhere.theme`, the command says that `testywhere.theme` is now
`default`: tell the user. Removing does not touch the theme's source folder.

## 8. Use the theme

- To make a Testywhere page with the theme, follow the `tm-testywhere` skill and give it the theme
  name. If you cannot load that skill, read `<plugin folder>/skills/tm-testywhere/SKILL.md`.
- To make the theme the one every new page uses, the setting `testywhere.theme` is changed with the
  `tm-setting` skill. If you cannot load that skill, read
  `<plugin folder>/skills/tm-setting/SKILL.md`.
- A page that already exists keeps its old theme until it is built again.

## 9. Example: a green theme with a dark scheme

For a worked run, read `<plugin folder>/skills/tm-testywhere-theme/example.md`.

## 10. Where the other rules are

Files in `<plugin folder>/skills/tm-testywhere-theme/`, each read only when its case comes up:

| Read | For |
|---|---|
| `list.md` | What `theme list` prints; using a sub-theme |
| `edit-theme.md` | Colors, dark scheme, fonts, pictures, icons, sounds and interface text |
| `example.md` | A worked run: a green theme with a dark scheme |

## Rules

- A theme holds no code and no network address. Put no CSS file (`.css`, `.scss`, ...), no file
  that runs (`.js`, `.html`, `.exe`, `.bat`, `.ps1`, `.py`, ...), no SVG picture with `<script>`,
  an `on…` attribute such as `onclick`, a `javascript:` address or a link outside the picture,
  and no network address (`https://…`, `www.…`, `mailto:…`, a network share) in
  `theme.json` or `strings.json`, not even in `author` or a comment. `theme check` refuses a theme
  that has any of these, and `theme install` will not install it. Never work around a refusal
  (by renaming a file, hiding or encoding an address, or copying the theme by hand): remove the
  part that is refused, and tell the user what was removed and why.
- Exit code 1: the message says what is wrong (a refused theme, a name that is taken, a theme
  that is not found). Fix what you can and run the command again; otherwise show the message
  to the user. Exit code 2: the command was called the wrong way; check
  `theme <action> --help` and call it again.
- If a `tm.py` command says it cannot write a file
  ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
  agents run commands in a sandbox that cannot write to `~/.testmation/` or the plugin
  folder. Ask the user to allow the command to run outside the sandbox, then run it
  again. Never work around the block.
- Never install a theme the user did not ask for, and never remove one they did not name.
