"""Formula syntax that TestMation supports.

Every piece of formula knowledge lives here as data, plus small functions that read an
exam `.md` the way Pandoc does:

- SUPPORTED, UNSUPPORTED: the two columns of the supported formula syntax. UNSUPPORTED also holds the
  commands that Pandoc breaks or changes without a warning, each with the
  spelling to write instead. The sample set in tests/fixtures/math/ and the agent's
  guide skills/tm-create/math.md are tested against these lists.
- iter_formulas: every `$..$` and `$$..$$` formula of an exam `.md`, with its line.
- scan_formula: what one formula holds that Word will not show as written.
- delimiter_problems: formulas wrapped in a way that Pandoc leaves as raw text.

The fix is always a rewrite of the `.md` in supported syntax; hand-written Word math code is
never inserted.
"""

from __future__ import annotations

import bisect
import re
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from testmation.i18n import message

# Groups of the supported formula syntax: key -> the name used in that table.
GROUPS: dict[str, str] = {
    "math": "Toán",
    "physics": "Vật lí",
    "chemistry": "Hóa học",
    "biology": "Sinh học",
    "layout": "Trình bày",
}

# What a Finding is about.
KINDS: tuple[str, ...] = (
    "unsupported",  # the "not supported" column of 3.4, or broken in Pandoc
    "silent_change",  # converted, but content changes or is lost without a warning
    "poor_display",  # converted without a warning, but Word shows it worse than intended
    "delimiter",  # the formula is wrapped so that Pandoc leaves raw text
    "spacing",  # a function name glued to its neighbour
)


@dataclass(frozen=True)
class SupportedItem:
    """One item of the supported column of the supported formula syntax."""

    group: str  # key of GROUPS
    item: str
    sample: str  # TeX, without the `$` delimiters


@dataclass(frozen=True)
class UnsupportedItem:
    """One command that the agent must not write, and what to write instead.

    `replacement` is the spelling to write instead (`..` marks where the content goes);
    "" means delete the command and keep its content; None means there is no supported
    spelling, so the question is named in report.md. `rewritten` is `sample`
    written with the replacement, None when there is none.
    """

    group: str
    item: str  # as the agent writes it: `\cfrac`, `dcases` (an environment), `\\`
    key: str  # stable identifier, part of the error codes of `check`
    sample: str
    replacement: str | None
    rewritten: str | None
    kind: str = "unsupported"


@dataclass(frozen=True)
class Formula:
    """One formula of an exam `.md`."""

    line: int  # 1-based line of the opening delimiter
    column: int  # 1-based column of the opening delimiter
    tex: str  # the TeX between the delimiters, without surrounding white space
    display: bool  # `$$..$$`
    raw: str  # the formula as written, with its delimiters


@dataclass(frozen=True)
class Finding:
    """Something in an exam `.md` that Word will not show as written."""

    line: int
    key: str
    command: str  # what was found, as written
    replacement: str | None  # what to write instead; "" = delete it; None = no supported spelling
    kind: str  # one of KINDS


SUPPORTED: tuple[SupportedItem, ...] = (
    SupportedItem("math", "superscripts and subscripts", "x_1^2 + x_2^2 = a_{n+1}"),
    SupportedItem("math", "fractions", "\\dfrac{1}{2} + \\frac{a}{b}"),
    SupportedItem("math", "roots", "\\sqrt{x^2 + 1} + \\sqrt[3]{8}"),
    SupportedItem("math", "absolute value", "\\left| x - 1 \\right| = |2x|"),
    SupportedItem("math", "stretchy brackets", "\\left( \\dfrac{1}{2} \\right)^n"),
    SupportedItem("math", "systems with cases", "\\begin{cases} x + y = 3 \\\\ x - y = 1 \\end{cases}"),
    SupportedItem(
        "math",
        "systems and alternatives with array",
        "\\left[ \\begin{array}{l} x = 1 \\\\ x = 2 \\end{array} \\right.",
    ),
    SupportedItem("math", "trigonometric functions", "\\sin^2\\,x + \\cos^2\\,x = 1"),
    SupportedItem("math", "exponential functions", "y = e^{x} + 2^{x+1}"),
    SupportedItem("math", "logarithms", "\\log_a\\,b + \\ln\\,x"),
    SupportedItem("math", "limits", "\\lim_{x \\to 0}\\,\\dfrac{\\sin\\,x}{x} = 1"),
    SupportedItem("math", "derivatives", "f'(x) = 3x^2 - 2x"),
    SupportedItem("math", "integrals", "\\int_0^1 {x^2\\,\\mathrm{d}x}"),
    SupportedItem("math", "sums", "\\sum_{k=1}^{n} k"),
    SupportedItem("math", "combinations, arrangements, factorials", "C_n^k + A_n^k + n!"),
    SupportedItem("math", "sets", "A \\cup B = \\{1; 2; 3\\}"),
    SupportedItem("math", "logic", "\\forall x \\in \\mathbb{R}: x^2 \\ge 0"),
    SupportedItem("math", "intervals and segments", "(-\\infty; 2) \\cup [3; +\\infty)"),
    SupportedItem("math", "vectors", "\\overrightarrow{AB} + \\vec{a}"),
    SupportedItem("math", "angles", "\\widehat{ABC} = 60^\\circ"),
    SupportedItem("math", "arcs", "\\wideparen{AB}"),
    SupportedItem("math", "parallel and perpendicular", "AB \\parallel CD,\\; d \\bot (P)"),
    SupportedItem(
        "math",
        "multi-line working with aligned",
        "\\begin{aligned} A &= (a + b)^2 \\\\ &= a^2 + 2ab + b^2 \\end{aligned}",
    ),
    SupportedItem("physics", "units with text or mathrm", "v = 5\\text{ m/s}"),
    SupportedItem("physics", "degrees", "30^\\circ"),
    SupportedItem("physics", "degrees Celsius", "25^\\circ\\mathrm{C}"),
    SupportedItem("physics", "ohm", "R = 10\\,\\Omega"),
    SupportedItem("physics", "micro", "C = 2\\,\\mu\\mathrm{F}"),
    SupportedItem("physics", "Greek letters", "\\alpha, \\beta, \\lambda, \\omega, \\varphi, \\Delta"),
    SupportedItem("physics", "nuclide symbols", "{}^{14}_{6}\\mathrm{C}"),
    SupportedItem("chemistry", "formulas and ions with mathrm", "\\mathrm{H_2SO_4}, \\mathrm{Fe^{3+}}, \\mathrm{SO_4^{2-}}"),
    SupportedItem("chemistry", "reaction arrow", "\\mathrm{2H_2 + O_2 \\rightarrow 2H_2O}"),
    SupportedItem("chemistry", "equilibrium arrow", "\\mathrm{N_2 + 3H_2 \\rightleftharpoons 2NH_3}"),
    SupportedItem("chemistry", "conditions on arrows", "\\mathrm{2KClO_3 \\xrightarrow{t^\\circ} 2KCl + 3O_2}"),
    SupportedItem("chemistry", "gas and precipitate arrows", "\\mathrm{CaCO_3 \\downarrow}, \\mathrm{CO_2 \\uparrow}"),
    SupportedItem("biology", "genotypes as fractions", "\\dfrac{AB}{ab}"),
    SupportedItem("biology", "sex chromosomes", "X^{A}X^{a}"),
    SupportedItem("biology", "crosses", "AaBb \\times aabb"),
    SupportedItem("biology", "male and female signs", "\u2642\\,AA \\times \u2640\\,aa"),
    SupportedItem("layout", "text in formulas", "\\text{với } x > 0"),
    SupportedItem("layout", "bold", "\\mathbf{F}"),
    SupportedItem("layout", "italic", "\\textit{abc}"),
    SupportedItem("layout", "decimal comma", "2{,}5"),
    SupportedItem("layout", "hand-written equation numbers", "x + y = 3 \\quad (1)"),
    # A table is written as a Markdown table, with formulas in its cells; this is one cell.
    SupportedItem("layout", "tables in Markdown", "f(x) = x^2"),
)

_ALIGNED = "\\begin{aligned} .. \\\\ .. \\end{aligned}"
_ALIGNED_SAMPLE = "\\begin{aligned} x &= 1 \\\\ y &= 2 \\end{aligned}"
_IN_REPORT = None  # no supported spelling: name the question in report.md


def _u(group: str, item: str, key: str, sample: str, replacement: str | None, rewritten: str | None,
       kind: str = "unsupported") -> UnsupportedItem:
    return UnsupportedItem(group, item, key, sample, replacement, rewritten, kind)


def _no_effect(group: str, item: str, key: str, sample: str, rewritten: str, kind: str = "unsupported") -> UnsupportedItem:
    """A command whose effect Word cannot show: delete it, keep the content."""
    return UnsupportedItem(group, item, key, sample, "", rewritten, kind)


_SIZE_COMMANDS = ("tiny", "scriptsize", "footnotesize", "small", "normalsize", "large", "Large", "LARGE", "huge", "Huge")
_STYLE_COMMANDS = ("displaystyle", "textstyle", "scriptstyle", "scriptscriptstyle")
_MULTIPLE_INTEGRALS = ("iint", "iiint", "iiiint", "idotsint", "oint", "oiint", "oiiint")
_FONT_SWITCHES = {"bf": "mathbf", "it": "mathit", "rm": "mathrm", "sf": "mathsf", "tt": "mathtt", "cal": "mathcal"}
# siunitx and physics unit macros (siunitx is not supported), by what they print
# inside \mathrm{..}.
_UNIT_SYMBOLS: dict[str, str] = {
    "meter": "m", "metre": "m", "second": "s", "kilogram": "kg", "gram": "g", "newton": "N",
    "joule": "J", "watt": "W", "volt": "V", "ampere": "A", "hertz": "Hz", "kelvin": "K", "mole": "mol",
    "pascal": "Pa", "coulomb": "C", "farad": "F", "henry": "H", "tesla": "T", "weber": "Wb",
    "liter": "L", "litre": "L", "electronvolt": "eV", "degreeCelsius": "{}^\\circ C", "ohm": "\\Omega",
    "kilo": "k", "mega": "M", "milli": "m", "micro": "\\mu ", "nano": "n", "centi": "c",
    "per": "/", "squared": "^2", "cubed": "^3",
}
# What to write for a unit macro standing on its own in a formula.
_UNIT_SPELLINGS: dict[str, str] = {
    **{name: f"\\mathrm{{{symbol}}}" for name, symbol in _UNIT_SYMBOLS.items()},
    "degreeCelsius": "^\\circ\\mathrm{C}", "per": "/", "squared": "^2", "cubed": "^3",
}
# Pandoc does not know these; \second it knows, but as the double prime ″; \ohm and \micro have
# items of their own.
_UNIT_MACROS = tuple(name for name in _UNIT_SYMBOLS if name not in ("ohm", "micro"))

