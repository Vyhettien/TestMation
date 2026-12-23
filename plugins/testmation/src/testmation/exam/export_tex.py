"""`export-tex`: an exam `.md` written as a LaTeX file for the ex_test package (version 3.1).

    export-tex <exam.md> [--platform olm|azota] [--option dethi|color|loigiai|solcolor|book] [--out FILE.tex]

The `.md` is read with its platform reader, so the exam is the one `build` and `testywhere`
see. Each part becomes `\\section*{PHẦN n: ...}` and keeps its answers in an answer file of its
own (`\\Opensolutionfile{ans}`), so the table at the end can read each part with the column count
of its kind of question. Each question is an `ex` environment:

- multiple choice: `\\choice` with `\\True` before the right option;
- true/false: `\\choiceTF` with `\\True` before every true statement;
- short answer: `\\shortans[0]{...}` (the 2025 exam layout, no box to write in);
- the solution, whole, in `\\loigiai{...}`.

The text of each block (formulas, bold, tables, images) is turned into LaTeX by Pandoc, read
the way `build` reads an exam. The file is plain LaTeX and is never compiled here: it needs
`ex_test.sty` next to it, which is not shipped with the plugin (its licence is not stated).
"""

from __future__ import annotations

import argparse
import contextlib
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from testmation.cli import ExitCode
from testmation.exam import platforms
from testmation.exam.model import Block, Exam, Group, Part, Question, int_to_roman
from testmation.i18n import message

READ_FORMAT = "markdown-fancy_lists-implicit_figures-smart-raw_html"  # the reader of `build`
PANDOC_TIMEOUT_SECONDS = 600
SUFFIX = ".tex"

# The options of `\usepackage[...]{ex_test}` (section 3.5 of its guide).
OPTIONS: tuple[str, ...] = ("dethi", "color", "loigiai", "solcolor", "book")
DEFAULT_OPTION = "dethi"

# Columns of the answer table per kind of question, as in the guide's `\inputansbox` examples.
ANSWER_COLUMNS = {"mcq": 10, "true_false": 4, "short_answer": 6}

DEFAULT_LABEL = "Câu"  # the word ex_test writes before a question number

