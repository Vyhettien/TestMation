"""Exam data for the Testywhere page.

The page `templates/testywhere.html` has no exam syntax reader: the platform readers
parse the `.md` file, and `exam_to_page_data` turns the resulting `Exam` into plain data that
`fill_page` writes into the page as JSON. Every piece of exam text is converted to HTML here,
with Pandoc and the same Markdown reader as `build`, so the page only shows ready HTML. Formulas
stay TeX inside `<span class="math inline|display">`; the formula library embedded in the page
(MathJax 3.2.2, no network) draws them. TeX that library does not understand is rewritten by
`page_tex` into an equivalent spelling.

A sub-exam is given as counts by part number: "1" is the first part of the exam (the
first `#` heading, or the questions before any heading), in document order, whether or not the
part has questions. `subexam_problems` lists the counts an exam cannot satisfy.

Nothing in the data makes the page load from the network: images are `<img src="">`
with the path in `data-tm-src`, and the page takes the picture from `media`; links lose their
address and keep their text.

Fields of the data (version 1). `[]` marks a list item.

- `format`: always `"testmation-testywhere"`, so a reader can tell the JSON apart from other data.
- `version`: the data layout version, an integer; this description is version 1.
- `title`: the exam name shown at the top of the page, chosen by the caller.
- `exam_name`: the exam's full name for the tooltip of the top bar and the browser tab: its `description` up to the first comma, else its subject and grade, else `title`.
- `heading`: the heading of the setup screen, the file name written with its diacritics ("Lịch sử · OLM · Tham khảo 2025 · Lớp 12"), or `title` as written when it already reads as words.
- `subject`: the subject(s) of the exam from its front matter, joined with ", ", shown alone in the top bar; empty when the exam names none.
- `preamble_html`: HTML of the text before the first part heading (exam header); may be empty.
- `parts`: the parts of the exam in document order (`# PHẦN..` / `# PART..` headings).
- `parts[].id`: a page-wide unique identifier of the part, for example `p1`.
- `parts[].heading_html`: HTML of the part heading without the `#`, for example "PHẦN 1:..."; empty when the part has no heading.
- `parts[].intro_html`: HTML of the text between the part heading and its first question or group.
- `parts[].outro_html`: HTML of free text written after a question of the part (outside any question or group); defect markers `[???]` are left out.
- `parts[].draw`: how many questions the page draws at random from the part at each attempt (a sub-exam, `testywhere.subexam`), or null to use every question of the part.
- `parts[].type`: the kind of the first question of the part (`mc`, `tf` or `sa`), used for the part name when the heading has none; empty when the part has no question.
- `parts[].groups`: the question groups of the part (OLM `[DIV]` / `[DIV][FIX]`, Azota clusters, English passages), in document order.
- `parts[].groups[].id`: a page-wide unique identifier of the group, for example `g1`.
- `parts[].groups[].title_html`: HTML of the group title written in the source (Azota cluster heading); often empty.
- `parts[].groups[].shared_html`: HTML of the shared material of the group (passage, data, figure) shown before its questions.
- `parts[].groups[].fixed_order`: true when the questions of the group must keep their order (OLM `[DIV][FIX]`), so the page never shuffles them.
- `parts[].questions`: every question of the part in document order, grouped or not.
- `parts[].questions[].id`: a page-wide unique identifier of the question, for example `q1`.
- `parts[].questions[].number`: the question number written in the source.
- `parts[].questions[].label`: the word before the number in the source, `Câu` or `Question`.
- `parts[].questions[].type`: `mc` (multiple choice), `tf` (true/false statements) or `sa` (short answer).
- `parts[].questions[].group`: the `id` of the group the question belongs to, or null.
- `parts[].questions[].stem_html`: HTML of the question text with every block that belongs to it (figures, tables, code).
- `parts[].questions[].options`: the options of a `mc` question or the statements of a `tf` question; empty for `sa`.
- `parts[].questions[].options[].label`: the option letter written in the source (`A`..`D`, or `a`..`d` for Azota statements).
- `parts[].questions[].options[].html`: HTML of the option text without its label.
- `parts[].questions[].options[].correct`: true for the right option of a `mc` question and for each true statement of a `tf` question.
- `parts[].questions[].answers`: the accepted answers of a `sa` question as plain text (several when the source lists alternatives); empty otherwise.
- `parts[].questions[].solution_html`: HTML of the solution: summary (with its "Tóm tắt:" heading), steps, option analysis and the guidance for equivalent questions; empty when the source has none.
- `media`: the images the exam uses, keyed by the path written in the `.md` file (URL-decoded); each value is a `data:` URI.
- `source`: what `testywhere export` needs to write the exam back to `.md`.
- `source.platform`: the platform syntax of `source.markdown`, `olm` or `azota`.
- `source.markdown`: the exam `.md` text written by the platform writer; with the reader of the same platform it gives the same exam back.
"""