UNSUPPORTED: tuple[UnsupportedItem, ...] = (
    # --- Toán
    _u("math", "\\cfrac", "cfrac", "\\cfrac{1}{1 + \\cfrac{1}{x}}", "\\dfrac", "\\dfrac{1}{1 + \\dfrac{1}{x}}"),
    # \tfrac is drawn as a slanted a/b; \frac and \dfrac give an upright fraction.
    _u("math", "\\tfrac", "tfrac", "\\tfrac{1}{2}", "\\dfrac", "\\dfrac{1}{2}"),
    _u("math", "\\dbinom", "dbinom", "\\dbinom{n}{k}", "\\binom", "\\binom{n}{k}"),
    _u("math", "\\tbinom", "tbinom", "\\tbinom{n}{k}", "\\binom", "\\binom{n}{k}"),
    _u(
        "math", "dcases", "dcases",
        "f(x) = \\begin{dcases} \\frac{1}{x} & x > 0 \\\\ 0 & x \\le 0 \\end{dcases}",
        "\\begin{cases}",
        "f(x) = \\begin{cases} \\dfrac{1}{x} & x > 0 \\\\ 0 & x \\le 0 \\end{cases}",
    ),
    _u(
        "math", "rcases", "rcases",
        "\\begin{rcases} x = 1 \\\\ x = 2 \\end{rcases}",
        "\\left. \\begin{array}{l} .. \\end{array} \\right\\}",
        "\\left. \\begin{array}{l} x = 1 \\\\ x = 2 \\end{array} \\right\\}",
    ),
    *(
        _u("math", f"\\{name}", name, f"\\{name}_D f\\,\\mathrm{{d}}S", _IN_REPORT, None)
        for name in _MULTIPLE_INTEGRALS
    ),
    _u("math", "\\nabla", "nabla", "\\nabla f", _IN_REPORT, None),
    # Partial derivatives are outside the THPT programme (3.4), so \partial has no replacement.
    _u("math", "\\partial", "partial", "\\dfrac{\\partial f}{\\partial x}", _IN_REPORT, None),
    _u("math", "\\norm", "norm", "\\norm{\\vec{v}}", "\\left\\| .. \\right\\|", "\\left\\| \\vec{v} \\right\\|"),
    # The owner left both out (3.4). \underbrace would also be drawn as a small brace that does
    # not stretch; \overbrace is drawn right, but stays out with it.
    _u("math", "\\underbrace", "underbrace", "\\underbrace{1 + 1 + \\cdots + 1}_{n}", _IN_REPORT, None),
    _u("math", "\\overbrace", "overbrace", "\\overbrace{1 + 1 + \\cdots + 1}^{n}", _IN_REPORT, None),
    _u("math", "\\\\", "bare_linebreak", "x = 1 \\\\ y = 2", _ALIGNED, _ALIGNED_SAMPLE),
    _u("math", "\\newline", "newline", "x = 1 \\newline y = 2", _ALIGNED, _ALIGNED_SAMPLE),
    _u("math", "\\linebreak", "linebreak", "x = 1 \\linebreak y = 2", _ALIGNED, _ALIGNED_SAMPLE),
    # split into two formulas with the words between them, outside any formula.
    _u("math", "\\intertext", "intertext", "\\begin{aligned} x &= 1 \\intertext{nên} y &= 2 \\end{aligned}", _IN_REPORT, None),
    _u("math", "\\overarc", "overarc", "\\overarc{AB}", "\\wideparen", "\\wideparen{AB}"),
    _u("math", "\\arc", "arc", "\\arc{AB}", "\\wideparen", "\\wideparen{AB}"),
    # Pandoc writes \varnothing as the diameter sign ⌀ (U+2300), not the empty set ∅.
    _u("math", "\\varnothing", "varnothing", "A \\cap B = \\varnothing", "\\emptyset", "A \\cap B = \\emptyset",
       "poor_display"),
    # Pandoc writes \perp as U+27C2, which Word glues to its neighbours (`d⟂(P)`, seen on the
    # page images); \bot is written ⊥ (U+22A5) and spaced as a relation.
    _u("math", "\\perp", "perp", "d \\perp (P)", "\\bot", "d \\bot (P)", "poor_display"),
    _u(
        "math", "drcases", "drcases",
        "\\begin{drcases} x = 1 \\\\ x = 2 \\end{drcases}",
        "\\left. \\begin{array}{l} .. \\end{array} \\right\\}",
        "\\left. \\begin{array}{l} x = 1 \\\\ x = 2 \\end{array} \\right\\}",
    ),
    _u(
        "math", "subarray", "subarray",
        "\\sum_{\\begin{subarray}{c} i = 1 \\\\ j = 1 \\end{subarray}} a_{ij}",
        "\\substack{.. \\\\ ..}", "\\sum_{\\substack{i = 1 \\\\ j = 1}} a_{ij}",
    ),
    # Old font switches: Pandoc does not know them.
    *(
        _u("math", f"\\{name}", name, f"{{\\{name} x}}", f"\\{style}{{..}}", f"\\{style}{{x}}")
        for name, style in _FONT_SWITCHES.items()
    ),
    # --- Vật lí
    _u("physics", "\\SI", "SI", "v = \\SI{5}{m/s}", "..\\,\\mathrm{..}", "v = 5\\,\\mathrm{m/s}"),
    _u("physics", "\\si", "si", "\\si{m/s}", "\\mathrm{..}", "\\mathrm{m/s}"),
    _u("physics", "\\qty", "qty", "\\qty{5}{m/s}", "..\\,\\mathrm{..}", "5\\,\\mathrm{m/s}"),
    _u("physics", "\\unit", "unit", "\\unit{m/s}", "\\mathrm{..}", "\\mathrm{m/s}"),
    _u("physics", "\\ang", "ang", "\\ang{30}", "..^\\circ", "30^\\circ"),
    # \num{2,5} silently becomes 2.5, losing the decimal comma.
    _u("physics", "\\num", "num", "\\num{2,5}", "..{,}..", "2{,}5", "silent_change"),
    _u("physics", "\\dv", "dv", "\\dv{y}{x}", "\\dfrac{\\mathrm{d}..}{\\mathrm{d}..}", "\\dfrac{\\mathrm{d}y}{\\mathrm{d}x}"),
    _u("physics", "\\pdv", "pdv", "\\pdv{f}{x}", _IN_REPORT, None),
    _u("physics", "\\vb", "vb", "\\vb{F}", "\\mathbf", "\\mathbf{F}"),
    _u("physics", "\\abs", "abs", "\\abs{x}", "\\left| .. \\right|", "\\left| x \\right|"),
    _u("physics", "\\degree", "degree", "30\\degree", "^\\circ", "30^\\circ"),
    _u("physics", "\\textdegree", "textdegree", "30\\textdegree", "^\\circ", "30^\\circ"),
    _u("physics", "\\celsius", "celsius", "25\\celsius", "^\\circ\\mathrm{C}", "25^\\circ\\mathrm{C}"),
    _u("physics", "\\ohm", "ohm", "10\\,\\ohm", "\\Omega", "10\\,\\Omega"),
    _u("physics", "\\micro", "micro", "2\\,\\micro\\mathrm{F}", "\\mu", "2\\,\\mu\\mathrm{F}"),
    # The rest of siunitx (3.4 excludes the whole package).
    _u("physics", "\\SIrange", "SIrange", "\\SIrange{1}{2}{m}", "..\\text{–}..\\,\\mathrm{..}", "1\\text{–}2\\,\\mathrm{m}"),
    _u("physics", "\\qtyrange", "qtyrange", "\\qtyrange{1}{2}{m}", "..\\text{–}..\\,\\mathrm{..}", "1\\text{–}2\\,\\mathrm{m}"),
    _u("physics", "\\numrange", "numrange", "\\numrange{1,5}{2}", "..\\text{–}..", "1{,}5\\text{–}2"),
    *(
        _u("physics", f"\\{name}", name, f"1\\,\\{name}", _UNIT_SPELLINGS[name], f"1\\,{_UNIT_SPELLINGS[name]}")
        for name in _UNIT_MACROS if name != "second"
    ),
    _u("physics", "\\second", "second", "1\\,\\second", "\\mathrm{s}", "1\\,\\mathrm{s}", "silent_change"),
    # The rest of the physics package (3.4 excludes the whole package).
    _u("physics", "\\derivative", "derivative", "\\derivative{y}{x}", "\\dfrac{\\mathrm{d}..}{\\mathrm{d}..}",
       "\\dfrac{\\mathrm{d}y}{\\mathrm{d}x}"),
    # Pandoc writes \dd as the double-struck ⅆ, not an upright d.
    _u("physics", "\\dd", "dd", "\\int_0^1 {x\\,\\dd x}", "\\mathrm{d}", "\\int_0^1 {x\\,\\mathrm{d} x}", "poor_display"),
    _u("physics", "\\vu", "vu", "\\vu{x}", "\\hat{\\mathbf{..}}", "\\hat{\\mathbf{x}}"),
    _u("physics", "\\va", "va", "\\va{F}", "\\vec", "\\vec{F}"),
    _u("physics", "\\vdot", "vdot", "\\vec{a} \\vdot \\vec{b}", "\\cdot", "\\vec{a} \\cdot \\vec{b}"),
    _u("physics", "\\cross", "cross", "\\vec{a} \\cross \\vec{b}", "\\times", "\\vec{a} \\times \\vec{b}"),
    _u("physics", "\\eval", "eval", "\\eval{x^2}_0^1", "\\left. .. \\right|", "\\left. x^2 \\right|_0^1"),
    _u("physics", "\\quantity", "quantity", "\\quantity(a + b)", "\\left( .. \\right)", "\\left( a + b \\right)"),
    *(
        _u("physics", f"\\{name}", name, f"\\{name}{{1 & 2 \\\\ 3 & 4}}", f"\\begin{{{matrix}}} .. \\end{{{matrix}}}",
           f"\\begin{{{matrix}}} 1 & 2 \\\\ 3 & 4 \\end{{{matrix}}}")
        for name, matrix in (("mqty", "matrix"), ("pmqty", "pmatrix"), ("bmqty", "bmatrix"), ("vmqty", "vmatrix"))
    ),
    _u("physics", "\\Tr", "Tr", "\\Tr\\,A", "\\operatorname{Tr}", "\\operatorname{Tr}\\,A"),
    # Vector calculus and quantum notation are outside the THPT programme (3.4).
    *(
        _u("physics", f"\\{name}", name, sample, _IN_REPORT, None)
        for name, sample in (
            ("grad", "\\grad f"), ("gradient", "\\gradient f"), ("curl", "\\curl \\vec{F}"),
            ("divergence", "\\divergence \\vec{F}"), ("laplacian", "\\laplacian f"),
            ("fdv", "\\fdv{F}{g}"), ("bra", "\\bra{a}"), ("ket", "\\ket{a}"), ("braket", "\\braket{a}{b}"),
            ("expval", "\\expval{A}"), ("comm", "\\comm{A}{B}"), ("order", "\\order{x^2}"),
        )
    ),
    # --- Hóa học
    _u("chemistry", "\\ce", "ce", "\\ce{H2SO4}", "\\mathrm{..}", "\\mathrm{H_2SO_4}"),
    _u("chemistry", "\\ch", "ch", "\\ch{H2O}", "\\mathrm{..}", "\\mathrm{H_2O}"),
    _u("chemistry", "\\pu", "pu", "\\pu{5 m/s}", "..\\,\\mathrm{..}", "5\\,\\mathrm{m/s}"),
    _u("chemistry", "\\isotope", "isotope", "\\isotope[14][6]{C}", "{}^{..}_{..}\\mathrm{..}", "{}^{14}_{6}\\mathrm{C}"),
    _u(
        "chemistry", "\\xrightleftharpoons", "xrightleftharpoons",
        "\\mathrm{N_2 + 3H_2 \\xrightleftharpoons{t^\\circ} 2NH_3}",
        "\\overset{..}{\\rightleftharpoons}",
        "\\mathrm{N_2 + 3H_2 \\overset{t^\\circ}{\\rightleftharpoons} 2NH_3}",
    ),
    _u(
        "chemistry", "\\xleftrightarrow", "xleftrightarrow",
        "A \\xleftrightarrow{t^\\circ} B", "\\overset{..}{\\longleftrightarrow}", "A \\overset{t^\\circ}{\\longleftrightarrow} B",
    ),
    _u("chemistry", "\\xlongequal", "xlongequal", "A \\xlongequal{t^\\circ} B", "\\overset{..}{=}", "A \\overset{t^\\circ}{=} B"),
    _u(
        "chemistry", "\\xRightarrow", "xRightarrow",
        "A \\xRightarrow{t^\\circ} B", "\\overset{..}{\\Longrightarrow}", "A \\overset{t^\\circ}{\\Longrightarrow} B",
    ),
    # --- Trình bày
    # \color is dropped without a warning. Formulas are black only.
    # Deleting the command with its colour keeps the braces of its content: `{x + 1}` is fine TeX.
    _no_effect("layout", "\\color", "color", "{\\color{red} x + 1}", "{ x + 1}", "silent_change"),
    _no_effect("layout", "\\textcolor", "textcolor", "\\textcolor{red}{x + 1}", "{x + 1}"),
    _no_effect("layout", "\\colorbox", "colorbox", "\\colorbox{yellow}{x + 1}", "{x + 1}"),
    _no_effect("layout", "\\fcolorbox", "fcolorbox", "\\fcolorbox{red}{yellow}{x + 1}", "{x + 1}"),
    *(_no_effect("layout", f"\\{name}", name, f"{{\\{name} x + 1}}", "{ x + 1}") for name in _SIZE_COMMANDS),
    # \tag{1} drops the number without a warning.
    _u("layout", "\\tag", "tag", "x + y = 3 \\tag{1}", "\\qquad (..)", "x + y = 3 \\qquad (1)", "silent_change"),
    # A label is not a number: the number is written by hand.
    _u("layout", "\\ref", "ref", "\\text{theo } \\ref{eq1}", "(..)", "\\text{theo } (1)"),
    _u("layout", "\\eqref", "eqref", "\\text{theo } \\eqref{eq1}", "(..)", "\\text{theo } (1)"),
    _u("layout", "\\hphantom", "hphantom", "\\hphantom{-}1", "\\phantom", "\\phantom{-}1"),
    _u("layout", "\\vphantom", "vphantom", "\\vphantom{A} x", "\\phantom", "\\phantom{A} x"),
    _no_effect("layout", "\\smash", "smash", "\\smash{x}", "{x}"),
    _u("layout", "\\rule", "rule", "x = \\rule{2cm}{0.4pt}", _IN_REPORT, None),
    _u("layout", "\\raisebox", "raisebox", "\\raisebox{2pt}{x}", _IN_REPORT, None),
    _u("layout", "\\hskip", "hskip", "a \\hskip 1em b", "\\quad", "a \\quad b"),
    _u("layout", "\\kern", "kern", "a \\kern 2pt b", "\\,", "a \\, b"),
    _u("layout", "\\mkern", "mkern", "a \\mkern 3mu b", "\\,", "a \\, b"),
    _u("layout", "\\enclose", "enclose", "\\enclose{circle}{x}", _IN_REPORT, None),
    _u("layout", "\\cancelto", "cancelto", "\\cancelto{0}{x}", "\\cancel{..} \\to ..", "\\cancel{x} \\to 0"),
    _u("layout", "\\fbox", "fbox", "\\fbox{x}", "\\boxed", "\\boxed{x}"),
    _u("layout", "\\def", "def", "\\def\\R{\\mathbb{R}} x \\in \\R", "\\newcommand", "\\newcommand{\\R}{\\mathbb{R}} x \\in \\R"),
    _no_effect("layout", "\\require", "require", "\\require{cancel} \\cancel{x}", "\\cancel{x}"),
    _u("layout", "\\verb", "verb", "\\verb|x + 1|", "\\texttt{..}", "\\texttt{x + 1}"),
    # The replacement is the character itself; scan_formula gives the one each \unicode names.
    _u("layout", "\\unicode", "unicode", "\\unicode{x2192}", "\u2192", "\u2192"),
    # Word math has no ruled tables; a table is a Markdown table.
    _u("layout", "tabular", "tabular", "\\begin{tabular}{cc} x & y \\end{tabular}", _IN_REPORT, None),
    _u("layout", "\\hline", "hline", "\\begin{array}{cc} \\hline x & y \\end{array}", _IN_REPORT, None, "silent_change"),
    _u("layout", "\\cline", "cline", "\\begin{array}{cc} \\cline{1-2} x & y \\end{array}", _IN_REPORT, None),
    _u("layout", "\\hdashline", "hdashline", "\\begin{array}{cc} \\hdashline x & y \\end{array}", _IN_REPORT, None),
    _u("layout", "array column rule", "array_rule", "\\begin{array}{c|c} x & y \\end{array}", _IN_REPORT, None, "silent_change"),
    _u(
        "layout", "\\heva", "heva",
        "\\heva{x + y = 3 \\\\ x - y = 1}",
        "\\left\\{ \\begin{array}{l} .. \\end{array} \\right.",
        "\\left\\{ \\begin{array}{l} x + y = 3 \\\\ x - y = 1 \\end{array} \\right.",
    ),
    _u(
        "layout", "\\hoac", "hoac",
        "\\hoac{x = 1 \\\\ x = 2}",
        "\\left[ \\begin{array}{l} .. \\end{array} \\right.",
        "\\left[ \\begin{array}{l} x = 1 \\\\ x = 2 \\end{array} \\right.",
    ),
    _u("layout", "\\tg", "tg", "\\tg\\,x", "\\operatorname{tg}", "\\operatorname{tg}\\,x"),
    _u("layout", "\\cotg", "cotg", "\\cotg\\,x", "\\operatorname{cotg}", "\\operatorname{cotg}\\,x"),
    *(
        _u("layout", f"\\{name}", name, f"\\{name}\\,x", f"\\operatorname{{{name}}}", f"\\operatorname{{{name}}}\\,x")
        for name in ("arctg", "arccotg", "cotan")
    ),
    _u("layout", "\\hbox", "hbox", "\\hbox{khi } x > 0", "\\text", "\\text{khi } x > 0"),
    _u("layout", "\\emph", "emph", "\\emph{x}", "\\textit", "\\textit{x}"),
    _no_effect("layout", "\\noindent", "noindent", "\\noindent x", "x"),
    _no_effect("layout", "\\centering", "centering", "\\centering x", "x"),
    # Notes and links are written in Markdown outside the formula.
    _u("layout", "\\footnote", "footnote", "x\\footnote{chú thích}", _IN_REPORT, None),
    _u("layout", "\\href", "href", "\\href{https://example.org}{x}", _IN_REPORT, None),
    _u("layout", "\\url", "url", "\\url{https://example.org}", _IN_REPORT, None),
    # Drawings become images.
    _u("layout", "\\tikz", "tikz", "\\tikz \\draw (0,0) -- (1,1);", _IN_REPORT, None),
    _u("layout", "\\tkzTabInit", "tkzTabInit", "\\tkzTabInit{x / 1, f(x) / 1}{-\\infty, +\\infty}", _IN_REPORT, None),
    _u("layout", "\\includegraphics", "includegraphics", "\\includegraphics{hinh.png}", _IN_REPORT, None),
    # Pandoc drops the style commands, so they change nothing in Word.
    *(
        _no_effect("layout", f"\\{name}", name, f"\\{name} \\sum_{{k=1}}^{{n}} k", "\\sum_{k=1}^{n} k", "poor_display")
        for name in _STYLE_COMMANDS
    ),
)

