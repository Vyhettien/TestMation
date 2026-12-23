---
name: tm-animate
description: Make an animation - a .gif by default, an .mp4 on request - from frames drawn with TeX or Matplotlib, or from a series of images. Use for "cho điểm M chạy trên đường tròn", "tạo ảnh gif con lắc dao động", "ghép các ảnh này thành gif", "make a gif from these images". Works in any folder; tm-create uses it when an exam needs a moving figure.
argument-hint: '<animation goal or image folder, e.g. "làm gif điểm M chạy trên đường tròn">'
---

# tm-animate: animations as a `.gif` or an `.mp4`

This skill makes an animation: a `.gif` by default, or an `.mp4` when the user asks for one.
The frames come from one source file that draws one frame per run: a `.tex` file written
as `tm-tex-img` writes it, or a `.py` file written as `tm-plot` writes it. A sequence of
images that already exist can be joined as well. Its products are the source file (or the
images) and the animation next to it. It works alone, in any folder, and needs no exam
template. `tm-create` follows it when an exam needs an animation.

Talk to the user in the language they write in.

## 1. Find the plugin and check that it is set up

1. The plugin folder is the folder two levels above this skill's own folder; it contains
   `tm.py`. Below, `<plugin folder>` means its full path, written with forward slashes `/`
   and kept inside double quotes.
2. Always run this first, before any other command:

   ```
   python "<plugin folder>/tm.py" config get language
   ```

3. Read the result:
   - Exit code 0: the plugin is ready. Continue with section 2.
   - Exit code 3, exit code 9009, the message "Python was not found", or no `python`
     command at all: TestMation is not set up on this machine yet. Follow the `tm-setup`
     skill of this plugin. If you cannot load that skill, read
     `<plugin folder>/skills/tm-setup/SKILL.md` and follow it. When setup is finished,
     come back here and do what the user asked.
   - Any other exit code: show the message to the user and stop.

The animation is made by `python "<plugin folder>/tm.py" animate ...`; a single frame is
checked with `python "<plugin folder>/tm.py" figure ...`. Before you use a command for the
first time, read its `--help` (`python "<plugin folder>/tm.py" animate --help`). Never
guess an option.

## 2. Where the files go

An exam folder is a folder that contains `.testmation/project.json`. The command writes its
result next to the source: `<name>.tex` or `<name>.py` gives `<name>.gif` in the same
folder; a sequence of images gives the animation next to the first image, or where
`--out` says. So the place where you save the source decides where the animation goes.

- **For an exam** (`tm-create` sent you here, or the user names an exam or one of its
  questions): save the source file (or the images) into the exam's `media/` folder. There
  `animate` also writes the last frame as `<name>.jpg`; the exam `.md` names the `.gif`,
  and `build` puts that last frame into the Word file in its place.
- **Called alone**: save it in the folder the user names, else the working folder. Never
  create `media/` or `report.md` outside an exam folder.

Name the file in plain ASCII letters, digits and `_`, after what it shows
(`diem_M_tren_duong_tron.tex`; for an exam `cau7_hinhdong.tex`). If `<name>.gif` or
`<name>.jpg` already exists and is not from this animation, choose another name.

## 3. Choose where the frames come from

1. **One source file that draws frame N** (the usual way): the command runs it once per
   frame. Use a `.tex` file for geometry, a function graph or a diagram, written by the
   rules of `tm-tex-img`; use a `.py` file for a chart of data, written by the rules of
   `tm-plot`. If you cannot load those skills, read
   `<plugin folder>/skills/tm-tex-img/SKILL.md` or
   `<plugin folder>/skills/tm-plot/SKILL.md`.
2. **A sequence of images** that already exist: images the user gave, or several `.png`
   files made one by one with `figure`. Read `<plugin folder>/skills/tm-animate/images.md`
   for their order and the command.

## 4. Write a frame source

The source draws one frame from two numbers: the frame number, from 1 to the number of
frames, and the number of frames.

- In a `.tex` file they are `\tmframe` and `\tmframes`. Put
  `\providecommand{\tmframe}{1}` and `\providecommand{\tmframes}{1}` on the first lines,
  before `\documentclass`: `animate` sets both for every frame, and the file still
  compiles alone with `figure`, which shows frame 1. Compute with them in TikZ, for
  example `\pgfmathsetmacro{\goc}{360*(\tmframe-1)/\tmframes}`.
- In a `.py` file they are `TM_FRAME` and `TM_FRAMES`, read as
  `int(os.environ.get("TM_FRAME", "1"))` and `int(os.environ.get("TM_FRAMES", "1"))`.