from __future__ import annotations

import json
import re
import subprocess
import unicodedata
from bisect import bisect_right
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import unquote

from testmation.core import paths
from testmation.i18n import message
from testmation.exam.model import Block, Exam, Group, Part, Question, int_to_roman

DATA_FORMAT = "testmation-testywhere"
DATA_VERSION = 1

# The one place in the template where `fill_page` writes the data.
DATA_SLOT = '<script type="application/json" id="tm-exam-data">null</script>'

# The sample exam the template shows when it is opened as it is (its exam data is null), so the
# page can be seen while it is being edited. dev-tests/dev/testywhere_preview.py writes it;
# `fill_page` takes it out of every page it fills. The comment before the element goes with it.
PREVIEW_ID = "tm-preview-data"
PREVIEW_RE = re.compile(
    r'(?:<!-- Preview data:[^\n]*-->\r?\n)?<script type="application/json" id="tm-preview-data">.*?</script>\r?\n?',
    re.S,
)

# Same Markdown reader as `build`, so the page reads the text the way Word does.
READ_FORMAT = "markdown-fancy_lists-implicit_figures-smart-raw_html"
PANDOC_TIMEOUT_SECONDS = 120

FIELDS: dict[str, str] = {}
for _line in (__doc__ or "").splitlines():
    _field = re.match(r"^- `([^`]+)`: (.+)$", _line)
    if _field:
        FIELDS[_field.group(1)] = _field.group(2)

_KIND_TO_TYPE = {"mcq": "mc", "true_false": "tf", "short_answer": "sa"}

# TeX the page library (MathJax 3.2.2) does not know, with the spelling it draws the same way.
# Found by drawing every sample in the page (tests/test_testywhere_page.py):
# - `\wideparen` is the arc over a chord; MathJax only has `\overparen`.
# - `\bm` (package bm) is `\boldsymbol` in MathJax.
# - `\allowbreak` only allows a line break; the page never breaks a formula, so it goes.
# - `\AA` is the Ångström sign; MathJax has no command for it, so the letter itself is written.
_PAGE_TEX_REWRITES: dict[str, str] = {
    "wideparen": "\\overparen",
    "bm": "\\boldsymbol",
    "allowbreak": "",
    "AA": "\\text{Å}",
}
# A control word, or a control symbol (`\\`, `\,`, `\{`..) taken whole, so the letters after a
# line break `\\` are never read as a command.
_COMMAND_RE = re.compile(r"\\(?:([A-Za-z]+)|.)", re.S)


class TestywhereDataError(Exception):
    """The exam cannot become page data; the message is ready for the user."""

    def __init__(self, text: str, *, missing: list[str] | None = None) -> None:
        super().__init__(text)
        self.missing = missing or []


def page_tex(tex: str) -> str:
    """Rewrite TeX the page formula library does not understand into an equivalent spelling."""

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name is None or name not in _PAGE_TEX_REWRITES:
            return match.group(0)
        return _PAGE_TEX_REWRITES[name]

    return _COMMAND_RE.sub(replace, tex)


def template_path() -> Path:
    """Return the Testywhere page template of the plugin."""
    return paths.testywhere_html()


def fill_page(template: str, data: Mapping[str, object]) -> str:
    """Write `data` as JSON into the data slot of the page `template`."""
    count = template.count(DATA_SLOT)
    if count != 1:
        raise ValueError(f"the Testywhere template must contain the data slot exactly once, found {count}")
    payload = script_json(data, newline_of(template))
    # A real page holds its own exam only: the template's sample exam is left out.
    template = without_preview(template)
    return template.replace(DATA_SLOT, DATA_SLOT.replace(">null<", f">{payload}<"))