_BOUNDARY_BASE = "TMTEXBOUNDARY"
_INLINE_BASE = "TMINLINE"
_PLACEHOLDER = "\x00{}\x00"
_PLACEHOLDER_RE = re.compile("\x00(\\d+)\x00")
_TEX_SPECIALS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
# What pdfLaTeX with the `vietnam` package (T5 encoding) typesets as written: ASCII, the
# Vietnamese letters, and the quotes, dashes and ellipsis of Vietnamese text.
_VIETNAMESE_LETTERS = (
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
)
_TEXT_SAFE = frozenset(_VIETNAMESE_LETTERS + _VIETNAMESE_LETTERS.upper() + "“”‘’–—…\n\t")
_GREEK = {
    "α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "ζ": "zeta", "η": "eta",
    "θ": "theta", "ι": "iota", "κ": "kappa", "λ": "lambda", "μ": "mu", "ν": "nu", "ξ": "xi",
    "π": "pi", "ρ": "rho", "ς": "varsigma", "σ": "sigma", "τ": "tau", "υ": "upsilon", "φ": "varphi",
    "χ": "chi", "ψ": "psi", "ω": "omega", "Γ": "Gamma", "Δ": "Delta", "Θ": "Theta", "Λ": "Lambda",
    "Ξ": "Xi", "Π": "Pi", "Σ": "Sigma", "Υ": "Upsilon", "Φ": "Phi", "Ψ": "Psi", "Ω": "Omega",
}
# Greek capitals that look like Latin ones have no command of their own.
_GREEK_LATIN_CAPITALS = dict(zip("ΑΒΕΖΗΙΚΜΝΟΡΤΧ", "ABEZHIKMNOPTX"))
_SYMBOLS = {
    "✔": r"\checkmark", "✘": r"\times", "−": "-", "×": r"\times", "÷": r"\div", "°": r"^\circ",
    "℃": r"^\circ\mathrm{C}", "±": r"\pm", "∓": r"\mp", "·": r"\cdot", "⋅": r"\cdot",
    "→": r"\rightarrow", "←": r"\leftarrow", "↑": r"\uparrow", "↓": r"\downarrow",
    "↔": r"\leftrightarrow", "⇒": r"\Rightarrow", "⇐": r"\Leftarrow", "⇔": r"\Leftrightarrow",
    "≤": r"\le", "≥": r"\ge", "≠": r"\ne", "≈": r"\approx", "≡": r"\equiv", "∼": r"\sim",
    "≅": r"\cong", "∝": r"\propto", "∞": r"\infty", "∈": r"\in", "∉": r"\notin", "⊂": r"\subset",
    "⊃": r"\supset", "⊆": r"\subseteq", "⊇": r"\supseteq", "∪": r"\cup", "∩": r"\cap",
    "∀": r"\forall", "∃": r"\exists", "∅": r"\emptyset", "√": r"\surd", "∠": r"\angle",
    "⊥": r"\perp", "∥": r"\parallel", "∂": r"\partial", "∆": r"\Delta", "∑": r"\sum",
    "∏": r"\prod", "∫": r"\int", "′": r"\prime", "″": r"\prime\prime", "µ": r"\mu", "Ω": r"\Omega",
}
_SUBSCRIPTS = dict(zip("₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎", "0123456789+-=()"))
_SUPERSCRIPTS = dict(zip("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ", "0123456789+-=()n"))
_UNICODE_TO_TEX: dict[str, str] = {
    **{char: rf"\ensuremath{{\{name}}}" for char, name in _GREEK.items()},
    **{char: rf"\ensuremath{{\mathrm{{{latin}}}}}" for char, latin in _GREEK_LATIN_CAPITALS.items()},
    **{char: rf"\ensuremath{{{tex}}}" for char, tex in _SYMBOLS.items()},
    **{char: rf"\textsubscript{{{plain}}}" for char, plain in _SUBSCRIPTS.items()},
    **{char: rf"\textsuperscript{{{plain}}}" for char, plain in _SUPERSCRIPTS.items()},
    " ": "~",
    "•": r"\textbullet{}",
    "®": r"\textregistered{}",
    "©": r"\copyright{}",
    "™": r"\texttrademark{}",
}
# The paragraph styles of the templates (`::: {custom-style="TM Center"}`), which Pandoc's LaTeX
# writer would drop; and code blocks, whose `verbatim` cannot stand inside the argument of
# `\loigiai` or `\choice`: each line becomes typewriter text, its leading spaces kept.
_LUA_FILTER = r"""
local environments = { ["TM Center"] = "center", ["TM Right"] = "flushright" }
function Div(div)
  local environment = environments[div.attributes["custom-style"]]
  if environment == nil then return nil end
  local blocks = { pandoc.RawBlock("latex", "\\begin{" .. environment .. "}") }
  for _, block in ipairs(div.content) do table.insert(blocks, block) end
  table.insert(blocks, pandoc.RawBlock("latex", "\\end{" .. environment .. "}"))
  return blocks
end
function CodeBlock(block)
  local lines = {}
  for line in (block.text .. "\n"):gmatch("(.-)\n") do
    local indent = line:match("^ *")
    local rest = line:sub(#indent + 1)
    local inlines = {}
    if #indent > 0 then table.insert(inlines, pandoc.RawInline("latex", "\\hspace*{" .. #indent .. "ex}")) end
    if #rest > 0 then table.insert(inlines, pandoc.Code(rest)) end
    table.insert(lines, inlines)
  end
  return pandoc.LineBlock(lines)
end
"""
# pdfLaTeX includes only these image formats; any other is converted next to the `.tex`.
_PDFLATEX_IMAGES = frozenset({".png", ".jpg", ".jpeg", ".pdf"})
_INCLUDEGRAPHICS_RE = re.compile(r"(\\includegraphics(?:\[[^\]]*\])?\{)([^}]*)(\})")
# What Pandoc's own LaTeX template defines for the tables and images its writer makes: a counter
# `none` (each longtable starts with `\def\LTcaptype{none}`) and `\pandocbounded` (Pandoc 3.5+
# wraps an image without a size in it).
_PANDOC_BOUNDED = r"""\makeatletter
\@ifundefined{c@none}{\newcounter{none}}{}
\newsavebox\pandoc@box
\newcommand*\pandocbounded[1]{%
  \sbox\pandoc@box{#1}%
  \Gscale@div\@tempa{\textheight}{\dimexpr\ht\pandoc@box+\dp\pandoc@box\relax}%
  \Gscale@div\@tempb{\linewidth}{\wd\pandoc@box}%
  \ifdim\@tempb\p@<\@tempa\p@\let\@tempa\@tempb\fi%
  \ifdim\@tempa\p@<\p@\scalebox{\@tempa}{\usebox\pandoc@box}%
  \else\usebox{\pandoc@box}%
  \fi%
}
\makeatother"""


