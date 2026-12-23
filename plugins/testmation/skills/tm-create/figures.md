# tm-create: which figure goes where

Read this file whenever an exam needs a figure: when you place the figures of a part
(`SKILL.md`, section 5, step 5), when a figure of the sources is missing (`core.md`,
section 3, `DAT-01`), and when the user asks for a new or changed figure (`edit.md`).

This file only chooses: which figure a question, a solution or an illustration gets, and
where it comes from. How a figure is drawn belongs to the drawing skills (section 6), and
this file never repeats their rules.

## 1. Three kinds of figure

| Kind | What it is | Where it comes from, in this order | From the web |
|---|---|---|---|
| Figure of a question | A figure that the source shows with a question, a group of questions or a passage | 1. Cut from the source. 2. Drawn again, only when the scan cannot be read or the user asks | Never |
| Figure of a solution | A figure you add to a solution, to show how the answer is reached | 1. The question's figure from the source, with the details of the answer drawn onto it, when it is usable. 2. A new figure drawn with a drawing tool | Never |
| Illustration | An image that the source exam does not have: a picture of a thing, a place, a living being, an apparatus, an event | 1. Found on the web. 2. Drawn with a drawing tool. 3. Made with the agent's own image generation tool. 4. None of these: skip it and write it into `report.md` | First choice |

Decide the kind first, then follow its section. Never take a figure of a question or of a
solution from the web, and never make one with an image generation tool: those two come
only from the source and from the drawing tools.

## 2. Figures of a question

1. Cut it from the source: follow `tm-doc-scan`; if you cannot load it, read
   `<plugin folder>/skills/tm-doc-scan/SKILL.md`. It crops each figure of a page into
   `media/`, and takes the images of a Word source into `media/` the same way. Point the
   question at that image, at the place where the source has the figure (`core.md`,
   section 1).
2. Keep it as the source shows it. Never add a detail to the figure of a question, least
   of all one that gives the answer away: the details of the answer belong to the figure
   of the solution (section 3).
3. Draw it again only in one of two cases:
   - the scan cannot be read: even cropped again from the source (from a PDF at a higher
     resolution, as `tm-doc-scan` says; a photo or a scan gives no sharper crop than the
     one you have), labels, numbers or lines of the figure stay unreadable, while what the
     figure shows is settled by its readable parts, the question and the options. Draw
     exactly that: every label, number and mark of the source, and nothing the source
     does not give. If what the figure shows is not settled, keep the crop: a blurred
     figure is better than an invented one;
   - the user asks for it, for example "vẽ lại hình câu 3".

   Draw it as section 6 says, and point the question at the new `.png` instead of the
   crop. The crop stays in `media/`.
4. A figure that the sources do not show at all is a missing figure, not one to draw:
   drawing it would invent content. Handle it as `core.md`, section 3, says for
   `DAT-01`. Draw it only when the user asks for it, from what the question gives.
5. Never search the web for the figure of a question, and never make it with an image
   generation tool.

## 3. Figures of a solution

When to add one depends on the setting `figures.solution_figures`:

- `auto`: add a static figure to a solution wherever it helps the reader follow the
  solution (section 5).
- `off`: add none on your own.

When the user asks for the figure of a named solution, make it whatever the setting says.

Where it comes from:

1. The question has a figure cut from the source, and it is usable: clear enough to
   read, and it shows the objects that the solution works on. Then draw the details of
   the answer onto it: an added line or point, a height, a marked angle or segment, a
   shaded region, the values read off a graph. `tm-tex-img` draws over an image cut from
   the source. The question keeps the figure cut from the source, and the solution points
   at the new `.png`.
2. Otherwise (the question has no figure, its figure is too blurred, or it does not show
   what the solution needs): draw a new figure with a drawing tool: `tm-tex-img` for
   geometry, the graph of a function, a variation or sign table, a diagram; `tm-plot` for
   a chart of data.
3. Never search the web for a solution figure, and never make it with an image
   generation tool.
4. If the drawing still fails after you corrected it the way the drawing skill says,
   leave the solution without that figure. Its text stays complete: a figure supports
   the solution and never replaces one of its steps.

## 4. Illustrations

An illustration is an image that the source exam does not have. Add one where it helps a
solution (section 5) while `figures.solution_figures` is `auto`, or where the user asks
for one. Never put an image into the statement of a question on your own: the question
copies the source (`core.md`, section 2).

Take the first of these steps that gives an image that meets the need, and stop there:

1. The web, when `figures.web_images` is `true`. Look for the image with your own search
   tool. Choose one that shows exactly what is needed, is clear and large enough, and
   carries no watermark and no text that does not belong to the exam. Then fetch it into
   the exam:

   ```
   python "<plugin folder>/tm.py" fetch-image "<image address>" --name <name> --project "<exam folder>"
   ```

   That is `fetch-image "<image address>" --name <name> --project "<exam folder>"`. It
   saves the image in `media/` as a JPEG (a PNG when it has a transparent background),
   writes its address into `media/sources.md`, and prints the path; a name that is
   taken gets `_2`, `_3`, so use the printed path. Exit code 1 (a bad address, not an image, too large, no
   connection): try the next result. Look at the saved image; if it does not meet the
   need, try the next result. Never point the `.md` at a web address: `build` takes
   images only from files and stops on a web address.
2. A drawing tool, when no image from the web fits or `figures.web_images` is `false`,
   and the thing can be drawn as a diagram or a chart: an apparatus, a circuit, a sketch
   of a map, a chart of data. Draw it as section 6 says.