def script_json(value: object, newline: str = "\n") -> str:
    """`value` as JSON for a `<script type="application/json">` element of the page.

    One field or list item per line, indented, so the page source can be read and searched;
    a long text (an image as a `data:` URI) still takes one line. `<` never appears raw, so
    `</script>` in exam text cannot end the element.
    """
    text = json.dumps(value, ensure_ascii=False, indent=1).replace("<", "\\u003c")
    return text.replace("\n", newline)


def newline_of(page: str) -> str:
    """The line ending the page uses, so the data written into it matches."""
    return "\r\n" if "\r\n" in page else "\n"


def without_preview(page: str) -> str:
    """`page` without the sample exam of the template (see PREVIEW_RE)."""
    return PREVIEW_RE.sub("", page, count=1)


def render_page(exam: Exam, *, title: str, media: Mapping[str, str] | None = None) -> str:
    """Return the Testywhere page of `exam`: the plugin template filled with its data."""
    template = template_path().read_text(encoding="utf-8")
    return fill_page(template, exam_to_page_data(exam, title=title, media=media))


def referenced_images(exam: Exam) -> list[str]:
    """Return every image target the exam text uses (URL-decoded), once each, in document order.

    Raises `TestywhereDataError` for the same unpaired `:::` lines and Pandoc warnings as
    `exam_to_page_data`, so a caller learns about them before it reads any image.
    """
    wrapped = _Wrapped(_PageBuilder(exam).fragments)
    ast, warnings = _markdown_to_ast(wrapped)
    _fragment_blocks(ast, wrapped)
    _stop_on_warnings(warnings, wrapped)
    return _image_targets(ast)


def _image_targets(ast: object) -> list[str]:
    found: list[str] = []
    for node in _iter_nodes(ast):
        if node.get("t") == "Image":
            target = unquote(node["c"][2][0])
            if target not in found:
                found.append(target)
    return found


def subexam_problems(exam: Exam, counts: Mapping[str, int]) -> list[str]:
    """Every count of the sub-exam `counts` (part number -> questions to draw) that `exam` cannot
    satisfy, as ready messages: a part the exam does not have, or more questions than the part has."""
    problems: list[str] = []
    for key, count in sorted(counts.items(), key=lambda item: int(item[0])):
        number = int(key)
        if number > len(exam.parts):
            problems.append(message("testywhere.error.subexam_no_part", part=number, parts=len(exam.parts)))
            continue
        part = exam.parts[number - 1]
        available = len(part.questions)
        if count > available:
            heading = part_heading(part) or message("testywhere.error.subexam_no_heading")
            problems.append(message("testywhere.error.subexam_too_many", part=number, heading=heading,
                                    count=count, available=available))
    return problems


def exam_to_page_data(exam: Exam, *, title: str, media: Mapping[str, str] | None = None,
                      subexam: Mapping[str, int] | None = None) -> dict[str, object]:
    """Turn an `Exam` read by a platform reader into the data of the Testywhere page.

    `media` maps each image path written in the `.md` file to a `data:` URI; every image the
    exam uses must be in it, or `TestywhereDataError` lists the missing ones. `subexam` maps a
    part number ("1" is the first part) to the number of questions the page draws from it at
    each attempt; a count the exam cannot satisfy raises `TestywhereDataError`.
    """
    platform = exam.source_platform
    if platform not in ("olm", "azota"):
        raise ValueError(f"the exam must come from the olm or azota reader, not {platform!r}")
    from testmation.exam import platforms

    subexam = dict(subexam or {})
    problems = subexam_problems(exam, subexam)
    if problems:
        raise TestywhereDataError("\n".join(problems))
    media = dict(media or {})
    builder = _PageBuilder(exam)
    html_parts, used = _fragments_to_html(builder.fragments, media)
    data = builder.assemble(html_parts)
    for number, part in enumerate(data["parts"], start=1):
        part["draw"] = subexam.get(str(number))
    data["title"] = title
    data["exam_name"], data["heading"] = page_titles(exam.metadata, title)
    # The top bar holds only the subject ("Lịch sử"): a phone has no room for the exam name
    data["subject"] = ", ".join(_subjects(exam.metadata))
    data["media"] = {target: media[target] for target in used}
    data["source"] = {"platform": platform, "markdown": platforms.write(platform, exam)}
    return {"format": DATA_FORMAT, "version": DATA_VERSION, **data}


