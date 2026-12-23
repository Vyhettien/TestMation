# tm-testywhere: when the command stops

Read this when `testywhere build` ends with any exit code other than 0.

The command prints what went wrong, and no page is written.

- **Exit code 7**: the exam's Word file has edits that are not in the `.md` yet. Bring them
  over, then make the page again:

  ```
  python "<plugin folder>/tm.py" sync "<folder>/<name>.md"
  python "<plugin folder>/tm.py" testywhere build "<folder>/<name>.md"
  ```

  Use the same options as the first time. If `sync` itself stops, show its message to the
  user.
- **Exit code 2**: the command cannot tell whether the file is OLM or Azota. Run it again with
  `--platform olm` or `--platform azota`. Ask the user which one if the file does not show it.
- **Exit code 1**, by what it says:
  - Images the exam uses are missing: tell the user which ones; make the page again when
    they are back in place.
  - The file is not written the way the plugin writes an exam (a list of lines): show the
    lines to the user. If the exam belongs to an exam folder, `tm-create` can fix it.
  - A `.docx` was given: use its `.md` (`SKILL.md`, section 2).
  - A file of the page's name exists and is not a Testywhere page: ask the user, then use
    `--out` with another name.
  - The theme is missing or broken, or `testywhere.theme` is not a theme name: run
    `theme list` and choose a theme that is there (`SKILL.md`, section 4).
  - A sub-exam count does not fit the exam (a part has fewer questions than its count, or
    the exam has no such part), or `testywhere.subexam` is not a set of counts: show the
    message to the user, set the counts again (`sub-exam.md`), then make the page again.
