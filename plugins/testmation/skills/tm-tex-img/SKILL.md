---
name: tm-tex-img
description: Draw a math or science figure with TeX (TikZ, PGFPlots, tkz-tab) and get a .tex source and a .png image, with Vietnamese text. Use for "vẽ đồ thị hàm số bậc hai này", "vẽ bảng biến thiên của hàm số", "vẽ tam giác ABC vuông tại A", "draw this graph with TikZ". Works in any folder; tm-create and tm-animate use it for their figures.
argument-hint: '<figure description, e.g. "vẽ đồ thị y = x^2 - 2x bằng TikZ">'
---

# tm-tex-img: TeX figures as a `.tex` source and a `.png` image

This skill draws a figure with TikZ, PGFPlots or tkz-tab. Its products are two files side
by side: the `.tex` source, which can be changed and compiled again, and the `.png` image
that the `figure` command makes from it. The figure may hold Vietnamese text, and the same
`.tex` file compiles with pdfLaTeX and with LuaLaTeX. It works alone, in any folder, and
needs no exam template. `tm-create` follows it to draw the figures of an exam, and
`tm-animate` follows it for the frames of a TeX animation.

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

The image is made by one command, `python "<plugin folder>/tm.py" figure "<file>.tex"`.
Before you use it for the first time, read `python "<plugin folder>/tm.py" figure --help`.
Never guess an option.

## 2. Where the files go

An exam folder is a folder that contains `.testmation/project.json`. The command writes its
result next to the source: `<name>.tex` gives `<name>.png` in the same folder, inside or
outside an exam folder alike. So the place where you save the `.tex` file decides where the
image goes.

- **For an exam** (`tm-create` sent you here, or the user names an exam or one of its
  questions): save the `.tex` file into the exam's `media/` folder.
- **Called alone**: save it in the folder the user names, else the working folder. Never
  create `media/` or `report.md` outside an exam folder.

Name the file in plain ASCII letters, digits and `_`, after what it shows (`do_thi_bac_hai.tex`;
for an exam `cau3.tex`, `cau3_loigiai.tex`). Give every source its own name: `cau3.tex` and
`cau3.py` in one folder would both write `cau3.png`. If `<name>.png` already exists and is
not the image of this figure, choose another name.

## 3. Write the `.tex` source

1. Start from the preamble of the samples (section 8, `samples.md`): the `standalone` class with
   `border=4pt`, then the `\ifPDFTeX` block, which loads the fonts for Vietnamese under
   pdfLaTeX (`T5` font encoding) and under LuaLaTeX (`fontspec`), then `babel` with
   `vietnamese`. Keep that block as it is: the `tex_engine` setting chooses the engine, and
   the same file must compile with both. Write Vietnamese text as it is, in UTF-8, and save
   the file as UTF-8.
2. Use only the packages that `setup` installs: `tikz` with its libraries, `pgfplots` (with
   `\pgfplotsset{compat=1.18}`), `tkz-tab`, `tkz-euclide`, `xcolor`, `amsmath` and
   `amssymb`. Another package may be missing on the user's machine.
3. One figure per file, on one page. Do not give `standalone` the `tikz` option: with it
   every `tikzpicture` becomes a page of its own, and `figure` keeps only page 1. Two
   figures that belong together (a graph and its table) may stand side by side in one
   file; two separate figures need two files.
4. Choose the tool by what is drawn: a graph of a function or data with PGFPlots (`axis`),
   a variation or sign table with tkz-tab (`\tkzTabInit`, `\tkzTabLine`, `\tkzTabVar`), a
   geometry figure or a diagram with TikZ (or `tkz-euclide`).
5. Draw at the size the figure is printed, at most about 16 cm wide. Enlarge with
   coordinates or `scale=`, never with a smaller font. Use `$...$` for every formula and
   every point name (`$A$`, `$I(1;-4)$`). Draw in black on white, with color only where it
   helps: exams are often printed in black and white.
6. To add details to a figure cut from the source exam (for example the answer of a
   solution drawn onto the question's figure), put the image in the picture with
   `\node[anchor=south west, inner sep=0] (hinh) at (0,0) {\includegraphics[width=8cm]{cau3.jpg}};`
   and draw over it. The image name is relative to the `.tex` file, so keep both in the
   same folder.

## 4. Make the image

1. Run:

   ```
   python "<plugin folder>/tm.py" figure "<folder>/<name>.tex"
   ```

   It compiles the file with the engine of the `tex_engine` setting, writes
   `<name>.png` next to it (a solid white background) and prints its path. Running it
   again replaces the image. Give `--transparent` only when the user asks for a
   transparent background. A compile usually takes a few seconds, but the first one on a
   machine can take minutes while TeX installs missing packages, and `figure` waits up to
   300 seconds before it stops the compile: give the command a tool time limit of at least
   360 seconds, so that your tool does not stop it first.
2. Read every warning the command prints, even when it ends with exit code 0. If it says
   the file produced several pages, only page 1 became the image: keep the figure on one
   page (step 3 of section 3) and run the command again.
3. Open the `.png` and look at it: every label readable and in its place, no line cut off
   at the edge, the Vietnamese letters right, the figure what the user asked for. If not,
   change the `.tex` file and run the command again, until it is right.

## 5. When the command fails

When `figure` ends with an error, read
`<plugin folder>/skills/tm-tex-img/troubleshooting.md` and follow it.

## 6. Redraw a figure that an exam already uses

When the user asks to change a figure that an exam already shows, read
`<plugin folder>/skills/tm-tex-img/redraw.md` and follow it.

If `tm-create` sent you here while it writes an exam, skip this section: `tm-create` runs
these steps itself.

## 7. Finish

- If `tm-create` or `tm-animate` sent you here, go back to it.
- Otherwise tell the user the paths of the `.tex` file and of the `.png` image, and that
  the `.tex` file can be changed and compiled again with this skill.

## 8. Samples

Whole `.tex` files with Vietnamese text: a graph with PGFPlots, a variation table with
tkz-tab and a geometry figure with TikZ. Read `<plugin folder>/skills/tm-tex-img/samples.md`
before you write the source, and start from the one closest to the request.

## 9. Where the other rules are

Files in this skill's own folder, `<plugin folder>/skills/tm-tex-img/`:

| Read | For |
|---|---|
| `samples.md` | Whole sample `.tex` files. Read it on every run, before you write the source |
| `troubleshooting.md` | What to do when `figure` ends with an error |
| `redraw.md` | Changing a figure that an exam already uses, and making the exam's files again |

## Rules

- The image is always made by `figure`, never by running `pdflatex` or another program
  yourself: the command gives the same image whether this skill is called alone or from
  `tm-create`, and it never leaves TeX's working files next to the source.
- Keep the `.tex` file next to its `.png`: it is the source to change and compile again.
- Never change or delete an image you did not make; never write into the folder of a
  source exam unless it is the folder the user named.
- If a `tm.py` command says it cannot write a file
  ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
  agents run commands in a sandbox that cannot write to `~/.testmation/`, the plugin
  folder or the output folder. Ask the user to allow the command to run outside the
  sandbox, then run it again. Never work around the block.
