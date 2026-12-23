# tm-plot: when the command fails

Read this file when `figure` ends with an error while you make a Matplotlib chart
(`SKILL.md`, section 4).

`figure` returns exit code 1 and prints what went wrong; the previous image is kept, so
nothing half-made replaces it.

1. Read the lines the command printed. For an error in the script, the message names the
   line of the `.py` file, shows that line and Python's error under it (for example
   `ValueError: x and y must have same first dimension`). A formula that Matplotlib cannot
   read is reported at the line of the label that holds it.
2. Fix the source file at that line. Change only what the error points at.
3. Run the same command again. Repeat until it ends with exit code 0, then look at the
   image as in `SKILL.md`, section 4.

Messages that need something else:

- The script finished but left no figure: it drew nothing, or closed the figure with
  `plt.close()`. Leave the figure open at the end of the file.
- Matplotlib is not installed: follow the `tm-setup` skill (if you cannot load it, read
  `<plugin folder>/skills/tm-setup/SKILL.md`); it asks the user before installing
  anything. Then run the command again.
- The script ran too long and was stopped: look for a loop that never ends or a call that
  waits for input (`input()`).
- The image cannot be written: close the program that has the `.png` open, then run again.
