"""Shared parsing, validation, transformation, and limitation helpers for exam platforms."""

from __future__ import annotations

import copy
import re
from collections.abc import Callable
from dataclasses import dataclass

from testmation.exam import model
from testmation.i18n import message
from testmation.exam.model import (
    Block,
    Exam,
    Group,
    Option,
    Part,
    Question,
    Solution,
)

SUPPORTED: tuple[str, ...] = ("olm", "azota")

PLATFORM_DEFAULTS: dict[str, dict[str, object]] = {
    "olm": {"numbering": "continuous", "groups": "on"},
    "azota": {"numbering": "per_part", "groups": "off", "answer_style": 1},
}

_NUMBERING_MODES = frozenset({"platform", "continuous", "per_part"})
_GROUPS_MODES = frozenset({"platform", "on", "off"})
_WRITE_OPTION_KEYS = frozenset({"numbering", "groups", "answer_style", "azota_answer_style"})

_CODE_FENCE_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")
_FENCED_DIV_OPEN_RE = re.compile(r"^:::\s*\{.*\}\s*$")
_FENCED_DIV_CLOSE_RE = re.compile(r"^:::\s*$")
_TABLE_SEP_RE = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")
_IMAGE_LINE_RE = re.compile(r"^!\[[^\]]*\]\([^)]+\)\s*$")
_PART_HEADING_RE = re.compile(r"^#\s+(.+?)\s*$")
_QUESTION_HEADING_RE = re.compile(r"^##\s+(.+?)\s*$")

_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_DISPLAY_MATH_RE = re.compile(r"\$\$.*?\$\$", re.DOTALL)
_INLINE_MATH_RE = re.compile(r"(?<!\\)\$[^$\n]+\$")
_RAW_HTML_TAG_RE = re.compile(
    r"</(?:u|b|i|code|br|p)>|<(?:u|b|i|code|p)(?:\s+[a-zA-Z_:.-]+\s*=\s*[^>]*)?>|<br\s*/?>",
    re.IGNORECASE,
)

_SINGLE_LINE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^\*\*\[(?:DIV|DIV\]\[FIX|ONE)\]\*\*$"),
    re.compile(r"^\*\*\[?\?\?\?\]?\*\*$"),
    re.compile(r"^\*\*\[[A-Za-z]+\]\{\.underline\}\.?\*\*.*$"),
    re.compile(r"^\*\*[A-Za-z]\.\*\*.*$"),
    re.compile(r"^\*\*[a-z]\)\*\*.*$"),
    re.compile(r"^\\\*\*\*[A-Za-z]\.\*\*.*$"),
    re.compile(r"^\\\*\*\*[a-z]\)\*\*.*$"),
    re.compile(r"^\*{1,3}[A-Za-z]\.\*{0,2}.*$"),
    re.compile(r"^\*{1,3}[a-z]\)\*{0,2}.*$"),
    re.compile(r"^\*<(?:b|u)>.*$"),
    re.compile(r"^<(?:b|u)>[A-Za-z0-9]+[.)]</(?:b|u)>.*$"),
    re.compile(r"^\([A-Za-z]\)\s+.*$"),
    re.compile(r"^[a-z]\)\s+.*$"),
    re.compile(r"^\*\*Trả lời:\*\*.*$"),
    re.compile(r"^\*\*\[HDG\]\s*Giải thích:\*\*.*$"),
    re.compile(r"^\*\*Lời giải\*\*.*$"),
    re.compile(r"^\*\*Giải thích:\*\*.*$"),
    re.compile(r"^\*\*Tóm tắt:\*\*.*$"),
    re.compile(r"^(?:\*\*)?Đáp án:.*$"),
    re.compile(r"^\*\*[✔✘]\*\*.*$"),
)

# Start of the F14 equivalent-question block, as both templates write it
# (azota/platform.md 4.3, olm/platform.md 10).
EQUIVALENT_HEADING_RE = re.compile(r"^\*\*Hướng dẫn giải các câu tương đương:?\*\*\s*$")
# Labels inside that block: bold on both platforms (`**Cách thông thường:**`, one identical F14
# block in both templates); older Azota files wrote them plain and are still read.
_EQUIVALENT_LABEL_RE = re.compile(r"^(?:\*\*)?(Cách thông thường:|Cách ngắn gọn:)(?:\*\*)?")


