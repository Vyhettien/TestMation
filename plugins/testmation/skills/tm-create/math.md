# tm-create: formulas

These rules hold for every formula of every exam `.md`, on every platform. `SKILL.md`
and `core.md` in this folder say when to read them.

`build` turns each formula into a Word equation with Pandoc. A command that Pandoc does
not know stops `build` with a warning. Many others build without any warning but change
or lose their content, or Word shows them badly; some (`\iint`, `\partial`, `\overbrace`)
build fine but are left out of the plugin on purpose. `build` does not
look for any of these: `check` does. So write only the syntax of section 2, rewrite
everything else as section 4 says, and leave a space as section 3 says. `check` reports
the mistakes of sections 1, 3 and 4, and the faults section 2 names (`check` says
"poor display"), each with its line and the spelling to write instead; the plugin's code
holds the same lists (`src/testmation/math.py`). The rest of section 2 is advice that no
tool checks.

## 1. Wrapping a formula

- Inside a line: `$...$`. As a block of its own: `$$...$$`, on a line of its own.
- No space right inside the dollar signs: write `$x$`, never `$ x $`.
- No digit right after the closing `$`: write `$x$ 5` or `$x5$`, never `$x$5`.
- No blank line inside `$$...$$`.
- Never `\(...\)` or `\[...\]`: Pandoc prints them as plain brackets. Escaped brackets
  around plain words stay allowed.
- Never a LaTeX command outside the dollar signs: `\dfrac{1}{2}` or `\begin{align}`
  written in the text disappears from the Word file.
- A dollar sign that is plain text is written `\$`.

Each of these mistakes leaves raw text in the Word file without a warning. A formula
inside the words of a formula, `\text{khi $x > 0$}`, makes `build` stop: write
`\text{khi }x > 0`.

## 2. What to write, group by group

This is the supported formula list. Each line names what the source shows and one way
to write it. The plugin's sample set holds every one of them and a corpus of 309 tested
formulas. The test suite builds them all and reads the Word math it gets for the faults
named here; the page images Word made of them were checked by eye.

### Toán

- Superscripts and subscripts: `x_1^2 + x_2^2 = a_{n+1}`.
- Fractions with `\frac` or `\dfrac`: `\dfrac{1}{2} + \frac{a}{b}`. Prefer `\dfrac`.
- Roots: `\sqrt{x^2 + 1} + \sqrt[3]{8}`.
- Absolute value: `\left| x - 1 \right| = |2x|`.
- Brackets that grow with their content, `\left..\right`: `\left( \dfrac{1}{2} \right)^n`.
- Systems with `cases`: `\begin{cases} x + y = 3 \\ x - y = 1 \end{cases}`.
- Systems and alternatives with `array`: `\left\{ \begin{array}{l} .. \end{array} \right.`
  for a system, `\left[ \begin{array}{l} x = 1 \\ x = 2 \end{array} \right.` for an
  alternative.
- Trigonometric functions: `\sin^2\,x + \cos^2\,x = 1`; `\sin`, `\cos`, `\tan`, `\cot`,
  `\operatorname{tg}`, `\operatorname{cotg}`, `\arcsin` and the others of section 3,
  spaced as section 3 says.
- Exponential functions: `y = e^{x} + 2^{x+1}`.
- Logarithms: `\log_a\,b + \ln\,x`; also `\lg\,x`, `\exp\,x`.
- Limits: `\lim_{x \to 0}\,\dfrac{\sin\,x}{x} = 1`; also `\max_{[a; b]}\,f(x)`.
- Derivatives: `f'(x) = 3x^2 - 2x`.
- Integrals: `\int_0^1 {x^2\,\mathrm{d}x}`; the bounds after integration:
  `\left. F(x) \right|_a^b`. After an integral with bounds, put the whole integrand and
  its `\mathrm{d}x` in braces: `\int_a^b {f(x)\,\mathrm{d}x}`. Without the braces Word
  puts only the first letter under the integral and shows `f (x)` with a gap, or a wide
  gap before `dx`. A bracket or a bar of the integrand goes inside the braces whole,
  signs and all: `\int_1^2 {(2x + 1)\,\mathrm{d}x}`, `\int_0^2 {|x - 1|\,\mathrm{d}x}`;
  never `\int_1^2 {(2x} + 1)`. An integral without bounds needs no braces.
- Sums: `\sum_{k=1}^{n} k`. The same braces for a sum or product with bounds whose term
  has more than one part: `\sum_{k=0}^{n} {C_n^k a^{n-k} b^k}`, `\sum_{k=1}^{n} {k(k+1)}`.
