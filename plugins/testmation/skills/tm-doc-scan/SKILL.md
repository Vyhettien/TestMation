---
name: tm-doc-scan
description: Read source files - PDF (with a text layer or scanned), page photos and Word files. Extracts the text with page markers, renders page images, reads scanned pages and crops figures to JPEG. Use for "quét file PDF này", "cắt các hình ở trang 3", "lấy chữ trong đề này ra file txt", "extract the text of this PDF". Works on any file, in or outside an exam folder; tm-create uses it to read sources.
argument-hint: '<PDF, Word, or image file path, e.g. "quét file D:/De_thi.pdf">'
---

# tm-doc-scan: page images, text and figures of a source

This skill turns a source file into what the next step needs: an image of every page,
the text of every page in a `.txt` file, and each figure cropped into its own image. It
works alone, in any folder, and needs no exam template. `tm-create` follows it to read
the sources of an exam.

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
   - Exit code 0: the plugin is ready. It prints the message language (`vi` or `en`);
     remember it for section 3. Continue with section 2.
   - Exit code 3, exit code 9009, the message "Python was not found", or no `python`
     command at all: TestMation is not set up on this machine yet. Follow the `tm-setup`
     skill of this plugin. If you cannot load that skill, read
     `<plugin folder>/skills/tm-setup/SKILL.md` and follow it. When setup is finished,
     come back here and do what the user asked.
   - Any other exit code: show the message to the user and stop.

Every command of this skill is a subcommand of `intake`, run as
`python "<plugin folder>/tm.py" intake <subcommand> ...`, except `preview`, which draws the
pages of a Word file (section 6). Before you use a subcommand for the first time, read
`python "<plugin folder>/tm.py" intake <subcommand> --help` (for `preview`:
`python "<plugin folder>/tm.py" preview --help`). Never guess an option.

## 2. Where the results go

An exam folder is a folder that contains `.testmation/project.json`. Whether a source is
inside one never depends on the working folder: the place of the source file decides.

- **Inside an exam folder** (for example a file in its `raw/`): `intake` ignores `--out`.
  Page images go to `.testmation/pages/` (those of a Word file to `.testmation/preview/`),
  the `.txt` file to `.testmation/` (a draft for the agent), cropped figures and images
  from Word files to `media/`.
- **Outside an exam folder**: everything goes to the folder given with `--out`; without
  `--out`, to the working folder. Use the folder the user names, else the working folder;
  below it is `<output folder>`. Here the products are the cropped images and the `.txt`
  file. The page images are only working files: render them into
  `<output folder>/pages` (`--out "<output folder>/pages"`) so they stay out of the way.
  Never create `media/` or `report.md` outside an exam folder.

Never write into the folder of a source file unless it is the output folder, and never
move, rename or change a source file.

## 3. PDF: page images and text

Page numbers in `--page`, `--pages`, the image names and the marker lines are positions in
the file, counted from 1: the first page of the file is page 1, whatever number is printed
on it.

1. Render the page images:

   ```
   python "<plugin folder>/tm.py" intake pages "<source>.pdf" --out "<output folder>/pages"
   ```

   It prints the path of every image it writes, one per line
   (`<name>_page_001.png`, ...). Inside an exam folder leave out `--out`.
2. Extract the text:

   ```
   python "<plugin folder>/tm.py" intake text "<source>.pdf" --out "<output folder>"
   ```

   It writes `<name>.txt` and prints how many pages have no text layer. Each page starts
   with a marker line in the message language: `=== Page N ===` or `=== Trang N ===` for
   a page with a text layer, `=== Page N (image only) ===` or
   `=== Trang N (chỉ có ảnh) ===` for a page without one (a scan). Inside an exam folder
   leave out `--out`.
3. A long document can be done a few pages at a time, and a request for some pages only
   needs only those: both subcommands take `--pages` (for example `--pages 1-4`). With
   `--pages`, `intake text` writes `<name>_p<pages>.txt`, so each chunk keeps its own
   file.
4. The user may name a page by the number printed on it, and a file often numbers its
   pages differently (a cover or front pages that are not counted). If the printed
   numbers differ from the positions, find the page image that shows that printed number
   and use its position; tell the user which page of the file you used.
5. A `.txt` file that already holds text you checked or wrote from the page images
   (`<name>.txt` or `<name>_p<pages>.txt`, from an earlier request or a run that was cut
   off) is finished work: use it as it is, and do not run `intake text` for those pages
   again, because it replaces the file without asking.

## 4. Compare the text with the page images

The page image is the truth. The text layer of a PDF can be wrong (poor text recognition,
old fonts that map letters to the wrong characters, symbols lost), so never use the text
until you have checked it. The same holds for the text of a Word file, checked against the
page images `preview` makes of it (section 6).

1. Compare every page of the text with its page image: open the image and read it
   against the text of that page. Look hardest at Vietnamese diacritics, formulas,
   subscripts and superscripts, signs such as `≤`, `≥`, `≠`, `√`, `π`, and the order of
   lines in tables and columns. Formulas often come out of a text layer broken: numbers
   and letters scattered over several lines (for example `27 8 2 a b c = = =` for
   `a=log₂₇5, b=log₈7, c=log₂3`). Write such a formula again from the page image. Other
   errors look like plain text and carry no mark: minus and plus signs that disappear
   (`A(2;2; 3)` for `A(2;2;−3)`), exponents run into the number (`3,200.107` for
   `3,200·10⁷`), subscripts written as plain digits (`CO2` for `CO₂`), and two options
   that come out the same because a sign was lost. So read every formula and every
   number against the image, not only the ones that look broken.
