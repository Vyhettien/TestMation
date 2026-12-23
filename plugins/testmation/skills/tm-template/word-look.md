# Change the look of the Word files (Word reference document)

Read this file when the user wants other fonts, font sizes or margins in the `.docx`
files, gives a `.docx` file to load, or wants to remove a loaded one (section 7 of
`SKILL.md`).

The `.docx` files take their fonts, font sizes and margins from a Word reference document.
The plugin ships a default one. The user edits a copy with Word, then loads it.

1. Choose a short name with the user (lowercase letters, digits, `-` or `_`; not
   `default` or `word`), for example `times-13`. Run `template copy <name>`. It copies
   the default file to `<projects_root>/word/<name>.docx`, outside the plugin (add
   `--out <path>` for another place), and prints the path.
2. Tell the user to open that file in Word and change these paragraph styles (Home >
   Styles > right-click the style > Modify), then save:
   - `Normal`: the font and size of the questions and options;
   - `Heading 1` and `Heading 2`: the headings of parts and groups;
   - `TM Center`, `TM Right`, `TM Code`: centred lines, right-aligned lines and code.
   Margins are set in Layout > Margins. Do not delete or rename these styles: the plugin
   needs `Heading 1`, `Heading 2`, `TM Center`, `TM Right` and `TM Code`. Never edit the
   Word file yourself; the user makes these changes in Word.
3. When the user has saved it, run `template add <file .docx>`. It checks that the five
   styles are there, then loads the file. When the user edits it again later, load it
   with `template add <file .docx> --replace`.
4. The output ends with `config set reference_docx <name>.docx`. Run that command only
   when the user wants this file for new exams; existing exams keep the Word reference
   document recorded in their own files. `reference_docx` is saved per template: the
   command sets it for the active template; add `--template <name>` when the user wants
   it for another loaded template.
5. To remove a loaded Word reference document: `template remove --word <name>`. In every
   template that used it, `reference_docx` goes back to `default`; the output names them, tell the user.
