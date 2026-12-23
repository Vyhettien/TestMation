"""OLM platform Markdown reader and writer."""

from __future__ import annotations

import re

from testmation.i18n import message
from testmation.exam.model import (
    Block,
    Exam,
    Group,
    Option,
    Part,
    Question,
    Solution,
    is_short_answer_part_title,
    is_true_false_part_title,
    looks_like_gap_fill,
    roman_to_int,
)
from testmation.exam.platforms._common import (
    EQUIVALENT_HEADING_RE,
    Problem,
    RawBlock,
    ReadResult,
    block_html_problems,
    find_raw_html_tags,
    heading_lookalike_problems,
    html_problems,
    normalize_newlines,
    prepare_exam_for_write,
    raw_block_to_model,
    reconstruct_raw,
    render_question_heading_text,
    restyle_equivalent_label,
    strip_single_leading_space,
    tokenize_blocks,
)

# Heading 1 patterns
_GROUP_TAG_HEADING_RE = re.compile(r"^#\s+(?:\*\*)?\[(DIV(?:\]\[FIX)?|ONE)\](?:\*\*)?\s*$")
_AZOTA_GROUP_HEADING_RE = re.compile(r"^#\s+(?:Câu hỏi chùm|Nhóm)\b.*$")
_PHAN_HEADING_RE = re.compile(
    r"^#\s+PHẦN\s+([0-9]+|[IVXLCDM]+)(?=\s*[:.]|\s|$)\s*(?:[:.])?\s*(.*?)\s*$", re.IGNORECASE
)
_PART_HEADING_RE = re.compile(
    r"^#\s+PART\s+([0-9]+|[IVXLCDM]+)(?=\s*[:.]|\s|$)\s*(?:[:.])?\s*(.*?)\s*$", re.IGNORECASE
)

# Group tag lines (Normal)
_DIV_FIX_TAG = "**[DIV][FIX]**"
_DIV_TAG = "**[DIV]**"
_ONE_TAG = "**[ONE]**"
_DEFECT_LINE_RE = re.compile(r"^\*\*\[?\?\?\?\]?\*\*$")

# Heading 2 patterns
_Q_VALID_RE = re.compile(r"^##\s+\*\*(Câu|Question)\s+(\d+)\.(?:\s+(\[TF\]))?\*\*(?:\s+(.*))?$")
_Q_COLON_RE = re.compile(r"^##\s+\*\*(Câu|Question)\s+(\d+):(?:\s+(\[TF\]))?\*\*(?:\s+(.*))?$")
_Q_UNBOLDED_RE = re.compile(r"^##\s+(Câu|Question)\s+(\d+)([.:])(?:\s+(\[TF\]))?(?:\s+(.*))?$")
_Q_HSA_RAW_RE = re.compile(r"^##\s+(?:\*\*)?Câu hỏi\s+(\d+)(?:[.:])?(?:\*\*)?(?:\s+(.*))?$")

# Option patterns
_OPT_OLM_CORRECT_RE = re.compile(r"^\*\*\[([A-Za-z])\]\{\.underline\}\.\*\*(.*)$")
_OPT_OLM_PLAIN_RE = re.compile(r"^\*\*([A-Za-z])\.\*\*(.*)$")
_OPT_OLM_DOT_UNDERLINE_RE = re.compile(r"^\*\*\[([A-Za-z])\.\]\s*\{\.underline\}\*\*(.*)$")
_OPT_HTML_UNDERLINE_RE = re.compile(r"^(?:\*\*)?<u>([A-Za-z])(\.?)</u>(\.?)(?:\*\*)?(.*)$")
_OPT_AZOTA_STAR_RE = re.compile(r"^(?:\\\*\*\*|\*{1,3})(?:<b>)?([A-Za-z][.)])(?:</b>)?(?:\*\*)?(.*)$")
_OPT_AZOTA_TF_PLAIN_RE = re.compile(r"^\*\*([a-d]\))\*\*(.*)$")
# HSA source option labels are uppercase (A)..(D) (HSA-01). Lowercase (a), (b), (c) label the
# sentences of an arrangement question, which both templates allow as body text.
_OPT_HSA_RAW_RE = re.compile(r"^\(([A-D])\)\s+(.*)$")
# Arrangement sentences in an English PART use `a.` or `(a)`, never `a)` (olm/platform.md 7.2, OLM-06).
_ARRANGEMENT_PAREN_LABEL_RE = re.compile(r"^(?:\*\*)?([a-z]\))(?:\*\*)?\s")