# ---------------------------------------------------------------------------- page titles

# File names are written without diacritics ("LichSu_OLM_ThamKhao2025_12"): the page shows the
# exam's own words instead, taken from its metadata block.
_NAME_PARTS = re.compile(r"[_.\-\s]+")
_NAME_TOKENS = re.compile(r"[A-ZĐ]?[a-zđ]+|[A-ZĐ]+(?![a-zđ])|\d+")


def _fold(text: str) -> str:
    """Lowercase letters without diacritics or spaces: "Lịch sử" -> "lichsu"."""
    plain = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in plain if ch.isalnum() and not unicodedata.combining(ch)).lower()


def _subjects(metadata: Mapping[str, str]) -> list[str]:
    from testmation.exam import front_matter

    written = str(metadata.get("subject") or "").strip()
    if not written:
        return []
    # fields hold a list as "Toán, Vật lí"; a file read by hand may still have the brackets
    return front_matter.split_list(written.strip("[]"))


def exam_name_of(metadata: Mapping[str, str], file_stem: str) -> str:
    """The name of the exam for the page's top bar: the start of `description` up to its first
    comma (the template writes "Đề kiểm tra giữa kỳ 1 Vật lí 12, 28 câu, ..."), else the
    subject and grade, else the file name."""
    description = str(metadata.get("description") or "").strip()
    if description:
        head = description.split(",", 1)[0].strip().rstrip(".").strip()
        if head:
            return head
    subjects, grade = _subjects(metadata), str(metadata.get("grade") or "").strip()
    if subjects:
        return " ".join([", ".join(subjects), grade]).strip()
    return file_stem


def heading_of(metadata: Mapping[str, str], file_stem: str) -> str:
    """The file name written with its diacritics, for the page's heading:
    "LichSu_OLM_ThamKhao2025_12" -> "Lịch sử · OLM · Tham khảo 2025 · Lớp 12". Each part of the
    name is matched against the subject, the platform, the grade and the words of the
    description; a part that matches nothing stays as it is written."""
    from testmation.exam.project import PLATFORM_DISPLAY_NAMES

    if re.search(r"\s", file_stem) or not file_stem.isascii():
        return file_stem
    subjects = _subjects(metadata)
    grade = str(metadata.get("grade") or "").strip()
    words = re.findall(r"[^\W_]+", " ".join([str(metadata.get("description") or ""), *subjects]))
    shown = []
    for part in (p for p in _NAME_PARTS.split(file_stem) if p):
        folded = _fold(part)
        subject = next((s for s in subjects if _fold(s) == folded), None)
        if subject:
            shown.append(subject)
        elif part.lower() in PLATFORM_DISPLAY_NAMES:
            shown.append(PLATFORM_DISPLAY_NAMES[part.lower()])
        elif part.isdigit() and part == grade:
            shown.append(f"Lớp {grade}")
        else:
            shown.append(_with_diacritics(part, words))
    return " · ".join(shown) or file_stem


def _with_diacritics(part: str, words: list[str]) -> str:
    """`part` ("ThamKhao2025") with its letters taken from `words` when a run of them spells it
    ("tham", "khảo" -> "Tham khảo 2025"); the part as written when they do not."""
    pieces: list[str] = []
    letters: list[str] = []

    def flush() -> bool:
        if not letters:
            return True
        target = _fold("".join(letters))
        for start in range(len(words)):
            joined = ""
            for end in range(start, len(words)):
                joined += _fold(words[end])
                if joined == target:
                    found = " ".join(word.lower() for word in words[start:end + 1])
                    pieces.append(found[:1].upper() + found[1:])
                    letters.clear()
                    return True
                if not target.startswith(joined):
                    break
        return False

    for token in _NAME_TOKENS.findall(part):
        if token.isdigit():
            if not flush():
                return part
            pieces.append(token)
        else:
            letters.append(token)
    if not flush() or not pieces:
        return part
    return " ".join(pieces)


