# Overflow check: look at the pages

Do this after `build`, for every `.docx` of the exam. The goal: nothing runs past the right
margin and nothing is cut. Fix the `.md` and build again. Never edit the `.docx`.

## 1. Make the page images

```
python "<plugin folder>/tm.py" preview "<exam folder>/<name>.docx"
```

Run it with a tool timeout of at least 300 seconds. A cold Word can take minutes, and after
its own time limit `preview` still needs time to end the hidden Word it started; a shell
tool that ends `preview` first leaves that Word running.
Run `preview` for one `.docx` at a time, never several at once.

- Exit code 0: the output is one `.png` path per line, one per page, in page order. For a
  `.docx` in an exam folder the images are in `<exam folder>/.testmation/preview/` (in the
  same subfolder there as the `.docx`, for one in a subfolder). For any other `.docx` they
  are next to it; `--out <folder>` names another folder.
- Exit code 2: the call is wrong (the file is not a `.docx`). Correct the call.
- Exit code 1 and the message says the file was not found: the path is wrong. Correct it.
- Exit code 1 for any other reason: read the message, then go to "When preview cannot make
  the images".

The images are working files. Each run replaces them. Use only the paths of the latest run.

## 2. Look at every page

Open every image, not only the first. Each image is one whole page. First find the
margins. The left margin is where the lines of text start (the question lines). The right
margin is as far from the right edge of the image as the left margin is from the left edge:
the page margins are equal. Body text is not justified, so its lines stop at different
places before the right margin; do not take the end of a long line for the margin. Then
look for these signs.

- **A formula past the right margin.** A row of a formula ends further right than the right
  margin, even when every term is visible. Often the row runs on to the right edge of the
  image and stops there, after a `+` or inside a bracket, and the terms that should follow
  are missing. Such a row often starts at the left margin instead of sitting centred like
  the others.
- **A formula with a broken first line.** The left side (`T`, `f(x)`, `A`) stands alone on
  one line, and the next line starts at the left margin with `=`. The part after the `=` is
  wider than the line: a fraction, a root, a matrix, or a row of `cases`. It usually runs
  past the right edge too.
- **A cut table cell.** A formula in a cell stops at the edge of the cell. Or a number or a
  word is split over two or more lines inside its cell: `111` above `1` where the `.md` has
  `1111`.
- **A cut image.** A tall image starts on a new page, leaves a gap at the bottom of the page
  before, and its own bottom is missing. Or an image runs past the right edge.

Where a row ends decides: a row that ends inside the right margin overflows, whether or not
anything is cut. Compare with the `.md` only to see what was cut: count the terms of the
formula, read the last digits of the number.

Leave alone a long formula that already sits on several lines inside the margins. Word
breaks a formula by itself before `+`, `-` and `=`. It never breaks inside a fraction, a
root, a matrix, a row of `cases` or a row of `aligned`.

## 3. Fix the `.md`

**Formula.** Break it into rows with `aligned`. Put `&` before the `=` of the first row.
Start every continuation row with `&\quad {} +` (or `{} -`); without the `{}` the sign
sticks to the next term.

Before, the first row runs off the page:

```
$$\begin{aligned} P &= (x+1)^2 + (x+2)^2 + (x+3)^2 + (x+4)^2 + (x+5)^2 + (x+6)^2 + (x+7)^2 + (x+8)^2 + (x+9)^2 + (x+10)^2 \\ &= 10x^2 + 110x + 385 \end{aligned}$$
```

After:

```
$$\begin{aligned}
P &= (x+1)^2 + (x+2)^2 + (x+3)^2 + (x+4)^2 + (x+5)^2 \\
&\quad {} + (x+6)^2 + (x+7)^2 + (x+8)^2 + (x+9)^2 + (x+10)^2 \\
&= 10x^2 + 110x + 385
\end{aligned}$$
```

- Every row of `aligned` must fit by itself. Keep each row well short of the line. When in
  doubt, use one more row.
- Never add a row to `cases`: each row of a system is an equation or a condition of its
  own, and an extra row changes the system. Give the long part of a row that is too wide a
  name, as below, and keep the rows as they are.
- A fraction, root or matrix cannot be broken inside. Give the long part a name: write
  `T = \dfrac{A}{\cos\,x + \cos\,2x}`, then give `A` in a formula of its own, broken with
  `aligned` when it is long.
- Never leave a blank line inside `$$ ... $$`: the formula vanishes from the `.docx`
  without any warning, and the page then looks clean. Write the rows on lines that follow
  each other, as in the example.
- Keep every term, in the same order. Change the layout, never the mathematics.

**Table.** Split a table that has many columns into two tables and repeat the first column
in both. Or move a long formula out of its cell into the text and leave a short name in the
cell. Shorten long header text.

**Image.** Give the image a smaller size: `![](media/hinh01.png){width=50%}` (a share of
the line width) or, for a tall image, `![](media/hinh01.png){height=8cm}`. The other side
shrinks with it.

## 4. Build and look again

Run `build`, then `check`, then `preview`, and look at all the new images: a fix can push
content onto another page. Repeat until every page is clean. If one spot still overflows
after three rounds, stop, and name that question and page in `report.md`.

When the exam is made for a second platform too, fix only the primary `.md`. Then run
`convert` and `build` again for the second set and preview its `.docx` as well. Never fix
the second `.md` by hand: the two sets would no longer match.

## When preview cannot make the images

Never stop the run for this. Skip the overflow check, finish the other steps, and say in
`report.md` that the pages were not looked at, with the reason:

- **Neither Word nor LibreOffice on the machine.** Write that the overflow check was skipped
  for this reason, and that long formulas, wide tables and large images should be checked by
  eye in the `.docx`.
- **The `.docx` is open in Word or another program.** Do not close that program. Write that
  the check was skipped because the file was open, and that `preview` can run once it is
  closed.
- **Word or LibreOffice did not finish, or failed.** Run `preview` once more. If it fails
  again, write that the check was skipped and copy the message.

Never end Word or LibreOffice yourself (no `Stop-Process`, no `taskkill`): the user may have
documents open in them. When a message says that a hidden Word may still be running, or was
left because it shows a window, copy that message, with the process number it gives, into
`report.md` for the user. This holds even when the pages were made (exit code 0).
