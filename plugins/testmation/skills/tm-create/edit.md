# Change an exam on request

Read this file when the user wants questions of an existing exam changed: an answer, a
statement, an option, a solution, a figure. Section 6 of `SKILL.md` sends you here once it
has found the exam folder. The exam was solved once, when it was made; from then on it
changes only where the user says.

The user names the questions. Change those, and nothing else.

## 1. `sync` first

Run it before you read or change the `.md`. It brings what the user changed in Word into
the `.md`, so your change starts from the latest text. It also builds the `.docx` again
and makes the second set again from the main set, with the options that set was made
with: after `sync` alone there is nothing to build or convert.

A Testywhere exam (`"output": "testywhere"` in `.testmation/project.json`) has no Word
file: skip `sync`, and skip `build` and `preview` in section 4 (`sync` and `build` would
make a `.docx` it must not have). Run only `check` there, then make the Testywhere page
again by following the `tm-testywhere` skill.

```
python "<plugin folder>/tm.py" sync "<exam folder>/<name>.md"
```

- Exit code 0: go on. If it says that formulas typed in Word have no supported spelling,
  it has named their questions in `report.md`. Rewrite those formulas as `math.md` says.
  That keeps the user's edit; only its spelling changes.
- Exit code 1 and a conflict: the same question was changed in Word and in the `.md`.
  Nothing was written. Never choose a side. Never edit a file to make the conflict go
  away. Make no change and end the run: name the questions in your reply and in
  `report.md`, so that the user decides which change to keep.
- Exit code 1 because the `.docx` is open in Word: nothing was written. Never edit
  around it. End the run and tell the user to save and close the file, then send the
  request again.
- Exit code 1 because the file is the second platform's set: run `sync` on the main set
  that the message names, and make the change there. The second set is made again from it
  (`SKILL.md`, section 6, step 5).
- Exit code 1 for another reason: do what the message says, if it is a fix in the `.md`.
  If it is not, write the message into `report.md` and end the run.
- A later command ends with exit code 7, or `check` reports `TM-031`: the Word file
  changed again in the meantime. Run `sync` again, then that command again, once. If it
  still ends that way, or `sync` now reports a conflict, end the run as for a conflict.
  If the conflict is in a question you already changed, your change is in the `.md` and
  the user's Word edit is in the `.docx`. Say so for that question in your reply and in
  `report.md`, with your change old and new.

## 2. Find the questions

- The user names a question by its number, its part, or a piece of its text. Find it in
  the `.md` by the label the template gives a question.
- The user names a question of the second set (its file or its platform): find it in that
  set first. Then find the same question in the main set by its part and its text, never
  by its number: the two sets can number questions differently. Change it in the main set.
- A question runs from its label to the next question or the next part heading: the
  statement, the options, the answer and the solution. A shared text belongs to its whole
  group; change it only when the user names it.
- A number the exam does not have, or words that fit no question or more than one: change
  nothing for it. Never guess. Name it in your reply and in `report.md`.

## 3. Change only the named questions

- Write the way the template recorded for the exam says. Its files come from
  `template show <that name> <exam type>` (`SKILL.md`, section 6, step 2): `platform.md`
  and the file of the exam type. Follow them, section 1 of `core.md` and `math.md`. Write
  each changed line the way the rest of the `.md` is written.
- The template is no longer loaded: follow section 6 of `core.md`.
- Do what the user asked, even where it differs from the source or from your own
  solution. If you think a requested answer is wrong, make the change all the same, and
  add a row to `Needs review` (`Cần xem lại`) that says why.
- A new answer: move the mark of the right option the way the template marks it. Then
  make the solution agree with the new answer: its reasoning, its result, and every line
  that judges an option. A solution that still proves the old answer is an error.
- A new statement or option: check that the answer and the solution still fit. Correct
  them if they do not.
- A new or changed figure: follow `figures.md`.
- An added or removed question: number the questions after it again, the way the
  template numbers them. Otherwise never renumber.
- The user approves the exam ("duyệt đề này", "approve this exam"): set `status: approved`
  in the metadata block (`status: draft` when the user takes the approval back). The Word
  file shows it as its Status. Change nothing else.
- Leave every other line of the `.md` exactly as it is: the other questions, the blank
  lines, the spelling of formulas, the image paths. Do not reformat, solve again or tidy
  up anything the user did not name.
- Never edit the `.docx`. The next step makes it again from the `.md`.

## 4. `build`, then `check`

```
python "<plugin folder>/tm.py" build "<exam folder>/<name>.md"
python "<plugin folder>/tm.py" check "<exam folder>/<name>.md"
```

- `build` ends with exit code 1: correct the cause the message names and run it again.
  If the cause is not in the `.md`, write it into `report.md`.
- Then correct what `check` reports in the questions you changed. Run `build` and `check`
  again, until `check` reports no error there.
- An issue in a question you did not change was there before. Leave it, and list it in
  `report.md`.
- Then `preview`, when the change can move text on the page: a longer line, a new
  formula, a figure. Follow `overflow.md`.
- The exam has a second set and you changed the `.md`: make it again as section 6, step 5
  of `SKILL.md` says.

## 5. Record the change in `report.md`

- Write a new `report.md` for this run, with the layout of section 4 of `core.md`.
- In the result: the request in one line, and the files changed (the second set too).
- Add one line for each question you changed: its number and what changed, old and new.
  For an answer: the old and the new right option.
- Move the rows that `sync` added at the end of the old `report.md` into `Needs review`.
  Copy over every earlier row of `Needs review` that this run did not settle.
- Add each question you could not find, each conflict and each doubt about a requested
  answer.