- Combinations, arrangements, factorials: `C_n^k + A_n^k + n!`.
- Sets: `A \cup B = \{1; 2; 3\}`; also `\in`, `\notin`, `\subset`, `\cap`, `\setminus`,
  `\mathbb{R}`. The empty set is `\emptyset`: Word draws `\varnothing` as the diameter
  sign ⌀.
- Logic: `\forall x \in \mathbb{R}: x^2 \ge 0`; also `\exists`, `\Rightarrow`,
  `\Leftrightarrow`, `\overline{P}`.
- Intervals and segments, a semicolon between the ends: `(-\infty; 2) \cup [3; +\infty)`,
  `[a; b]`.
- Vectors: `\overrightarrow{AB} + \vec{a}`.
- Angles: `\widehat{ABC} = 60^\circ`.
- Arcs: `\wideparen{AB}`.
- Parallel and perpendicular: `AB \parallel CD,\; d \bot (P)`. Write `\bot` for
  "perpendicular": Word glues `\perp` to its neighbours.
- Working over several lines, with `aligned`:
  `\begin{aligned} A &= (a + b)^2 \\ &= a^2 + 2ab + b^2 \end{aligned}`. This is the only
  way to break a formula into lines; `overflow.md` uses it for a formula that runs off
  the page.

### Vật lí

- Units in upright letters, with `\text{}` or `\mathrm{}`: `v = 5\text{ m/s}`, or
  `F = 10\,\mathrm{N}` (a thin space before the unit).
- Degrees: `30^\circ`. Degrees Celsius: `25^\circ\mathrm{C}`.
- Ohm: `R = 10\,\Omega`. Micro: `C = 2\,\mu\mathrm{F}`.
- Greek letters: `\alpha, \beta, \lambda, \omega, \varphi, \Delta`.
- Nuclide symbols: `{}^{14}_{6}\mathrm{C}`.

### Hóa học

- Formulas and ions, always inside `\mathrm{}`: `\mathrm{H_2SO_4}, \mathrm{Fe^{3+}}, \mathrm{SO_4^{2-}}`.
- Reaction arrow: `\mathrm{2H_2 + O_2 \rightarrow 2H_2O}`.
- Equilibrium arrow: `\mathrm{N_2 + 3H_2 \rightleftharpoons 2NH_3}`.
- Conditions above or below the arrow, with `\xrightarrow` or `\overset`:
  `\mathrm{2KClO_3 \xrightarrow{t^\circ} 2KCl + 3O_2}`; below the arrow:
  `\xrightarrow[\text{xt}]{t^\circ}`. The arrow does not grow with a long condition; it
  stays readable.
- Gas and precipitate: `\mathrm{CaCO_3 \downarrow}, \mathrm{CO_2 \uparrow}`. When a `+`
  or `-` follows the arrow, put an empty group `{}` between them:
  `\mathrm{BaCl_2 + H_2SO_4 \rightarrow BaSO_4 \downarrow {} + 2HCl}`. Without it Word
  reads the plus as a sign and shows `↓ +2HCl`.

### Sinh học

- Genotypes as fractions: `\dfrac{AB}{ab}`.
- Sex chromosomes: `X^{A}X^{a}`.
- Crosses: `AaBb \times aabb`.
- Male and female signs, typed as characters: `♂\,AA \times ♀\,aa`.

### Trình bày

- Words inside a formula: `\text{với } x > 0` (the space inside the braces is kept).
- Bold: `\mathbf{F}`. Italic: `\textit{abc}`. Only for letters without Vietnamese
  marks: Word shows `\textbf{chú ý}` with `ú ý` plain. Write Vietnamese words upright
  with `\text{chú ý}`, or put them outside the formula in Markdown bold or italic.
- Decimal comma, never a decimal point, in braces: `2{,}5`.
- An equation number typed by hand: `x + y = 3 \quad (1)`.
- A table is a Markdown table outside any formula, with one formula per cell where
  needed, for example a cell that holds `f(x) = x^2` between dollar signs. Never a table
  inside a formula.

Syntax that is in neither list (`math.SUPPORTED` or `math.UNSUPPORTED`) but that Pandoc converts (a matrix,
`\boxed`, `\cancel`, `\binom`) is not blocked, but nothing guarantees how Word shows it.
Use it only when the source needs it.

## 3. A thin space around function names

Word glues a function name to its neighbours: `\sin x` comes out as `sinx`, `2\sin x` as
`2sin x`. Write a thin space `\,`:

- after the name, after its exponent or its base: `\sin\,x`, `\cos\,2x`, `\ln\,x`,
  `\log_a\,b`, `\sin^2\,x`, `\operatorname{tg}\,x`, `\sin\,\alpha`, `\det\,A`;
