"""`check`: the exam checklist as code, with error codes.

Reads one exam `.md` the way the plugin does (the platform reader, the formula lists,
the build record) and reports what would be lost, changed or rejected on the way
to Word and to the platform. Every issue has a stable code:

- codes of `Cloud_Template` and of the official templates where the meaning is the same
  (`OLM-01`, `AZO-02`, `DAT-06`, `FMT-01`,...);
- `TM-` plus three digits for what only the plugin's `.md` format needs.

The table is CODES; the catalog holds a title for each code (`check.code.<code>`) in both
languages. Each check is one small function in CHECKS: a later task adds a code by adding a
CODES entry, a function and its catalog keys.

Nothing here needs Word or a loaded template: `check` runs on any exam `.md`. Only
TM-031 reads a `.docx` with Pandoc, and only when the `.docx` is not the file `build` wrote.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.parse
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from testmation.exam import front_matter
from testmation.exam import math as math_syntax
from testmation.exam import platforms, project
from testmation.cli import ExitCode
from testmation.i18n import message
from testmation.exam.model import Group
from testmation.exam.platforms import ReadResult

ERROR = "error"
WARNING = "warning"


@dataclass(frozen=True)
class CodeInfo:
    """One row of the code table: how serious the issue is and where the rule comes from."""

    severity: str  # ERROR or WARNING
    source: str  # the rule behind the code, for whoever maintains this table


# The stable table of codes. Never renumber: skills, report.md and users refer to these codes.
CODES: dict[str, CodeInfo] = {
    "DAT-01": CodeInfo(ERROR, "Cloud_Template DAT-01: an image is missing (its file does not exist)"),
    "DAT-06": CodeInfo(ERROR, "Cloud_Template DAT-06: question numbers jump"),
    "FMT-01": CodeInfo(ERROR, "Cloud_Template FMT-01: raw HTML tags left or formulas written as plain text"),
    "FMT-02": CodeInfo(ERROR, "Cloud_Template FMT-02: a colour other than black"),
    "HSA-01": CodeInfo(ERROR, "templates exams/<platform>_hsa.md HSA-01: source labels (A)..(D) not normalised"),
    "META-01": CodeInfo(ERROR, "platform.md section 1: an exam inside an exam folder has no metadata block"),
    "META-02": CodeInfo(ERROR, "platform.md section 1: metadata key missing, unknown or with a malformed value"),
    "META-03": CodeInfo(ERROR, "platform.md section 1: metadata platform differs from the checked platform"),
    "OLM-01": CodeInfo(ERROR, "olm/platform.md OLM-01: [DIV], [DIV][FIX], [ONE] structure"),
    "OLM-02": CodeInfo(ERROR, "olm/platform.md OLM-02: right-answer underline, bold content, Azota syntax"),
    "OLM-03": CodeInfo(ERROR, "olm/platform.md OLM-03: [TF], [[...]], [HDG], part and question labels"),
    "OLM-04": CodeInfo(ERROR, "olm/platform.md OLM-04: X, x, ✓, ✗, emoji or a repeated label in a ✔/✘ line"),
    "OLM-06": CodeInfo(ERROR, "olm/platform.md OLM-06: cloze blanks not renumbered, arrangement sentences labelled a), b)"),
    "AZO-01": CodeInfo(ERROR, "azota/platform.md AZO-01: group syntax of Azota"),
    "AZO-02": CodeInfo(ERROR, "azota/platform.md AZO-02: bold content, right-answer marking, Style 1 and 2 mixed"),
    "AZO-03": CodeInfo(ERROR, "azota/platform.md AZO-03: X, x, ✓, ✗, emoji or a repeated label in a ✔/✘ line"),
    "AZO-05": CodeInfo(ERROR, "azota/platform.md AZO-05: cloze blanks not renumbered, arrangement sentences labelled a), b)"),
    "AZO-06": CodeInfo(ERROR, "azota/platform.md AZO-06: two groups with the same name"),
    "TM-001": CodeInfo(ERROR, "question number repeated or going backwards"),
    "TM-002": CodeInfo(ERROR, "question structure: options, answer and solution in the wrong place"),
    "TM-003": CodeInfo(ERROR, "a code block, ::: block or $$ formula opened and never closed"),
    "TM-004": CodeInfo(ERROR, "Azota part or question heading"),
    "TM-005": CodeInfo(ERROR, "Azota answer line (Lời giải, Đáp án) or True/False statements"),
    "TM-006": CodeInfo(ERROR, "OLM syntax in an Azota exam"),
    "TM-010": CodeInfo(ERROR, "formula syntax that is not supported"),
    "TM-011": CodeInfo(ERROR, "formula content changed or lost without a warning"),
    "TM-012": CodeInfo(WARNING, "formula shown worse than it could be"),
    "TM-013": CodeInfo(ERROR, "formula delimiters that leave raw text"),
    "TM-014": CodeInfo(WARNING, "function name glued to its argument, needs \\,"),
    "TM-020": CodeInfo(ERROR, "lines that touch are merged into one paragraph, or a stray trailing \\"),
    "TM-021": CodeInfo(ERROR, "a line starting with a number label `1.` becomes a list"),
    "TM-022": CodeInfo(ERROR, "a line starting with + - * > #. or four spaces"),
    "TM-030": CodeInfo(WARNING, "an image changed since the last build: build again"),
    "TM-031": CodeInfo(ERROR, "the .docx and the .md are out of step: Word edits not synced, or the .md not built"),
}


@dataclass(frozen=True)
class Issue:
    """One problem found in an exam `.md`."""

    line: int  # 1-based line of the .md
    code: str  # a key of CODES
    message: str  # the code's title and what is wrong here, in the user's language
    severity: str  # ERROR or WARNING


class CheckError(Exception):
    """The check could not run (unreadable file, damaged project or build record)."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.message = text


def make_issue(line: int, code: str, detail: str) -> Issue:
    """An Issue with the code's title and severity from CODES and `detail` for this place."""
    info = CODES[code]
    # A detail may quote a formula written on several lines; the output is one line per issue.
    detail = re.sub(r"\s*\n\s*", " ", detail)
    text = message("check.issue", title=message(f"check.code.{code}"), detail=detail)
    return Issue(line=line, code=code, message=text, severity=info.severity)


# --- the exam as the checks see it ---------------------------------------------------------------

TEXT = "text"
BLANK = "blank"
CODE = "code"  # a fenced code block, fences included
CONTINUATION = "continuation"  # second and later lines of one formula