def page_titles(metadata: Mapping[str, str], file_stem: str) -> tuple[str, str]:
    """(the exam name for the top bar, the file name with diacritics for the heading)."""
    return exam_name_of(metadata, file_stem), heading_of(metadata, file_stem)


# ---------------------------------------------------------------------------- exam walk


def _blocks_text(blocks: list[Block]) -> str:
    return "\n\n".join(block.text for block in blocks if block.kind != "defect")


def part_heading(part: Part) -> str:
    """The heading of `part` as written in the `.md` without the `#` ("PHẦN 1:..."); empty when it has none."""
    if not part.has_heading:
        return ""
    number = ""
    if part.number is not None:
        number = int_to_roman(part.number) if part.number_is_roman else str(part.number)
    word = "PART" if part.kind == "part" else "PHẦN"
    if number:
        return f"{word} {number}: {part.title}" if part.title else f"{word} {number}"
    return part.title


def _solution_text(question: Question) -> str:
    solution = question.solution
    if solution is None:
        return ""
    chunks: list[str] = []
    if solution.summary_blocks:
        chunks.append("**Tóm tắt:**")
        chunks.append(_blocks_text(solution.summary_blocks))
    chunks.append(_blocks_text(solution.blocks))
    chunks.append(_blocks_text(solution.equivalent_blocks))
    return "\n\n".join(chunk for chunk in chunks if chunk)


def _question_stem(question: Question) -> str:
    return "\n\n".join(chunk for chunk in (question.stem, _blocks_text(question.body_blocks)) if chunk)


class _PageBuilder:
    """Collects every text of the exam as one fragment, then rebuilds the data around their HTML.

    Trailing blocks of a question only follow a defect marker `[???]` (a missing question), so
    they are left out like the marker itself.
    """

    def __init__(self, exam: Exam) -> None:
        self.exam = exam
        self.fragments: list[tuple[str, int]] = []
        self.preamble = self._add(_blocks_text(exam.preamble_blocks), 1)
        self.parts: list[dict[str, object]] = []
        question_count = group_count = 0
        for part_index, part in enumerate(exam.parts, start=1):
            entry: dict[str, object] = {
                "id": f"p{part_index}",
                "heading": self._add(part_heading(part), part.line),
                "intro": self._add(_blocks_text(part.preamble_blocks), part.line),
                "groups": [],
                "questions": [],
            }
            outro: list[Block] = []
            for item in part.items:
                if isinstance(item, Group):
                    group_count += 1
                    group_id = f"g{group_count}"
                    entry["groups"].append({
                        "id": group_id,
                        "title": self._add(item.title, item.line),
                        "shared": self._add(_blocks_text(item.shared_blocks), item.line),
                        "fixed_order": item.kind == "div_fix",
                    })
                    for question in item.questions:
                        question_count += 1
                        entry["questions"].append(self._question(question, question_count, group_id))
                elif isinstance(item, Question):
                    question_count += 1
                    entry["questions"].append(self._question(item, question_count, None))
                elif item.kind != "defect":
                    outro.append(item)
            entry["outro"] = self._add(_blocks_text(outro), part.line)
            self.parts.append(entry)

    def _add(self, text: str, line: int) -> int:
        self.fragments.append((text, line))
        return len(self.fragments) - 1

    def _question(self, question: Question, count: int, group_id: str | None) -> dict[str, object]:
        return {
            "id": f"q{count}",
            "number": question.number,
            "label": question.label_word,
            "type": _KIND_TO_TYPE[question.kind],
            "group": group_id,
            "stem": self._add(_question_stem(question), question.line),
            "options": [
                {"label": option.label, "html": self._add(option.text, option.line), "correct": option.is_correct}
                for option in (question.options if question.kind != "short_answer" else [])
            ],
            "answers": list(question.short_answers) if question.kind == "short_answer" else [],
            "solution": self._add(_solution_text(question), question.line),
        }

    def assemble(self, html_parts: list[str]) -> dict[str, object]:
        parts: list[dict[str, object]] = []
        for entry in self.parts:
            questions = [
                {
                    "id": question["id"],
                    "number": question["number"],
                    "label": question["label"],
                    "type": question["type"],
                    "group": question["group"],
                    "stem_html": html_parts[question["stem"]],
                    "options": [
                        {"label": option["label"], "html": _unwrap_paragraph(html_parts[option["html"]]),
                         "correct": option["correct"]}
                        for option in question["options"]
                    ],
                    "answers": question["answers"],
                    "solution_html": html_parts[question["solution"]],
                }
                for question in entry["questions"]
            ]
            parts.append({
                "id": entry["id"],
                "heading_html": _unwrap_paragraph(html_parts[entry["heading"]]),
                "intro_html": html_parts[entry["intro"]],
                "outro_html": html_parts[entry["outro"]],
                "type": questions[0]["type"] if questions else "",
                "groups": [
                    {"id": group["id"], "title_html": _unwrap_paragraph(html_parts[group["title"]]),
                     "shared_html": html_parts[group["shared"]], "fixed_order": group["fixed_order"]}
                    for group in entry["groups"]
                ],
                "questions": questions,
            })
        return {"preamble_html": html_parts[self.preamble], "parts": parts}