- before the name when a letter, a digit, a Greek letter or a closing bracket stands
  right before it: `2\,\sin\,x\,\cos\,x`, `A\,\cos(\omega t + \varphi)`.

`\lim`, `\max`, `\min`, `\sup`, `\inf` are glued the same way to what follows, with or
without a subscript. Word puts the subscript below the name, or after it inside a line,
and the name still touches what comes next: `\max_{[a; b]} f(x)` comes out as `maxf(x)`.
Put the space after the subscript: `\max_{[a; b]}\,f(x)`, `\lim_{x \to 0}\,f(x)`,
`\lim\,u_n = 0`, `\min\,f`, `\sup\,A`.

A bracket or a bar keeps the name apart on its own, so write no space before it:
`\sin(x)`, `\cos(4\pi t)`, `A\,\cos(\omega t + \varphi)`, never `\cos\,(4\pi t)`, which Word
shows with a gap, `cos (4πt)`. No space is needed either after an operator, a relation,
`\int` or `\sum`: `\sin\left( x + 1 \right)`, `\ln|x|`, `\max_{[a; b]} |f(x)|`,
`a \cdot \sin\,x`, `\int_0^{\pi} {\sin\,x\,\mathrm{d}x}`. The names that need it are
`\sin`, `\cos`, `\tan`, `\cot`, `\sec`, `\csc`, `\arcsin`, `\arccos`, `\arctan`, `\sinh`,
`\cosh`, `\tanh`, `\coth`, `\ln`, `\lg`, `\log`, `\exp`, `\det`, `\gcd`, `\deg`, `\arg`,
`\dim`, `\ker`, every `\operatorname{...}`, and `\lim`, `\max`, `\min`, `\sup`, `\inf`.

## 4. Never write these; write this instead

Each line names commands, then what to write instead of every one of them, then an
example. `..` marks what you copy from the source: `check` fills it in with what you
actually wrote, for example `\tag{2}` becomes `\qquad (2)`. "Delete it" means: delete the
command and its settings (a colour, a length) and keep its content. "No supported
spelling" means: follow section 5.

### Toán

- `\cfrac`, `\tfrac`: `\dfrac` (`\cfrac{1}{1 + \cfrac{1}{x}}` becomes
  `\dfrac{1}{1 + \dfrac{1}{x}}`; `\tfrac` is drawn as a/b on one line).
- `\dbinom`, `\tbinom`: `\binom` (`\dbinom{n}{k}` becomes `\binom{n}{k}`). In a THPT exam
  `C_n^k` is usually what the source means.
- `dcases`: `\begin{cases}`, with `\dfrac` inside.
- `rcases`, `drcases`: `\left. \begin{array}{l} .. \end{array} \right\}`
  (`\left. \begin{array}{l} x = 1 \\ x = 2 \end{array} \right\}`).
- `subarray`: `\substack{.. \\ ..}` (`\sum_{\substack{i = 1 \\ j = 1}} a_{ij}`).
- `\\` outside any environment, `\newline`, `\linebreak`: `\begin{aligned} .. \\ .. \end{aligned}`
  (`\begin{aligned} x &= 1 \\ y &= 2 \end{aligned}`).
- `\intertext`: no supported spelling inside a formula; split the formula in two and
  write the words between them as text.
- `\overarc`, `\arc`: `\wideparen` (`\wideparen{AB}`).
- `\norm`: `\left\| .. \right\|` (`\left\| \vec{v} \right\|`).
- `\varnothing`: `\emptyset`. Word draws `\varnothing` as the diameter sign ⌀.
- `\perp`: `\bot` (`d \bot (P)`). Word glues `\perp` to its neighbours, `d⟂(P)`; `\bot`
  is spaced like `\parallel`.
- `\bf`: `\mathbf{..}` (`{\bf x}` becomes `\mathbf{x}`).
- `\it`: `\mathit{..}`.
- `\rm`: `\mathrm{..}`.
- `\sf`: `\mathsf{..}`.
- `\tt`: `\mathtt{..}`.
- `\cal`: `\mathcal{..}`.
- `\iint`, `\iiint`, `\iiiint`, `\idotsint`, `\oint`, `\oiint`, `\oiiint` (multiple and
  line integrals), `\nabla`, `\partial` (partial derivatives): no supported spelling; they
  are outside the THPT programme.
- `\underbrace`, `\overbrace`: no supported spelling. Both are omitted on purpose;
  `\underbrace` would also be drawn with a small brace that does not stretch over the
  terms.

### Vật lí