class ExportTexError(Exception):
    """Expected failure of `export-tex`, carrying localized text and an exit code."""

    def __init__(self, text: str, exit_code: int = ExitCode.ERROR) -> None:
        super().__init__(text)
        self.message = text
        self.exit_code = exit_code


# --- the public entry points --------------------------------------------------------------------


def default_output(md: Path) -> Path:
    """`<name>.tex` next to the exam `.md`."""
    return md.with_suffix(SUFFIX)


def export_tex(
    md: Path,
    output: Path | None = None,
    *,
    platform: str | None = None,
    option: str = DEFAULT_OPTION,
) -> Path:
    """Write the exam `md` as an ex_test LaTeX file to `output` (default: default_output) and
    return its path. Raises ValueError for an unknown `option`, ExportTexError otherwise."""
    if option not in OPTIONS:
        raise ValueError(f"Unknown ex_test option: {option!r}")
    md = Path(os.path.abspath(md))
    output = Path(os.path.abspath(output)) if output is not None else default_output(md)
    if not md.is_file():
        raise ExportTexError(message("export_tex.error.missing_source", path=str(md)))
    if output.suffix.lower() != SUFFIX:
        # Never overwrite the exam's `.md` or `.docx` (or any other kind of file) with LaTeX.
        raise ExportTexError(message("export_tex.error.out_not_tex", path=str(output)))

    text = _read_text(md)
    exam = _read_exam(md, text, platform)
    writer = _TexWriter(exam, md, output, option, text)
    tex = writer.document()
    _write_text_atomic(output, tex)
    if writer.unknown_characters:
        listed = ", ".join(f"{char} (U+{ord(char):04X})" for char in sorted(writer.unknown_characters))
        print(message("export_tex.warning.unicode", characters=listed), file=sys.stderr)
    for image in writer.unreadable_images:
        print(message("export_tex.warning.image", image=image), file=sys.stderr)
    return output


# --- reading ------------------------------------------------------------------------------------