# --- lookups built from the data -------------------------------------------------------------

_BY_COMMAND: dict[str, UnsupportedItem] = {
    entry.item[1:]: entry for entry in UNSUPPORTED if entry.item.startswith("\\") and entry.item[1:].isalpha()
}
_BY_ENVIRONMENT: dict[str, UnsupportedItem] = {
    entry.item: entry for entry in UNSUPPORTED if entry.item.isalpha()
}
_BY_KEY: dict[str, UnsupportedItem] = {entry.key: entry for entry in UNSUPPORTED}

# names that Pandoc writes as a plain run of letters, glued to what stands next to them.
FUNCTION_NAMES: frozenset[str] = frozenset({
    "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan",
    "sinh", "cosh", "tanh", "coth", "ln", "lg", "log", "exp", "det", "gcd", "deg", "arg", "dim", "ker",
})
# Names that take their subscript below (`\lim_{x \to 0}`, `\max_{[0; 1]}`). They are glued to
# what follows like \sin, with or without the subscript: Word draws `\max_{[a; b]} f(x)` as
# `maxf(x)` (seen on Word's page images). Nothing stands before them in practice.
LIMIT_NAMES: frozenset[str] = frozenset({"lim", "max", "min", "sup", "inf"})
# Commands after a function name that leave room or open a bracket: no `\,` needed.
_NO_SPACE_AFTER: frozenset[str] = frozenset({
    "quad", "qquad", "enspace", "thinspace", "medspace", "thickspace", "negthinspace", "hspace", "space",
    "left", "right", "big", "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr", "biggl", "biggr",
    "Biggl", "Biggr", "lvert", "rvert", "lVert", "rVert", "langle", "rangle", "lfloor", "rfloor",
    "lceil", "rceil", "lbrace", "rbrace", "cdot", "times", "div", "pm", "mp", "le", "leq", "ge", "geq",
    "ne", "neq", "approx", "equiv", "sim", "to", "rightarrow", "Rightarrow", "leftarrow", "Leftarrow",
    "leftrightarrow", "Leftrightarrow", "iff", "implies", "in", "notin", "subset", "subseteq", "supset",
    "cup", "cap", "setminus", "mid", "parallel", "perp", "bot", "cdots", "ldots", "dots", "end", "limits",
    "nolimits", "colon",
})
# Brackets and bars that open a function's argument. They keep the name apart on their own
# (`\sin(x)` reads well), so a `\,` before them only widens the gap.
_OPENING_COMMANDS: frozenset[str] = frozenset({
    "left", "big", "Big", "bigg", "Bigg", "bigl", "Bigl", "biggl", "Biggl",
    "lvert", "lVert", "langle", "lfloor", "lceil", "lbrace",
})
# Commands drawn as an ordinary symbol: a function name right after one is glued to it.
_SYMBOL_COMMANDS: frozenset[str] = frozenset({
    "alpha", "beta", "gamma", "delta", "epsilon", "varepsilon", "zeta", "eta", "theta", "vartheta",
    "iota", "kappa", "lambda", "mu", "nu", "xi", "pi", "varpi", "rho", "varrho", "sigma", "varsigma",
    "tau", "upsilon", "phi", "varphi", "chi", "psi", "omega", "Gamma", "Delta", "Theta", "Lambda",
    "Xi", "Pi", "Sigma", "Upsilon", "Phi", "Psi", "Omega", "infty", "hbar", "ell",
})
_TEXT_COMMANDS: frozenset[str] = frozenset({"text", "textit", "textbf", "mathrm", "mathit", "mathbf", "texttt"})
# Bold and italic that Word applies only to letters without marks (see _styled_marked_letters).
_LATIN_ONLY_STYLES: frozenset[str] = frozenset({"textbf", "textit", "mathbf", "mathit", "boldsymbol", "bm"})
# Of those, the ones whose content is math, so it can stand on its own once the style goes.
_MATH_STYLES: frozenset[str] = frozenset({"mathbf", "mathit", "boldsymbol", "bm"})
# Commands whose argument holds rows separated by `\\`, like an environment.
_ROW_COMMANDS: frozenset[str] = frozenset({"substack", "heva", "hoac", "mqty", "pmqty", "bmqty", "vmqty"})