# Short answer & solution patterns
_SHORT_ANS_RE = re.compile(r"^\*\*Trả lời:\*\*\s*(.*)$")
_SHORT_BRACKETS_RE = re.compile(r"^\[\[(.*)\]\]$")
_HDG_SOLUTION_RE = re.compile(r"^\*\*\[HDG\]\s*Giải thích:\*\*(?:\s*(.*))?$")
_AZOTA_LOI_GIAI_RE = re.compile(r"^\*\*Lời giải\*\*$")
_AZOTA_GIAI_THICH_RE = re.compile(r"^\*\*Giải thích:\*\*(?:\s*(.*))?$")
_AZOTA_DAP_AN_RE = re.compile(r"^(?:\*\*)?Đáp án:\s*(.*)$")
_SUMMARY_HEADING_RE = re.compile(r"^\*\*Tóm tắt:\*\*(?:\s*(.*))?$")

# Lines that only make sense inside a question; outside one they are misplaced
# (for example a solution written after the group's `**[ONE]**`).
_QUESTION_ONLY_LINE_RES: tuple[re.Pattern[str], ...] = (
    _HDG_SOLUTION_RE,
    _SHORT_ANS_RE,
    _OPT_OLM_CORRECT_RE,
    _OPT_OLM_PLAIN_RE,
    _AZOTA_LOI_GIAI_RE,
    _AZOTA_DAP_AN_RE,
)