def _unwrap_paragraph(fragment: str) -> str:
    """Drop the `<p>` around a one-paragraph fragment, for text shown inline (options, headings)."""
    match = re.fullmatch(r"<p>(.*)</p>", fragment, re.S)
    if match and "<p>" not in match.group(1):
        return match.group(1)
    return fragment


# ---------------------------------------------------------------------------- Pandoc


class _Wrapped:
    """One Markdown document where fragment N sits in a fenced div with id `tmf-N`.

    `fragments` are (text, line) pairs; the line is where the text starts in the user's `.md`
    file, so a problem Pandoc finds in the document can be reported at a line of that file.
    """

    def __init__(self, fragments: list[tuple[str, int]]) -> None:
        self.fragments = fragments
        self.starts: list[int] = []
        pieces: list[str] = []
        line = 1
        for index, (text, _) in enumerate(fragments):
            piece = f"::::: {{#tmf-{index}}}\n{text}\n:::::"
            self.starts.append(line)
            pieces.append(piece)
            line += piece.count("\n") + 2  # the lines of the piece and the blank line after it
        self.text = "\n\n".join(pieces) + "\n"

    def source_line(self, index: int) -> int:
        """The line of the user's file where fragment `index` starts."""
        return self.fragments[max(index, 0)][1] if self.fragments else 0

    def source_line_of(self, document_line: int) -> int:
        """The line of the user's file for a line of the wrapped document."""
        return self.source_line(bisect_right(self.starts, document_line) - 1)


