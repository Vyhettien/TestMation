# tm-tex-img: redraw a figure that an exam already uses

Read this file when the user asks to change a figure that an exam already shows.

When the user asks to change a figure that an exam already shows:

1. Change the source file in place, keep its name, and run `figure` again: the new `.png`
   replaces the old one, so the exam `.md` still points at it. If the exam shows an image
   cut from the source (a `.jpg` in `media/`) and the user wants it drawn, write a new
   `.tex` file in `media/` and change that link in the exam `.md` to the new `.png`.
2. Make the Word file again: `python "<plugin folder>/tm.py" build "<exam>.md"`, for every
   `.md` of the exam that shows the figure. Until then the `.docx` keeps the old image,
   and `check` reports `TM-030` for it. If `build` stops with exit code 7, the Word file
   has edits that are not in the `.md` yet: run `python "<plugin folder>/tm.py" sync "<exam>.md"`,
   then `build` again.
3. If the exam has a base64 copy, `<exam>_base64.md` next to its `.md`, make it again:
   `python "<plugin folder>/tm.py" export-md "<exam>.md"`.
4. If the exam has a Testywhere page (an `.html` file in `testywhere/`), make it again:
   follow the `tm-testywhere` skill; if you cannot load it, read
   `<plugin folder>/skills/tm-testywhere/SKILL.md`.

If `tm-create` sent you here while it writes an exam, skip this file: `tm-create` runs
these steps itself.