The packages `siunitx` and `physics` are not supported at all.

- `\SI`, `\qty`: `..\,\mathrm{..}` (`\SI{5}{m/s}` becomes `5\,\mathrm{m/s}`).
- `\si`, `\unit`: `\mathrm{..}` (`\mathrm{m/s}`).
- `\SIrange`, `\qtyrange`: `..\text{–}..\,\mathrm{..}` (`\SIrange{1}{2}{m}` becomes
  `1\text{–}2\,\mathrm{m}`).
- `\numrange`: `..\text{–}..`.
- `\ang`: `..^\circ` (`\ang{30}` becomes `30^\circ`).
- `\num`: `..{,}..` (`\num{2,5}` becomes `2{,}5`). `\num{2,5}` silently becomes `2.5` and
  loses the decimal comma.
- `\degree`, `\textdegree`: `^\circ`.
- `\celsius`, `\degreeCelsius`: `^\circ\mathrm{C}`.
- `\ohm`: `\Omega`.
- `\micro`: `\mu`.
- `\meter`, `\metre`, `\milli`: `\mathrm{m}`.
- `\second`: `\mathrm{s}`. Pandoc draws `\second` as the double prime ″ without a warning.
- `\kilogram`: `\mathrm{kg}`.
- `\gram`: `\mathrm{g}`.
- `\newton`: `\mathrm{N}`.
- `\joule`: `\mathrm{J}`.
- `\watt`: `\mathrm{W}`.
- `\volt`: `\mathrm{V}`.
- `\ampere`: `\mathrm{A}`.
- `\hertz`: `\mathrm{Hz}`.
- `\kelvin`: `\mathrm{K}`.
- `\mole`: `\mathrm{mol}`.
- `\pascal`: `\mathrm{Pa}`.
- `\coulomb`: `\mathrm{C}`.
- `\farad`: `\mathrm{F}`.
- `\henry`: `\mathrm{H}`.
- `\tesla`: `\mathrm{T}`.
- `\weber`: `\mathrm{Wb}`.
- `\liter`, `\litre`: `\mathrm{L}`.
- `\electronvolt`: `\mathrm{eV}`.
- `\kilo`: `\mathrm{k}`.
- `\mega`: `\mathrm{M}`.
- `\nano`: `\mathrm{n}`.
- `\centi`: `\mathrm{c}`.
- `\per`: `/` (`\mathrm{m/s}`).
- `\squared`: `^2`.
- `\cubed`: `^3`.
- `\dv`, `\derivative`: `\dfrac{\mathrm{d}..}{\mathrm{d}..}` (`\dv{y}{x}` becomes
  `\dfrac{\mathrm{d}y}{\mathrm{d}x}`).
- `\dd`: `\mathrm{d}`. Word draws `\dd` as the double-struck ⅆ.
- `\vb`: `\mathbf`.
- `\va`: `\vec`.
- `\vu`: `\hat{\mathbf{..}}`.
- `\vdot`: `\cdot`.
- `\cross`: `\times`.
- `\abs`: `\left| .. \right|` (`\left| x \right|`).
- `\eval`: `\left. .. \right|` (`\eval{x^2}_0^1` becomes `\left. x^2 \right|_0^1`).
- `\quantity`: `\left( .. \right)`.
- `\mqty`: `\begin{matrix} .. \end{matrix}`.
- `\pmqty`: `\begin{pmatrix} .. \end{pmatrix}`.
- `\bmqty`: `\begin{bmatrix} .. \end{bmatrix}`.
- `\vmqty`: `\begin{vmatrix} .. \end{vmatrix}`.
- `\Tr`: `\operatorname{Tr}`.
- `\pdv`, `\fdv`, `\grad`, `\gradient`, `\curl`, `\divergence`, `\laplacian`, `\bra`,
  `\ket`, `\braket`, `\expval`, `\comm`, `\order`: no supported spelling; partial
  derivatives, vector calculus and quantum notation are outside the THPT programme.

### Hóa học

- `\ce`, `\ch`: `\mathrm{..}` with `_`, `^` and `\rightarrow` (`\ce{H2SO4}` becomes
  `\mathrm{H_2SO_4}`).
- `\pu`: `..\,\mathrm{..}` (`\pu{5 m/s}` becomes `5\,\mathrm{m/s}`).
- `\isotope`: `{}^{..}_{..}\mathrm{..}` (`\isotope[14][6]{C}` becomes `{}^{14}_{6}\mathrm{C}`).
- `\xrightleftharpoons`: `\overset{..}{\rightleftharpoons}`.
- `\xleftrightarrow`: `\overset{..}{\longleftrightarrow}`.
- `\xlongequal`: `\overset{..}{=}`.
- `\xRightarrow`: `\overset{..}{\Longrightarrow}`.