def read(text: str) -> ReadResult:
    """Parse an OLM `.md` document into a `model.Exam` and collect all syntax problems."""
    normalized = normalize_newlines(text)
    raw_blocks, _trailing, problems = tokenize_blocks(normalized)

    exam = Exam(source_platform="olm")
    if not raw_blocks:
        problems.append(
            Problem(line=1, key="empty_exam", message=message("platforms.problem.empty_exam"))
        )
        exam.capture_source(normalized)
        return ReadResult(exam=exam, problems=problems)

    current_part: Part | None = None
    part_start_idx: int | None = None

    current_group: Group | None = None
    group_start_idx: int | None = None

    current_q: Question | None = None
    q_start_idx: int | None = None
    q_saw_azota_answer = False
    # After a `**[???]**` marker inside a group, blocks belong to the question's trailing blocks.
    q_in_trailing = False
    # Set once a question has an option or a `**Trả lời:**` line: only the solution may follow.
    q_answer_started = False

    in_solution = False
    sol_start_idx: int | None = None
    sol_blocks_all: list[RawBlock] = []
    sol_summary_pending = False
    in_equiv = False
    # Azota writes its `Đáp án:` answer line directly below `**Lời giải**` (azota/platform.md
    # 3.1, 3.3, 4). Only there, or in the question outside any solution, is such a line Azota
    # syntax; elsewhere in a solution it is prose, for example `Đáp án: 43. Cạm bẫy: …`.
    sol_answer_slot = False

    def _ensure_part(blk_idx: int, blk: RawBlock) -> Part:
        nonlocal current_part, part_start_idx
        if current_part is None:
            current_part = Part(kind="phan", has_heading=False, line=blk.line)
            part_start_idx = blk_idx
        return current_part

    def _finalize_solution(end_idx: int) -> None:
        nonlocal in_solution, sol_start_idx, sol_blocks_all, sol_summary_pending, in_equiv, sol_answer_slot
        sol_answer_slot = False
        if not in_solution or current_q is None or current_q.solution is None:
            in_solution = False
            sol_start_idx = None
            sol_blocks_all = []
            sol_summary_pending = False
            in_equiv = False
            return
        if sol_start_idx is not None and end_idx >= sol_start_idx:
            current_q.solution.capture_source(reconstruct_raw(raw_blocks[sol_start_idx : end_idx + 1]))
        in_solution = False
        sol_start_idx = None
        sol_blocks_all = []
        sol_summary_pending = False
        in_equiv = False

    def _finalize_question(end_idx: int) -> None:
        nonlocal current_q, q_start_idx, q_saw_azota_answer, q_in_trailing, q_answer_started
        if current_q is None:
            return
        _finalize_solution(end_idx)
        q = current_q
        if q.options and (q.short_answers or q.kind == "short_answer"):
            problems.append(
                Problem(
                    line=q.line,
                    key="conflicting_question_kind",
                    message=message("platforms.problem.conflicting_question_kind", number=q.number),
                )
            )
        elif q.options:
            if q.kind == "mcq":
                correct_count = sum(1 for opt in q.options if opt.is_correct)
                if correct_count == 0 and not q_saw_azota_answer:
                    problems.append(
                        Problem(
                            line=q.line,
                            key="mcq_no_correct_option",
                            message=message("platforms.problem.mcq_no_correct_option", number=q.number),
                        )
                    )
                elif correct_count > 1:
                    problems.append(
                        Problem(
                            line=q.line,
                            key="mcq_multiple_correct_options",
                            message=message("platforms.problem.mcq_multiple_correct_options", number=q.number),
                        )
                    )
        elif q.kind != "short_answer" and not q_saw_azota_answer:
            problems.append(
                Problem(
                    line=q.line,
                    key="question_missing_content",
                    message=message("platforms.problem.question_missing_content", number=q.number),
                )
            )
        elif q.kind == "short_answer" and not q_answer_started and not q_saw_azota_answer:
            problems.append(
                Problem(
                    line=q.line,
                    key="short_answer_missing",
                    message=message("platforms.problem.short_answer_missing", number=q.number),
                )
            )

        if q_start_idx is not None and end_idx >= q_start_idx:
            q.capture_source(reconstruct_raw(raw_blocks[q_start_idx : end_idx + 1]))

        if current_group is not None:
            current_group.questions.append(q)
        elif current_part is not None:
            current_part.items.append(q)

        current_q = None
        q_start_idx = None
        q_saw_azota_answer = False
        q_in_trailing = False
        q_answer_started = False

    def _finalize_group(end_idx: int, *, closed_explicitly: bool) -> None:
        nonlocal current_group, group_start_idx
        if current_group is None:
            return
        _finalize_question(end_idx - 1 if closed_explicitly else end_idx)
        grp = current_group
        if not closed_explicitly:
            tag = _DIV_FIX_TAG if grp.kind == "div_fix" else _DIV_TAG
            problems.append(
                Problem(
                    line=grp.line,
                    key="group_not_closed",
                    message=message("platforms.problem.group_not_closed", tag=tag),
                )
            )
        elif not grp.questions:
            problems.append(
                Problem(
                    line=grp.line,
                    key="empty_group",
                    message=message("platforms.problem.empty_group"),
                )
            )
        if group_start_idx is not None and end_idx >= group_start_idx:
            grp.capture_source(reconstruct_raw(raw_blocks[group_start_idx : end_idx + 1]))
        if current_part is not None:
            current_part.items.append(grp)
        current_group = None
        group_start_idx = None

    def _finalize_part(end_idx: int) -> None:
        nonlocal current_part, part_start_idx
        if current_part is None:
            return
        if current_group is not None:
            _finalize_group(end_idx, closed_explicitly=False)
        else:
            _finalize_question(end_idx)
        if part_start_idx is not None and end_idx >= part_start_idx:
            current_part.capture_source(reconstruct_raw(raw_blocks[part_start_idx : end_idx + 1]))
        # A headerless part that only held the exam preamble has nothing of its own.
        if current_part.has_heading or current_part.items or current_part.preamble_blocks:
            exam.parts.append(current_part)
        current_part = None
        part_start_idx = None

    for idx, blk in enumerate(raw_blocks):
        txt = blk.text
        problems.extend(heading_lookalike_problems(blk))

        # Heading 1
        if blk.kind == "heading1":
            grp_heading_match = _GROUP_TAG_HEADING_RE.match(txt)
            if grp_heading_match:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="group_tag_as_heading",
                        message=message(
                            "platforms.problem.group_tag_as_heading",
                            tag=f"**[{grp_heading_match.group(1)}]**",
                        ),
                    )
                )
                continue

            if _AZOTA_GROUP_HEADING_RE.match(txt):
                problems.append(
                    Problem(
                        line=blk.line,
                        key="azota_group_in_olm",
                        message=message("platforms.problem.azota_group_in_olm", heading=txt),
                    )
                )
                continue

            _finalize_part(idx - 1)
            problems.extend(html_problems(txt, blk.line))
            phan_match = _PHAN_HEADING_RE.match(txt)
            part_match = _PART_HEADING_RE.match(txt)
            if phan_match:
                raw_num = phan_match.group(1)
                title = phan_match.group(2).strip()
                if raw_num.isdigit():
                    num: int | None = int(raw_num)
                    is_roman = False
                else:
                    num = roman_to_int(raw_num)
                    is_roman = True
                    problems.append(
                        Problem(
                            line=blk.line,
                            key="olm_roman_part_number",
                            message=message("platforms.problem.olm_roman_part_number", numeral=raw_num),
                        )
                    )
                current_part = Part(
                    kind="phan",
                    number=num,
                    number_is_roman=is_roman,
                    title=title,
                    has_heading=True,
                    line=blk.line,
                )
                part_start_idx = idx
            elif part_match:
                raw_num = part_match.group(1)
                title = part_match.group(2).strip()
                num = int(raw_num) if raw_num.isdigit() else roman_to_int(raw_num)
                current_part = Part(
                    kind="part",
                    number=num,
                    number_is_roman=not raw_num.isdigit(),
                    title=title,
                    has_heading=True,
                    line=blk.line,
                )
                part_start_idx = idx
            else:
                current_part = Part(
                    kind="phan",
                    number=None,
                    title=txt.lstrip("#").strip(),
                    has_heading=True,
                    line=blk.line,
                )
                part_start_idx = idx
            continue

        # Explicit group tags
        # Trailing spaces are invisible and Pandoc ignores them, so tags compare without them.
        if txt.rstrip() in (_DIV_TAG, _DIV_FIX_TAG):
            _ensure_part(idx, blk)
            if current_group is not None:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="nested_group",
                        message=message("platforms.problem.nested_group"),
                    )
                )
                # Close the previous open group cleanly before opening the nested one.
                _finalize_question(idx - 1)
                if not current_group.questions:
                    problems.append(
                        Problem(
                            line=current_group.line,
                            key="empty_group",
                            message=message("platforms.problem.empty_group"),
                        )
                    )
                if current_part is not None:
                    current_part.items.append(current_group)
                current_group = None
                group_start_idx = None
            else:
                _finalize_question(idx - 1)
            current_group = Group(
                kind="div_fix" if txt.rstrip() == _DIV_FIX_TAG else "div",
                line=blk.line,
            )
            group_start_idx = idx
            continue

        if txt.rstrip() == _ONE_TAG:
            if current_group is None:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="unexpected_group_close",
                        message=message("platforms.problem.unexpected_group_close"),
                    )
                )
                continue
            _finalize_group(idx, closed_explicitly=True)
            continue

        # Standalone defect marker **[???]** between questions
        if _DEFECT_LINE_RE.match(txt.rstrip()) and current_group is None and current_part is not None:
            _finalize_question(idx - 1)
            current_part.items.append(raw_block_to_model(blk))
            continue

        # Inside a group the marker stands for a missing sub-question: it follows the current
        # question (after its solution) and the group stays open.
        if _DEFECT_LINE_RE.match(txt.rstrip()) and current_q is not None:
            _finalize_solution(idx - 1)
            q_in_trailing = True
            current_q.trailing_blocks.append(raw_block_to_model(blk))
            continue

        # Heading 2 (Question)
        if blk.kind == "heading2":
            _ensure_part(idx, blk)
            _finalize_question(idx - 1)

            q_valid = _Q_VALID_RE.match(txt)
            q_colon = _Q_COLON_RE.match(txt)
            q_unbold = _Q_UNBOLDED_RE.match(txt)
            q_hsa = _Q_HSA_RAW_RE.match(txt)

            label_word = "Câu"
            number = len(exam.all_questions()) + (len(current_part.questions) if current_part else 0) + 1
            has_tf_tag = False
            stem = ""

            if q_valid:
                label_word = q_valid.group(1)
                number = int(q_valid.group(2))
                has_tf_tag = q_valid.group(3) is not None
                stem = (q_valid.group(4) or "").strip()
            elif q_colon:
                label_word = q_colon.group(1)
                number = int(q_colon.group(2))
                has_tf_tag = q_colon.group(3) is not None
                stem = (q_colon.group(4) or "").strip()
                problems.append(
                    Problem(
                        line=blk.line,
                        key="question_colon_in_olm",
                        message=message("platforms.problem.question_colon_in_olm", number=number),
                    )
                )
            elif q_unbold:
                label_word = q_unbold.group(1)
                number = int(q_unbold.group(2))
                has_tf_tag = q_unbold.group(4) is not None
                stem = (q_unbold.group(5) or "").strip()
                problems.append(
                    Problem(
                        line=blk.line,
                        key="question_label_not_bold",
                        message=message("platforms.problem.question_label_not_bold", heading=txt),
                    )
                )
                if q_unbold.group(3) == ":":
                    problems.append(
                        Problem(
                            line=blk.line,
                            key="question_colon_in_olm",
                            message=message("platforms.problem.question_colon_in_olm", number=number),
                        )
                    )
            elif q_hsa:
                number = int(q_hsa.group(1))
                stem = (q_hsa.group(2) or "").strip()
                problems.append(
                    Problem(
                        line=blk.line,
                        key="question_heading_malformed",
                        message=message("platforms.problem.question_heading_malformed", heading=txt),
                    )
                )
            else:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="question_heading_malformed",
                        message=message("platforms.problem.question_heading_malformed", heading=txt),
                    )
                )
                stem = txt.lstrip("#").strip()

            part_is_tf = current_part is not None and is_true_false_part_title(current_part.title)
            if part_is_tf and not has_tf_tag:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="missing_tf_tag",
                        message=message("platforms.problem.missing_tf_tag", number=number),
                    )
                )

            q_kind = "true_false" if (has_tf_tag or part_is_tf) else "mcq"
            if current_part is not None and is_short_answer_part_title(current_part.title):
                q_kind = "short_answer"

            for html_line, tag in find_raw_html_tags(stem, blk.line):
                problems.append(
                    Problem(
                        line=html_line,
                        key="raw_html_tag",
                        message=message("platforms.problem.raw_html_tag", tag=tag),
                    )
                )

            current_q = Question(
                number=number,
                label_word=label_word,
                kind=q_kind,
                stem=stem,
                has_tf_tag=has_tf_tag,
                line=blk.line,
            )
            q_start_idx = idx
            q_saw_azota_answer = False
            continue

        if current_q is not None and q_in_trailing:
            problems.extend(block_html_problems(blk))
            current_q.trailing_blocks.append(raw_block_to_model(blk))
            continue

        # Content outside any question
        if current_q is None:
            part = _ensure_part(idx, blk)
            problems.extend(block_html_problems(blk))
            if blk.kind == "line" and any(pattern.match(txt) for pattern in _QUESTION_ONLY_LINE_RES):
                problems.append(
                    Problem(
                        line=blk.line,
                        key="content_outside_question",
                        message=message("platforms.problem.content_outside_question", snippet=txt),
                    )
                )
            model_blk = raw_block_to_model(blk)
            if current_group is not None:
                current_group.shared_blocks.append(model_blk)
            elif not part.items and not part.has_heading:
                exam.preamble_blocks.append(model_blk)
                # The exam preamble is written on its own, so it is not part of this part's source.
                part_start_idx = idx + 1
            elif not part.items:
                part.preamble_blocks.append(model_blk)
            else:
                part.items.append(model_blk)
            continue

        # Content inside a question
        if in_solution:
            assert current_q.solution is not None
            if blk.kind != "code":
                for html_line, tag in find_raw_html_tags(txt, blk.line):
                    problems.append(
                        Problem(
                            line=html_line,
                            key="raw_html_tag",
                            message=message("platforms.problem.raw_html_tag", tag=tag),
                        )
                    )
            is_azota_heading = bool(_AZOTA_GIAI_THICH_RE.match(txt) or _AZOTA_LOI_GIAI_RE.match(txt))
            is_azota_answer = sol_answer_slot and bool(_AZOTA_DAP_AN_RE.match(txt))
            if is_azota_heading or is_azota_answer:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="azota_syntax_in_olm",
                        message=message("platforms.problem.azota_syntax_in_olm", snippet=txt),
                    )
                )
                if is_azota_answer:
                    q_saw_azota_answer = True
                else:
                    sol_answer_slot = bool(_AZOTA_LOI_GIAI_RE.match(txt))
                continue
            sol_answer_slot = False
            sum_match = _SUMMARY_HEADING_RE.match(txt)
            if sum_match:
                sol_summary_pending = True
                inline_sum = (sum_match.group(1) or "").strip()
                problems.extend(html_problems(inline_sum, blk.line))
                if inline_sum:
                    current_q.solution.summary_blocks.append(Block(kind="paragraph", text=inline_sum, line=blk.line))
                    sol_summary_pending = False
                continue
            if EQUIVALENT_HEADING_RE.match(txt):
                in_equiv = True
                sol_summary_pending = False
                current_q.solution.equivalent_blocks.append(raw_block_to_model(blk))
                continue
            model_blk = raw_block_to_model(blk)
            sol_blocks_all.append(blk)
            if in_equiv:
                current_q.solution.equivalent_blocks.append(model_blk)
            elif sol_summary_pending:
                current_q.solution.summary_blocks.append(model_blk)
                sol_summary_pending = False
            else:
                current_q.solution.blocks.append(model_blk)
            continue

        # Solution headers
        hdg_match = _HDG_SOLUTION_RE.match(txt)
        if hdg_match:
            in_solution = True
            sol_start_idx = idx
            sol_blocks_all = []
            sol_summary_pending = False
            in_equiv = False
            current_q.solution = Solution(line=blk.line)
            inline_text = (hdg_match.group(1) or "").strip()
            problems.extend(html_problems(inline_text, blk.line))
            if inline_text:
                current_q.solution.blocks.append(Block(kind="paragraph", text=inline_text, line=blk.line))
            continue

        if _AZOTA_LOI_GIAI_RE.match(txt) or _AZOTA_GIAI_THICH_RE.match(txt):
            problems.append(
                Problem(
                    line=blk.line,
                    key="azota_syntax_in_olm",
                    message=message("platforms.problem.azota_syntax_in_olm", snippet=txt),
                )
            )
            in_solution = True
            sol_start_idx = idx
            sol_blocks_all = []
            sol_summary_pending = False
            in_equiv = False
            sol_answer_slot = bool(_AZOTA_LOI_GIAI_RE.match(txt))
            current_q.solution = Solution(line=blk.line)
            continue

        # Outside a solution a `Đáp án:` line stands where Azota's answer line goes: after the
        # question's options or text, before its explanation.
        azota_ans_match = _AZOTA_DAP_AN_RE.match(txt)
        if azota_ans_match:
            problems.append(
                Problem(
                    line=blk.line,
                    key="azota_syntax_in_olm",
                    message=message("platforms.problem.azota_syntax_in_olm", snippet=txt),
                )
            )
            q_saw_azota_answer = True
            continue

        # Short answer
        short_match = _SHORT_ANS_RE.match(txt)
        if short_match:
            current_q.kind = "short_answer"
            q_answer_started = True
            payload = short_match.group(1).strip()
            problems.extend(html_problems(payload, blk.line))
            brackets = _SHORT_BRACKETS_RE.match(payload)
            if not brackets:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="olm_short_answer_missing_brackets",
                        message=message("platforms.problem.olm_short_answer_missing_brackets"),
                    )
                )
                if payload:
                    current_q.short_answers.append(payload)
            else:
                inner = brackets.group(1).strip()
                if not inner:
                    problems.append(
                        Problem(
                            line=blk.line,
                            key="olm_short_answer_empty",
                            message=message("platforms.problem.olm_short_answer_empty"),
                        )
                    )
                elif "|" in inner and "||" not in inner:
                    problems.append(
                        Problem(
                            line=blk.line,
                            key="olm_short_answer_single_pipe",
                            message=message("platforms.problem.olm_short_answer_single_pipe"),
                        )
                    )
                    current_q.short_answers.extend(part.strip() for part in inner.split("|") if part.strip())
                else:
                    current_q.short_answers.extend(part.strip() for part in inner.split("||") if part.strip())
            continue

        # Options
        opt_obj = _parse_olm_option(blk, current_q, problems)
        if opt_obj is not None:
            problems.extend(html_problems(opt_obj.text, blk.line))
            existing_labels = {o.label.upper() for o in current_q.options}
            if opt_obj.label.upper() in existing_labels:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="duplicate_option_label",
                        message=message("platforms.problem.duplicate_option_label", label=opt_obj.label),
                    )
                )
            opt_obj.capture_source(blk.text)
            current_q.options.append(opt_obj)
            q_answer_started = True
            continue

        # Normal body block inside question (before options/short answer/solution). After the
        # options a writer would move it above them, so it must follow `**[HDG] Giải thích:**`.
        if q_answer_started:
            problems.append(
                Problem(
                    line=blk.line,
                    key="content_after_options",
                    message=message("platforms.problem.content_after_options", heading="**[HDG] Giải thích:**"),
                )
            )
        problems.extend(block_html_problems(blk))
        arrangement_label = _ARRANGEMENT_PAREN_LABEL_RE.match(txt)
        if arrangement_label and current_part is not None and current_part.kind == "part":
            problems.append(
                Problem(
                    line=blk.line,
                    key="olm_arrangement_paren_label",
                    message=message(
                        "platforms.problem.olm_arrangement_paren_label", label=arrangement_label.group(1)
                    ),
                )
            )
        current_q.body_blocks.append(raw_block_to_model(blk))

    if current_part is not None:
        _finalize_part(len(raw_blocks) - 1)

    if not exam.all_questions() and not any(p.key == "empty_exam" for p in problems):
        problems.append(
            Problem(line=1, key="empty_exam", message=message("platforms.problem.empty_exam"))
        )

    exam.capture_source(normalized)
    return ReadResult(exam=exam, problems=problems)