_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
_CODE_SPAN_RE = re.compile(r"(?<![`\\])(`+)(?!`)(.+?)(?<!`)\1(?!`)")
# An image as Pandoc reads it: `![alt](target "title")`, `![alt][label]`, `![alt][]` or `![label]`.
# An inline target runs to the `)` that closes the link, spaces and balanced parentheses included
# (`media/hình vẽ (1).png`); a title after a space is cut off by _link_target.
_IMAGE_RE = re.compile(
    r"!\[(?P<alt>[^\]\n]*)\]"
    r"(?:\((?P<inline>[^()\n]*(?:\([^()\n]*\)[^()\n]*)*)\)|\[(?P<label>[^\]\n]*)\])?"
)
_REFERENCE_RE = re.compile(r"^ {0,3}\[(?P<label>[^\]\n]+)\]:[ \t]*(?P<target>.*)$")
# Pandoc cuts off a quoted title after an inline target; a reference definition may also have
# its title in parentheses (`[h1]: media/a .png (Hình 1)`). In an inline target `(..)` is part of
# the file name: `![](media/a b.png (Hình 1))` is the image `media/a b.png (Hình 1)`.
_INLINE_TITLE_RE = re.compile(r"^(?P<target>.*?)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*$")
_REFERENCE_TITLE_RE = re.compile(r"^(?P<target>.*?)(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*$")
# Markdown drops the backslash before ASCII punctuation: `hinh\_01.png` is `hinh_01.png`.
_ESCAPE_RE = re.compile(r"\\([!-/:-@\[-`{-~ ])")
_REMOTE_SCHEMES = frozenset({"http", "https", "ftp", "ftps"})
# The row under a pipe table's header: `|---|:--:|`, or `--|--` without outer pipes (it must
# hold a `|`: `---` alone is a rule).
_PIPE_SEPARATOR_RE = re.compile(r"^ {0,3}(?=.*\|)\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
_GRID_BORDER_RE = re.compile(r"^ {0,3}\+(?:[-=:]+\+)+[ \t]*$")
_GRID_ROW_RE = re.compile(r"^ {0,3}[+|]")
_CAPTION_RE = re.compile(r"^ {0,3}:[ \t]")


@dataclass
class ExamText:
    """One exam `.md` and what the checks read from it; each view is computed once."""

    path: Path
    platform: str
    text: str  # newlines normalised to \n, without a byte order mark, metadata lines blank
    front: front_matter.FrontMatter | None = None  # the metadata block, None without one
    front_required: bool = False  # the exam lives in an exam folder: the block must be there

    @cached_property
    def lines(self) -> list[str]:
        return self.text.split("\n")

    @cached_property
    def read(self) -> ReadResult:
        return platforms.read(self.platform, self.text)

    @cached_property
    def formula_list(self) -> list[math_syntax.Formula]:
        return math_syntax.iter_formulas(self.text)

    @cached_property
    def formula_findings(self) -> list[math_syntax.Finding]:
        """Delimiter problems and every formula checked against the supported formula syntax."""
        return math_syntax.scan_markdown(self.text)

    @cached_property
    def line_kinds(self) -> list[str]:
        """TEXT, BLANK, CODE or CONTINUATION for each line."""
        kinds: list[str] = []
        fence = ""
        for line in self.lines:
            if fence:
                closing = _FENCE_CLOSE_RE.match(line)
                if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= len(fence):
                    fence = ""
                kinds.append(CODE)
                continue
            opening = _FENCE_OPEN_RE.match(line)
            # A backtick in the info string makes the line a code span, not a fence (CommonMark).
            if opening and not (opening.group(1)[0] == "`" and "`" in opening.group(2)):
                fence = opening.group(1)
                kinds.append(CODE)
                continue
            # For Pandoc a blank line holds only spaces and tabs; a no-break space is text.
            kinds.append(TEXT if line.strip(" \t") else BLANK)
        for formula in self.formula_list:
            for offset in range(1, formula.raw.count("\n") + 1):
                kinds[formula.line - 1 + offset] = CONTINUATION
        for first, last in self.broken_display_blocks:
            for number in range(first + 1, last + 1):
                kinds[number - 1] = CONTINUATION
        return kinds

    @cached_property
    def broken_display_blocks(self) -> list[tuple[int, int]]:
        """(first, last) line of each `$$` pair that a blank line inside keeps as raw text.

        TM-013 reports it once, with its fix; the other checks leave its lines alone.
        """
        starts = [0] + [index + 1 for index, char in enumerate(self.text) if char == "\n"]
        blocks: list[tuple[int, int]] = []
        for finding in self.formula_findings:
            if finding.key != "display_blank_line":
                continue
            opening = self.text.find("$$", starts[finding.line - 1])
            closing = self.text.find("$$", opening + 2) if opening >= 0 else -1
            if closing >= 0:
                blocks.append((finding.line, self.text.count("\n", 0, closing) + 1))
        return blocks

    @cached_property
    def table_lines(self) -> frozenset[int]:
        """0-based indexes of the lines of the tables Pandoc reads (pipe and grid tables), with
        a `: caption` line written right after a table."""
        kinds = self.line_kinds
        found: set[int] = set()
        for index, line in enumerate(self.lines):
            if kinds[index] != TEXT or index in found:
                continue
            if _PIPE_SEPARATOR_RE.match(line) and index > 0 and kinds[index - 1] == TEXT and "|" in self.lines[index - 1]:
                rows = [index - 1, index]
                rows += self._following(index + 1, lambda text: "|" in text)
            elif _GRID_BORDER_RE.match(line):
                rows = [index, *self._following(index + 1, lambda text: _GRID_ROW_RE.match(text) is not None)]
            else:
                continue
            after = rows[-1] + 1
            if after < len(self.lines) and kinds[after] == TEXT and _CAPTION_RE.match(self.lines[after]):
                rows.append(after)
            found.update(rows)
        return frozenset(found)

    def _in_broken_display(self, number: int) -> bool:
        return any(first < number <= last for first, last in self.broken_display_blocks)

    def _following(self, start: int, belongs: Callable[[str], bool]) -> list[int]:
        """The run of TEXT lines from `start` for which `belongs` holds."""
        rows: list[int] = []
        index = start
        while index < len(self.lines) and self.line_kinds[index] == TEXT and belongs(self.lines[index]):
            rows.append(index)
            index += 1
        return rows

    @cached_property
    def prose(self) -> list[str]:
        """The lines with code and formulas replaced by spaces, so that only text is searched."""
        chars = list(self.text)
        starts = [0] + [index + 1 for index, char in enumerate(self.text) if char == "\n"]
        for formula in self.formula_list:
            start = starts[formula.line - 1] + formula.column - 1
            for position in range(start, start + len(formula.raw)):
                if chars[position] != "\n":
                    chars[position] = " "
        lines = "".join(chars).split("\n")
        return [
            " " * len(line)
            if kind == CODE or self._in_broken_display(number)
            else _CODE_SPAN_RE.sub(lambda match: " " * len(match.group(0)), line)
            for number, (line, kind) in enumerate(zip(lines, self.line_kinds, strict=True), start=1)
        ]

    @cached_property
    def images(self) -> list[tuple[int, str]]:
        """(line, target as Pandoc reads it) of every image stored in a local file.

        "" is an image with no target (`![]()`). A reference with no definition is text for
        Pandoc, so it is no image here either.
        """
        definitions: dict[str, str] = {}
        for line in self.prose:
            reference = _REFERENCE_RE.match(line)
            if reference:
                definitions.setdefault(_reference_label(reference.group("label")), _link_target(reference.group("target"), _REFERENCE_TITLE_RE))
        found: list[tuple[int, str]] = []
        for number, line in enumerate(self.prose, start=1):
            for match in _IMAGE_RE.finditer(line):
                if match.group("inline") is not None:
                    target: str | None = _link_target(match.group("inline"), _INLINE_TITLE_RE)
                else:
                    label = match.group("label") or match.group("alt")
                    target = definitions.get(_reference_label(label))
                if target is not None and _is_local_image(target):
                    found.append((number, target))
        return found


def _link_target(written: str, title_re: re.Pattern[str]) -> str:
    """The target of a link as Pandoc reads it: no `<>`, no title, no backslash escapes."""
    written = written.strip()
    if written.startswith("<"):
        end = written.find(">")
        target = written[1:end] if end >= 0 else written[1:]
    else:
        title = title_re.match(written)
        target = title.group("target") if title else written
    return _ESCAPE_RE.sub(r"\1", target.strip())


def _reference_label(label: str) -> str:
    """Reference labels match without regard to case or runs of white space."""
    return " ".join(label.split()).casefold()


def _is_local_image(target: str) -> bool:
    """False for web images, images embedded in the .md and network paths.

    A network path (two leading slashes) is never looked up: Windows would contact the host,
    possibly sending the user's credentials; `build` refuses such images itself.
    """
    if target[:5].lower() == "data:" or urllib.parse.urlsplit(target).scheme.lower() in _REMOTE_SCHEMES:
        return False
    for text in (target, urllib.parse.unquote(target)):
        if len(text) >= 2 and text[0] in "/\\" and text[1] in "/\\":
            return False
    return True


def _image_candidates(target: str, md_path: Path) -> list[Path]:
    """Where an image may be: the path as written and percent-decoded, relative to the .md."""
    candidates: list[Path] = []
    for text in (urllib.parse.unquote(target), target):
        candidate = Path(text)
        if not candidate.is_absolute():
            candidate = md_path.parent / candidate
        candidates.append(Path(os.path.abspath(candidate)))
    return candidates


def _find_image(target: str, md_path: Path) -> Path | None:
    if not target:
        return None
    return next((path for path in _image_candidates(target, md_path) if path.is_file()), None)


Check = Callable[[ExamText], Iterable[Issue]]


# --- reader problems: answer syntax per question kind, groups, labels ---------------------------

_SHARED_READER_CODES: dict[str, str | None] = {
    "empty_exam": "TM-002",
    "conflicting_question_kind": "TM-002",
    "question_missing_content": "TM-002",
    "content_outside_question": "TM-002",
    "content_after_options": "TM-002",
    "duplicate_option_label": "TM-002",
    "option_missing_space": "TM-002",
    "unclosed_code_fence": "TM-003",
    "unclosed_fenced_div": "TM-003",
    "unclosed_math_block": "TM-003",
    "hsa_raw_option_label": "HSA-01",
    # check_html reports every tag, in every block, with what to write instead.
    "raw_html_tag": None,
}

# platform -> reader problem key -> code (None: another check reports it).
READER_CODES: dict[str, dict[str, str | None]] = {
    "olm": {
        **_SHARED_READER_CODES,
        "group_not_closed": "OLM-01",
        "empty_group": "OLM-01",
        "group_tag_as_heading": "OLM-01",
        "azota_group_in_olm": "OLM-01",
        "nested_group": "OLM-01",
        "unexpected_group_close": "OLM-01",
        "mcq_no_correct_option": "OLM-02",
        "mcq_multiple_correct_options": "OLM-02",
        "olm_underline_includes_dot": "OLM-02",
        "azota_syntax_in_olm": "OLM-02",
        "missing_tf_tag": "OLM-03",
        "short_answer_missing": "OLM-03",
        "olm_short_answer_missing_brackets": "OLM-03",
        "olm_short_answer_empty": "OLM-03",
        "olm_short_answer_single_pipe": "OLM-03",
        "olm_missing_hdg_tag": "OLM-03",
        "question_colon_in_olm": "OLM-03",
        "question_label_not_bold": "OLM-03",
        "question_heading_malformed": "OLM-03",
        "part_heading_malformed": "OLM-03",
        "olm_roman_part_number": "OLM-03",
        "olm_arrangement_paren_label": "OLM-06",
        "olm_html_underline": "FMT-01",
    },
    "azota": {
        **_SHARED_READER_CODES,
        "olm_group_in_azota": "AZO-01",
        "empty_group": "AZO-01",
        "mcq_no_correct_option": "AZO-02",
        "mcq_multiple_correct_options": "AZO-02",
        "azota_mixed_answer_styles": "AZO-02",
        "azota_answer_bolded": "AZO-02",
        "azota_unescaped_star_label": "AZO-02",
        "arrangement_uses_tf_label": "AZO-05",
        "duplicate_group_name": "AZO-06",
        "azota_question_missing_colon": "TM-004",
        "azota_question_colon_english": "TM-004",
        "question_label_not_bold": "TM-004",
        "question_heading_malformed": "TM-004",
        "part_heading_malformed": "TM-004",
        "azota_missing_loi_giai": "TM-005",
        "azota_answer_empty": "TM-005",
        "azota_tf_has_answer_line": "TM-005",
        "azota_invalid_answer_letter": "TM-005",
        "azota_short_answer_double_pipe": "TM-005",
        "azota_tf_uppercase_option": "TM-005",
        "short_answer_missing": "TM-005",
        "olm_tf_tag_in_azota": "TM-006",
        "olm_syntax_in_azota": "TM-006",
        "azota_html_star_label": "FMT-01",
    },
}

# Reader problems about the HTML tag of an option label, with a more precise fix than check_html
# gives: problem key -> the label as the reader matches it (`_OPT_HTML_UNDERLINE_RE` of
# platforms/olm.py, `_OPT_AZOTA_HTML_STAR_RE` of platforms/azota.py). Only that span is left to
# the reader: the same tag elsewhere on the line is still reported by check_html.
_READER_HTML_LABELS: dict[str, re.Pattern[str]] = {
    "olm_html_underline": re.compile(r"^[ \t]*(?:\*\*)?<u>[A-Za-z]\.?</u>"),
    "azota_html_star_label": re.compile(r"^[ \t]*\*<b>[A-Za-z][.)]</b>"),
}


def check_metadata(exam: ExamText) -> list[Issue]:
    """The metadata block (META-01..03): required for an exam inside an exam folder, checked
    wherever it is written."""
    return [
        make_issue(problem.line, problem.code, message(f"check.issue.meta_{problem.kind}", detail=problem.detail))
        for problem in front_matter.problems(exam.front, exam.platform, required=exam.front_required)
    ]


def check_reader_problems(exam: ExamText) -> list[Issue]:
    """What the platform reader rejects, with the reader's own explanation."""
    mapping = READER_CODES[exam.platform]
    issues: list[Issue] = []
    for problem in exam.read.problems:
        if problem.key not in mapping:
            # A reader problem nobody gave a code: a programming error, caught by the tests.
            raise LookupError(f"reader problem {problem.key!r} of {exam.platform} has no check code")
        code = mapping[problem.key]
        if problem.key == "unclosed_math_block" and any(
            first <= problem.line <= last for first, last in exam.broken_display_blocks
        ):
            continue  # the `$$` pair is closed; its blank line is TM-013 (check_formulas)
        if code is not None:
            issues.append(make_issue(problem.line, code, problem.message))
    return issues


# --- analysis lines ✔ / ✘ -----------------------------------------------------------------------

# `**✔** “[option]”: **ĐÚNG.** [reason]` (olm/platform.md 3.5, azota/platform.md 5). A line is an
# analysis line when a one-sign mark (or X, x) is followed by a quotation, a colon and ĐÚNG or SAI.
_ANALYSIS_RE = re.compile(
    r"^ {0,3}(?:\*\*)?[ \t]*(?P<symbol>[Xx]|[^\w\s*“”\"]{1,3})[ \t]*(?:\*\*)?[ \t]*[“\"]"
    r"(?P<quote>[^”\"]*)[”\"][ \t]*:[ \t]*(?:\*\*)?[ \t]*(?:ĐÚNG|SAI)(?!\w)"
)
_ANALYSIS_SYMBOLS = frozenset({"✔", "✘"})  # U+2714, U+2718
_QUOTED_LABEL_RE = re.compile(r"^[ \t]*(?:\*\*)?(?P<label>[A-Da-d][.)])(?:\*\*)?(?:[ \t]|$)")
ANALYSIS_CODES = {"olm": "OLM-04", "azota": "AZO-03"}


def check_analysis_lines(exam: ExamText) -> list[Issue]:
    """Analysis lines marked with another sign than ✔ / ✘, or quoting an option label."""
    code = ANALYSIS_CODES[exam.platform]
    issues: list[Issue] = []
    for number, line in enumerate(exam.prose, start=1):
        match = _ANALYSIS_RE.match(line)
        if match is None:
            continue
        if match.group("symbol") not in _ANALYSIS_SYMBOLS:
            issues.append(make_issue(number, code, message("check.issue.analysis_symbol", symbol=match.group("symbol"))))
        label = _QUOTED_LABEL_RE.match(match.group("quote"))
        if label:
            issues.append(make_issue(number, code, message("check.issue.analysis_label", label=label.group("label"))))
    return issues


# --- bold content and cloze blanks ---------------------------------------------------------------

# Only the label is bold: a question or option whose whole content is one bold span breaks
# OLM-02 / AZO-02 (olm/platform.md 3, azota/platform.md 2). Bold words inside it are allowed.
_WHOLLY_BOLD_RE = re.compile(r"^\*\*(?!\*)(?:(?!\*\*).)*[^*\s](?:(?!\*\*).)*\*\*$")
BOLD_CONTENT_CODES = {"olm": "OLM-02", "azota": "AZO-02"}


def check_bold_content(exam: ExamText) -> list[Issue]:
    """Question or option content written wholly in bold."""
    code = BOLD_CONTENT_CODES[exam.platform]
    issues: list[Issue] = []
    for part in exam.read.exam.parts:
        for question in part.questions:
            places = [(question.line, question.stem), *((option.line, option.text) for option in question.options)]
            for line, content in places:
                if _WHOLLY_BOLD_RE.match(content.strip()):
                    issues.append(make_issue(line, code, message("check.issue.bold_content")))
    return issues


# A numbered blank of a cloze passage: `(1) ______`.
_BLANK_RE = re.compile(r"\((\d+)\)[ \t]*(?:_{3,}|(?:\\_){3,})")
_CLOZE_GROUP_KINDS = frozenset({"div_fix", "part_passage"})  # OLM [DIV][FIX], an Azota PART passage
CLOZE_CODES = {"olm": "OLM-06", "azota": "AZO-05"}


def check_cloze_blanks(exam: ExamText) -> list[Issue]:
    """The blanks of each cloze passage are numbered (1), (2),... again (OLM-06, AZO-05)."""
    code = CLOZE_CODES[exam.platform]
    issues: list[Issue] = []
    for part in exam.read.exam.parts:
        for group in part.items:
            if isinstance(group, Group) and group.kind in _CLOZE_GROUP_KINDS:
                issues.extend(_cloze_blank_issues(group, code))
    return issues


def _cloze_blank_issues(group: Group, code: str) -> list[Issue]:
    """The first blank of `group`'s passage out of the order (1), (2),..., if any."""
    expected = 1
    for block in group.shared_blocks:
        for match in _BLANK_RE.finditer(block.text):
            found = int(match.group(1))
            if found != expected:
                line = block.line + block.text.count("\n", 0, match.start())
                detail = message("check.issue.cloze_blank", found=found, expected=expected)
                return [make_issue(line, code, detail)]
            expected += 1
    return []


# --- question numbers ---------------------------------------------------------------------------

_UNKNOWN_LINE_RE = re.compile(r"^\s*(?:\*\*)?\[\?\?\?\](?:\*\*)?\s*$")


_CONTINUE = "continue"  # numbers go on across parts
_RESTART = "restart"  # every part starts again at 1


def check_question_numbers(exam: ExamText) -> list[Issue]:
    """Numbers go up by one, across the exam or starting again at 1 in every part (both
    platforms' numbering modes). The first part boundary chooses the mode and every later part
    must follow it (one choice for the whole exam, platform.md checklists). A gap is fine when a
    `**[???]**` line marks it (Cloud_Template DAT-06)."""
    unknown_lines = [number for number, line in enumerate(exam.lines, start=1) if _UNKNOWN_LINE_RE.match(line)]
    issues: list[Issue] = []
    previous: int | None = None
    previous_line = 0
    mode: str | None = None
    for part in exam.read.exam.parts:
        for index, question in enumerate(part.questions):
            if previous is None:
                allowed: tuple[int, ...] = (1,)
            elif index > 0:
                allowed = (previous + 1,)
            elif mode is None:
                allowed = (1, previous + 1)
                mode = _RESTART if question.number == 1 else _CONTINUE
            else:
                mode_issue = _numbering_mode_issue(question.number, question.line, previous, mode)
                if mode_issue is not None:
                    issues.append(mode_issue)
                    previous, previous_line = question.number, question.line
                    continue
                allowed = (1,) if mode == _RESTART else (previous + 1,)
            expected = max(allowed)
            if question.number > expected:
                marked = any(previous_line < line < question.line for line in unknown_lines)
                if not marked:
                    detail = message(
                        "check.issue.number_gap",
                        number=question.number,
                        expected=expected,
                        count=question.number - expected,
                    )
                    issues.append(make_issue(question.line, "DAT-06", detail))
            elif question.number not in allowed:
                detail = message("check.issue.number_repeat", number=question.number, expected=expected)
                issues.append(make_issue(question.line, "TM-001", detail))
            previous, previous_line = question.number, question.line
    return issues


def _numbering_mode_issue(number: int, line: int, previous: int, mode: str) -> Issue | None:
    """TM-001 when the first question of a part follows the other numbering mode."""
    if mode == _CONTINUE and number == 1 and previous + 1 != 1:
        detail = message("check.issue.number_mode_continue", number=number, expected=previous + 1)
        return make_issue(line, "TM-001", detail)
    if mode == _RESTART and number == previous + 1 and number != 1:
        return make_issue(line, "TM-001", message("check.issue.number_mode_restart", number=number))
    return None


# --- HTML leftovers -----------------------------------------------------------------------------

# A tag needs a known name and, after a space, only name=value attributes: `a<b và c>d` is text.
_HTML_TAG_RE = re.compile(
    r"</?(u|b|i|s|em|strong|br|p|code|pre|sup|sub|span|font|div|center|mark|small|big|del|ins|strike"
    r"|tt|kbd|img|a|h[1-6]|ul|ol|li|table|tr|td|th|hr)"
    r"(?:\s+[A-Za-z_:][-A-Za-z0-9_:.]*\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+))*\s*/?>",
    re.IGNORECASE,
)
_HTML_REPLACEMENTS: dict[str, str] = {
    "u": "[..]{.underline}",
    "b": "**..**",
    "strong": "**..**",
    "i": "*..*",
    "em": "*..*",
    "s": "~~..~~",
    "del": "~~..~~",
    "strike": "~~..~~",
}
_HTML_REPLACEMENT_KEYS: dict[str, str] = {
    "br": "check.html.br",
    "p": "check.html.p",
    "center": "check.html.p",
    "code": "check.html.code",
    "pre": "check.html.code",
    # Dropping these tags would change the content (H2O, x2): the formula keeps the meaning.
    "sub": "check.html.sub",
    "sup": "check.html.sup",
}
_HTML_COMMENT = "<!--"


def check_html(exam: ExamText) -> list[Issue]:
    """HTML tags and comments in text: Pandoc reads them as raw text."""
    explained_by_reader: dict[int, list[re.Pattern[str]]] = {}
    for problem in exam.read.problems:
        if problem.key in _READER_HTML_LABELS:
            explained_by_reader.setdefault(problem.line, []).append(_READER_HTML_LABELS[problem.key])
    issues: list[Issue] = []
    for number, line in enumerate(exam.prose, start=1):
        if _HTML_COMMENT in line:
            issues.append(make_issue(number, "FMT-01", message("check.issue.html_comment")))
        # The reader already gave the precise fix for the label's own tag: blank out that span only.
        for label in explained_by_reader.get(number, ()):
            line = label.sub(lambda match: " " * len(match.group(0)), line, count=1)
        seen: set[str] = set()
        for match in _HTML_TAG_RE.finditer(line):
            name = match.group(1).lower()
            if name in seen:
                continue
            seen.add(name)
            detail = message("check.issue.html_tag", tag=match.group(0), replacement=_html_replacement(name))
            issues.append(make_issue(number, "FMT-01", detail))
    return issues


# Formula signs that only plain text written instead of a formula has (FMT-01: `√2`, `∫`, `a^2`).
# `a/b` is left out: it is also an ordinary slash in text.
_PLAIN_FORMULA_RE = re.compile(r"√|∫|(?<=[\w)\]])\^(?=[\w({+\-])")
# Where a caret is a file name or a web address, not a formula: the `(target)` of a link or an
# image, a `<scheme:..>` autolink and a bare `scheme://..` address (a reference definition's
# target is blanked through _REFERENCE_RE).
_LINK_TARGET_RES = (
    re.compile(r"(?<=\])\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)"),
    re.compile(r"<[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]*>"),
    re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://\S+"),
)
# The answer lines are written as students type them (azota/platform.md 3.3, olm/platform.md 3.3).
_TYPED_ANSWER_RE = re.compile(r"^ {0,3}(?:\*\*)?(?:Đáp án:|Trả lời:\*\*)")


def check_plain_formulas(exam: ExamText) -> list[Issue]:
    """Formulas written as plain text instead of `$..$` (FMT-01 of both platform.md)."""
    lines = list(exam.prose)
    # A formula with wrong delimiters (`\(x^2\)`) is TM-013 already, with its own fix.
    for finding in exam.formula_findings:
        if finding.kind == "delimiter":
            for offset, part in enumerate(finding.command.split("\n")):
                index = finding.line - 1 + offset
                if part and index < len(lines):
                    lines[index] = lines[index].replace(part, " " * len(part), 1)
    issues: list[Issue] = []
    for number, line in enumerate(lines, start=1):
        if _TYPED_ANSWER_RE.match(line):
            continue
        line = _blank_link_targets(line)
        match = _PLAIN_FORMULA_RE.search(line)
        if match:
            start = line.rfind(" ", 0, match.start()) + 1
            end = line.find(" ", match.end())
            word = line[start:] if end < 0 else line[start:end]
            issues.append(make_issue(number, "FMT-01", message("check.issue.plain_formula", text=word)))
    return issues


def _blank_link_targets(line: str) -> str:
    """The line with link and image targets and web addresses replaced by spaces."""
    reference = _REFERENCE_RE.match(line)
    if reference:
        start, end = reference.span("target")
        line = line[:start] + " " * (end - start) + line[end:]
    for pattern in _LINK_TARGET_RES:
        line = pattern.sub(lambda match: " " * len(match.group(0)), line)
    return line


def _html_replacement(name: str) -> str:
    if name in _HTML_REPLACEMENTS:
        return _HTML_REPLACEMENTS[name]
    return message(_HTML_REPLACEMENT_KEYS.get(name, "check.html.other"))


# --- formulas -----------------------------------------------------------------------------------

FORMULA_CODES: dict[str, str] = {
    "unsupported": "TM-010",
    "silent_change": "TM-011",
    "poor_display": "TM-012",
    "delimiter": "TM-013",
    "spacing": "TM-014",
}
# Colour in a formula is F19 first: reported as FMT-02 whatever math.py calls it.
COLOUR_FORMULA_KEYS = frozenset({"color", "textcolor", "colorbox", "fcolorbox"})


def check_formulas(exam: ExamText) -> list[Issue]:
    """Delimiters and every formula against the supported formula syntax."""
    issues: list[Issue] = []
    for finding in exam.formula_findings:
        if finding.key in COLOUR_FORMULA_KEYS and not _sets_black_text(finding):
            issues.append(make_issue(finding.line, "FMT-02", message("check.issue.colour", text=finding.command)))
            continue
        issues.append(make_issue(finding.line, FORMULA_CODES[finding.kind], _formula_detail(finding)))
    return issues


# `\color{black}`, `\textcolor[rgb]{0,0,0}`: black text is allowed; the command still has
# no effect in Word, so it is reported like any other command to remove.
_TEXT_COLOUR_ARGUMENT_RE = re.compile(r"^\\(?:color|textcolor)\s*(?:\[[^\]]*\])?\s*\{([^{}]*)\}")


def _sets_black_text(finding: math_syntax.Finding) -> bool:
    argument = _TEXT_COLOUR_ARGUMENT_RE.match(finding.command)
    return argument is not None and re.sub(r"\s", "", argument.group(1)).lower() in _BLACK | {"0,0,0"}


def _formula_detail(finding: math_syntax.Finding) -> str:
    if finding.key == "display_blank_line":
        return message("check.issue.formula_blank_line")
    if finding.replacement is None:
        return message("check.issue.formula_no_replacement", command=finding.command)
    if finding.replacement == "":
        return message("check.issue.formula_remove", command=finding.command)
    return message("check.issue.formula_replace", command=finding.command, replacement=finding.replacement)


# --- colour in text -----------------------------------------------------------------------------

_ATTRIBUTES_RE = re.compile(r"\{[^{}\n]*\}")
_COLOUR_ATTRIBUTE_RE = re.compile(r"\bcolou?r\s*=\s*[\"']?([^\"'\s}]+)", re.IGNORECASE)
_STYLE_COLOUR_RE = re.compile(r"(background(?:-colou?r)?|(?<![-\w])colou?r)\s*:\s*([^;\"'}]+)", re.IGNORECASE)
_BLACK = frozenset({"black", "#000", "#000000", "rgb(0,0,0)"})
_MARK_CLASS_RE = re.compile(r"(?<![\w-])\.mark(?![\w-])")


def check_colour(exam: ExamText) -> list[Issue]:
    """Text in a colour other than black, or on a coloured background."""
    issues: list[Issue] = []
    for number, line in enumerate(exam.prose, start=1):
        for attributes in _ATTRIBUTES_RE.finditer(line):
            block = attributes.group(0)
            values = [match.group(1) for match in _COLOUR_ATTRIBUTE_RE.finditer(block)]
            # Pandoc writes the `.mark` class as a yellow highlight (no background).
            background = _MARK_CLASS_RE.search(block) is not None
            for match in _STYLE_COLOUR_RE.finditer(block):
                background = background or match.group(1).lower().startswith("background")
                values.append(match.group(2))
            if background or any(re.sub(r"\s", "", value).lower() not in _BLACK for value in values):
                issues.append(make_issue(number, "FMT-02", message("check.issue.colour", text=block)))
    return issues


# --- lines that Pandoc changes -------------------------------------------------------

_HEADING_RE = re.compile(r"^ {0,3}#{1,6}(?:[ \t]|$)")
_DIV_FENCE_RE = re.compile(r"^ {0,3}:::")
_DIV_CLOSE_RE = re.compile(r"^ {0,3}:::+[ \t]*$")


def check_merged_lines(exam: ExamText) -> list[Issue]:
    """Two lines with no blank line between them become one paragraph."""
    issues: list[Issue] = []
    kinds = exam.line_kinds
    for index in range(1, len(exam.lines)):
        if kinds[index] != TEXT or kinds[index - 1] not in (TEXT, CONTINUATION):
            continue
        before, line = exam.lines[index - 1], exam.lines[index]
        if kinds[index - 1] == TEXT and (_HEADING_RE.match(before) or _DIV_FENCE_RE.match(before)):
            continue  # a heading or a::: line ends where it is
        if _DIV_CLOSE_RE.match(line):
            continue
        if index - 1 in exam.table_lines:
            continue  # a row of a table, or the line after it: Pandoc ends the table there
        key = "check.issue.merged_backslash" if before.rstrip(" \t").endswith("\\") else "check.issue.merged"
        issues.append(make_issue(index + 1, "TM-020", message(key, previous=index)))
    for index, line in enumerate(exam.prose):
        touches_next = index + 1 < len(kinds) and kinds[index + 1] == TEXT
        if kinds[index] == TEXT and not touches_next and _ends_with_line_break(line):
            # core.md: never end a line with \; at the end of a paragraph it is a stray break.
            issues.append(make_issue(index + 1, "TM-020", message("check.issue.trailing_backslash")))
    return issues


def _ends_with_line_break(line: str) -> bool:
    """An odd number of trailing backslashes: the last one is not escaped."""
    text = line.rstrip(" \t")
    return (len(text) - len(text.rstrip("\\"))) % 2 == 1


_NUMBER_LABEL_RE = re.compile(r"^ {0,3}(\d+)\.(?=[ \t]|$)")


def check_number_labels(exam: ExamText) -> list[Issue]:
    """`1.` at the start of a line becomes an automatic list and the label is lost."""
    issues: list[Issue] = []
    for number, (line, kind) in enumerate(zip(exam.lines, exam.line_kinds, strict=True), start=1):
        match = _NUMBER_LABEL_RE.match(line) if kind == TEXT else None
        if match:
            label = match.group(1)
            detail = message("check.issue.number_label", label=f"{label}.", escaped=f"{label}\\.")
            issues.append(make_issue(number, "TM-021", detail))
    return issues


# Four columns of indent make a code block; a tab moves to the next multiple of four columns.
_INDENTED_RE = re.compile(r"^ {4,}\S")
_LIST_SIGN_RE = re.compile(r"^ {0,3}([-+*]|#\.)(?:[ \t]|$)")
_QUOTE_RE = re.compile(r"^ {0,3}>")
# Three or more - * _ make a rule; `--` or `===` alone stay text (a setext underline that touches
# a text line is a merged line, TM-020).
_RULE_RE = re.compile(r"^ {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$")


def check_line_starts(exam: ExamText) -> list[Issue]:
    """Lines Pandoc turns into a list, a quotation, a code block or a rule."""
    issues: list[Issue] = []
    for number, (line, kind) in enumerate(zip(exam.lines, exam.line_kinds, strict=True), start=1):
        if kind != TEXT:
            continue
        detail = _line_start_detail(line)
        if detail is not None:
            issues.append(make_issue(number, "TM-022", detail))
    return issues


def _line_start_detail(line: str) -> str | None:
    if _INDENTED_RE.match(line.expandtabs(4)):
        return message("check.issue.indented")
    sign = _LIST_SIGN_RE.match(line)
    if sign:
        return message("check.issue.list_marker", sign=sign.group(1), escaped="\\" + sign.group(1))
    if _QUOTE_RE.match(line):
        return message("check.issue.quote_marker")
    if _RULE_RE.match(line):
        return message("check.issue.rule_line", text=line.strip())
    return None


# --- images -------------------------------------------------------------------------------------


def check_missing_images(exam: ExamText) -> list[Issue]:
    """Images whose file does not exist (Cloud_Template DAT-01)."""
    issues: list[Issue] = []
    for number, target in exam.images:
        if not target:
            issues.append(make_issue(number, "DAT-01", message("check.issue.image_empty")))
        elif _find_image(target, exam.path) is None:
            path = _image_candidates(target, exam.path)[0]
            detail = message("check.issue.image_missing", image=target, path=str(path))
            issues.append(make_issue(number, "DAT-01", detail))
    return issues


def missing_image_count(md_path: Path, text: str) -> int:
    """How many images the exam text names without a file, as `check` counts them (DAT-01).

    For the dashboard, which reads the text already. The platform only matters to the
    question checks, not to images, so any supported one will do here.
    """
    _, body = front_matter.split(text.replace("\r\n", "\n").replace("\r", "\n"))
    exam = ExamText(path=Path(os.path.abspath(md_path)), platform=platforms.SUPPORTED[0], text=body)
    return len(check_missing_images(exam))


def check_changed_images(exam: ExamText) -> list[Issue]:
    """Images whose file changed since the last `build` recorded its hash."""
    record = _build_record(exam.path)
    if record is None:
        return []
    record_path, data = record
    images = data.get("images", {})
    if not isinstance(images, dict):
        raise CheckError(message("check.error.invalid_build_record", path=str(record_path)))
    recorded: dict[str, str] = {}
    for target, digest in images.items():
        if not isinstance(digest, str):
            raise CheckError(message("check.error.invalid_build_record", path=str(record_path)))
        found = _find_image(target, exam.path) if _is_local_image(target) else None
        if found is not None:
            recorded[os.path.normcase(found)] = digest
    issues: list[Issue] = []
    for number, target in exam.images:
        found = _find_image(target, exam.path)
        if found is None:
            continue  # check_missing_images reports it
        digest = recorded.get(os.path.normcase(found))
        if digest is not None and digest != _sha256_file(found):
            issues.append(make_issue(number, "TM-030", message("check.issue.image_changed", image=target)))
    return issues


def check_docx_in_step(exam: ExamText) -> list[Issue]:
    """The.docx twin holds Word edits not synced, or the .md changed after its last build."""
    from testmation.exam import sync

    record = _build_record(exam.path)
    if record is None:
        return []
    record_path, data = record
    recorded_docx = data.get("docx")
    docx = exam.path.with_suffix(".docx")
    if isinstance(recorded_docx, str) and recorded_docx:
        docx = Path(recorded_docx) if Path(recorded_docx).is_absolute() else record_path.parents[2] / recorded_docx
    if not docx.is_file():
        return []
    try:
        word_edited = sync.docx_differs_from_baseline(docx, record_path)
    except sync.SyncError as error:
        raise CheckError(error.message) from error
    if word_edited:
        return [make_issue(1, "TM-031", message("check.issue.unsynced_word_edits", docx=docx.name))]
    if _sha256_file(exam.path) != data.get("md_sha256"):
        return [make_issue(1, "TM-031", message("check.issue.md_not_built", docx=docx.name))]
    return []


def _build_record(md_path: Path) -> tuple[Path, dict[str, object]] | None:
    """The record `build` wrote for this .md (`.testmation/baseline/<name>.json`), if any."""
    exam_dir = project.find_project(md_path)
    if exam_dir is None:
        return None
    record_path = exam_dir / project.MARKER_DIR / "baseline" / f"{md_path.stem}.json"
    if not record_path.is_file():
        return None
    return record_path, _read_json_object(record_path, "check.error.invalid_build_record")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as error:
        reason = error.strerror or str(error)
        raise CheckError(message("check.error.io", path=str(path), reason=reason)) from error
    return digest.hexdigest()


def _read_json_object(path: Path, error_key: str) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise CheckError(message(error_key, path=str(path))) from error
    if not isinstance(data, dict):
        raise CheckError(message(error_key, path=str(path)))
    return data


# --- the registry ---------------------------------------------------------------------------------

# Every check, in the order its issues are listed within one line. A new check is one function
# here; its code goes into CODES, its title and messages into both catalogs (check.code.<code>),
# and a bad sample tests/fixtures/check/<code>.md into the tests.
CHECKS: tuple[Check, ...] = (
    check_metadata,
    check_reader_problems,
    check_analysis_lines,
    check_bold_content,
    check_cloze_blanks,
    check_question_numbers,
    check_html,
    check_plain_formulas,
    check_formulas,
    check_colour,
    check_merged_lines,
    check_number_labels,
    check_line_starts,
    check_missing_images,
    check_changed_images,
    check_docx_in_step,
)


def check_exam(md_path: Path, platform: str) -> list[Issue]:
    """Run every check on the exam `.md` at `md_path`, read with the rules of `platform`.

    Returns the issues sorted by line. Raises CheckError when the file or the exam folder's
    build record cannot be read, and ValueError for an unknown platform.
    """
    if platform not in platforms.SUPPORTED:
        raise ValueError(f"unknown platform {platform!r}; expected one of {platforms.SUPPORTED}")
    path = Path(os.path.abspath(md_path))
    front, text = front_matter.split(_read_exam(md_path))
    required = project.find_project(path) is not None
    exam = ExamText(path=path, platform=platform, text=text, front=front, front_required=required)
    issues = [issue for run_check in CHECKS for issue in run_check(exam)]
    # Two findings can say the same thing about one place (two stray `$` of one `$$`).
    unique = list(dict.fromkeys(issues))
    return sorted(unique, key=lambda issue: issue.line)


def _read_exam(md_path: Path) -> str:
    try:
        data = md_path.read_bytes()
    except FileNotFoundError as error:
        raise CheckError(message("check.error.missing_source", path=str(md_path))) from error
    except OSError as error:
        reason = error.strerror or str(error)
        raise CheckError(message("check.error.io", path=str(md_path), reason=reason)) from error
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise CheckError(message("check.error.not_utf8", path=str(md_path))) from error
    # Same line numbering as the platform reader: \r\n and \r count as one line break.
    return text.replace("\r\n", "\n").replace("\r", "\n")


# --- command line -------------------------------------------------------------------------------


class _NoPlatform(Exception):
    """The platform cannot be told without --platform: a usage problem."""


def register(parser: argparse.ArgumentParser) -> None:
    """Register arguments for `check`."""
    parser.add_argument("source", help=message("check.help.source"))
    parser.add_argument("--platform", choices=platforms.SUPPORTED, default=None, help=message("check.help.platform"))
    parser.epilog = message("check.help.epilog")


def _resolve_platform(md_path: Path, explicit: str | None) -> str:
    """The platform whose rules `md_path` follows.

    `explicit` (--platform) wins. Inside an exam folder: the platform of project.json for the
    primary set; for a second platform's set, the platform its last build recorded.
    Before the first build names the primary set, a file whose D-06 name names the other
    platform (as `convert` names its output) is a second set too.
    A file outside an exam folder, or a second set never built, follows the platform its
    metadata block names. Raises _NoPlatform when none of these tells, CheckError when
    project.json or the build record is damaged.
    """
    if explicit is not None:
        return explicit
    exam_dir = project.find_project(md_path)
    if exam_dir is None:
        return _metadata_platform(md_path)
    marker = exam_dir / project.MARKER_DIR / project.MARKER_FILE
    data = _read_json_object(marker, "check.error.invalid_project_file")
    platform = data.get("platform")
    if not (isinstance(platform, str) and platform in platforms.SUPPORTED):
        raise CheckError(message("check.error.invalid_project_file", path=str(marker)))
    primary = data.get("primary")
    if isinstance(primary, str) and primary and primary == md_path.stem:
        return platform
    recorded = _recorded_platform(md_path)
    if recorded is not None:
        return recorded
    if isinstance(primary, str) and primary:
        return _metadata_platform(md_path)  # a second set never built
    named = _platform_in_name(md_path.stem)
    if named is not None and named != platform:
        return _metadata_platform(md_path)  # converted for the other platform before the first build
    return platform


def _metadata_platform(md_path: Path) -> str:
    """The platform the file's metadata block names, the last source asked.
    Raises _NoPlatform when there is no block or it names no supported platform."""
    front, _ = front_matter.split(_read_exam(md_path))
    written = front.fields.get("platform") if front is not None else None
    if written in platforms.SUPPORTED:
        return written
    raise _NoPlatform


def _recorded_platform(md_path: Path) -> str | None:
    """The platform the last build of `md_path` recorded, None when it was never built."""
    record = _build_record(md_path)
    if record is None or "platform" not in record[1]:
        return None
    recorded = record[1]["platform"]
    if not (isinstance(recorded, str) and recorded in platforms.SUPPORTED):
        raise CheckError(message("check.error.invalid_build_record", path=str(record[0])))
    return recorded


def _platform_in_name(stem: str) -> str | None:
    """The platform a D-06 name `[subject]_[OLM|Azota]_...` names, if exactly one."""
    words = {word.casefold() for word in re.split(r"[_\-\s]+", stem) if word}
    named = [name for name in platforms.SUPPORTED if name in words]
    return named[0] if len(named) == 1 else None


def run(args: argparse.Namespace) -> int:
    """Execute `testmation check`: exit 0 without errors, 1 with errors, 2 without a platform."""
    md_path = Path(os.path.abspath(Path(args.source).expanduser()))
    if not md_path.is_file():
        print(message("check.error.missing_source", path=str(md_path)), file=sys.stderr)
        return ExitCode.ERROR
    try:
        platform = _resolve_platform(md_path, args.platform)
        issues = check_exam(md_path, platform)
    except _NoPlatform:
        print(message("check.error.no_platform", path=str(md_path)), file=sys.stderr)
        return ExitCode.USAGE
    except CheckError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR

    for issue in issues:
        print(f"{issue.line}: {issue.code} {issue.message}")
    errors = sum(1 for issue in issues if issue.severity == ERROR)
    print(message("check.summary", errors=errors, warnings=len(issues) - errors))
    return ExitCode.ERROR if errors else ExitCode.OK
