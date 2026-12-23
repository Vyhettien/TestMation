---
name: tm-setting
description: View or change TestMation settings - the only supported way to edit tm_settings.json. Covers message language, solution detail, question numbering, figures and animations, extra outputs, TeX engine, Word template, the Testywhere theme and page language, and the active exam template. Use for "lời giải ngắn gọn thôi" (shorter solutions in the exams, not shorter chat replies), "đánh số câu liên tục", "đổi thông báo sang tiếng Anh", "show my TestMation settings".
argument-hint: '<setting to view or change, e.g. "lời giải ngắn gọn">'
---

# tm-setting: view and change TestMation settings

This skill shows the plugin's settings and changes them for the user. It works in any
folder, inside or outside an exam folder, and needs no exam template.

Talk to the user in the language they write in. Explain settings in plain words, not as
JSON keys, unless the user asks for the keys.

## 1. Find the plugin and check that it is set up

1. The plugin folder is the folder two levels above this skill's own folder; it contains
   `tm.py`. Below, `<plugin folder>` means its full path, written with forward slashes `/`
   and kept inside double quotes.
2. Always run this first, before any other command:

   ```
   python "<plugin folder>/tm.py" config get language
   ```

3. Read the result:
   - Exit code 0: the plugin is ready. Continue with section 2 or 3.
   - Exit code 3, exit code 9009, the message "Python was not found", or no `python`
     command at all: TestMation is not set up on this machine yet. Follow the `tm-setup`
     skill of this plugin. If you cannot load that skill, read
     `<plugin folder>/skills/tm-setup/SKILL.md` and follow it. When setup is finished,
     come back here and do what the user asked.
   - Any other exit code: show the message to the user and stop.

## 2. Show the settings

1. Run `python "<plugin folder>/tm.py" config list`.
2. Each line has the form `key = value  # meaning`. A line under it that starts with `!`
   means the current value is invalid, and says what is accepted. The general settings
   come first; after the line starting with `#` come the exam-writing settings of the
   active template (section 4).
3. Tell the user, one short line per setting, what it controls and what the current value
   means in practice (for example "Lời giải: đầy đủ"). Point out every setting flagged
   with `!` and offer to fix it.
4. To answer a question about one setting, `config get <key>` prints just its value.

## 3. Change a setting

1. Run `config list` and match the user's words to one key and one accepted value, using
   the meanings it prints. Common requests:

   | The user says | Command |
   |---|---|
   | "lời giải ngắn gọn" / "short solutions" | `config set solution_detail brief` |
   | "lời giải đầy đủ" / "full solutions" | `config set solution_detail full` |
   | "thông báo bằng tiếng Anh" / "messages in English" | `config set language en` |
   | "thông báo bằng tiếng Việt" | `config set language vi` |
   | "đánh số câu liên tục" / "number questions continuously" | `config set numbering continuous` |
   | "bỏ phần dịch" / "no translation in English solutions" | `config set translation false` |
   | "bỏ câu tự luận có đáp số" / "leave out numeric essay questions" | `config set essay_numeric skip` |
   | "dùng LuaLaTeX" | `config set tex_engine lualatex` |
   | "hình động dạng mp4" | `config set figures.animation_format mp4` |
   | "xuất thêm file Testywhere" | `config set outputs.testywhere true` |
   | "tác giả là Trường THPT Nguyễn Du" / "the author is ..." | `config set metadata.author "Trường THPT Nguyễn Du"` |
   | "đề mới ghi là đã duyệt" / "new exams are approved" | `config set metadata.status approved` |
   | "dùng mẫu Azota" / "use the OLM template" | `config set platform azota` (or `olm`) |

2. Value formats: `true` or `false` for yes/no settings; a list as comma-separated codes,
   for example `config set extra_platforms "olm,azota"`, and `""` for an empty list or an
   empty value; `testywhere.subexam` as JSON, for example `"{\"1\": 12, \"2\": 4}"`.
   Put a value with spaces in double quotes.
3. Run `python "<plugin folder>/tm.py" config set <key> <value>` and read the result:
   - Exit code 0: the output is ``Updated `key`: old -> new``. Tell the user the old and
     the new value in plain words.
   - Exit code 2: the key does not exist or the value is not accepted; the message lists
     the valid keys or the accepted values. Pick the right value from it, or ask the user
     one short question if the request fits several values.
   - Exit code 4 or 5: the key is saved per template (section 4) and no template is
     loaded (4) or chosen (5). Tell the user, and ask which loaded template the change is
     for; then run the command again with `--template <name>`.
   - Exit code 1: read the message. If it says the template is not loaded (after
     `config set platform` or `--template`), tell the user that this template is not loaded yet and that
     templates are loaded with the `tm-template` skill, then follow `tm-template` if the
     user wants to load it. If you cannot load that skill, read
     `<plugin folder>/skills/tm-template/SKILL.md`. Do not load a template yourself.
     For any other message (for example a settings file that is open in another program),
     show it to the user.
4. Several changes in one request: run one `config set` per key, then report every change.

## 4. Settings per template

Each loaded template keeps its own exam-writing settings: `numbering`, `groups`,
`solution_detail`, `equivalent_question`, `azota_answer_style`, `translation`,
`essay_numeric`, `figures.*`, `outputs.*`, `reference_docx`
and `metadata.*` (`metadata.author`, `metadata.status`: the Word file properties of new
exams). They are saved in `config/template/<name>/settings.json`; the other
keys are general and saved in `tm_settings.json`.

1. Without `--template`, `config list`, `config get` and `config set` use the active
   template (`platform`). After `config set` of such a key, the output names the template
   whose settings changed: tell the user, for example "đã lưu cho mẫu olm".
2. When the user names another loaded template ("cho mẫu azota", "for the azota
   template"), add `--template <name>`, for example
   `config set solution_detail brief --template azota`. `--template` is refused (exit
   code 2) for a general key.
3. Switching `platform` switches to that template's own exam-writing settings; say so when
   the user changes `platform`.

## Rules

- Never edit `tm_settings.json`, a template's `settings.json` or their shared copies in
  `~/.testmation/` yourself; change
  settings only with `config set`. The user may still edit the file by hand.
- If a `tm.py` command says it cannot write a file
  ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
  agents run commands in a sandbox that cannot write to `~/.testmation/` or the plugin
  folder. Ask the user to allow the command to run outside the sandbox, then run it
  again. Never work around the block.
- Only the keys that `config list` prints exist. If nothing matches what the user wants
  (for example a font size), say clearly that TestMation has no such setting and name the
  closest ones; never invent a key.
- `platform` (the active template) changes only when the user names the template. Never
  choose one on your own, even when only one template is loaded.
- Settings apply to new work. An existing exam keeps the platform and Word template
  recorded in its own files, so say so when the user changes `platform` or
  `reference_docx`.
- Loading or editing Word templates (`reference_docx`) belongs to `tm-template`; Local
  Test themes (`testywhere.theme`) are installed and created with `tm-testywhere-theme`.