def restyle_equivalent_label(text: str, *, bold: bool) -> str:
    """Write a `Cách thông thường:` / `Cách ngắn gọn:` label the way the target template does."""

    def replace(match: re.Match[str]) -> str:
        return f"**{match.group(1)}**" if bold else match.group(1)

    return _EQUIVALENT_LABEL_RE.sub(replace, text, count=1)


@dataclass(frozen=True)
class Problem:
    """A single syntax or structure error found while reading an exam."""

    line: int
    key: str
    message: str


@dataclass(frozen=True)
class Limitation:
    """A source feature that cannot be represented identically on the target platform."""

    line: int
    key: str
    message: str


@dataclass
class ReadResult:
    """Result returned by `platforms.read(platform, text)`."""

    exam: Exam
    problems: list[Problem]

    @property
    def ok(self) -> bool:
        """True when parsing finished with no reported problems."""
        return not self.problems


@dataclass(frozen=True)
class RawBlock:
    """A logical Markdown block together with its 1-based starting line and leading blank lines."""

    text: str
    kind: str  # "heading1", "heading2", "code", "fenced_div", "math", "table", "image", "line", "paragraph"
    line: int
    leading_sep: str


def normalize_newlines(text: str) -> str:
    """Normalize CRLF and CR line endings to LF and drop a leading byte order mark.

    A BOM left at the start would hide the first `# ` heading.
    """
    return text.removeprefix("﻿").replace("\r\n", "\n").replace("\r", "\n")


def _split_lines_keepends(text: str) -> list[str]:
    """Split on `\\n` only, keeping each line ending.

    `str.splitlines` also breaks on form feed, vertical tab, U+0085 and U+2028, which editors and
    Pandoc treat as part of the line; reported line numbers must count `\\n` only.
    """
    lines = [line + "\n" for line in text.split("\n")]
    lines[-1] = lines[-1][:-1]
    if lines[-1] == "":
        lines.pop()
    return lines


def _is_single_line_token(stripped: str) -> bool:
    if stripped.startswith("# ") or stripped.startswith("## "):
        return True
    if _IMAGE_LINE_RE.match(stripped) or EQUIVALENT_HEADING_RE.match(stripped):
        return True
    return any(pattern.match(stripped.rstrip()) for pattern in _SINGLE_LINE_PATTERNS)


def _is_heading_line(line: str) -> bool:
    return line.startswith("# ") or line.startswith("## ")


def _drop_trailing_blank_lines(parts: list[str]) -> int:
    """Remove blank lines at the end of `parts`; return how many were removed."""
    removed = 0
    while len(parts) > 1 and parts[-1].strip() == "":
        parts.pop()
        removed += 1
    return removed


