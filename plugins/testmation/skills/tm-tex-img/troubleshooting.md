# tm-tex-img: when the command fails

Read this file when `figure` ends with an error while you make a TeX figure
(`SKILL.md`, section 4).

`figure` returns exit code 1 and prints what went wrong; the previous image is kept, so
nothing half-made replaces it.

1. Read the lines the command printed. For a compile error it prints the relevant part of
   the TeX log: it starts at the error (`! Undefined control sequence.`, `! Missing $
   inserted.`, `Package pgfkeys Error: ...`) and ends with the line that starts with `l.`
   and a number. That number is the line of your `.tex` file where TeX stopped; the
   cause is on that line or just before it (a misspelt command, a missing `;`, `}` or
   `\end{...}`, a formula outside `$...$`).
2. Fix the source file at that place. Change only what the error points at.
3. Run the same command again. Repeat until it ends with exit code 0, then look at the
   image as in `SKILL.md`, section 4.

Messages that need something else:

- The font lacks some letters (it names the missing letters): the preamble lost its
  `\ifPDFTeX` block. Put back the block of the samples.
- No TeX compiler on this machine: follow the `tm-setup` skill (if you cannot load it,
  read `<plugin folder>/skills/tm-setup/SKILL.md`); it asks the user before installing
  anything. Then run the command again.
- The `tex_engine` setting names an engine this machine does not have: tell the user; the
  setting can be changed with the `tm-setting` skill.
- The compile took too long and was stopped: look for a loop (`\foreach` without an end)
  or a very heavy plot (lower `samples=`).
- The image cannot be written: close the program that has the `.png` open, then run again.
