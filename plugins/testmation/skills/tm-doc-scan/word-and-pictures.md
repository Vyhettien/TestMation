# Word files and pictures

Read this file when a source is a Word file (`.docx`), a photo or scan of a page, or a
picture that is itself a figure (section 6 of `SKILL.md`). A PDF never needs it.

- **`.docx`**: run `python "<plugin folder>/tm.py" intake docx "<source>.docx" --out "<output folder>"`
  for the raw Markdown with its images (the images are already converted for an exam), and
  `python "<plugin folder>/tm.py" intake text "<source>.docx" --out "<output folder>"`
  for the `.txt` file. An image of the Word file that cannot be read is replaced by a note
  that starts with `[???`; it marks a figure that is missing. Tell the user, or leave it
  for `tm-create` inside an exam folder.

  Then have Word or LibreOffice draw the pages:
  `python "<plugin folder>/tm.py" preview "<source>.docx" --out "<output folder>/pages"`.
  Give it a tool time limit of at least 300 seconds (a cold Word can take minutes) and run
  it for one file at a time. It prints the path of every page image, one per line in page
  order (`<name>_page-001.png`, ...). Inside an exam folder leave out `--out`: the images
  go to `.testmation/preview/`, in the same subfolder there as the `.docx`
  (`.testmation/preview/raw/` for a file in `raw/`), and nothing is written into `raw/`.
  Outside an exam folder always give `--out`: without it the images land next to the
  `.docx`.

  Then compare the text with these page images as in section 4 of `SKILL.md`: for a Word file too, the
  page image wins. The `.txt` of a Word file has no page markers, so go through the page
  images in order and check each one against its part of the text. Look hardest at what
  Pandoc can lose: a formula made with MathType or another equation editor reaches Pandoc
  as a picture and leaves a gap in the text, and question numbers and option letters that
  Word adds by itself (automatic numbering) can come out different from the page.

  If `preview` cannot make the images, follow its message. When the page images cannot be
  had (no Word and no LibreOffice, the file is open in another program, or the conversion
  keeps failing), use the text as Pandoc gives it and tell the user that it was not
  checked against the pages.
- **A photo or scan of a page** (`.jpg`, `.png`, ...): the file is its own page image. Read
  its text from the image as in section 4 of `SKILL.md` and crop its figures with
  `python "<plugin folder>/tm.py" intake crop "<source>.jpg" --box <left,top,right,bottom> --name <name> --out "<output folder>"`
  (no `--page` and no `--dpi`; a multi-page TIFF needs `--page`). There is no `.txt`
  command for a picture: write `<source name>.txt` in the output folder yourself, each
  page under an image-only marker line of section 3 of `SKILL.md`.
- **A picture that is itself a figure** (a separate figure file): convert it with
  `python "<plugin folder>/tm.py" intake image "<source>" --out "<output folder>"`.