# --- TeX reading -----------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"\\([A-Za-z]+)\*?|\\(.)|(.)", re.DOTALL)


@dataclass(frozen=True)
class _Token:
    start: int
    end: int
    command: str | None  # letters of `\name`
    symbol: str | None  # the character of `\,`, `\\`, `\{`
    char: str | None  # any other character


def _tokens(tex: str) -> list[_Token]:
    return [
        _Token(match.start(), match.end(), match.group(1), match.group(2), match.group(3))
        for match in _TOKEN_RE.finditer(tex)
    ]


def _skip_space(tex: str, position: int) -> int:
    while position < len(tex) and tex[position].isspace():
        position += 1
    return position


def _group_end(tex: str, position: int) -> int | None:
    """Index after the `}` that closes the `{` at `position`, or None."""
    if position >= len(tex) or tex[position] != "{":
        return None
    depth = 0
    index = position
    while index < len(tex):
        char = tex[index]
        if char == "\\":
            index += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return None


def _argument_end(tex: str, position: int) -> int:
    """Index after one TeX argument starting at `position`: a group, a command or one character."""
    position = _skip_space(tex, position)
    if position >= len(tex):
        return position
    group = _group_end(tex, position)
    if group is not None:
        return group
    match = _TOKEN_RE.match(tex, position)
    return match.end() if match else position + 1


def _group_text(tex: str, position: int) -> tuple[str, int] | None:
    """(content, end) of the brace group at `position` (after white space), or None."""
    start = _skip_space(tex, position)
    end = _group_end(tex, start)
    if end is None:
        return None
    return tex[start + 1:end - 1], end


# --- scan_formula ------------------------------------------------------------------------------


def scan_formula(formula: Formula) -> list[Finding]:
    """Everything in one formula that Word will not show as written, in the order found.

    Reports the "not supported" column of the supported formula syntax and the commands Pandoc breaks,
    each with its V16 replacement; silent changes; poor display; function names
    glued to their neighbours, which need a thin space `\\,`; and a `\\,` between a
    function name and its bracket, which only leaves a gap.
    """
    tex = formula.tex
    found: list[tuple[int, Finding]] = []

    def add(position: int, key: str, command: str, replacement: str | None, kind: str) -> None:
        found.append((position, Finding(_line_of(formula, position), key, command, replacement, kind)))

    def add_item(position: int, entry: UnsupportedItem, command: str) -> None:
        add(position, entry.key, command, entry.replacement, entry.kind)

    def add_entry(entry: UnsupportedItem, start: int, after: int) -> int:
        """Report `entry` found at `start` (its name ends at `after`); returns where it ends."""
        rewriter = _REWRITERS.get(entry.key)
        rewritten = rewriter(tex, start, after) if rewriter is not None else None
        if rewritten is None:
            add_item(start, entry, tex[start:after])
            return after
        end, replacement = rewritten
        add(start, entry.key, tex[start:end], replacement, entry.kind)
        return end

    defined = _defined_names(tex)
    environments: list[str] = []
    row_groups_end = 0  # end of the argument of the last \substack, \heva, \hoac
    skip_until = 0  # end of a command whose replacement already rewrote what it holds
    for token in _tokens(tex):
        if token.start < skip_until:
            continue
        if token.command in _ROW_COMMANDS:
            argument_end = _group_end(tex, _skip_space(tex, token.end))
            if argument_end is not None:
                row_groups_end = max(row_groups_end, argument_end)
        if token.command in ("begin", "end"):
            group = _group_text(tex, token.end)
            if group is None:
                continue
            name, name_end = group
            if token.command == "end":
                if environments:
                    environments.pop()
                continue
            environments.append(name)
            entry = _BY_ENVIRONMENT.get(name.rstrip("*"))
            if entry is not None:
                add_entry(entry, token.start, name_end)
            if name == "array":
                spec = _group_text(tex, name_end)
                if spec is not None and "|" in spec[0]:
                    add_item(token.start, _BY_KEY["array_rule"], "{" + spec[0] + "}")
        elif token.command is not None and token.command in _BY_COMMAND and token.command not in defined:
            entry = _BY_COMMAND[token.command]
            end = add_entry(entry, token.start, token.end)
            if entry.key in _SELF_CONTAINED:
                skip_until = end
        elif token.symbol == "\\" and not environments and token.start >= row_groups_end:
            add_item(token.start, _BY_KEY["bare_linebreak"], "\\\\")

    for position, command, replacement in _glued_function_names(tex):
        add(position, "function_spacing", command, replacement, "spacing")
    for position, command, replacement in _styled_marked_letters(tex):
        add(position, "styled_marked_letters", command, replacement, "poor_display")
    for position, command, replacement in _formulas_inside_text(tex):
        add(position, "dollar_in_formula", command, replacement, "delimiter")
    for position, command, replacement in _split_nary_bodies(tex):
        add(position, "nary_body", command, replacement, "poor_display")
    for position, command, replacement in _signs_after_arrows(tex):
        add(position, "sign_after_arrow", command, replacement, "poor_display")

    found.sort(key=lambda pair: pair[0])
    return [finding for _, finding in found]


def _line_of(formula: Formula, position: int) -> int:
    """Line in the .md of the character at `position` of formula.tex."""
    offset = formula.raw.find(formula.tex) if formula.tex else -1
    if offset < 0:
        return formula.line
    return formula.line + formula.raw.count("\n", 0, offset + position)


# --- replacements built from the arguments as written ---------------------------------------
#
# V16 gives each rewrite as a pattern. For a command with arguments the finding names the whole
# command, arguments included, and gives the rewrite of those very arguments: `\tag{2}` becomes
# `\qquad (2)`, not the `(1)` of the example. A rewriter takes the formula, where the command
# starts and where its name ends, and returns (end of the command, replacement), or None when
# the arguments cannot be read; the item's own pattern is reported then.

_Rewrite = Callable[[str, int, int], "tuple[int, str | None] | None"]


def _optional_argument(tex: str, position: int) -> tuple[str, int] | None:
    """(content, end) of a `[..]` argument at `position` (after white space), or None."""
    start = _skip_space(tex, position)
    if start >= len(tex) or tex[start] != "[":
        return None
    depth = 0
    for index in range(start, len(tex)):
        if tex[index] == "{":
            depth += 1
        elif tex[index] == "}":
            depth -= 1
        elif tex[index] == "]" and depth == 0:
            return tex[start + 1:index], index + 1
    return None


def _arguments(tex: str, position: int, count: int, optional: int = 0) -> tuple[list[str | None], list[str], int] | None:
    """(optional arguments or None, `count` brace arguments, end) read from `position`."""
    options: list[str | None] = []
    for _ in range(optional):
        found = _optional_argument(tex, position)
        options.append(found[0] if found else None)
        if found:
            position = found[1]
    groups: list[str] = []
    for _ in range(count):
        found = _group_text(tex, position)
        if found is None:
            return None
        groups.append(found[0])
        position = found[1]
    return options, groups, position


def _with_arguments(count: int, build: Callable[..., str | None], optional: int = 0) -> _Rewrite:
    """A rewriter for a command with `optional` `[..]` and `count` `{..}` arguments."""

    def rewrite(tex: str, start: int, after: int) -> tuple[int, str | None] | None:
        read = _arguments(tex, after, count, optional)
        if read is None:
            return None
        options, groups, end = read
        return end, build(*options, *groups)

    return rewrite


def _decimal(number: str) -> str:
    """`2,5` -> `2{,}5`: the decimal comma kept, in braces."""
    return re.sub(r"\s*,\s*", "{,}", number.strip())


def _unit(text: str) -> str:
    """A siunitx unit as upright text: `\\meter\\per\\second` -> `m/s`, `kg.m/s^2` -> `kg \\cdot m/s^2`."""
    text = re.sub(r"\\([A-Za-z]+)\s*", lambda match: _UNIT_SYMBOLS.get(match.group(1), match.group(0)), text)
    return re.sub(r"(?<=[A-Za-z])\.(?=[A-Za-z\\])", " \\\\cdot ", text).strip()


def _quantity(number: str, unit: str) -> str:
    return f"{_decimal(number)}\\,\\mathrm{{{_unit(unit)}}}"


def _range(first: str, second: str, unit: str | None = None) -> str:
    text = f"{_decimal(first)}\\text{{–}}{_decimal(second)}"
    return text if unit is None else f"{text}\\,\\mathrm{{{_unit(unit)}}}"


def _angle(value: str) -> str:
    """`30` -> `30^\\circ`; `30;15;0` -> `30^\\circ 15' 0''`."""
    parts = [part.strip() for part in value.split(";")]
    marks = ["^\\circ", "'", "''"]
    return " ".join(_decimal(part) + mark for part, mark in zip(parts, marks) if part)


def _chemistry_unit(content: str) -> str:
    """mhchem `\\pu{5 m/s}` -> `5\\,\\mathrm{m/s}`."""
    number, _, unit = content.strip().partition(" ")
    if unit and re.fullmatch(r"[-+]?[\d.,]+", number):
        return _quantity(number, unit)
    return f"\\mathrm{{{content.strip()}}}"


def _derivative(order: str | None, function: str, variable: str | None = None) -> str:
    power = f"^{{{order}}}" if order else ""
    if variable is None:  # `\dv{x}`: the operator alone
        return f"\\dfrac{{\\mathrm{{d}}{power}}}{{\\mathrm{{d}}{function}{power}}}"
    return f"\\dfrac{{\\mathrm{{d}}{power}{function}}}{{\\mathrm{{d}}{variable}{power}}}"


