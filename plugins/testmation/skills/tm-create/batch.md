# Run multiple exam projects in one prompt (`batch`)

Read this file when a single prompt names several separate exam projects or syllabi to
convert one after another. The `batch` command keeps progress on disk so an error in one
project never stops the remaining projects, and re-running the prompt skips projects that
already finished.

## 1. Before starting the batch

1. Complete the checks of `SKILL.md` Section 1 and pass the four stops of `SKILL.md`
   Section 3 once for the whole batch.
2. Write every shared choice from the prompt into plugin settings (`SKILL.md` Section 4)
   once before processing the first project.
3. Choose one safe, distinct project folder name for each exam syllabus in the prompt.
4. Initialize or resume the batch state:

   ```
   python "<plugin folder>/tm.py" batch init "<project 1>" "<project 2>" "<project 3>"
   ```

   Re-running `batch init` with the same project names keeps every project already marked
   `done` so it is skipped automatically, while resetting `failed` and interrupted projects
   to `todo`. Pass `--reset` only when the user explicitly requests rebuilding every project
   from scratch.

## 2. Process one project at a time

Loop until `batch next` reports that every project has been processed:

1. Get the next pending project:

   ```
   python "<plugin folder>/tm.py" batch next --json
   ```

   When `"done"` is `true`, leave the loop and go to Section 3.

2. Mark the project as started:

   ```
   python "<plugin folder>/tm.py" batch start "<project>" --source "<source path>"
   ```

3. Run the full single-exam workflow of `SKILL.md` Section 5 (or Section 7 when resuming an
   interrupted project folder) for that project alone.
4. If the project completes, mark it done with its output files and question count:

   ```
   python "<plugin folder>/tm.py" batch done "<project>" --files "<output files>" --questions <count>
   ```

5. If an unrecoverable error stops that project (missing or unreadable source, `.docx` open
   in Word, unresolved sync conflict), record the reason in that project's `report.md` if
   its folder exists, then mark it failed and immediately continue to the next project:

   ```
   python "<plugin folder>/tm.py" batch fail "<project>" --reason "<one-line cause>"
   ```

   `batch fail` exits with code `0` so the batch loop continues. Never abort the remaining
   projects because one project failed.

   The only exception is a sandbox write block ("Access is denied" or "Permission denied"):
   ask the user to allow the command to run outside the sandbox, then retry the blocked
   command. Never work around the block.

## 3. Print the summary table

After the loop ends, run:

```
python "<plugin folder>/tm.py" batch summary
```

Include the summary table (every project, its status, produced files or failure reason, and
totals) in your final reply to the user.