def _read_text(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ExportTexError(message("export_tex.error.io", path=str(path), reason=error.strerror or str(error))) from error
    try:
        return data.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError as error:
        raise ExportTexError(message("export_tex.error.not_utf8", path=str(path))) from error


def _read_exam(md: Path, text: str, explicit: str | None) -> Exam:
    chosen = _platform_of(md, text, explicit)
    result = platforms.read(chosen, text)
    if not result.ok:
        details = "\n".join(
            message("export_tex.error.syntax_item", line=problem.line, text=problem.message) for problem in result.problems
        )
        raise ExportTexError(message("export_tex.error.syntax", path=str(md), platform=chosen, details=details))
    return result.exam


def _platform_of(md: Path, text: str, explicit: str | None) -> str:
    """The syntax `md` follows, decided the way `check` decides it: `--platform`; in an exam
    folder project.json for the main set, and the build record or the file name for a second
    set; else the content. Raises ExportTexError (exit 2) when nothing tells."""
    from testmation.exam import check

    try:
        return check._resolve_platform(md, explicit)
    except check._NoPlatform:
        pass
    except check.CheckError as error:
        raise ExportTexError(error.message) from error
    guessed = platforms.detect_platform(text)
    if guessed is None:
        raise ExportTexError(message("export_tex.error.cannot_detect_platform", path=str(md)), ExitCode.USAGE)
    return guessed


# --- writing the document -----------------------------------------------------------------------


class _TexWriter:
    """Lays out the document with a placeholder for every piece of Markdown, then turns all the
    pieces into LaTeX in one Pandoc run."""

    def __init__(self, exam: Exam, md: Path, output: Path, option: str, source: str) -> None:
        self.exam = exam
        self.md = md
        self.output = output
        self.option = option
        self.fragments: list[str] = []
        self.answer_files: list[tuple[str, int]] = []  # (file name, columns) per part
        self.label = DEFAULT_LABEL  # what ex_test writes before the number (`\nameex`)
        self.unknown_characters: set[str] = set()
        self.unreadable_images: list[str] = []
        self.converted_images: dict[Path, str] = {}
        # Text that follows a marker on its line (`**A.** 5.`, `## **Câu 1.** 1. Tính`) is not a
        # block of its own: this word put in front keeps Pandoc from reading `5.` as a list.
        self.inline_mark = _unused_word(_INLINE_BASE, source)

    def document(self) -> str:
        lines = self._head()
        for block in self.exam.preamble_blocks:
            lines += [self._markdown(block.text), ""]
        for part in self.exam.parts:
            lines += self._part(part)
        lines += self._answer_table()
        lines += ["\\end{document}", ""]
        layout = "\n".join(lines)
        converted = [self._finish(piece) for piece in _to_latex(self.fragments)]
        return _PLACEHOLDER_RE.sub(lambda match: converted[int(match.group(1))], layout)

    def _markdown(self, text: str) -> str:
        self.fragments.append(text)
        return _PLACEHOLDER.format(len(self.fragments) - 1)

    def _inline(self, text: str) -> str:
        """Placeholder for text that starts on the line of a marker."""
        return self._markdown(f"{self.inline_mark} {text}")

    def _finish(self, latex: str) -> str:
        """Pandoc's LaTeX made ready for pdfLaTeX: the inline mark taken off, characters the
        `vietnam` package cannot typeset spelled in TeX, images in a format pdfLaTeX reads."""
        if latex == self.inline_mark:
            latex = ""
        elif latex.startswith(self.inline_mark + " "):
            latex = latex[len(self.inline_mark) + 1 :]
        return self._portable_images(self._unicode_to_tex(latex))

    def _unicode_to_tex(self, text: str) -> str:
        out: list[str] = []
        for char in text:
            if char in _UNICODE_TO_TEX:
                out.append(_UNICODE_TO_TEX[char])
            elif ord(char) < 0x80 or char in _TEXT_SAFE:
                out.append(char)
            else:
                # Marked where it stood, so the file still compiles and the place is easy to find.
                self.unknown_characters.add(char)
                out.append(rf"\fbox{{\texttt{{U+{ord(char):04X}}}}}")
        return "".join(out)

    def _portable_images(self, latex: str) -> str:
        return _INCLUDEGRAPHICS_RE.sub(
            lambda match: match.group(1) + self._portable_image(match.group(2)) + match.group(3), latex
        )

    def _portable_image(self, name: str) -> str:
        """`name`, or the name of a PNG/JPEG copy next to the `.tex` when pdfLaTeX cannot read
        its format (an animated GIF from tm-animate gives its last frame, as in `build`)."""
        if Path(name).suffix.lower() in _PDFLATEX_IMAGES:
            return name
        from testmation.media import images

        source = _image_file(name, self.md)
        if source is None:
            self.unreadable_images.append(name)
            return name
        if source not in self.converted_images:
            folder = self.output.parent / f"{_safe_stem(self.output.stem)}-media"
            try:
                folder.mkdir(parents=True, exist_ok=True)
                converted = images.convert_file(source, folder / f"image{len(self.converted_images) + 1}")
            except images.NotAnImage:
                self.unreadable_images.append(name)
                return name
            except OSError as error:
                raise ExportTexError(
                    message("export_tex.error.io", path=str(folder), reason=error.strerror or str(error))
                ) from error
            self.converted_images[source] = os.path.relpath(converted, self.output.parent).replace("\\", "/")
        return self.converted_images[source]

    def _head(self) -> list[str]:
        lines = [
            "\\documentclass[12pt,a4paper]{article}",
            f"% Made by TestMation `export-tex` from {_comment(self.md.name)}.",
            "% Compile with pdfLaTeX, with ex_test.sty (ex_test 3.1) next to this file; ex_test needs",
            "% the `vietnam` package. ex_test options: dethi (questions), color (answers coloured),",
            "% loigiai (questions and solutions), solcolor (both), book (solutions kept apart).",
            "\\usepackage[a4paper,margin=2cm]{geometry}",
            "\\usepackage{amsmath,amssymb}",
            "\\usepackage{graphicx}",
            "\\usepackage{longtable,booktabs,array,calc}",
            f"\\usepackage[{self.option}]{{ex_test}}",
            "\\providecommand{\\tightlist}{\\setlength{\\itemsep}{0pt}\\setlength{\\parskip}{0pt}}",
            "\\providecommand{\\ul}[1]{\\underline{#1}}",
            _PANDOC_BOUNDED,
        ]
        image_dir = _relative_dir(self.md.parent, self.output.parent)
        if image_dir is not None:
            # Images are named relative to the `.md`; the `.tex` lives elsewhere.
            lines.append(f"\\graphicspath{{{{{image_dir}}}}}")
        return lines + ["", "\\begin{document}", ""]

    def _part(self, part: Part) -> list[str]:
        lines: list[str] = []
        heading = _part_heading(part)
        if heading:
            lines += [f"\\section*{{{self._inline(heading)}}}", ""]
        for block in part.preamble_blocks:
            lines += [self._markdown(block.text), ""]
        questions = part.questions
        answer_file = None
        if questions:
            answer_file = f"{_safe_stem(self.output.stem)}-ans-{len(self.answer_files) + 1}"
            # A part of mixed kinds (HSA) gets the columns of the kind most of its questions are.
            kind = Counter(question.kind for question in questions).most_common(1)[0][0]
            self.answer_files.append((answer_file, ANSWER_COLUMNS[kind]))
            lines += [f"\\Opensolutionfile{{ans}}[{answer_file}]", ""]
        for item in part.items:
            if isinstance(item, Question):
                lines += self._question(item)
            elif isinstance(item, Group):
                lines += self._group(item)
            else:
                lines += [self._markdown(item.text), ""]
        if answer_file is not None:
            lines += ["\\Closesolutionfile{ans}", ""]
        return lines

    def _group(self, group: Group) -> list[str]:
        # The shared text of a group stays in front of its questions, as in the `.md`.
        lines = [self._blocks(group.shared_blocks), ""] if group.shared_blocks else []
        for question in group.questions:
            lines += self._question(question)
        return lines

    def _question(self, question: Question) -> list[str]:
        lines: list[str] = []
        if question.label_word != self.label:
            self.label = question.label_word
            lines.append(f"\\renewcommand{{\\nameex}}{{{_escape(self.label)}}}")
        # ex_test numbers `ex` straight through the file; the `.md` may restart at each part.
        lines += [f"\\setcounter{{ex}}{{{max(question.number - 1, 0)}}}", "\\begin{ex}"]
        stem = question.stem.strip()
        body = "\n\n".join(block.text for block in question.body_blocks).strip()
        if stem:
            lines.append(self._inline(f"{stem}\n\n{body}" if body else stem))
        elif body:
            lines.append(self._markdown(body))
        if question.kind in ("mcq", "true_false") and question.options:
            # The options keep the punctuation the `.md` gives them; ex_test would add a dot
            # after each (`\dotEX`, set again at the start of every `ex`).
            lines.append("\\def\\dotEX{}")
            lines.append("\\choice" if question.kind == "mcq" else "\\choiceTF")
            for option in question.options:
                mark = "\\True " if option.is_correct else ""
                lines.append(f"  {{{mark}{self._inline(option.text.strip())}}}")
        elif question.kind == "short_answer":
            # `\shortans` takes one answer: the first is the one the answer table shows.
            answers = [answer.strip() for answer in question.short_answers] or [""]
            lines.append(f"\\shortans[0]{{{_escape(answers[0])}}}")
            if len(answers) > 1:
                lines.append(f"% Other accepted answers: {_comment('; '.join(answers[1:]))}")
        solution = question.solution
        if solution is not None:
            blocks = [*solution.summary_blocks, *solution.blocks, *solution.equivalent_blocks]
            if blocks:
                lines += ["\\loigiai{", self._blocks(blocks), "}"]
        # What follows the solution in the `.md` stays after it.
        if question.trailing_blocks:
            lines.append(self._blocks(question.trailing_blocks))
        return lines + ["\\end{ex}", ""]

    def _blocks(self, blocks: Iterable[Block]) -> str:
        return self._markdown("\n\n".join(block.text for block in blocks))

    def _answer_table(self) -> list[str]:
        if not self.answer_files:
            return []
        english = all(question.label_word == "Question" for question in self.exam.all_questions())
        lines = ["\\newpage", f"\\section*{{{'ANSWER KEY' if english else 'BẢNG ĐÁP ÁN'}}}", ""]
        for name, columns in self.answer_files:
            lines += [f"\\inputansbox{{{columns}}}{{{name}}}", ""]
        return lines


def _part_heading(part: Part) -> str:
    if not part.has_heading:
        return ""
    word = "PHẦN" if part.kind == "phan" else "PART"
    if part.number is None:
        # `# ĐỀ THAM KHẢO`: the platform writers keep such a heading as its title alone.
        return part.title
    number = int_to_roman(part.number) if part.number_is_roman else str(part.number)
    return f"{word} {number}: {part.title}" if part.title else f"{word} {number}"


def _escape(text: str) -> str:
    """`text` as LaTeX text: TeX's special characters escaped, nothing else changed."""
    return "".join(_TEX_SPECIALS.get(char, char) for char in text)


def _comment(text: str) -> str:
    """`text` safe inside a `%` comment line."""
    return text.replace("\n", " ").replace("\r", " ")


def _safe_stem(stem: str) -> str:
    """A file name for an answer file: ASCII letters, digits, `_` and `-` only, as TeX reads it
    in any engine."""
    ascii_text = unicodedata.normalize("NFKD", stem.replace("đ", "d").replace("Đ", "D"))
    ascii_text = ascii_text.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", ascii_text).strip("-")
    return cleaned or "exam"


def _unused_word(base: str, text: str) -> str:
    """`base`, lengthened until `text` does not hold it."""
    while base in text:
        base += "X"
    return base


def _image_file(name: str, md: Path) -> Path | None:
    """The file an image name of the `.md` points at (relative to the `.md`), or None."""
    for written in (urllib.parse.unquote(name), name):
        candidate = Path(written)
        candidate = candidate if candidate.is_absolute() else md.parent / candidate
        if candidate.is_file():
            return Path(os.path.abspath(candidate))
    return None


def _relative_dir(images: Path, tex_dir: Path) -> str | None:
    """The folder of the images as `\\graphicspath` wants it (forward slashes, ending in `/`),
    or None when the `.tex` sits next to the `.md`."""
    if os.path.normcase(images) == os.path.normcase(tex_dir):
        return None
    try:
        relative = os.path.relpath(images, tex_dir)
    except ValueError:  # another drive on Windows
        relative = str(images)
    return relative.replace("\\", "/").rstrip("/") + "/"


# --- Pandoc -------------------------------------------------------------------------------------


def _to_latex(fragments: list[str]) -> list[str]:
    """Each Markdown fragment as LaTeX, in one Pandoc run."""
    if not fragments:
        return []
    boundary = _BOUNDARY_BASE
    while any(boundary in fragment for fragment in fragments):
        boundary += "X"
    source = f"\n\n{boundary}\n\n".join(fragments) + "\n"
    output = _pandoc(source)
    pieces = re.split(rf"^{boundary}$", output, flags=re.MULTILINE)
    if len(pieces) != len(fragments):
        raise ExportTexError(message("export_tex.error.pandoc", details="fragment count changed"))
    return [piece.strip("\n") for piece in pieces]


def _pandoc(source: str) -> str:
    import pypandoc

    with tempfile.TemporaryDirectory(prefix="tm-tex-") as scratch:
        lua = Path(scratch) / "styles.lua"
        lua.write_text(_LUA_FILTER, encoding="utf-8")
        try:
            proc = subprocess.run(
                [pypandoc.get_pandoc_path(), "-f", READ_FORMAT, "-t", "latex", "--wrap=none", "--lua-filter", str(lua)],
                input=source,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
                timeout=PANDOC_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as error:
            raise ExportTexError(message("export_tex.error.pandoc", details=f"timeout {PANDOC_TIMEOUT_SECONDS} s")) from error
    if proc.returncode != 0:
        raise ExportTexError(message("export_tex.error.pandoc", details=proc.stderr.strip() or f"exit {proc.returncode}"))
    return proc.stdout


# --- writing the file ---------------------------------------------------------------------------


def _write_text_atomic(path: Path, text: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(text.encode("utf-8"))
            os.replace(tmp_name, path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp_name)
            raise
    except OSError as error:
        raise ExportTexError(message("export_tex.error.io", path=str(path), reason=error.strerror or str(error))) from error


# --- command line -------------------------------------------------------------------------------


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for `export-tex`."""
    parser.add_argument("source", help=message("export_tex.help.source"))
    parser.add_argument("--platform", choices=platforms.SUPPORTED, default=None, help=message("export_tex.help.platform"))
    parser.add_argument("--option", choices=OPTIONS, default=DEFAULT_OPTION, help=message("export_tex.help.option"))
    parser.add_argument("-o", "--out", "--output", dest="out", default=None, help=message("export_tex.help.out"))


def run(args: argparse.Namespace) -> int:
    """Execute `testmation export-tex`: 0 when written, 2 when the platform is unknown, 1 on an error."""
    md = Path(os.path.abspath(Path(args.source).expanduser()))
    output = Path(os.path.abspath(Path(args.out).expanduser())) if args.out else None
    try:
        written = export_tex(md, output, platform=args.platform, option=args.option)
    except ExportTexError as error:
        print(error.message, file=sys.stderr)
        return int(error.exit_code)
    print(message("export_tex.done", path=str(written)))
    return ExitCode.OK
