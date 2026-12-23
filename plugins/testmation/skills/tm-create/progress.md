# Write part by part and keep the progress on disk

Read this file right after `new` (section 5 of `SKILL.md`, step 1), and whenever you
continue an unfinished run (section 2 of `SKILL.md`).

An exam can have hundreds of questions, and a run can be cut off. Never hold the exam
in your head: write it to disk part by part, and record how far you are in
`.testmation/tm-create/progress.md` of the exam folder. No command writes into
`.testmation/tm-create/`. Do this for every exam; a short one just has few parts.

1. Create the file right after `new`, with `Step: sources`. After reading the sources,
   split the exam into parts: one section of the exam is one part, and a long section
   is cut into runs of about 20 questions. Never cut a group of questions between two
   parts: let the part end where the group ends. Add the list of parts before you
   write the first question:

   ```
   Exam: Toan_OLM_GiuaKy1_12.md
   Exam type: mixed
   Step: write

   | Part | Source | Questions | State |
   |---|---|---|---|
   | 1 | raw/de_toan.pdf, pages 1-2 | 1-12 | done |
   | 2 | raw/de_toan.pdf, pages 3-4 | 13-22 | todo |
   ```

2. For each part: write its questions with their answers and solutions and place its
   figures; add the part to the end of the `.md`; add its rows to `report.md`; then at
   once set its state from `todo` to `done`. Complete a part before you begin the next
   one. Never leave half a question in the file.
3. `Step` says where the run is, in the order of section 5 of `SKILL.md`: `sources`, `write`,
   `figures`, `build`, `check`, `preview`, `second set`, `outputs`, `report`,
   `finished`. Change it each time you move on.
4. With one exam per source file, keep one such block for each exam.
5. An unfinished run (`Step` is not `finished`): continue it, never start over.
   - If the exam already has a `.docx`, do step 1 of section 6 of `SKILL.md` first.
   - Parts marked `done` stay as they are. If the `.md` ends with a part that is not
     marked `done`, cut the file back to the end of the last `done` part, drop the rows
     that part already put into `report.md`, and write that part again.
   - Go on from the first `todo` part, or from the step that `Step` names. No progress
     file and no exam `.md`: go on from step 2 of section 5 of `SKILL.md`.
   - Use the template recorded in `.testmation/project.json`, and the page images and
     text that are already in the exam folder. If that template is no longer loaded:
     with no exam `.md` yet, end the run, and tell the user that the template is gone
     and that loading it again with `tm-template` lets the run go on; with a part of
     the `.md` written, follow section 6 of `core.md`.
   - Keep `report.md`: do not start it again. Add the rows of the parts you write now,
     and complete it at the end.
6. Keep `progress.md` when the run is finished: later runs read the exam type there.