def tokenize_blocks(text: str) -> tuple[list[RawBlock], str, list[Problem]]:
    """Split normalized Markdown text into lossless `RawBlock` tokens."""
    normalized = normalize_newlines(text)
    raw_lines = _split_lines_keepends(normalized)
    blocks: list[RawBlock] = []
    problems: list[Problem] = []

    pending_sep = ""
    index = 0
    total = len(raw_lines)

    while index < total:
        raw_line = raw_lines[index]
        line_no = index + 1
        stripped = raw_line.rstrip("\n")

        if stripped.strip() == "":
            pending_sep += raw_line
            index += 1
            continue

        # Fenced code block (``` or ~~~)
        fence_match = _CODE_FENCE_RE.match(stripped)
        if fence_match:
            fence = fence_match.group(1)
            fence_char = fence[0]
            fence_len = len(fence)
            parts = [stripped]
            index += 1
            closed = False
            while index < total:
                next_raw = raw_lines[index]
                next_stripped = next_raw.rstrip("\n")
                parts.append(next_stripped)
                index += 1
                if (
                    len(next_stripped.strip()) >= fence_len
                    and set(next_stripped.strip()) == {fence_char}
                ):
                    closed = True
                    break
            if not closed:
                problems.append(
                    Problem(
                        line=line_no,
                        key="unclosed_code_fence",
                        message=message("platforms.problem.unclosed_code_fence"),
                    )
                )
            blocks.append(RawBlock(text="\n".join(parts), kind="code", line=line_no, leading_sep=pending_sep))
            pending_sep = ""
            continue

        # Pandoc fenced div (::: {custom-style="..."}...:::)
        if _FENCED_DIV_OPEN_RE.match(stripped):
            parts = [stripped]
            index += 1
            closed = False
            depth = 1
            while index < total:
                next_stripped = raw_lines[index].rstrip("\n")
                # The agent's divs never hold headings: an unclosed div ends before the next
                # heading instead of swallowing the questions that follow.
                if _is_heading_line(next_stripped):
                    break
                parts.append(next_stripped)
                index += 1
                if _FENCED_DIV_OPEN_RE.match(next_stripped):
                    depth += 1
                elif _FENCED_DIV_CLOSE_RE.match(next_stripped):
                    depth -= 1
                    if depth == 0:
                        closed = True
                        break
            if not closed:
                index -= _drop_trailing_blank_lines(parts)
                problems.append(
                    Problem(
                        line=line_no,
                        key="unclosed_fenced_div",
                        message=message("platforms.problem.unclosed_fenced_div"),
                    )
                )
            blocks.append(
                RawBlock(text="\n".join(parts), kind="fenced_div", line=line_no, leading_sep=pending_sep)
            )
            pending_sep = ""
            continue

        # Display math block ($$...$$ single line or multi-line). A line such as
        # `$$x = 1$$ là nghiệm` closes on the same line and is an ordinary paragraph.
        close_at = stripped.find("$$", 2) if stripped.startswith("$$") else -1
        if stripped.startswith("$$") and close_at != -1 and stripped[close_at + 2 :].strip() == "":
            blocks.append(RawBlock(text=stripped, kind="math", line=line_no, leading_sep=pending_sep))
            pending_sep = ""
            index += 1
            continue
        if stripped.startswith("$$") and close_at == -1:
            parts = [stripped]
            index += 1
            closed = False
            while index < total:
                next_stripped = raw_lines[index].rstrip("\n")
                # Pandoc display math cannot span a blank line, so an unclosed block ends there.
                if next_stripped.strip() == "" or _is_heading_line(next_stripped):
                    break
                parts.append(next_stripped)
                index += 1
                if "$$" in next_stripped:
                    closed = True
                    break
            if not closed:
                problems.append(
                    Problem(
                        line=line_no,
                        key="unclosed_math_block",
                        message=message("platforms.problem.unclosed_math_block"),
                    )
                )
            blocks.append(RawBlock(text="\n".join(parts), kind="math", line=line_no, leading_sep=pending_sep))
            pending_sep = ""
            continue

        # Markdown pipe table (header + separator + rows)
        if (
            stripped.startswith("|")
            and index + 1 < total
            and _TABLE_SEP_RE.match(raw_lines[index + 1].rstrip("\n"))
        ):
            parts = [stripped, raw_lines[index + 1].rstrip("\n")]
            index += 2
            while index < total:
                row = raw_lines[index].rstrip("\n")
                if not row.startswith("|"):
                    break
                parts.append(row)
                index += 1
            blocks.append(RawBlock(text="\n".join(parts), kind="table", line=line_no, leading_sep=pending_sep))
            pending_sep = ""
            continue

        # Headings
        if stripped.startswith("# "):
            blocks.append(RawBlock(text=stripped, kind="heading1", line=line_no, leading_sep=pending_sep))
            pending_sep = ""
            index += 1
            continue
        if stripped.startswith("## "):
            blocks.append(RawBlock(text=stripped, kind="heading2", line=line_no, leading_sep=pending_sep))
            pending_sep = ""
            index += 1
            continue

        # Image on its own line
        if _IMAGE_LINE_RE.match(stripped):
            blocks.append(RawBlock(text=stripped, kind="image", line=line_no, leading_sep=pending_sep))
            pending_sep = ""
            index += 1
            continue

        # Single-line structural tokens
        if _is_single_line_token(stripped):
            blocks.append(RawBlock(text=stripped, kind="line", line=line_no, leading_sep=pending_sep))
            pending_sep = ""
            index += 1
            continue

        # Normal paragraph (coalesces consecutive non-blank non-structural lines)
        parts = [stripped]
        index += 1
        while index < total:
            next_stripped = raw_lines[index].rstrip("\n")
            if next_stripped.strip() == "":
                break
            if (
                _CODE_FENCE_RE.match(next_stripped)
                or _FENCED_DIV_OPEN_RE.match(next_stripped)
                or next_stripped.startswith("$$")
                or _is_single_line_token(next_stripped)
            ):
                break
            if (
                next_stripped.startswith("|")
                and index + 1 < total
                and _TABLE_SEP_RE.match(raw_lines[index + 1].rstrip("\n"))
            ):
                break
            parts.append(next_stripped)
            index += 1
        blocks.append(RawBlock(text="\n".join(parts), kind="paragraph", line=line_no, leading_sep=pending_sep))
        pending_sep = ""

    return blocks, pending_sep, problems