def _rewrite_derivative(tex: str, start: int, after: int) -> tuple[int, str | None] | None:
    """`\\dv{y}{x}`, `\\dv[2]{y}{x}` and `\\dv{x}` written as a fraction of `\\mathrm{d}`."""
    two = _arguments(tex, after, 2, 1)
    if two is not None:
        (order,), (function, variable), end = two
        return end, _derivative(order, function, variable)
    one = _arguments(tex, after, 1, 1)
    if one is None:
        return None
    (order,), (variable,), end = one
    return end, _derivative(order, variable)


def _over_arrow(symbol: str) -> _Rewrite:
    """`\\xlongequal[below]{above}` -> `\\underset{below}{\\overset{above}{=}}`."""

    def build(below: str | None, above: str) -> str:
        arrow = f"\\overset{{{above}}}{{{symbol}}}"
        return arrow if not below else f"\\underset{{{below}}}{{{arrow}}}"

    return _with_arguments(1, build, optional=1)


def _array_of_rows(opening: str, closing: str, rows: str) -> str:
    """Rows written in an `array`, one `l` column per cell of the widest row."""
    columns = 1 + max(row.count("&") for row in re.split(r"\\\\", rows))
    return f"{opening} \\begin{{array}}{{{'l' * columns}}}{rows}\\end{{array}} {closing}"


def _rows_of_command(opening: str, closing: str) -> _Rewrite:
    """`\\heva{..}` -> a brace and an `array`; the `&` that aligned rows are dropped."""

    def build(rows: str) -> str:
        rows = re.sub(r"(?<!\\)&\s*", "", rows)
        return _array_of_rows(opening, closing, " " + rows.strip() + " ")

    return _with_arguments(1, build)


def _environment_end(tex: str, name: str, position: int) -> tuple[int, int] | None:
    """(start of the matching `\\end{name}`, its end) for the environment opened before
    `position`, or None when it is not closed."""
    depth = 1
    for match in re.finditer(r"\\(begin|end)\s*\{" + re.escape(name) + r"\}", tex[position:]):
        depth += 1 if match.group(1) == "begin" else -1
        if depth == 0:
            return position + match.start(), position + match.end()
    return None


def _rewrite_environment(build: Callable[[str], str]) -> _Rewrite:
    """A rewriter for a whole `\\begin{X}.. \\end{X}`, built from what it holds."""

    def rewrite(tex: str, start: int, after: int) -> tuple[int, str | None] | None:
        name = re.match(r"\\begin\s*\{([^}]*)\}", tex[start:after])
        closing = _environment_end(tex, name.group(1), after) if name else None
        if closing is None:
            return None
        return closing[1], build(tex[after:closing[0]])

    return rewrite


def _cases_with_full_fractions(rows: str) -> str:
    """`dcases` -> `cases` with `\\dfrac` inside: dcases only made its fractions full size."""
    return "\\begin{cases}" + re.sub(r"\\frac(?![A-Za-z])", r"\\dfrac", rows) + "\\end{cases}"


def _rewrite_dimension(replacement: str) -> _Rewrite:
    """`\\kern 2pt`, `\\hskip 1em plus 1fil`: the length goes with the command."""

    def rewrite(tex: str, start: int, after: int) -> tuple[int, str | None] | None:
        length = re.match(
            r"\s*-?\s*(?:\d+(?:[.,]\d*)?|[.,]\d+)\s*(?:pt|em|ex|mu|cm|mm|in|bp|pc|sp|dd|cc)"
            r"(?:\s*(?:plus|minus)\s*-?\s*[\d.,]*\s*(?:pt|em|ex|mu|cm|mm|in|fill?l?))*",
            tex[after:],
        )
        return None if length is None else (after + length.end(), replacement)

    return rewrite


def _rewrite_verbatim(tex: str, start: int, after: int) -> tuple[int, str | None] | None:
    """`\\verb|x + 1|` -> `\\texttt{x + 1}`."""
    if after >= len(tex):
        return None
    closing = tex.find(tex[after], after + 1)
    return None if closing < 0 else (closing + 1, f"\\texttt{{{tex[after + 1:closing]}}}")


def _rewrite_definition(tex: str, start: int, after: int) -> tuple[int, str | None] | None:
    """`\\def\\R{..}` -> `\\newcommand{\\R}{..}`."""
    name = re.match(r"\s*(\\[A-Za-z]+)", tex[after:])
    if name is None:
        return None
    body = _group_text(tex, after + name.end())
    return None if body is None else (body[1], f"\\newcommand{{{name.group(1)}}}{{{body[0]}}}")


def _unicode_character(code: str) -> str | None:
    """The character `\\unicode{x2192}` or `\\unicode{8594}` names, None when it names none."""
    number = re.fullmatch(r"\s*(?:[xX]([0-9A-Fa-f]{1,6})|([0-9]{1,7}))\s*", code)
    if number is None:
        return None
    code_point = int(number.group(1), 16) if number.group(1) else int(number.group(2))
    return chr(code_point) if code_point <= 0x10FFFF else None


def _delete_with_arguments(count: int, optional: int = 0) -> _Rewrite:
    """A command to delete together with its settings (`\\color{red}`): its content stays."""
    return _with_arguments(count, lambda *_: "", optional)


_REWRITERS: dict[str, _Rewrite] = {
    "tag": _with_arguments(1, lambda number: f"\\qquad ({number.strip()})"),
    "ref": _with_arguments(1, lambda _label: "(..)"),
    "eqref": _with_arguments(1, lambda _label: "(..)"),
    "num": _with_arguments(1, lambda _options, number: _decimal(number), optional=1),
    "SI": _with_arguments(2, lambda _options, number, unit: _quantity(number, unit), optional=1),
    "qty": _with_arguments(2, lambda _options, number, unit: _quantity(number, unit), optional=1),
    "si": _with_arguments(1, lambda _options, unit: f"\\mathrm{{{_unit(unit)}}}", optional=1),
    "unit": _with_arguments(1, lambda _options, unit: f"\\mathrm{{{_unit(unit)}}}", optional=1),
    "SIrange": _with_arguments(3, lambda _options, first, second, unit: _range(first, second, unit), optional=1),
    "qtyrange": _with_arguments(3, lambda _options, first, second, unit: _range(first, second, unit), optional=1),
    "numrange": _with_arguments(2, lambda _options, first, second: _range(first, second), optional=1),
    "ang": _with_arguments(1, lambda _options, value: _angle(value), optional=1),
    "pu": _with_arguments(1, _chemistry_unit),
    "isotope": _with_arguments(
        1, lambda mass, number, symbol: f"{{}}^{{{mass or ''}}}_{{{number or ''}}}\\mathrm{{{symbol}}}", optional=2
    ),
    "dv": _rewrite_derivative,
    "derivative": _rewrite_derivative,
    "abs": _with_arguments(1, lambda content: f"\\left| {content.strip()} \\right|"),
    "norm": _with_arguments(1, lambda content: f"\\left\\| {content.strip()} \\right\\|"),
    "vu": _with_arguments(1, lambda content: f"\\hat{{\\mathbf{{{content.strip()}}}}}"),
    "eval": _with_arguments(1, lambda content: f"\\left. {content.strip()} \\right|"),
    "cancelto": _with_arguments(2, lambda value, content: f"\\cancel{{{content}}} \\to {value}"),
    "xrightleftharpoons": _over_arrow("\\rightleftharpoons"),
    "xleftrightarrow": _over_arrow("\\longleftrightarrow"),
    "xlongequal": _over_arrow("="),
    "xRightarrow": _over_arrow("\\Longrightarrow"),
    "heva": _rows_of_command("\\left\\{", "\\right."),
    "hoac": _rows_of_command("\\left[", "\\right."),
    "dcases": _rewrite_environment(_cases_with_full_fractions),
    "rcases": _rewrite_environment(lambda rows: _array_of_rows("\\left.", "\\right\\}", rows)),
    "drcases": _rewrite_environment(lambda rows: _array_of_rows("\\left.", "\\right\\}", rows)),
    "kern": _rewrite_dimension("\\,"),
    "mkern": _rewrite_dimension("\\,"),
    "hskip": _rewrite_dimension("\\quad"),
    "verb": _rewrite_verbatim,
    "def": _rewrite_definition,
    "unicode": _with_arguments(1, _unicode_character),
    "color": _delete_with_arguments(1, optional=1),
    "textcolor": _delete_with_arguments(1, optional=1),
    "colorbox": _delete_with_arguments(1, optional=1),
    "fcolorbox": _delete_with_arguments(2, optional=1),
    "require": _delete_with_arguments(1),
}

# Commands whose replacement already rewrites what their arguments hold (unit macros).
_SELF_CONTAINED: frozenset[str] = frozenset({"SI", "qty", "si", "unit", "SIrange", "qtyrange", "numrange", "pu"})


def _styled_marked_letters(tex: str) -> Iterator[tuple[int, str, str]]:
    """(position, as written, `\\text{..}`) for bold or italic text holding letters with marks.

    Pandoc writes `\\textbf`, `\\textit`, `\\mathbf`, `\\mathit` as a math style run, and Word
    styles only the letters without marks: `\\textbf{chú ý}` shows `ú ý` plain (seen on the
    page images). Upright `\\text{..}` shows every letter. A style inside a reported
    one is not reported again when the replacement already took it away.
    """
    skip_until = 0
    for token in _tokens(tex):
        if token.start < skip_until or token.command not in _LATIN_ONLY_STYLES:
            continue
        group = _group_text(tex, token.end)
        if group is None:
            continue
        content, end = group
        if any(_is_marked_latin_letter(char) for char in content):
            replacement = _unstyled(token.command, content)
            if replacement.startswith("\\text{") and "\\" not in replacement[len("\\text{"):]:
                skip_until = end  # the styles inside are gone with this one
            yield token.start, tex[token.start:end], replacement


# Commands that only style the text they hold; texmath converts none of them inside `\\text`.
_STYLE_WRAPPERS: frozenset[str] = _LATIN_ONLY_STYLES | {"text", "textrm", "mathrm"}


def _unstyled(command: str, content: str) -> str:
    """What to write instead of `\\<command>{content}`: upright `\\text{..}` with every style
    inside taken away (`\\text{\\textit{..}}` would not convert), or, for a math style around
    math, the content alone (`\\mathbf{F_{\\text{ma sát}}}` -> `F_{\\text{ma sát}}`)."""
    if command in _MATH_STYLES:
        inner = _unwrapped(content)
        if "\\" in inner:
            return content.strip()  # math content stands on its own
        return "\\text{" + inner + "}"
    return "\\text{" + _without_styles(content) + "}"


def _unwrapped(content: str) -> str:
    """`content` without the style commands that wrap it whole: `\\textit{\\text{x}}` -> `x`."""
    while True:
        stripped = content.strip()
        match = re.match(r"\\([A-Za-z]+)\s*(?=\{)", stripped)
        if match is None or match.group(1) not in _STYLE_WRAPPERS:
            return content
        if _group_end(stripped, match.end()) != len(stripped):
            return content
        content = stripped[match.end() + 1:-1]


