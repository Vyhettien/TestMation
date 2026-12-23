# tm-animate: when the command fails

Read this file when `animate` ends with an error (`SKILL.md`, section 5).

`animate` returns exit code 1 (exit code 2 for options that do not fit) and prints what
went wrong; nothing is written, and the previous image is kept, so nothing half-made
replaces it.

1. Read the lines the command printed. A source that fails names the frame that failed
   (`\tmframe` or `TM_FRAME` = its number); above that line is the error of that frame,
   as `figure` prints it: the TeX log ending with the line `l.<number>` of the `.tex`
   file, or the line of the `.py` file with Python's error.
2. Fix the source file at that place. An error only in some frames comes from a value
   computed from the frame number (a division by zero at frame 1, a point outside the
   axis at the last frame).
3. Run the same command again, with the same options.

Messages that need something else:

- An `.mp4` needs ffmpeg and this machine has none (or none that can make an `.mp4`):
  offer the `.gif`, or, if the user wants the `.mp4`, follow the `tm-setup` skill (if
  you cannot load it, read `<plugin folder>/skills/tm-setup/SKILL.md`) to install ffmpeg;
  it asks the user first.
- No TeX or no Matplotlib on this machine: follow the `tm-setup` skill the same way.
- The frames are not all the same size: fix the size of the frame (`SKILL.md`, section 4).
- Exit code 2: `--out` works only with a sequence of images, `--frames` only with a
  source file, and one call takes either one source file or two or more images.
- An image already has the name of the last frame: rename that image or the source.