2. Where they differ, the page image wins: change the text in the `.txt` file to what the
   page image shows. A `[???]` that `intake text` wrote stands for a character it could
   not read; replace it with what the page image shows.
3. A page marked image only has no text: read its text from the page image yourself and
   write it under that page's marker line in the `.txt` file. Keep the marker line, so
   the reader knows the text of that page was read from the image. There is no text
   recognition program in TestMation, and none is installed for this: you are the reader.
4. How to write the text you read yourself (an image-only page, or a part you write
   again from the image):
   - Formulas in TeX between `$...$` (for example `$\sqrt{x^2+1}$`), the way
     `intake text` writes the formulas of a Word file.
   - Each question, each option and each table row on a line of its own, even when the
     page puts four options on one line. Line breaks inside a paragraph that came from
     the command can stay as they are.
   - A table: one row per line, cells separated by ` | `. A header that spans several
     columns goes once on a line of its own, just above the header row it covers. A
     label printed beside the table (for example `M₁`) goes on the line before it.
   - Emphasis that a question relies on (for example "the underlined word"):
     `**bold**`, `*italic*` or `[word]{.underline}`.
5. Leave out what is not content, in the text `intake text` wrote as well as in the text
   you write: printed page numbers and running headers or footers (the marker line
   already gives the page), stamps, logos and scanning marks.
6. A spot you cannot read for sure (blurred, cut off, covered): guess it from the context
   and mark it `[???]` right after the guess, or write `[???]` alone when there is no
   reasonable guess. Never leave an unsure spot unmarked, and never stop to ask.
7. Text is small or blurred at the default 150 DPI: render that page again with
   `--pages <page> --dpi 300` (and the same `--out`; it replaces that page image) and read
   the new image.

## 5. Crop the figures

1. Look at each page image and find every figure: drawings, graphs, tables drawn as
   pictures, photos, diagrams. A table or a formula that can be written as text is text,
   not a figure. Logos, stamps, QR codes, decorations and cover photos are not figures.
2. For each figure, measure its box on the page image as fractions of the page width and
   height, from the top-left corner: `--box left,top,right,bottom`, each between 0 and 1
   (for example `0.12,0.40,0.55,0.62`). Measure on the image as you see it, scaled or not:
   a fraction is the same at any size. If you measure in pixels, divide by the width and
   the height of the page image as you see it. Include the whole figure with its labels (letters
   at the points, axis names, the caption that belongs to the drawing) and a small white
   margin; leave out the question text around it. Where the figure lies close to text or
   to another figure, put that edge in the white gap between them.
3. Crop it from the PDF itself, which gives a sharper image than the page image:

   ```
   python "<plugin folder>/tm.py" intake crop "<source>.pdf" --page <page> --box <left,top,right,bottom> --dpi 300 --name <name> --out "<output folder>"
   ```

   Name each crop `<source name>_p<page>_<n>`, where `<n>` counts the figures of that page
   from top to bottom (for example `de_toan_p3_1`); cropping the same figure again with
   the same name replaces the old file. The command prints the path of the image it
   wrote. Inside an exam folder leave out `--out`; the image goes to `media/`.
4. Look at every crop. If part of the figure is cut off, make the box larger; if it holds
   question text or a piece of another figure, make it smaller; then crop it again with
   the same name. Repeat until the crop shows the whole figure and nothing else.
5. In the `.txt` file, at the place of each figure, write the image's file name on a line
   of its own in square brackets (for example `[de_toan_p3_1.jpg]`), so the reader knows
   where it belongs. A figure printed beside a question goes after the line of the
   question it belongs to, before its options.

## 6. Word files and pictures

A `.docx`, a photo or scan of a page (`.jpg`, `.png`, ...) or a picture that is itself a
figure: read `word-and-pictures.md`, in this skill's folder, and follow it. For a Word file
too the page image wins over the text, so it also makes page images of the `.docx`.

## 7. Finish

- If `tm-create` sent you here, go back to it: it uses the checked text and the crops,
  and records the `[???]` spots in `report.md`.
- Otherwise, wherever the source is, tell the user where the `.txt` file and the cropped
  images are (inside an exam folder: the `.txt` in `.testmation/`, the crops in
  `media/`), how many pages were read from the image, and every `[???]` you left, with
  its page. Do not start `tm-create`: the user asked only for this skill.

## Rules

- Never correct the content of the source: copy what the page shows, mistakes included.
  A wrong answer, a typo, a missing word or a question number that jumps stay as they
  are. Changing the text of the `.txt` file to match the page image (section 4) is not a
  correction of the source: the page is the source, the text layer is only a copy.
- A file that cannot be read: `intake` names it and goes on with the other files (exit
  code 1). Tell the user which file failed and why.
- If a `tm.py` command says it cannot write a file
  ("Access is denied" or "Permission denied"), your sandbox may be blocking it: some
  agents run commands in a sandbox that cannot write to `~/.testmation/`, the plugin
  folder or the output folder. Ask the user to allow the command to run outside the
  sandbox, then run it again. Never work around the block.