Every frame must have the same size, or the picture jumps: in TikZ fix the frame with
`\path[use as bounding box] (x1,y1) rectangle (x2,y2);` and keep everything inside that
box (what lies outside it is cut off), in Matplotlib fix `figsize`, the axis limits and the
labels. Only what moves changes from frame to frame.

Before you make the whole animation, check one frame: run
`python "<plugin folder>/tm.py" figure "<folder>/<name>.tex"` and look at the `.png`. Then
delete that `.png` if the user does not need it.

`figure` shows frame 1. To look at another frame with `figure` (for example the last one,
where a point may leave the picture), change the defaults for that one check: in a `.tex`
file the `1` of `\providecommand{\tmframe}{1}` and `\providecommand{\tmframes}{1}`
becomes the frame number and the number of frames (the last of 36 frames: `{36}` and
`{36}`); in a `.py` file the `"1"` of `TM_FRAME` and `TM_FRAMES` changes the same way. Run
`figure`, look at the `.png`, then put both back to `1`.

## 5. Make the animation

1. From a source file:

   ```
   python "<plugin folder>/tm.py" animate "<folder>/<name>.tex" --frames 24 --fps 12
   ```

   `--frames` is the number of frames (2 to 200, default 20); `--fps` the frames per
   second (1 to 50, default 10). More frames move more smoothly but take longer: every
   frame is one compile or one run of the script, about 2 to 5 seconds per frame (36
   frames: one to three minutes), and the first TeX compile on a machine can take minutes
   while TeX installs missing packages. Give the command a tool time limit of at least
   600 seconds, so that your tool does not stop it halfway, before it writes anything. If
   your tool cannot wait that long, use fewer frames: about 100 frames fit in 600 seconds.
2. From a sequence of images: run the command of `images.md`.
3. The result is a `.gif`. Add `--format mp4` only when the user asks for an `.mp4` (the
   setting `figures.animation_format` may also choose it). An `.mp4` needs ffmpeg.
4. The command prints the path of the animation and, inside an exam folder, the path of
   its last frame. Running it again replaces both. Look at the last frame to see that the
   picture is right: the `.jpg` in an exam, else look at the last frame with `figure` as
   section 4 says.
5. A `.gif` over 5 MB gets a warning. Inside an exam folder `animate` notes it in
   `report.md` itself; outside, tell the user. To make it lighter use fewer frames or
   smaller frames.

## 6. When the command fails

When `animate` ends with an error (exit code 1 or 2), read
`<plugin folder>/skills/tm-animate/troubleshooting.md` and follow it.

## 7. Redraw a figure that an exam already uses

When the user asks to change an animation that an exam already shows, read
`<plugin folder>/skills/tm-animate/redraw.md` and follow it.

If `tm-create` sent you here while it writes an exam, skip this section: `tm-create` runs
these steps itself.

## 8. Finish

- If `tm-create` sent you here, go back to it.
- Otherwise tell the user the paths of the source file and of the animation, and that the
  source can be changed and the animation made again with this skill.

## 9. Samples

Whole frame sources for `animate`: a point moving on a circle drawn with TeX, and a
tangent line moving along a parabola drawn with Matplotlib. Read
`<plugin folder>/skills/tm-animate/samples.md` before you write a frame source, and start
from the one closest to the request.

## 10. Where the other rules are

Files in this skill's own folder, `<plugin folder>/skills/tm-animate/`:

| Read | For |
|---|---|
| `samples.md` | Whole sample frame sources, TeX and Matplotlib. Read it before you write a frame source |
| `images.md` | An animation from a sequence of images that already exist |
| `troubleshooting.md` | What to do when `animate` ends with an error |
| `redraw.md` | Changing an animation that an exam already uses, and making the exam's files again |

## Rules

- The animation is always made by `animate`, never by another program: the command gives
  the same result whether this skill is called alone or from `tm-create`, and writes the
  last frame that `build` needs.
- Keep the source file next to its animation: it is the source to change and run again.
- Make an `.mp4` only when the user asks for one; the `.gif` is the default.
- Never change or delete an image you did not make; never write into the folder of a
  source exam unless it is the folder the user named.
- If a `tm.py` command says it cannot write a file
  ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
  agents run commands in a sandbox that cannot write to `~/.testmation/`, the plugin
  folder or the output folder. Ask the user to allow the command to run outside the
  sandbox, then run it again. Never work around the block.