def _parse_olm_option(blk: RawBlock, question: Question, problems: list[Problem]) -> Option | None:
    txt = blk.text

    m = _OPT_OLM_CORRECT_RE.match(txt)
    if m:
        label, rest = m.group(1), m.group(2)
        if rest and not rest.startswith(" "):
            problems.append(
                Problem(
                    line=blk.line,
                    key="option_missing_space",
                    message=message("platforms.problem.option_missing_space", label=f"**[{label}]{{.underline}}.**"),
                )
            )
        return Option(label=label, text=strip_single_leading_space(rest), is_correct=True, line=blk.line)

    m = _OPT_OLM_PLAIN_RE.match(txt)
    if m:
        label, rest = m.group(1), m.group(2)
        if rest and not rest.startswith(" "):
            problems.append(
                Problem(
                    line=blk.line,
                    key="option_missing_space",
                    message=message("platforms.problem.option_missing_space", label=f"**{label}.**"),
                )
            )
        return Option(label=label, text=strip_single_leading_space(rest), is_correct=False, line=blk.line)

    m = _OPT_OLM_DOT_UNDERLINE_RE.match(txt)
    if m:
        label, rest = m.group(1), m.group(2)
        problems.append(
            Problem(
                line=blk.line,
                key="olm_underline_includes_dot",
                message=message("platforms.problem.olm_underline_includes_dot", label=label),
            )
        )
        return Option(label=label, text=strip_single_leading_space(rest), is_correct=True, line=blk.line)

    m = _OPT_HTML_UNDERLINE_RE.match(txt)
    if m:
        label, dot_inside, _dot_outside, rest = m.group(1), m.group(2), m.group(3), m.group(4)
        problems.append(
            Problem(
                line=blk.line,
                key="olm_html_underline",
                message=message("platforms.problem.olm_html_underline", label=label),
            )
        )
        if dot_inside:
            problems.append(
                Problem(
                    line=blk.line,
                    key="olm_underline_includes_dot",
                    message=message("platforms.problem.olm_underline_includes_dot", label=label),
                )
            )
        return Option(label=label, text=strip_single_leading_space(rest), is_correct=True, line=blk.line)

    m = _OPT_AZOTA_STAR_RE.match(txt)
    if m:
        raw_lbl, rest = m.group(1), m.group(2)
        problems.append(
            Problem(
                line=blk.line,
                key="azota_syntax_in_olm",
                message=message("platforms.problem.azota_syntax_in_olm", snippet=txt.split(" ", 1)[0]),
            )
        )
        return Option(
            label=raw_lbl[0].upper(),
            text=strip_single_leading_space(rest),
            is_correct=True,
            line=blk.line,
        )

    m = _OPT_AZOTA_TF_PLAIN_RE.match(txt)
    if m:
        raw_lbl, rest = m.group(1), m.group(2)
        problems.append(
            Problem(
                line=blk.line,
                key="azota_syntax_in_olm",
                message=message("platforms.problem.azota_syntax_in_olm", snippet=f"**{raw_lbl}**"),
            )
        )
        return Option(
            label=raw_lbl[0].upper(),
            text=strip_single_leading_space(rest),
            is_correct=False,
            line=blk.line,
        )

    m = _OPT_HSA_RAW_RE.match(txt)
    if m:
        label, rest = m.group(1), m.group(2)
        problems.append(
            Problem(
                line=blk.line,
                key="hsa_raw_option_label",
                message=message("platforms.problem.hsa_raw_option_label", label=f"({label})"),
            )
        )
        return Option(label=label.upper(), text=rest, is_correct=False, line=blk.line)

    return None