def _without_styles(text: str) -> str:
    """`text` with every style command replaced by what it holds: `chú \\textit{ý}` -> `chú ý`."""
    while True:
        for token in _tokens(text):
            if token.command in _STYLE_WRAPPERS:
                group = _group_text(text, token.end)
                if group is not None:
                    text = text[:token.start] + group[0] + text[group[1]:]
                    break
        else:
            return text


def _is_marked_latin_letter(char: str) -> bool:
    """A Latin letter outside ASCII (`ú`, `ệ`, `Đ`); Greek letters have bold and italic forms."""
    return not char.isascii() and char.isalpha() and unicodedata.name(char, "").startswith("LATIN")


_DEFINITION_RE = re.compile(
    r"\\(?:(?:re)?newcommand|DeclareMathOperator)\*?\s*\{?\s*\\([A-Za-z]+)|\\def\s*\\([A-Za-z]+)"
)


def _defined_names(tex: str) -> set[str]:
    """Commands the formula defines itself (`\\DeclareMathOperator{\\tg}{tg}`): Pandoc knows
    them there, so they are not reported."""
    return {match.group(1) or match.group(2) for match in _DEFINITION_RE.finditer(tex)}


_UNESCAPED_DOLLAR_RE = re.compile(r"(?<!\\)(?:\\\\)*\$")


def _formulas_inside_text(tex: str) -> Iterator[tuple[int, str, str]]:
    """(position, as written, rewritten) for `\\text{.. $x$..}`: `build` refuses a `$` inside a
    formula, so the formula inside the words goes outside the `\\text{..}`."""
    for token in _tokens(tex):
        if token.command not in ("text", "textrm", "mbox"):
            continue
        group = _group_text(tex, token.end)
        if group is None or not _UNESCAPED_DOLLAR_RE.search(group[0]):
            continue
        content, end = group
        parts = re.split(r"(?<!\\)\$", content)
        pieces = []
        for index, part in enumerate(parts):
            if index % 2 == 0:
                if part:
                    pieces.append("\\text{" + part + "}")
            else:
                pieces.append(part.strip())
        yield token.start, tex[token.start:end], "".join(pieces)


_NARY_OPERATORS: frozenset[str] = frozenset({"int", "sum", "prod", "bigcup", "bigcap"})
# The differential that ends the body of an integral: `\mathrm{d}x`, `dx`, `\,dt`, `\mathrm{d}\theta`.
_DIFFERENTIAL_RE = re.compile(
    r"(?:\\mathrm\s*\{\s*d\s*\}|\\operatorname\s*\{\s*d\s*\}|(?<![A-Za-z\\])d)\s*(?:\\[A-Za-z]+|[A-Za-z])(?![A-Za-z])"
)
# Commands that end the body of a sum: a relation, an arrow, a wide space.
_BODY_STOPS: frozenset[str] = frozenset({
    "le", "leq", "ge", "geq", "ne", "neq", "approx", "equiv", "sim", "simeq", "cong", "to", "rightarrow",
    "Rightarrow", "leftarrow", "Leftarrow", "leftrightarrow", "Leftrightarrow", "longrightarrow", "iff",
    "implies", "quad", "qquad", "pm", "mp", "in", "notin", "subset", "subseteq", "right", "end",
})


def _split_nary_bodies(tex: str) -> Iterator[tuple[int, str, str]]:
    """(position, as written, with its body in braces) for each bounded `\\int`, `\\sum`...
    whose body is more than one atom.

    Pandoc puts only the first atom after the bounds into Word's n-ary operator, so
    `\\int_a^b f(x)\\,\\mathrm{d}x` shows `f (x)` with a gap and `\\int_0^1 x^2\\,\\mathrm{d}x` a
    wide gap before `dx` (seen on the page images). In braces the whole body goes in.
    Without bounds Pandoc writes a plain ∫ or ∑, which is fine.
    """
    for token in _tokens(tex):
        if token.command not in _NARY_OPERATORS:
            continue
        scripts_end = _scripts_end(tex, token.end)
        if scripts_end == token.end:
            continue
        body_start = _skip_space(tex, scripts_end)
        outer_bar = _bar_open_at(tex, token.start)
        body_end = _nary_body_end(tex, body_start, integral=token.command == "int", outer_bar=outer_bar)
        body_end = _past_unclosed_brackets(tex, body_start, body_end)
        body = tex[body_start:body_end].rstrip()
        if _atom_count(body) > 1:
            yield token.start, tex[token.start:body_start + len(body)], (
                tex[token.start:scripts_end].rstrip() + " {" + body + "}"
            )


def _nary_body_end(tex: str, start: int, integral: bool, outer_bar: bool = False) -> int:
    """End of the body of an n-ary operator that starts at `start`.

    An integral's body runs to its differential, signs included (`\\int_0^1 x + 1\\,dx`); a
    sum's, or an integral's without a differential, ends at a sign, a relation or the end of its
    group. Brackets and bars are matched, so a sign inside them stays in the body: `(x+1)`.
    The closer of an outer group ends the body too: `(\\sum_k k)^2` (see _closes_outer_group).
    """
    if integral:
        differential_end = _differential_end(tex, start, outer_bar)
        if differential_end is not None:
            return differential_end
    position = start
    while True:
        position = _skip_space(tex, position)
        if (position >= len(tex) or _ends_body(tex, position, signs=position != start)
                or _closes_outer_group(tex, position, start, outer_bar)):
            return min(position, len(tex))
        position = _body_atom_end(tex, position)


def _differential_end(tex: str, start: int, outer_bar: bool = False) -> int | None:
    """End of the differential that closes the integral body starting at `start`, or None when
    a relation, the closer of an outer group or the end of the group comes first."""
    position = start
    while True:
        position = _skip_space(tex, position)
        if position >= len(tex):
            return None
        differential = _DIFFERENTIAL_RE.match(tex, position)
        if differential is not None:
            return differential.end()
        if _ends_body(tex, position, signs=False) or _closes_outer_group(tex, position, start, outer_bar):
            return None
        position = _body_atom_end(tex, position)


def _closes_outer_group(tex: str, position: int, start: int, outer_bar: bool) -> bool:
    """Whether the character at `position` closes a group opened before the body that starts at
    `start`: a `)`, `]` or `\\}` (the body's own brackets are matched by _body_atom_end, so one
    met here was opened outside), or a bar while a bar opened before the operator is still open
    (`outer_bar`). A bar at the very start of the body opens one: `|\\sum_k |a_k||`."""
    char = tex[position]
    return (char in ")]" or tex.startswith("\\}", position)
            or (char == "|" and outer_bar and position != start))


def _bar_open_at(tex: str, position: int) -> bool:
    """Whether a plain bar opened before `position`, in the same `{..}` group, is still open:
    in `|\\sum_k a_k| \\le 1` the second bar closes the one opened before the `\\sum`."""
    open_bars = [False]  # one entry per `{` group that encloses `position`
    sized = False
    for token in _tokens(tex[:position]):
        if sized:
            sized = False  # `\left|`, `\big|`: a sized delimiter, not a plain bar
            continue
        if token.command in _DELIMITER_SIZERS:
            sized = True
        elif token.char == "{":
            open_bars.append(False)
        elif token.char == "}" and len(open_bars) > 1:
            open_bars.pop()
        elif token.char == "|":
            open_bars[-1] = not open_bars[-1]
    return open_bars[-1]


def _command_at(tex: str, position: int) -> str | None:
    match = _TOKEN_RE.match(tex, position)
    return match.group(1) if match is not None else None


def _ends_body(tex: str, position: int, signs: bool) -> bool:
    """Whether the character at `position` ends an n-ary body: a relation, a separator, the end
    of the group, or (when `signs`) a sign."""
    char = tex[position]
    if char in "=<>,;&}" or (char in "+-" and signs):
        return True
    if char == "\\":
        match = _TOKEN_RE.match(tex, position)
        if match.group(1) in ("pm", "mp"):
            return signs
        return match.group(2) == "\\" or match.group(1) in _BODY_STOPS
    return False


# The plain brackets of a body, each with its closer; `\{.. \}` is a brace set, `\{a_k\}`.
_CLOSING_BRACKETS = {"(": ")", "[": "]", "|": "|", "\\{": "\\}"}


def _body_atom_end(tex: str, position: int) -> int:
    """End of the atom at `position` as the body extends: like _atom_end, but a bracket or bar
    runs to its match with its scripts, `(x+1)^2`. An unmatched one is a single character."""
    opening = next((opening for opening in _CLOSING_BRACKETS if tex.startswith(opening, position)), None)
    if opening is not None:
        closing = _CLOSING_BRACKETS[opening]
        inner = position + len(opening)
        while inner < len(tex):
            inner = _skip_space(tex, inner)
            if inner >= len(tex):
                break
            if tex.startswith(closing, inner):
                return _scripts_end(tex, inner + len(closing))
            if (tex[inner] in "&}" or _command_at(tex, inner) in ("right", "end")
                    or tex.startswith("\\\\", inner) or tex.startswith("\\}", inner)):
                break
            inner = _body_atom_end(tex, inner)
    return _atom_end(tex, position)


# Commands whose next token is a sized delimiter, not a plain bracket of the body.
_DELIMITER_SIZERS: frozenset[str] = frozenset({
    "left", "right", "middle", "big", "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr",
    "biggl", "biggr", "Biggl", "Biggr",
})


def _unclosed_brackets(text: str) -> tuple[int, bool]:
    """(brackets opened and not closed, whether a bar is open) among the plain brackets of
    `text`, the ones Pandoc writes as characters: `{(x}` leaves one open."""
    depth = 0
    bar_open = False
    sized = False
    for token in _tokens(text):
        if sized:
            sized = False
            continue
        if token.command in _DELIMITER_SIZERS:
            sized = True
        elif token.char in ("(", "["):
            depth += 1
        elif token.char in (")", "]"):
            depth -= 1
        elif token.char == "|":
            bar_open = not bar_open
    return max(depth, 0), bar_open


def _past_unclosed_brackets(tex: str, start: int, end: int) -> int:
    """`end`, or past the brackets that close what the body `tex[start:end]` left open:
    `\\sum_{k=1}^{n} {k(k}+1)` has its `+1)` outside the braces, so the body goes on to the `)`."""
    depth, bar_open = _unclosed_brackets(tex[start:end])
    position = end
    while depth > 0 or bar_open:
        position = _skip_space(tex, position)
        if position >= len(tex) or tex[position] in "&}" or tex.startswith("\\\\", position):
            return end  # nothing closes them here: keep the body as found
        char = tex[position]
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif char == "|":
            bar_open = not bar_open
        position = _atom_end(tex, position)
    return position


def _atom_count(body: str) -> int:
    count = 0
    position = _skip_space(body, 0)
    while position < len(body):
        position = _skip_space(body, _atom_end(body, position))
        count += 1
    return count