def reconstruct_raw(blocks: list[RawBlock]) -> str:
    """Reconstruct exact raw source spanning a contiguous slice of `RawBlock`s.

    Block text excludes its own final line break, and `leading_sep` holds only the blank lines
    before a block, so the line break that ends the previous block is restored here.
    """
    if not blocks:
        return ""
    pieces = [blocks[0].text]
    for blk in blocks[1:]:
        pieces.append("\n")
        pieces.append(blk.leading_sep)
        pieces.append(blk.text)
    return "".join(pieces)


def raw_block_to_model(blk: RawBlock) -> Block:
    """Convert a `RawBlock` into a model `Block`."""
    if blk.kind == "code":
        return Block(kind="code", text=blk.text, line=blk.line)
    if blk.kind == "fenced_div":
        return Block(kind="styled", text=blk.text, line=blk.line)
    if blk.kind == "math":
        return Block(kind="math", text=blk.text, line=blk.line)
    if blk.kind == "table":
        return Block(kind="table", text=blk.text, line=blk.line)
    if blk.kind == "image":
        return Block(kind="image", text=blk.text, line=blk.line)
    if blk.text.strip() in ("**[???]**", "[???]"):
        return Block(kind="defect", text=blk.text, line=blk.line)
    return Block(kind="paragraph", text=blk.text, line=blk.line)


def find_raw_html_tags(text: str, start_line: int) -> list[tuple[int, str]]:
    """Return `(1-based line, tag)` for leftover HTML tags outside inline code/math."""
    found: list[tuple[int, str]] = []
    for offset, line in enumerate(text.split("\n")):
        cleaned = _INLINE_CODE_RE.sub("", line)
        cleaned = _DISPLAY_MATH_RE.sub("", cleaned)
        cleaned = _INLINE_MATH_RE.sub("", cleaned)
        match = _RAW_HTML_TAG_RE.search(cleaned)
        if match:
            found.append((start_line + offset, match.group(0)))
    return found


def html_problems(text: str, start_line: int) -> list[Problem]:
    """Return a `raw_html_tag` problem for each line of `text` that holds a leftover HTML tag."""
    return [
        Problem(
            line=line_no,
            key="raw_html_tag",
            message=message("platforms.problem.raw_html_tag", tag=tag),
        )
        for line_no, tag in find_raw_html_tags(text, start_line)
    ]


def block_html_problems(blk: RawBlock) -> list[Problem]:
    """Like `html_problems` for a whole block; code blocks may show HTML on purpose."""
    if blk.kind == "code":
        return []
    return html_problems(blk.text, blk.line)


_QUESTION_HEADING_LOOKALIKE_RE = re.compile(
    r"^(?:\s*#+\s*\**\s*(?:Câu|Question)\s+\d+|\*\*(?:Câu|Question)\s+\d+\s*[.:])"
)
_PART_HEADING_LOOKALIKE_RE = re.compile(r"^\s*#+\s*\**\s*(?:PHẦN|PART)\b", re.IGNORECASE)