def write(exam: Exam, *, numbering: str | None = None, groups: str | None = None) -> str:
    """Serialize `exam` to OLM Markdown, preserving untouched source text verbatim."""
    if exam.source_platform == "olm" and numbering is None and groups is None and exam.is_unchanged():
        assert exam._raw_source is not None
        return exam._raw_source

    target = (
        prepare_exam_for_write(exam, "olm", numbering=numbering, groups=groups)
        if (numbering is not None or groups is not None)
        else exam
    )
    from_olm = target.source_platform == "olm"

    chunks: list[str] = []
    for blk in target.preamble_blocks:
        chunks.append(blk.text)

    for part in target.parts:
        if from_olm and part.is_unchanged() and part._raw_source is not None:
            chunks.append(part._raw_source)
            continue

        if part.has_heading:
            if part.kind == "part" and part.number is not None:
                chunks.append(f"# PART {part.number}: {part.title}" if part.title else f"# PART {part.number}")
            elif part.number is not None:
                chunks.append(f"# PHẦN {part.number}: {part.title}" if part.title else f"# PHẦN {part.number}")
            elif part.title:
                chunks.append(f"# {part.title}")

        for blk in part.preamble_blocks:
            chunks.append(blk.text)

        for item in part.items:
            if isinstance(item, Block):
                chunks.append(item.text)
            elif isinstance(item, Group):
                chunks.append(_render_group(item, part, from_olm=from_olm))
            else:
                chunks.append(_render_question(item, from_olm=from_olm))

    if not chunks:
        return ""
    return "\n\n".join(chunks) + "\n"