def _atom_end(tex: str, position: int) -> int:
    """End of the atom at `position` with its scripts: a group, a command with its arguments,
    a `\\left.. \\right` pair, or one character."""
    if tex.startswith("\\left", position) and not tex[position + 5:position + 6].isalpha():
        end = _left_right_end(tex, position)
    elif tex[position] == "{":
        end = _group_end(tex, position) or len(tex)
    elif tex[position] == "\\":
        match = _TOKEN_RE.match(tex, position)
        end = match.end()
        if match.group(1) is not None:
            while True:
                argument = _skip_space(tex, end)
                if argument < len(tex) and tex[argument] == "{":
                    end = _group_end(tex, argument) or len(tex)
                elif argument < len(tex) and tex[argument] == "[" and match.group(1) == "sqrt":
                    optional = _optional_argument(tex, argument)
                    end = optional[1] if optional else argument + 1
                else:
                    break
    else:
        end = position + 1
    return _scripts_end(tex, end)


def _left_right_end(tex: str, position: int) -> int:
    """End of the `\\left.. \\right<delimiter>` that starts at `position`."""
    depth = 0
    for token in _tokens(tex[position:]):
        if token.command == "left":
            depth += 1
        elif token.command == "right":
            depth -= 1
            if depth == 0:
                delimiter = _TOKEN_RE.match(tex, _skip_space(tex, position + token.end))
                return delimiter.end() if delimiter else position + token.end
    return len(tex)


def _signs_after_arrows(tex: str) -> Iterator[tuple[int, str, str]]:
    """(position, as written, with `{}` added) for a `+` or `-` right after `\\downarrow` or
    `\\uparrow`: Word reads it as a sign, `BaSO₄ ↓ +2HCl` (seen on the page images)."""
    for match in re.finditer(r"\\(downarrow|uparrow)(?![A-Za-z])\s*([+-])", tex):
        yield match.start(), match.group(0), f"\\{match.group(1)} {{}} {match.group(2)}"


def _glued_function_names(tex: str) -> Iterator[tuple[int, str, str]]:
    """(position, as written, as it should be) for each function name glued to a neighbour,
    with `\\,` added, or with a `\\,` before its bracket taken out."""
    for token in _tokens(tex):
        if token.command == "operatorname":
            name_end = _group_end(tex, _skip_space(tex, token.end))
            if name_end is None:
                continue
        elif token.command in FUNCTION_NAMES or token.command in LIMIT_NAMES:
            name_end = token.end
        else:
            continue
        scripts_end = _scripts_end(tex, name_end)
        after_end = _glued_after(tex, scripts_end)
        bracket = _spaced_bracket(tex, scripts_end)
        before_start = None if token.command in LIMIT_NAMES else _glued_before(tex, token.start)
        if after_end is None and bracket is None and before_start is None:
            continue
        start = token.start if before_start is None else before_start
        end = scripts_end
        replacement = tex[token.start:scripts_end]
        if before_start is not None:
            replacement = tex[before_start:token.start].rstrip() + "\\," + replacement
        if after_end is not None:
            replacement = replacement + "\\," + tex[_skip_space(tex, scripts_end):after_end]
            end = after_end
        elif bracket is not None:
            replacement = replacement + tex[bracket[0]:bracket[1]]
            end = bracket[1]
        yield start, tex[start:end], replacement


def _spaced_bracket(tex: str, position: int) -> tuple[int, int] | None:
    """(start, end) of the bracket or bar that a `\\,` at `position` puts after a function name."""
    position = _skip_space(tex, position)
    if not tex.startswith("\\,", position):
        return None
    start = _skip_space(tex, position + 2)
    if start < len(tex) and tex[start] in "([|":
        return start, start + 1
    match = _TOKEN_RE.match(tex, start)
    if match and (match.group(1) in _OPENING_COMMANDS or match.group(2) in ("{", "|")):
        return start, match.end()
    return None


def _scripts_end(tex: str, position: int) -> int:
    """Skip the `^..`, `_..`, `\\limits` that follow a function name."""
    while True:
        next_position = _skip_space(tex, position)
        if next_position < len(tex) and tex[next_position] in "^_":
            position = _argument_end(tex, next_position + 1)
            continue
        match = _TOKEN_RE.match(tex, next_position)
        if match and match.group(1) in ("limits", "nolimits"):
            position = match.end()
            continue
        return position


def _glued_after(tex: str, position: int) -> int | None:
    """End of the argument right after a function name when nothing separates them."""
    position = _skip_space(tex, position)
    if position >= len(tex):
        return None
    char = tex[position]
    if char.isalnum():
        end = position
        while end < len(tex) and tex[end].isalnum():
            end += 1
        return end
    if char == "{":
        return _group_end(tex, position)
    match = _TOKEN_RE.match(tex, position)
    if match and match.group(1) is not None and match.group(1) not in _NO_SPACE_AFTER:
        return match.end()
    return None


def _glued_before(tex: str, position: int) -> int | None:
    """Start of what stands right before a function name when it is glued to it."""
    end = _skip_space_back(tex, position)
    if end == 0:
        return None
    start = _atom_start(tex, end)
    if _is_script(tex, start) and _script_base_is_operator(tex, start):
        return None  # `\int_0^1 \sin\,x`: the function is the operand of the operator
    char = tex[end - 1]
    if tex[start] == "\\":
        # `\pi\sin` is glued; `\cdot\sin`, `\int\sin`, `\,\sin` are not.
        return start if tex[start + 1:end] in _SYMBOL_COMMANDS else None
    if char.isalnum():
        return start
    if char in ")]!'":
        return end - 1
    if char == "}":
        return None if _text_group_ends_with_space(tex, end - 1) else end - 1
    return None


def _skip_space_back(tex: str, end: int) -> int:
    while end > 0 and tex[end - 1].isspace():
        end -= 1
    return end


def _atom_start(tex: str, end: int) -> int:
    """Start of the TeX atom that ends at `end`: a group, a command, a run of letters and
    digits, or one character."""
    char = tex[end - 1]
    if char == "}" and not _escaped(tex, end - 1):
        return _group_start(tex, end - 1)
    if char.isascii() and char.isalpha():
        start = end
        while start > 0 and tex[start - 1].isascii() and tex[start - 1].isalpha():
            start -= 1
        if start > 0 and tex[start - 1] == "\\" and not _escaped(tex, start - 1):
            return start - 1
    if char.isalnum():
        start = end
        while start > 0 and tex[start - 1].isalnum():
            start -= 1
        return start
    if end >= 2 and _escaped(tex, end - 1):
        return end - 2  # `\,`, `\;`, `\{`...
    return end - 1


def _group_start(tex: str, closing: int) -> int:
    """Index of the `{` that the `}` at `closing` closes (0 when there is none)."""
    depth = 0
    for index in range(closing, -1, -1):
        if tex[index] == "}" and not _escaped(tex, index):
            depth += 1
        elif tex[index] == "{" and not _escaped(tex, index):
            depth -= 1
            if depth == 0:
                return index
    return 0


def _is_script(tex: str, start: int) -> bool:
    """Whether the atom at `start` is the argument of `^` or `_`."""
    before = _skip_space_back(tex, start)
    return before > 0 and tex[before - 1] in "^_" and not _escaped(tex, before - 1)


_BIG_OPERATORS: frozenset[str] = frozenset({
    "int", "iint", "iiint", "oint", "sum", "prod", "lim", "max", "min", "sup", "inf", "bigcup", "bigcap",
})


def _script_base_is_operator(tex: str, start: int) -> bool:
    """Whether the script whose argument starts at `start` belongs to `\\int`, `\\sum`, `\\lim`..."""
    while _is_script(tex, start):
        base_end = _skip_space_back(tex, _skip_space_back(tex, start) - 1)
        if base_end == 0:
            return False
        start = _atom_start(tex, base_end)
    return tex[start] == "\\" and tex[start + 1:_command_end(tex, start)] in _BIG_OPERATORS


def _command_end(tex: str, start: int) -> int:
    match = _TOKEN_RE.match(tex, start)
    return match.end() if match else start + 1


def _escaped(tex: str, position: int) -> bool:
    """Whether the character at `position` follows an odd number of backslashes."""
    count = 0
    while position - count - 1 >= 0 and tex[position - count - 1] == "\\":
        count += 1
    return count % 2 == 1


def _text_group_ends_with_space(tex: str, closing: int) -> bool:
    """Whether the `}` at `closing` ends `\\text{.. }` (or a similar command) with a space."""
    index = _group_start(tex, closing)
    before = tex[:index]
    command = re.search(r"\\([A-Za-z]+)\s*$", before)
    return bool(command and command.group(1) in _TEXT_COMMANDS and tex[index + 1:closing][-1:].isspace())


# --- reading the .md like Pandoc ---------------------------------------------------------------

_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
_SPACE = " \t\n\r"


def _normalise(markdown: str) -> str:
    return markdown.replace("\r\n", "\n").replace("\r", "\n")


def _blank_code(text: str) -> str:
    """`text` with fenced code blocks and code spans replaced by spaces (same length)."""
    lines = text.split("\n")
    out: list[str] = []
    fence_char = ""
    fence_length = 0
    for line in lines:
        if fence_char:
            close = _FENCE_CLOSE_RE.match(line)
            if close is not None and close.group(1)[0] == fence_char and len(close.group(1)) >= fence_length:
                fence_char = ""
            out.append(" " * len(line))
            continue
        opening = _FENCE_OPEN_RE.match(line)
        if opening is not None and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
            fence_char = opening.group(1)[0]
            fence_length = len(opening.group(1))
            out.append(" " * len(line))
            continue
        out.append(_blank_code_spans(line))
    return "\n".join(out)


def _blank_code_spans(line: str) -> str:
    chars = list(line)
    index = 0
    while index < len(line):
        if line[index] == "\\":
            index += 2
            continue
        if line[index] != "`":
            index += 1
            continue
        run_end = index
        while run_end < len(line) and line[run_end] == "`":
            run_end += 1
        fence = line[index:run_end]
        close = _find_backtick_run(line, run_end, len(fence))
        if close is None:
            index = run_end
            continue
        for position in range(index, close + len(fence)):
            chars[position] = " "
        index = close + len(fence)
    return "".join(chars)


def _find_backtick_run(line: str, start: int, length: int) -> int | None:
    index = start
    while index < len(line):
        if line[index] != "`":
            index += 1
            continue
        end = index
        while end < len(line) and line[end] == "`":
            end += 1
        if end - index == length:
            return index
        index = end
    return None


def _next_line_is_blank(text: str, newline: int) -> bool:
    """Whether the line after the newline at `newline` holds only spaces and tabs."""
    index = newline + 1
    while index < len(text) and text[index] in " \t":
        index += 1
    return index < len(text) and text[index] == "\n"


def _display_end(text: str, start: int) -> int | None:
    """End of the `$$..$$` formula opening at `start`, as Pandoc reads it, or None."""
    index = start + 2
    first = True
    while index < len(text):
        if not first and text.startswith("$$", index):
            return index + 2
        if text[index] == "\n" and _next_line_is_blank(text, index):
            return None
        index += 1
        first = False
    return None