def heading_lookalike_problems(blk: RawBlock) -> list[Problem]:
    """Report lines that look like a question or part heading but are not `## ` / `# ` headings.

    Such a line is otherwise read as text of the previous question, which hides a question or a
    part from the exam without any error.
    """
    if blk.kind not in ("paragraph", "line"):
        return []
    found: list[Problem] = []
    for offset, line in enumerate(blk.text.split("\n")):
        if _QUESTION_HEADING_LOOKALIKE_RE.match(line):
            found.append(
                Problem(
                    line=blk.line + offset,
                    key="question_heading_malformed",
                    message=message("platforms.problem.question_heading_malformed", heading=line.strip()),
                )
            )
        elif _PART_HEADING_LOOKALIKE_RE.match(line):
            found.append(
                Problem(
                    line=blk.line + offset,
                    key="part_heading_malformed",
                    message=message("platforms.problem.part_heading_malformed", heading=line.strip()),
                )
            )
    return found


def validate_platform(platform: str) -> str:
    """Validate that `platform` is in `SUPPORTED`, else raise `ValueError`."""
    if platform not in SUPPORTED:
        raise ValueError(
            message(
                "platforms.error.unknown_platform",
                platform=platform,
                supported=", ".join(SUPPORTED),
            )
        )
    return platform


def resolve_write_options(
    platform: str,
    options: dict[str, object],
) -> tuple[str | None, str | None, int | None]:
    """Validate and unpack `numbering`, `groups`, and `answer_style` options for `write`."""
    validate_platform(platform)
    for key in options:
        if key not in _WRITE_OPTION_KEYS:
            raise ValueError(message("platforms.error.unknown_option", name=key, platform=platform))

    if platform == "olm" and ("answer_style" in options or "azota_answer_style" in options):
        if options.get("answer_style") is not None or options.get("azota_answer_style") is not None:
            name = "answer_style" if "answer_style" in options else "azota_answer_style"
            raise ValueError(message("platforms.error.unknown_option", name=name, platform=platform))

    raw_numbering = options.get("numbering")
    numbering: str | None = None
    if raw_numbering is not None:
        if not isinstance(raw_numbering, str) or raw_numbering not in _NUMBERING_MODES:
            raise ValueError(message("platforms.error.invalid_numbering", value=str(raw_numbering)))
        numbering = raw_numbering

    raw_groups = options.get("groups")
    groups: str | None = None
    if raw_groups is not None:
        if not isinstance(raw_groups, str) or raw_groups not in _GROUPS_MODES:
            raise ValueError(message("platforms.error.invalid_groups", value=str(raw_groups)))
        groups = raw_groups

    raw_style = options.get("answer_style", options.get("azota_answer_style"))
    answer_style: int | None = None
    if raw_style is not None:
        if isinstance(raw_style, bool) or not isinstance(raw_style, int) or raw_style not in (1, 2):
            raise ValueError(message("platforms.error.invalid_answer_style", value=str(raw_style)))
        answer_style = raw_style

    return numbering, groups, answer_style


def resolve_mode(platform: str, setting_key: str, value: str | None) -> str:
    """Resolve `"platform"` or `None` to the platform's built-in default."""
    if value is None or value == "platform":
        return str(PLATFORM_DEFAULTS[platform][setting_key])
    return value


def prepare_exam_for_write(
    exam: Exam,
    target_platform: str,
    *,
    numbering: str | None,
    groups: str | None,
) -> Exam:
    """Return a copy of `exam` transformed for `numbering` and `groups` settings."""
    prepared = copy.deepcopy(exam)

    # Renumber while groups still exist, so group lead-in ranges can follow the new numbers.
    if numbering is not None:
        old_part_numbers = [_question_numbers(part.questions) for part in prepared.parts]
        old_group_numbers = [_question_numbers(group.questions) for group in prepared.all_groups()]
        effective_numbering = resolve_mode(target_platform, "numbering", numbering)
        if effective_numbering == "continuous":
            counter = 1
            for question in prepared.all_questions():
                question.number = counter
                counter += 1
        elif effective_numbering == "per_part":
            for part in prepared.parts:
                counter = 1
                for question in part.questions:
                    question.number = counter
                    counter += 1
        _update_question_ranges(prepared, old_part_numbers, old_group_numbers)

    if groups is not None:
        effective_groups = resolve_mode(target_platform, "groups", groups)
        for part in prepared.parts:
            if part.kind == "part":
                continue  # English PART passages remain grouped (Cloud_Template rule)
            if effective_groups == "off":
                part.items = _ungroup(part.items, lambda index: True)
            elif target_platform == "azota":
                # An Azota group runs to the next Heading 1 and has no closing mark, so every
                # group with a single question anywhere after it in the same part is written
                # ungrouped (azota/platform.md 5); analyze_limitations lists each such group.
                part.items = _ungroup(part.items, lambda index: _single_question_follows(part.items, index))

    return prepared