3. Your own image generation tool, when the thing cannot be drawn that way,
   `figures.ai_images` is `true`, and you have such a tool. Save the image in `media/`
   under a name of plain ASCII letters, digits and `_` (for example
   `cau7_minhhoa.png`). Look at it: an image that shows something wrong is not used.
4. Nothing fits: no image fits, a setting turned the step off, or you have no image
   generation tool. Then skip the illustration and write it into `report.md` (section 9).
   The exam goes on without it.

## 5. Static figures and animations

Static figures are made automatically where they help: a solution that adds a line or a
point to a figure, reads a value off a graph, studies a function with a variation table,
compares numbers that a chart shows at a glance, or speaks of a thing the reader may never
have seen. Make none where it does not help: a solution that only computes, a figure that
repeats the question's figure and adds nothing, a picture for decoration.

An animation only when the user asks for one: the prompt asks for animations (section 4
of `SKILL.md` then sets `figures.animation` to `true`), or the user asks for the animation
of a named question. While `figures.animation` is `true`, add an animation to a solution
where the motion is the point: a point that moves along a curve, a graph that shifts, a
body that swings. Make it with `tm-animate` (section 6). The `.md` points at the `.gif`:
the Word file gets its last frame and the Testywhere page plays it.

The exam always needs the `.gif`, whatever `figures.animation_format` says: an `.mp4`
cannot go into the exam files. That setting, or the user, only decides whether an `.mp4`
is made as well. The command of `tm-animate` makes the format of that setting unless it
is told which format to make, so while the setting is `mp4`, name the `.gif` format first,
then make the `.mp4`. Before the `.md` points at the `.gif`, see that it is in `media/`.
Keep the `.mp4` in `media/` and name its path in your reply and in `report.md`.

## 6. Drawing a figure

Whenever this file says to draw, follow the drawing skill for everything about the
drawing: the source file, its name and its place in `media/`, the command, and what to do
when the command fails. If you cannot load the skill, read its file and follow that:

| To draw | Follow | Or read |
|---|---|---|
| Geometry, the graph of a function, a variation or sign table, a diagram, details drawn over a figure cut from the source | `tm-tex-img` | `<plugin folder>/skills/tm-tex-img/SKILL.md` |
| A chart of data | `tm-plot` | `<plugin folder>/skills/tm-plot/SKILL.md` |
| An animation | `tm-animate` | `<plugin folder>/skills/tm-animate/SKILL.md` |

Then come back here. When a drawing skill tells what to do after redrawing a figure that
an exam already shows, do section 8 of this file instead.

## 7. How the exam `.md` points at a figure

Every image of an exam lives in `media/`, and the `.md` points at it on a line of its own
(`core.md`, section 1):

- A figure cut from the source, or an image fetched from the web: the file that the
  command wrote in `media/`.
- A drawn figure: the `.png` that the drawing skill made, for example
  `![](media/cau3_loigiai.png)`. Never point at a `.jpg` of a drawn figure, and never
  convert, copy or save a drawn figure as a JPEG yourself: `build` makes the JPEG for the
  Word file each time it runs, and `export-md` and the Testywhere page do the same, so
  there is only one image to keep up to date. A `.png` with transparent pixels stays PNG.
- An animation: its `.gif`.
- A generated illustration: the file you saved in `media/`.

## 8. Redrawing a figure that the exam already shows

A figure is redrawn when the user asks to change it, or when you correct it while you
work on an existing exam.

1. Change it as the drawing skill says: its source file in place, under the same name.
   The new `.png` replaces the old one, so the `.md` still points at it and does not
   change. Still you must run `build` again, for every `.md` of the exam that shows the
   figure (a second set with `--platform <its platform code>`, as `SKILL.md` says).
   Until then the `.docx` keeps the old image, and `check` reports `TM-030` for it. If
   `build` stops with exit code 7, run `sync`, then `build` again.
2. A figure cut from the source that is drawn instead: change its link in the `.md` to
   the new `.png`. If the exam has a second set, its `.md` still points at the crop: make
   the second set again with `convert`, with the options that set was made with, as
   `SKILL.md`, section 6, step 5, says. Never change the link in the second `.md` by
   hand. Then do step 1.
3. If the exam has a base64 copy (a file ending in `_base64.md` next to its `.md`), run
   `export-md` again.
4. If the exam has a Testywhere page (an `.html` file in `testywhere/`), make it again:
   follow `tm-testywhere`; if you cannot load it, read
   `<plugin folder>/skills/tm-testywhere/SKILL.md`.

During the first run of a new exam nothing more is needed: `build` and the extra outputs
come later in that run (`SKILL.md`, section 5).

## 9. What goes into `report.md`

`core.md`, section 4, gives the layout. One row or line per figure, with its question:

- under `Needs review` (`Cần xem lại`): each figure of a question you redrew because the
  scan could not be read, with every label you had to guess; each figure of a question
  you kept blurred because what it shows was not settled; each illustration you
  generated with an image generation tool, so that the user checks it; each missing
  figure (`DAT-01`, as `core.md` says);
- under `Skipped steps` (`Bước bỏ qua`): each illustration you skipped, with the image
  that was meant and why; each solution figure that could not be drawn, with the error;
- under `Result`: each `.mp4` you made, with its path.

The address of each image fetched from the web is in `media/sources.md`; it needs no row.
