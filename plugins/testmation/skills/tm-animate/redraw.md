# tm-animate: redraw a figure that an exam already uses

Read this file when the user asks to change an animation that an exam already shows.

When the user asks to change an animation that an exam already shows:

1. Change the source file in place (or replace the images), keep its name, and run
   `animate` again with the same options: the new `.gif` and its last frame replace the
   old ones, so the exam `.md` still points at the `.gif`.
2. Make the Word file again: `python "<plugin folder>/tm.py" build "<exam>.md"`, for every
   `.md` of the exam that shows the animation. Until then the `.docx` keeps the old last
   frame, and `check` reports `TM-030` for it. If `build` stops with exit code 7, the Word
   file has edits that are not in the `.md` yet: run
   `python "<plugin folder>/tm.py" sync "<exam>.md"`, then `build` again.
3. If the exam has a base64 copy, `<exam>_base64.md` next to its `.md`, make it again:
   `python "<plugin folder>/tm.py" export-md "<exam>.md"`.
4. If the exam has a Testywhere page (an `.html` file in `testywhere/`), make it again:
   follow the `tm-testywhere` skill; if you cannot load it, read
   `<plugin folder>/skills/tm-testywhere/SKILL.md`. The animation moves only there: the
   Word file shows its last frame.

If `tm-create` sent you here while it writes an exam, skip this file: `tm-create` runs
these steps itself.