### Trình bày

- `\color`, `\textcolor`, `\colorbox`, `\fcolorbox`: delete it, with its colours
  (`\textcolor{red}{x + 1}` becomes `{x + 1}`); formulas are black only. `\color` is even
  dropped without a warning.
- `\tiny`, `\scriptsize`, `\footnotesize`, `\small`, `\normalsize`, `\large`, `\Large`,
  `\LARGE`, `\huge`, `\Huge`: delete it.
- `\displaystyle`, `\textstyle`, `\scriptstyle`, `\scriptscriptstyle`: delete it; they
  change nothing in Word. A fraction is full size with `\dfrac` in a `$$` block.
- `\tag`: `\qquad (..)` (`\tag{1}` becomes `\qquad (1)`). `\tag{1}` silently loses its
  number.
- `\ref`, `\eqref`: `(..)`, the number written by hand.
- `\hphantom`, `\vphantom`: `\phantom`.
- `\smash`, `\require`, `\noindent`, `\centering`: delete it.
- `\hskip`: `\quad` (`\hskip 1em` becomes `\quad`).
- `\kern`, `\mkern`: `\,` (`\kern 2pt` becomes `\,`).
- `\cancelto`: `\cancel{..} \to ..` (`\cancel{x} \to 0`).
- `\fbox`: `\boxed`.
- `\enclose`, `\rule`, `\raisebox`: no supported spelling. A blank to fill in is written
  as text outside the formula.
- `\def`: `\newcommand`; better still, write the macro out in full.
- `\verb`: `\texttt{..}`.
- `\hbox`: `\text`.
- `\emph`: `\textit`.
- `\unicode`: `→`, or whichever character it names, typed as itself (`\unicode{x2192}`
  becomes `→`).
- `tabular`, `\hline`, `\cline`, `\hdashline`, an array column rule (a `|` in `{c|c}`):
  no supported spelling inside a formula; a table is a Markdown table (section 2). The
  rules of `\hline` and `|` are lost without a warning.
- `\heva`: `\left\{ \begin{array}{l} .. \end{array} \right.`.
- `\hoac`: `\left[ \begin{array}{l} .. \end{array} \right.`.
- `\tg`: `\operatorname{tg}`. Add the space of section 3.
- `\cotg`: `\operatorname{cotg}`.
- `\arctg`: `\operatorname{arctg}`.
- `\arccotg`: `\operatorname{arccotg}`.
- `\cotan`: `\operatorname{cotan}`.
- `\footnote`, `\href`, `\url`: no supported spelling inside a formula; write the note
  or the link in Markdown outside it.
- `\tikz`, `\tkzTabInit`, `\includegraphics`: no supported spelling; a drawing is never a
  formula. Make it a figure (`figures.md` says which figure skill draws it).

Bold or italic around a letter with a Vietnamese mark (`\textbf{chú ý}`, `\mathbf`,
`\textit`, `\mathit`, `\boldsymbol`, `\bm`): write it upright with `\text{..}` (section
2, Trình bày).

## 5. A formula you cannot write in supported syntax

1. If the content is part of the THPT programme, it can be written: use section 2 and
   the replacements of section 4.
2. If not (a double integral, a partial derivative, `\nabla`, a brace under terms), write
   the closest form that keeps the meaning with the syntax of section 2, for example
   `f'_x` for a partial derivative, or the label of a brace in words next to the
   formula. Never leave the unsupported command in the `.md`: `check` reports it, even
   when `build` would convert it without a warning (`\iint`, `\partial`, `\overbrace`).
3. Then add a row to `report.md`: name the question, quote the formula of the source
   and say what you wrote instead (`core.md`, section 3).

## 6. Never write Word math code

Never write Word math code (OMML), Word XML or a raw block such as
` ```{=openxml} ` to get an effect that Pandoc does not give: colour, a stretching
brace, an arrow that grows with its text. `build` refuses raw blocks, and version 1 of
the plugin makes every formula from the `.md` alone. Rewrite the formula instead.

## 7. Program code (Tin học)

A variable name, a statement, a function call or an expression written in the syntax of
the program in a code block (`range(1, 4)`, `s = s + i`, a printed value `6`) is written
as plain text, exactly as in the code, when a question, an option or a solution repeats
it: never between dollar signs. A mathematical formula of a Tin học question (a
complexity, a storage calculation) is still written between dollar signs:
`$O(n^2)$`, `$2^{10}\text{ byte}$`.