def _render_group(group: Group, part: Part, *, from_olm: bool) -> str:
    if from_olm and group.is_unchanged() and group._raw_source is not None:
        return group._raw_source

    use_fix = group.kind == "div_fix" or (
        group.kind == "part_passage" and looks_like_gap_fill(part.title, group.shared_blocks)
    )
    chunks: list[str] = [_DIV_FIX_TAG if use_fix else _DIV_TAG]
    for blk in group.shared_blocks:
        chunks.append(blk.text)
    for q in group.questions:
        chunks.append(_render_question(q, from_olm=from_olm))
    chunks.append(_ONE_TAG)
    return "\n\n".join(chunks)


def _render_question(question: Question, *, from_olm: bool) -> str:
    if from_olm and question.is_unchanged() and question._raw_source is not None:
        return question._raw_source

    heading = render_question_heading_text(
        question.label_word,
        question.number,
        colon=False,
        tf_tag=(question.kind == "true_false"),
    )
    if question.stem:
        heading = f"{heading} {question.stem}"
    chunks: list[str] = [heading]

    for blk in question.body_blocks:
        chunks.append(blk.text)

    if question.kind == "short_answer":
        chunks.append(f"**Trả lời:** [[{'||'.join(question.short_answers)}]]")
    else:
        for opt in question.options:
            if from_olm and opt.is_unchanged() and opt._raw_source is not None:
                chunks.append(opt._raw_source)
                continue
            lbl = opt.label.upper()
            prefix = f"**[{lbl}]{{.underline}}.**" if opt.is_correct else f"**{lbl}.**"
            chunks.append(f"{prefix} {opt.text}" if opt.text else prefix)

    if question.solution is not None:
        chunks.append(_render_solution(question.solution, from_olm=from_olm))

    for blk in question.trailing_blocks:
        chunks.append(blk.text)

    return "\n\n".join(chunks)


def _render_solution(solution: Solution, *, from_olm: bool) -> str:
    if from_olm and solution.is_unchanged() and solution._raw_source is not None:
        return solution._raw_source

    chunks: list[str] = ["**[HDG] Giải thích:**"]
    if solution.summary_blocks:
        chunks.append("**Tóm tắt:**")
        for blk in solution.summary_blocks:
            chunks.append(blk.text)
    for blk in solution.blocks:
        chunks.append(blk.text)
    for blk in solution.equivalent_blocks:
        chunks.append(blk.text if from_olm else restyle_equivalent_label(blk.text, bold=True))
    return "\n\n".join(chunks)