def _single_question_follows(items: list[Question | Group | Block], index: int) -> bool:
    """True when a question that belongs to no group comes anywhere after `items[index]`.

    A later group in between does not end the check: when that group is split for the same
    reason, its questions become single questions that follow the group at `index`.
    """
    return any(isinstance(item, Question) for item in items[index + 1 :])


def _ungroup(items: list[Question | Group | Block], split: Callable[[int], bool]) -> list[Question | Group | Block]:
    """Replace each group at an index where `split` holds by its questions, shared material copied in.

    The group lead-in that names question numbers is left out: a reference such as "cho Câu 3 và
    Câu 4" is wrong under a question that stands alone (azota/platform.md 5, olm/platform.md 2).
    """
    new_items: list[Question | Group | Block] = []
    for index, item in enumerate(items):
        if isinstance(item, Group) and split(index):
            shared = _shared_material(item)
            for child in item.questions:
                child.body_blocks = [copy.deepcopy(blk) for blk in shared] + child.body_blocks
                new_items.append(child)
        else:
            new_items.append(item)
    return new_items


# A question reference in a Vietnamese group lead-in: "từ câu 3 đến câu 4", "Câu 3 và Câu 4",
# "câu 3, câu 4 và câu 5".
_QUESTION_REFERENCE = r"từ (?:câu )?\d+ đến (?:câu )?\d+|câu \d+(?:\s*(?:,|và)\s*câu \d+)+"
# The lead-in is the first sentence of the group's first paragraph, bold or not, ending in ":" or ".".
# The V-ACT template lead-in (olm/exams/olm_vact.md, azota/exams/azota_vact.md) has no closing punctuation:
# there the sentence ends at the closing "**" of a bold lead-in, or at the end of a plain paragraph.
_LEAD_IN_RE = re.compile(
    rf"^(?P<bold>\*\*)?(?P<sentence>[^:.\n]*?(?:{_QUESTION_REFERENCE})[^:.\n]*?"
    r"(?:[:.]|(?(bold)(?=\*\*)|$)))(?(bold)\*\*)\s*",
    re.IGNORECASE,
)


def _shared_material(group: Group) -> list[Block]:
    """The group's shared blocks without the lead-in sentence that names the group's questions."""
    blocks = list(group.shared_blocks)
    if not blocks or blocks[0].kind != "paragraph":
        return blocks
    match = _LEAD_IN_RE.match(blocks[0].text)
    if match is None:
        return blocks
    named = {int(number) for number in re.findall(r"\d+", match.group("sentence"))}
    if not named <= {question.number for question in group.questions}:
        return blocks  # names other questions, so it is not this group's lead-in: keep the text
    rest = blocks[0].text[match.end() :]
    if not rest.strip():
        return blocks[1:]
    return [Block(kind="paragraph", text=rest, line=blocks[0].line), *blocks[1:]]


# "questions from 3 to 4" in an English PART instruction and "các câu từ 3 đến 4" in a lead-in
# name question numbers; "numbered blanks from 1 to 4" names gap-fill blanks and never changes.
_ENGLISH_RANGE_RE = re.compile(r"(?<!blanks )(?<!blank )\bfrom (\d+) to (\d+)\b", re.IGNORECASE)
_VIETNAMESE_RANGE_RE = re.compile(r"\btừ (câu )?(\d+) đến (câu )?(\d+)\b", re.IGNORECASE)
# "cho Câu 3 và Câu 4", "câu 3, câu 4": each number names one question of the group or part.
_VIETNAMESE_LIST_RE = re.compile(r"\bcâu \d+(?:\s*(?:,|và)\s*câu \d+)+\b", re.IGNORECASE)


