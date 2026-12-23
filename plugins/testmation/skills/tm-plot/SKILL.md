---
name: tm-plot
description: Draw a chart or plot with Matplotlib and get a .py source and a .png image, with Vietnamese text. Use for "vẽ biểu đồ cột từ bảng số liệu này", "vẽ biểu đồ tròn tỉ lệ học sinh", "plot this data". Works in any folder; tm-create and tm-animate use it for their charts.
argument-hint: '<chart description or data table, e.g. "vẽ biểu đồ cột từ bảng số liệu">'
---

# tm-plot: Matplotlib charts as a `.py` source and a `.png` image

This skill draws a chart or a graph with Matplotlib. Its products are two files side by
side: the `.py` source, which can be changed and run again, and the `.png` image that the
`figure` command makes from it. The chart may hold Vietnamese text. It works alone, in any
folder, and needs no exam template. `tm-create` follows it to draw the charts of an exam,
and `tm-animate` follows it for the frames of a Matplotlib animation.

Use it for data: bar, line, pie and scatter charts, histograms, a chart read from a table.
A graph of a function or a geometry figure in a math exam looks better drawn with TeX: use
`tm-tex-img` for those unless the user asks for Matplotlib (if you cannot load it, read
`<plugin folder>/skills/tm-tex-img/SKILL.md`).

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

The image is made by one command, `python "<plugin folder>/tm.py" figure "<file>.py"`.
Before you use it for the first time, read `python "<plugin folder>/tm.py" figure --help`.
Never guess an option.

## 2. Where the files go

An exam folder is a folder that contains `.testmation/project.json`. The command writes its
result next to the source: `<name>.py` gives `<name>.png` in the same folder, inside or
outside an exam folder alike. So the place where you save the `.py` file decides where the
image goes.

- **For an exam** (`tm-create` sent you here, or the user names an exam or one of its
  questions): save the `.py` file into the exam's `media/` folder.
- **Called alone**: save it in the folder the user names, else the working folder. Never
  create `media/` or `report.md` outside an exam folder.

Name the file in plain ASCII letters, digits and `_`, after what it shows
(`bieu_do_cot_hoc_sinh.py`; for an exam `cau5.py`, `cau5_loigiai.py`). Give every source its
own name: `cau5.py` and `cau5.tex` in one folder would both write `cau5.png`. If
`<name>.png` already exists and is not the image of this chart, choose another name.

## 3. Write the `.py` source

1. Build the chart with `matplotlib.pyplot`: `fig, ax = plt.subplots(figsize=(6.4, 4.8))`,
   then draw on `ax`. Leave the figure open at the end of the file: the command saves the
   current figure itself, at the right resolution and on a solid white background. Do not
   call `savefig`, and never `plt.close()` at the end (`plt.show()` is ignored).
2. One chart per file. Several charts that belong together go into one figure with
   `plt.subplots(1, 2)`; separate charts need separate files.
3. Use only Matplotlib, NumPy and the Python standard library: nothing else is installed
   in the plugin's Python.
4. Copy the numbers of the request into the file (lists or a dict). Data in a file next to
   the script can be read by its name alone, because the script runs in its own folder;
   open text files with `encoding="utf-8"`.
5. Write Vietnamese text as it is: the default font has every Vietnamese letter. Use
   `$...$` for a formula (`"$y = x^2$"`, `"$\\frac{1}{2}$"`); keep formulas simple.
6. Make the chart readable when printed: a title, axis names with their units, values on
   the bars when the numbers matter (`ax.bar_label`), a legend only when there are
   several series. Exams are often printed in black and white: tell series apart by
   hatching, markers or line styles too, not by color alone.

## 4. Make the image

1. Run:

   ```
   python "<plugin folder>/tm.py" figure "<folder>/<name>.py"
   ```

   It runs the script in its own folder, writes `<name>.png` next to it (a solid white
   background) and prints its path. Running it again replaces the image. Give
   `--transparent` only when the user asks for a transparent background. A run usually
   takes a few seconds, but the first one on a machine is slower while Matplotlib builds
   its font cache, and `figure` waits up to 120 seconds before it stops the script: give
   the command a tool time limit of at least 180 seconds, so that your tool does not stop
   it first.
2. Open the `.png` and look at it: every label readable and not overlapping, the numbers
   right, the Vietnamese letters right, the chart what the user asked for. If not, change
   the `.py` file and run the command again, until it is right.

## 5. When the command fails

When `figure` ends with an error, read
`<plugin folder>/skills/tm-plot/troubleshooting.md` and follow it.

## 6. Redraw a figure that an exam already uses

When the user asks to change a chart that an exam already shows, read
`<plugin folder>/skills/tm-plot/redraw.md` and follow it.

If `tm-create` sent you here while it writes an exam, skip this section: `tm-create` runs
these steps itself.

## 7. Finish

- If `tm-create` or `tm-animate` sent you here, go back to it.
- Otherwise tell the user the paths of the `.py` file and of the `.png` image, and that
  the `.py` file can be changed and run again with this skill.

## 8. Samples

Whole `.py` files with Vietnamese text: a bar chart from a table and a line chart with two
series. Read `<plugin folder>/skills/tm-plot/samples.md` before you write the source, and
start from the one closest to the request.

## 9. Where the other rules are

Files in this skill's own folder, `<plugin folder>/skills/tm-plot/`:

| Read | For |
|---|---|
| `samples.md` | Whole sample `.py` files. Read it on every run, before you write the source |
| `troubleshooting.md` | What to do when `figure` ends with an error |
| `redraw.md` | Changing a chart that an exam already uses, and making the exam's files again |

## Rules

- The image is always made by `figure`, never by running the script yourself with
  `savefig`: the command gives the same image whether this skill is called alone or from
  `tm-create`.
- Keep the `.py` file next to its `.png`: it is the source to change and run again.
- Never change or delete an image you did not make; never write into the folder of a
  source exam unless it is the folder the user named.
- If a `tm.py` command says it cannot write a file
  ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
  agents run commands in a sandbox that cannot write to `~/.testmation/`, the plugin
  folder or the output folder. Ask the user to allow the command to run outside the
  sandbox, then run it again. Never work around the block.