def _run_pandoc(args: list[str], text: str) -> tuple[str, str]:
    """Run Pandoc; return its output and its warnings (stderr). A failure stops here."""
    import pypandoc

    try:
        proc = subprocess.run(
            [pypandoc.get_pandoc_path(), *args],
            input=text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=PANDOC_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise TestywhereDataError(message("testywhere_data.error.pandoc_timeout", seconds=PANDOC_TIMEOUT_SECONDS)) from error
    details = proc.stderr.strip()
    if proc.returncode != 0:
        raise TestywhereDataError(message("testywhere_data.error.pandoc_failed", details=details or f"exit {proc.returncode}"))
    return proc.stdout, details


def _stop_on_warnings(warnings: str, wrapped: _Wrapped | None = None) -> None:
    """A Pandoc warning stops the conversion like an error, as in `build` (never hide errors)."""
    if not warnings:
        return
    if wrapped is not None:
        # Pandoc counts lines of the wrapped document; the user needs a line of the `.md` file.
        warnings = re.sub(r"line (\d+)(?:,? column \d+)?",
                          lambda found: f"line {wrapped.source_line_of(int(found.group(1)))}", warnings)
    raise TestywhereDataError(message("testywhere_data.error.pandoc_warning", details=warnings))


def _markdown_to_ast(wrapped: _Wrapped) -> tuple[dict[str, object], str]:
    """Read the wrapped document; return its AST and Pandoc's warnings."""
    output, warnings = _run_pandoc(["-f", READ_FORMAT, "-t", "json"], wrapped.text)
    return json.loads(output), warnings


def _iter_nodes(node: object):
    if isinstance(node, dict):
        if "t" in node:
            yield node
        for value in node.values():
            yield from _iter_nodes(value)
    elif isinstance(node, list):
        for value in node:
            yield from _iter_nodes(value)


def _fragment_blocks(ast: dict[str, object], wrapped: _Wrapped) -> list[list[object]]:
    """Return the blocks of each fragment, checking every wrapper div came back whole.

    A stray `:::` in fragment N closes its wrapper early (blocks follow it outside any wrapper);
    an unclosed one swallows the wrappers after it (they are missing). Either way fragment N is
    the last wrapper that came back in order, and its line is reported.
    """
    blocks: list[list[object]] = []
    for block in ast["blocks"]:
        identifier = block["c"][0][0] if block.get("t") == "Div" else ""
        if identifier != f"tmf-{len(blocks)}":
            break
        blocks.append(block["c"][1])
    else:
        if len(blocks) == len(wrapped.fragments):
            return blocks
    line = wrapped.source_line(len(blocks) - 1)
    raise TestywhereDataError(message("testywhere_data.error.unbalanced_div", line=line))


def _prepare_inline_nodes(node: object, media: Mapping[str, str], missing: list[str]) -> None:
    """Rewrite formulas for the page library, detach images and drop link addresses, in place."""
    if isinstance(node, list):
        for index, child in enumerate(node):
            if isinstance(child, dict) and child.get("t") == "Link":
                # Link: [attr, inlines, target] -> Span: [attr, inlines]
                node[index] = {"t": "Span", "c": [child["c"][0], child["c"][1]]}
                child = node[index]
            _prepare_inline_nodes(child, media, missing)
        return
    if not isinstance(node, dict):
        return
    tag = node.get("t")
    if tag == "Math":
        node["c"][1] = page_tex(node["c"][1])
    elif tag == "Image":
        attr, _, target = node["c"]
        path = unquote(target[0])
        if path not in media and path not in missing:
            missing.append(path)
        attr[2].append(["tm-src", path])
        target[0] = ""
    for value in node.values():
        _prepare_inline_nodes(value, media, missing)


def _fragments_to_html(fragments: list[tuple[str, int]], media: Mapping[str, str]) -> tuple[list[str], list[str]]:
    """Convert each Markdown fragment to HTML with two Pandoc runs for the whole exam.

    Returns the HTML of each fragment and the image targets used, in document order.
    """
    wrapped = _Wrapped(fragments)
    ast, warnings = _markdown_to_ast(wrapped)
    used = _image_targets(ast)
    # A broken `:::` also makes Pandoc warn; the message about the fence says more, so it goes first.
    blocks_by_fragment = _fragment_blocks(ast, wrapped)
    _stop_on_warnings(warnings, wrapped)
    missing: list[str] = []
    joined: list[object] = []
    for index, blocks in enumerate(blocks_by_fragment):
        _prepare_inline_nodes(blocks, media, missing)
        joined.append({"t": "RawBlock", "c": ["html", f"<!--tmf:{index}-->"]})
        joined.extend(blocks)
    if missing:
        raise TestywhereDataError(
            message("testywhere_data.error.missing_images", images=", ".join(missing)), missing=missing
        )
    ast["blocks"] = joined
    output, warnings = _run_pandoc(["-f", "json", "-t", "html", "--math-method=katex", "--wrap=none"], json.dumps(ast))
    _stop_on_warnings(warnings)
    pieces = re.split(r"<!--tmf:(\d+)-->\n?", output)
    result = [""] * len(fragments)
    for position in range(1, len(pieces), 2):
        result[int(pieces[position])] = pieces[position + 1].strip()
    return result, used


__all__ = [
    "DATA_FORMAT",
    "DATA_SLOT",
    "DATA_VERSION",
    "FIELDS",
    "PREVIEW_ID",
    "PREVIEW_RE",
    "TestywhereDataError",
    "exam_to_page_data",
    "fill_page",
    "newline_of",
    "script_json",
    "without_preview",
    "page_tex",
    "part_heading",
    "referenced_images",
    "render_page",
    "subexam_problems",
    "template_path",
]