def _rewrite_ranges(text: str, old: tuple[int, int], new: tuple[int, int]) -> str:
    """Replace each question range in `text` that names exactly `old` with `new`."""

    def english(match: re.Match[str]) -> str:
        if (int(match.group(1)), int(match.group(2))) != old:
            return match.group(0)
        return f"{match.group(0)[:4]} {new[0]} to {new[1]}"

    def vietnamese(match: re.Match[str]) -> str:
        if (int(match.group(2)), int(match.group(4))) != old:
            return match.group(0)
        word = match.group(0)[:2]
        return f"{word} {match.group(1) or ''}{new[0]} đến {match.group(3) or ''}{new[1]}"

    return _VIETNAMESE_RANGE_RE.sub(vietnamese, _ENGLISH_RANGE_RE.sub(english, text))


def _rewrite_number_lists(text: str, renumbered: dict[int, int]) -> str:
    """Renumber each "Câu X và Câu Y" list in `text` whose numbers all belong to `renumbered`."""

    def replace(match: re.Match[str]) -> str:
        numbers = [int(number) for number in re.findall(r"\d+", match.group(0))]
        if not all(number in renumbered for number in numbers):
            return match.group(0)
        return re.sub(r"\d+", lambda number: str(renumbered[int(number.group(0))]), match.group(0))

    return _VIETNAMESE_LIST_RE.sub(replace, text)


def _rewrite_question_numbers(text: str, old_numbers: list[int], new_numbers: list[int]) -> str:
    """Make the ranges and lists of question numbers in `text` follow the renumbering."""
    old, new = (old_numbers[0], old_numbers[-1]), (new_numbers[0], new_numbers[-1])
    return _rewrite_number_lists(_rewrite_ranges(text, old, new), dict(zip(old_numbers, new_numbers)))


def _rewrite_block_numbers(blocks: list[Block], old_numbers: list[int], new_numbers: list[int]) -> None:
    for blk in blocks:
        if blk.kind != "code":
            blk.text = _rewrite_question_numbers(blk.text, old_numbers, new_numbers)


def _question_numbers(questions: list[Question]) -> list[int]:
    return [question.number for question in questions]


def _update_question_ranges(
    exam: Exam,
    old_part_numbers: list[list[int]],
    old_group_numbers: list[list[int]],
) -> None:
    """Keep the question numbers in part instructions and group lead-ins in step with renumbering.

    Both templates require them to match the numbers in use (azota/platform.md 2, olm/platform.md 2:
    the HSA and V-ACT lead-in "từ [X] đến [Y]", the GDPT lead-in "cho Câu 3 và Câu 4").
    """
    for part, old in zip(exam.parts, old_part_numbers):
        new = _question_numbers(part.questions)
        if not old or old == new:
            continue
        part.title = _rewrite_question_numbers(part.title, old, new)
        _rewrite_block_numbers(part.preamble_blocks, old, new)
    for group, old in zip(exam.all_groups(), old_group_numbers):
        new = _question_numbers(group.questions)
        if not old or old == new:
            continue
        _rewrite_block_numbers(group.shared_blocks, old, new)


def detect_platform(text: str) -> str | None:
    """Heuristically identify `'olm'` or `'azota'` from Markdown content, or None if unclear."""
    blocks, _, _ = tokenize_blocks(text)
    olm_score = 0
    azota_score = 0

    for blk in blocks:
        if blk.kind == "code":
            continue
        t = blk.text
        if re.match(r"^\*\*\[(?:DIV|DIV\]\[FIX|ONE)\]\*\*$", t.rstrip()):
            olm_score += 3
        if re.match(r"^##\s+\*\*Câu\s+\d+\.\s*\[TF\]\*\*", t):
            olm_score += 3
        if re.match(r"^\*\*\[[A-Z]\]\{\.underline\}\.\*\*", t):
            olm_score += 3
        if t.startswith("**Trả lời:**"):
            olm_score += 3
        if t.startswith("**[HDG]"):
            olm_score += 3
        if re.match(r"^##\s+\*\*Câu\s+\d+\.\*\*", t):
            olm_score += 2
        if re.match(r"^#\s+PHẦN\s+\d+\s*:", t):
            olm_score += 1

        if re.match(r"^#\s+(?:Câu hỏi chùm|Nhóm)\s+\d+", t):
            azota_score += 3
        if re.match(r"^##\s+\*\*Câu\s+\d+:\*\*", t):
            azota_score += 3
        if re.match(r"^\\\*\*\*[A-Za-z][.)]\*\*", t):
            azota_score += 3
        if re.match(r"^\*\*[a-d]\)\*\*", t):
            azota_score += 3
        if t == "**Lời giải**" or t == "**Giải thích:**":
            azota_score += 2
        if t.startswith("Đáp án:"):
            azota_score += 2
        if re.match(r"^#\s+PHẦN\s+[IVXLCDM]+\s*:", t):
            azota_score += 2

    if olm_score > azota_score and olm_score > 0:
        return "olm"
    if azota_score > olm_score and azota_score > 0:
        return "azota"
    return None