def _inline_end(text: str, start: int) -> int | None:
    """End of the `$..$` formula opening at `start`, as Pandoc reads it, or None.

    The opening `$` has a non-space right after it, the closing `$` a non-space right before
    it and no digit right after it; a blank line ends the attempt.
    """
    index = start + 1
    if index >= len(text) or text[index] in _SPACE:
        return None
    first = True
    while index < len(text):
        char = text[index]
        if not first and char == "$":
            if index + 1 < len(text) and text[index + 1].isdigit():
                return None
            return index + 1
        if char == "\\":
            if text.startswith("text{", index + 1):
                end = _group_end(text, index + 5)
                index = end if end is not None else index + 2
            else:
                index += 2
        elif char in _SPACE:
            index = _skip_inline_space(text, index)
            if index is None or (index < len(text) and text[index] == "$"):
                return None
        else:
            index += 1
        first = False
    return None


def _skip_inline_space(text: str, index: int) -> int | None:
    """Skip spaces and at most one line break inside `$..$`; None at a blank line."""
    while index < len(text) and text[index] in " \t":
        index += 1
    if index < len(text) and text[index] in "\n\r":
        if _next_line_is_blank(text, index):
            return None
        index += 1
    return index


def _scan_dollars(text: str) -> tuple[list[tuple[int, int, bool]], list[int]]:
    """(formulas as (start, end, display), positions of `$` that open nothing) of `text`,
    which has its code blanked."""
    formulas: list[tuple[int, int, bool]] = []
    stray: list[int] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char != "$":
            index += 1
            continue
        if text.startswith("$$", index):
            end = _display_end(text, index)
            if end is not None:
                formulas.append((index, end, True))
                index = end
                continue
        end = _inline_end(text, index)
        if end is not None:
            formulas.append((index, end, False))
            index = end
            continue
        stray.append(index)
        index += 1
    return formulas, stray


class _Places:
    """Turns an index of the text into a (line, column) pair, both 1-based."""

    def __init__(self, text: str) -> None:
        self._starts = [0] + [index + 1 for index, char in enumerate(text) if char == "\n"]

    def __call__(self, index: int) -> tuple[int, int]:
        line = bisect.bisect_right(self._starts, index)
        return line, index - self._starts[line - 1] + 1


def iter_formulas(markdown: str) -> list[Formula]:
    """Every `$..$` and `$$..$$` formula of an exam `.md`, in order, as Pandoc finds them.

    Fenced code blocks and code spans are skipped, and so is an escaped `\\$`.
    """
    text = _normalise(markdown)
    places = _Places(text)
    formulas, _ = _scan_dollars(_blank_code(text))
    found: list[Formula] = []
    for start, end, display in formulas:
        raw = text[start:end]
        delimiter = 2 if display else 1
        line, column = places(start)
        found.append(Formula(line, column, raw[delimiter:-delimiter].strip(), display, raw))
    return found


# --- delimiter_problems ------------------------------------------------------------------------

# `\(..\)` or `\[..\]`; the content never holds another opening delimiter, so a lone `\[` is
# not paired with a later `\[TF\]`.
_TEX_DELIMITED_RE = re.compile(
    r"(?<!\\)\\\(((?:(?!\\[(\[]).)+?)\\\)|(?<!\\)\\\[((?:(?!\\[(\[]).)+?)\\\]",
    re.DOTALL,
)
_TEX_LIKE_RE = re.compile(r"[\\^_{]")
_BARE_COMMAND_RE = re.compile(r"\\[A-Za-z]+")


def delimiter_problems(markdown: str) -> list[Finding]:
    """Formulas wrapped so that Pandoc leaves raw text, without a warning.

    Reports `\\(..\\)` and `\\[..\\]` around TeX, `$ x $` (a space inside), `$x$5` (a digit
    right after), `$$` with a blank line inside, a `$` that opens nothing, and a LaTeX command
    written outside any formula. Code blocks and code spans are never looked into.
    """
    text = _normalise(markdown)
    places = _Places(text)
    prose = _blank_code(text)
    formulas, stray = _scan_dollars(prose)
    found: list[tuple[int, Finding]] = []

    def add(index: int, key: str, command: str, replacement: str | None) -> None:
        found.append((index, Finding(places(index)[0], key, command, replacement, "delimiter")))

    blanked = list(prose)

    def blank(start: int, end: int) -> None:
        for position in range(start, end):
            if blanked[position] != "\n":
                blanked[position] = " "

    for start, end, _ in formulas:
        blank(start, end)
    for start, end, key, replacement in _classify_stray_dollars(prose, stray):
        # A display formula with a blank line spans lines: name its opening `$$` only.
        add(start, key, "$$" if key == "display_blank_line" else text[start:end], replacement)
        blank(start, end)

    prose = "".join(blanked)
    for match in _TEX_DELIMITED_RE.finditer(prose):
        inline = match.group(1) is not None
        content = match.group(1) if inline else match.group(2)
        if not _TEX_LIKE_RE.search(content):
            continue  # escaped brackets around plain words, such as `\[TF\]`
        wrapped = f"${content.strip()}$" if inline else f"$${content.strip()}$$"
        add(match.start(), "tex_paren" if inline else "tex_bracket", text[match.start():match.end()], wrapped)
        blank(match.start(), match.end())

    prose = "".join(blanked)
    blanked_until = 0
    for match in _BARE_COMMAND_RE.finditer(prose):
        if _escaped(prose, match.start()):
            continue  # `\\` is an escaped backslash, not the start of a command
        if match.start() < blanked_until:
            continue  # inside a bare command or environment already reported whole
        end = match.end()
        while (group := _group_end(prose, end)) is not None:
            end = group
        command = text[match.start():end]
        # `\begin{tabular}{cc}`: the name, then the arguments of the environment.
        environment = re.match(r"\\begin\s*\{([^}]*)\}", command)
        if environment is not None:
            closing = _environment_end(prose, environment.group(1), end)
            if closing is None:
                name = environment.group(1)
                pattern = f"{command} .. \\end{{{name}}}"
                add(match.start(), "bare_command", command, _wrapped_bare_command(pattern, display=True))
                continue
            command = text[match.start():closing[1]]
            blanked_until = closing[1]
            add(match.start(), "bare_command", command, _wrapped_bare_command(command, display=True))
            continue
        # `\sqrt{\ce{H2O}}` is one bare command: its wrapped form already covers the `\ce`.
        blanked_until = end
        add(match.start(), "bare_command", command, _wrapped_bare_command(command))

    found.sort(key=lambda pair: pair[0])
    return [finding for _, finding in found]


def _wrapped_bare_command(command: str, display: bool = False) -> str | None:
    """`$command$` (`$$..$$` for an environment), with what scan_formula says written in, so
    that the fix is never itself unsupported: `\\ce{H2O}` -> `$\\mathrm{..}$`,
    `\\begin{dcases}..` -> `$$\\begin{cases}..$$`; None when the command has no spelling.

    A replacement that is a pattern (`\\mathrm{..}` for `\\ce{H2O}`) is written in place of
    its command only, so what surrounds it stays: `\\sqrt{\\ce{H2O}}` -> `$\\sqrt{\\mathrm{..}}$`.
    """
    delimiter = "$$" if display else "$"
    tex = command
    for _ in range(10):
        findings = scan_formula(Formula(1, 1, tex, display, f"{delimiter}{tex}{delimiter}"))
        if not findings:
            break
        finding = findings[0]
        if finding.replacement is None:
            return None
        tex = _written_in(tex, finding.command, finding.replacement)
    return f"{delimiter}{tex}{delimiter}"


def _written_in(tex: str, command: str, replacement: str) -> str:
    """`tex` with its first `command` replaced. A pattern given for a command name alone
    (`\\mathrm{..}` for `\\ce`) takes the place of the arguments too: `\\ce{H2O}` is one
    `\\mathrm{..}`, never `\\mathrm{..}{H2O}`."""
    tail = "(?![A-Za-z])" if command[-1:].isalpha() else ""
    # the command was read from `tex`, so the plain search always finds it
    match = re.search(re.escape(command) + tail, tex) or re.search(re.escape(command), tex)
    end = match.end()
    if ".." in replacement and ".." not in command and _BARE_COMMAND_RE.fullmatch(command):
        while (optional := _optional_argument(tex, end)) is not None:
            end = optional[1]
        while (group := _group_end(tex, _skip_space(tex, end))) is not None:
            end = group
    return tex[:match.start()] + replacement + tex[end:]


def _classify_stray_dollars(text: str, stray: list[int]) -> Iterator[tuple[int, int, str, str | None]]:
    """(start, end, key, replacement) for the `$` signs that open no formula."""
    consumed = -1
    for position in stray:
        if position < consumed:
            continue
        if text.startswith("$$", position) and position + 1 in stray:
            closing = text.find("$$", position + 2)
            if closing >= 0 and "\n\n" in re.sub(r"\n[ \t]+\n", "\n\n", text[position:closing]):
                consumed = closing + 2
                yield position, consumed, "display_blank_line", None
                continue
        line_end = text.find("\n", position)
        line_end = len(text) if line_end < 0 else line_end
        closing = next((other for other in stray if position < other < line_end), None)
        if closing is not None and not _is_prose_between(text, position, closing):
            content = text[position + 1:closing]
            if content.strip() and (content[0] in _SPACE or content[-1] in _SPACE):
                consumed = closing + 1
                yield position, consumed, "space_inside", f"${content.strip()}$"
                continue
            if content.strip() and closing + 1 < len(text) and text[closing + 1].isdigit():
                consumed = closing + 1
                yield position, closing + 2, "digit_after", f"${content}$ {text[closing + 1]}"
                continue
        yield position, position + 1, "stray_dollar", "\\$"


# Two words in a row: the text between two `$` is a sentence, not a formula written `$ x $`.
_WORDS_RE = re.compile(r"[^\W\d_]{2,}\s+[^\W\d_]{2,}")


def _is_prose_between(text: str, opening: int, closing: int) -> bool:
    """Whether the two stray `$` at `opening` and `closing` are prices in a sentence (V12 is
    about formulas only): `20$ và 30$`, `costs $5 and... $10`."""
    if opening > 0 and text[opening - 1].isdigit():
        return True  # `20$...`: an amount written before its `$`
    if text[closing - 1] in _SPACE and closing + 1 < len(text) and text[closing + 1].isdigit():
        return True  # `... $10`: an amount written after its `$`
    content = text[opening + 1:closing]
    return not _TEX_LIKE_RE.search(content) and bool(_WORDS_RE.search(content))


# --- all together ---------------------------------------------------------------------------------


def scan_markdown(markdown: str) -> list[Finding]:
    """delimiter_problems and scan_formula of every formula, in line order."""
    findings = delimiter_problems(markdown)
    for formula in iter_formulas(markdown):
        findings.extend(scan_formula(formula))
    return sorted(findings, key=lambda finding: finding.line)


def describe(finding: Finding, language: str | None = None) -> str:
    """The finding in words, for the user or the agent."""
    if finding.key == "display_blank_line":
        return message("math.finding.display_blank_line", language, line=finding.line)
    if finding.replacement is None:
        return message("math.finding.no_replacement", language, line=finding.line, command=finding.command)
    if finding.replacement == "":
        return message("math.finding.remove", language, line=finding.line, command=finding.command)
    return message(
        "math.finding.replace", language, line=finding.line, command=finding.command, replacement=finding.replacement
    )