def analyze_limitations(
    source_platform: str,
    target_platform: str,
    exam: Exam,
    *,
    groups: str | None = None,
) -> list[Limitation]:
    """List source structures that cannot be represented faithfully on `target_platform`."""
    validate_platform(source_platform)
    validate_platform(target_platform)
    if source_platform == target_platform:
        return []

    effective_groups = resolve_mode(target_platform, "groups", groups)
    limitations: list[Limitation] = []

    if source_platform == "olm" and target_platform == "azota":
        for part in exam.parts:
            if part.kind == "part":
                limitations.extend(_english_part_passage_limitations(part))
            seen_group = False
            for index, item in enumerate(part.items):
                if isinstance(item, Block) and seen_group and effective_groups == "on" and part.kind != "part":
                    limitations.append(
                        Limitation(
                            line=item.line or 1,
                            key="block_after_group",
                            message=message("platforms.limitation.block_after_group", text=item.text),
                        )
                    )
                if isinstance(item, Group):
                    seen_group = True
                    if item.kind == "div_fix" and part.kind != "part":
                        limitations.append(
                            Limitation(
                                line=item.line or 1,
                                key="fixed_order_group",
                                message=message("platforms.limitation.fixed_order_group"),
                            )
                        )
                    if (
                        effective_groups == "on"
                        and part.kind != "part"
                        and item.questions
                        and _single_question_follows(part.items, index)
                    ):
                        limitations.append(
                            Limitation(
                                line=item.line or 1,
                                key="group_before_single_question",
                                message=message(
                                    "platforms.limitation.group_before_single_question",
                                    first=item.questions[0].number,
                                    last=item.questions[-1].number,
                                ),
                            )
                        )

    elif source_platform == "azota" and target_platform == "olm":
        if effective_groups == "on":
            for group in exam.all_groups():
                if group.kind == "azota_group":
                    limitations.append(
                        Limitation(
                            line=group.line or 1,
                            key="named_group_heading",
                            message=message(
                                "platforms.limitation.named_group_heading",
                                title=group.title or "Nhóm",
                            ),
                        )
                    )

    return limitations


def _english_part_passage_limitations(part: Part) -> list[Limitation]:
    """An Azota English PART holds one passage, written before its first question.

    A later passage follows the previous question's solution, so on Azota it reads as part of
    that solution.
    """
    limitations: list[Limitation] = []
    content_before = False
    for item in part.items:
        if isinstance(item, Group):
            if content_before:
                limitations.append(
                    Limitation(
                        line=item.line or 1,
                        key="part_multiple_passages",
                        message=message("platforms.limitation.part_multiple_passages"),
                    )
                )
            content_before = True
        elif isinstance(item, Question):
            content_before = True
    return limitations


def render_question_heading_text(label_word: str, number: int, *, colon: bool, tf_tag: bool) -> str:
    """Format `## **Câu 1.**` / `## **Câu 1:**` / `## **Câu 1. [TF]**` / `## **Question 1.**`."""
    punct = ":" if colon else "."
    if tf_tag:
        return f"## **{label_word} {number}{punct} [TF]**"
    return f"## **{label_word} {number}{punct}**"


def strip_single_leading_space(text: str) -> str:
    """Strip the single separator space after an option label."""
    if text.startswith(" "):
        return text[1:]
    return text
