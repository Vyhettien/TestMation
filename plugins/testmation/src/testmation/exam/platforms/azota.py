"""Azota platform Markdown reader and writer."""

from __future__ import annotations

import re
from dataclasses import dataclass

from testmation.i18n import message
from testmation.exam.model import (
    Block,
    Exam,
    Group,
    Option,
    Part,
    Question,
    Solution,
    int_to_roman,
    is_short_answer_part_title,
    is_true_false_part_title,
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
_AZOTA_GROUP_HEADING_RE = re.compile(r"^#\s+((?:Câu hỏi chùm|Nhóm)\s+.+?)\s*$")
_PHAN_HEADING_RE = re.compile(
    r"^#\s+PHẦN\s+([0-9]+|[IVXLCDM]+)(?=\s*[:.]|\s|$)\s*(?:[:.])?\s*(.*?)\s*$", re.IGNORECASE
)
_PART_HEADING_RE = re.compile(
    r"^#\s+PART\s+([0-9]+|[IVXLCDM]+)(?=\s*[:.]|\s|$)\s*(?:[:.])?\s*(.*?)\s*$", re.IGNORECASE
)

# OLM group tags forbidden on Azota
_OLM_GROUP_TAG_RE = re.compile(r"^\*\*\[(DIV(?:\]\[FIX)?|ONE)\]\*\*$")
_DEFECT_LINE_RE = re.compile(r"^\*\*\[?\?\?\?\]?\*\*$")

# Heading 2 patterns
_Q_CAU_COLON_RE = re.compile(r"^##\s+\*\*Câu\s+(\d+):(?:\s+(\[TF\]))?\*\*(?:\s+(.*))?$")
_Q_CAU_DOT_RE = re.compile(r"^##\s+\*\*Câu\s+(\d+)\.(?:\s+(\[TF\]))?\*\*(?:\s+(.*))?$")
_Q_QUESTION_RE = re.compile(r"^##\s+\*\*Question\s+(\d+)([.:])(?:\s+(\[TF\]))?\*\*(?:\s+(.*))?$")
_Q_UNBOLDED_RE = re.compile(r"^##\s+(Câu|Question)\s+(\d+)([.:])(?:\s+(\[TF\]))?(?:\s+(.*))?$")
_Q_HSA_RAW_RE = re.compile(r"^##\s+(?:\*\*)?Câu hỏi\s+(\d+)(?:[.:])?(?:\*\*)?(?:\s+(.*))?$")

# Option patterns
_OPT_AZOTA_STAR_VALID_RE = re.compile(r"^\\\*\*\*([A-Za-z][.)])\*\*(.*)$")
_OPT_AZOTA_PLAIN_RE = re.compile(r"^\*\*([A-Za-z][.)])\*\*(.*)$")
_OPT_AZOTA_HTML_STAR_RE = re.compile(r"^\*<b>([A-Za-z][.)])</b>(.*)$")
_OPT_AZOTA_UNESCAPED_STAR_RE = re.compile(r"^(?:\*{1,3})([A-Za-z][.)])(?:\*\*)?(.*)$")
_OPT_OLM_CORRECT_RE = re.compile(r"^\*\*\[([A-Za-z])(\.?)\]\{\.underline\}(\.?)\*\*(.*)$")
_OPT_HTML_UNDERLINE_RE = re.compile(r"^(?:\*\*)?<u>([A-Za-z])(\.?)</u>(\.?)(?:\*\*)?(.*)$")
# HSA source option labels are uppercase (A)..(D) (HSA-01). Lowercase (a), (b), (c) label the
# sentences of an arrangement question, which both templates allow as body text.
_OPT_HSA_RAW_RE = re.compile(r"^\(([A-D])\)\s+(.*)$")
_ARRANGEMENT_TF_LIKE_RE = re.compile(r"^([a-z]\))\s+.*$")

# Solution & answer patterns
_LOI_GIAI_RE = re.compile(r"^\*\*Lời giải\*\*$")
_GIAI_THICH_RE = re.compile(r"^\*\*Giải thích:\*\*(?:\s*(.*))?$")
_SUMMARY_HEADING_RE = re.compile(r"^\*\*Tóm tắt:\*\*(?:\s*(.*))?$")
_DAP_AN_PLAIN_RE = re.compile(r"^Đáp án:(.*)$")
_DAP_AN_BOLDED_RE = re.compile(r"^\*\*Đáp án:(.*?)\*\*$")
_OLM_SHORT_ANS_RE = re.compile(r"^\*\*Trả lời:\*\*\s*(.*)$")
_OLM_HDG_RE = re.compile(r"^\*\*\[HDG\]\s*Giải thích:\*\*(?:\s*(.*))?$")

# Lines that only make sense inside a question; outside one they are misplaced.
_QUESTION_ONLY_LINE_RES: tuple[re.Pattern[str], ...] = (
    _LOI_GIAI_RE,
    _GIAI_THICH_RE,
    _DAP_AN_PLAIN_RE,
    _OPT_AZOTA_STAR_VALID_RE,
    _OPT_AZOTA_PLAIN_RE,
    _OLM_HDG_RE,
    _OLM_SHORT_ANS_RE,
)


def read(text: str) -> ReadResult:
    """Parse an Azota `.md` document into a `model.Exam` and collect all syntax problems."""
    normalized = normalize_newlines(text)
    raw_blocks, _trailing, problems = tokenize_blocks(normalized)

    exam = Exam(source_platform="azota")
    if not raw_blocks:
        problems.append(
            Problem(line=1, key="empty_exam", message=message("platforms.problem.empty_exam"))
        )
        exam.capture_source(normalized)
        return ReadResult(exam=exam, problems=problems)

    seen_group_names: set[str] = set()

    current_part: Part | None = None
    part_start_idx: int | None = None

    current_group: Group | None = None
    group_start_idx: int | None = None

    current_q: Question | None = None
    q_start_idx: int | None = None
    q_has_star_answer = False
    q_has_line_answer = False
    # After a `**[???]**` marker inside a group, blocks belong to the question's trailing blocks.
    q_in_trailing = False
    # Set once a question has an option or statement: only the solution may follow.
    q_answer_started = False
    exam_mcq_style: int | None = None

    in_solution = False
    saw_loi_giai = False
    sol_start_idx: int | None = None
    sol_section = "explanation"  # "summary", "explanation", "equivalent"
    sol_candidate: Solution | None = None
    # The `Đáp án:` answer line stands directly below `**Lời giải**`, before `**Tóm tắt:**` and
    # `**Giải thích:**` (azota/platform.md 3.1, 3.3, 4). Further down the solution a paragraph
    # that starts with `Đáp án:` is explanation prose, for example `Đáp án: 43. Cạm bẫy: …`.
    sol_answer_slot = False

    def _ensure_part(blk_idx: int, blk: RawBlock) -> Part:
        nonlocal current_part, part_start_idx
        if current_part is None:
            current_part = Part(kind="phan", has_heading=False, line=blk.line)
            part_start_idx = blk_idx
        return current_part

    def _finalize_solution(end_idx: int) -> None:
        nonlocal in_solution, saw_loi_giai, sol_start_idx, sol_section, sol_candidate, sol_answer_slot
        sol_answer_slot = False
        if current_q is not None and sol_candidate is not None:
            if (
                sol_candidate.summary_blocks
                or sol_candidate.blocks
                or sol_candidate.equivalent_blocks
            ):
                if sol_start_idx is not None and end_idx >= sol_start_idx:
                    sol_candidate.capture_source(reconstruct_raw(raw_blocks[sol_start_idx : end_idx + 1]))
                current_q.solution = sol_candidate
            else:
                current_q.solution = None
        in_solution = False
        saw_loi_giai = False
        sol_start_idx = None
        sol_section = "explanation"
        sol_candidate = None

    def _record_answer_style(q: Question) -> None:
        # The whole exam uses one answer style (AZO-02); True/False statements use `\***a)**`
        # in both styles, so only multiple-choice questions decide it.
        nonlocal exam_mcq_style
        if q.kind != "mcq" or not q.options or q_has_star_answer == q_has_line_answer:
            return
        style = 2 if q_has_star_answer else 1
        q._source_answer_style = style
        if exam_mcq_style is None:
            exam_mcq_style = style
        elif style != exam_mcq_style:
            problems.append(
                Problem(
                    line=q.line,
                    key="azota_mixed_answer_styles",
                    message=message("platforms.problem.azota_mixed_answer_styles", number=q.number),
                )
            )

    def _finalize_question(end_idx: int) -> None:
        nonlocal current_q, q_start_idx, q_has_star_answer, q_has_line_answer, q_in_trailing, q_answer_started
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
                if correct_count == 0 and not q_has_line_answer:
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
        elif q.kind != "short_answer" and not q_has_line_answer:
            problems.append(
                Problem(
                    line=q.line,
                    key="question_missing_content",
                    message=message("platforms.problem.question_missing_content", number=q.number),
                )
            )
        elif q.kind == "short_answer" and not q_has_line_answer and not q.short_answers:
            problems.append(
                Problem(
                    line=q.line,
                    key="short_answer_missing",
                    message=message("platforms.problem.short_answer_missing", number=q.number),
                )
            )

        _record_answer_style(q)

        if q_start_idx is not None and end_idx >= q_start_idx:
            q.capture_source(reconstruct_raw(raw_blocks[q_start_idx : end_idx + 1]))

        if current_group is not None:
            current_group.questions.append(q)
        elif current_part is not None:
            current_part.items.append(q)

        current_q = None
        q_start_idx = None
        q_has_star_answer = False
        q_has_line_answer = False
        q_in_trailing = False
        q_answer_started = False

    def _finalize_group(end_idx: int) -> None:
        nonlocal current_group, group_start_idx
        if current_group is None:
            return
        _finalize_question(end_idx)
        grp = current_group
        if not grp.questions:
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
            _finalize_group(end_idx)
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

        # OLM group tags forbidden on Azota
        olm_grp = _OLM_GROUP_TAG_RE.match(txt.rstrip())
        if olm_grp:
            problems.append(
                Problem(
                    line=blk.line,
                    key="olm_group_in_azota",
                    message=message("platforms.problem.olm_group_in_azota", tag=txt),
                )
            )
            continue

        # Heading 1
        if blk.kind == "heading1":
            az_grp = _AZOTA_GROUP_HEADING_RE.match(txt)
            if az_grp:
                _ensure_part(idx, blk)
                if current_group is not None:
                    _finalize_group(idx - 1)
                else:
                    _finalize_question(idx - 1)
                group_title = az_grp.group(1).strip()
                problems.extend(html_problems(group_title, blk.line))
                key_name = group_title.casefold()
                if key_name in seen_group_names:
                    problems.append(
                        Problem(
                            line=blk.line,
                            key="duplicate_group_name",
                            message=message("platforms.problem.duplicate_group_name", name=group_title),
                        )
                    )
                seen_group_names.add(key_name)
                current_group = Group(kind="azota_group", title=group_title, line=blk.line)
                group_start_idx = idx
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

        # Defect marker **[???]**. An Azota group runs to the next Heading 1, so inside a group the
        # marker follows the current question (after its solution) and the group stays open.
        if _DEFECT_LINE_RE.match(txt.rstrip()) and current_part is not None:
            if current_group is not None and current_q is not None:
                _finalize_solution(idx - 1)
                q_in_trailing = True
                current_q.trailing_blocks.append(raw_block_to_model(blk))
                continue
            if current_group is None:
                _finalize_question(idx - 1)
                current_part.items.append(raw_block_to_model(blk))
                continue

        if current_q is not None and q_in_trailing and blk.kind != "heading2":
            problems.extend(block_html_problems(blk))
            current_q.trailing_blocks.append(raw_block_to_model(blk))
            continue

        # Heading 2 (Question)
        if blk.kind == "heading2":
            part = _ensure_part(idx, blk)
            # In an English # PART, stimulus blocks before the first question form an implicit part_passage group.
            if (
                part.kind == "part"
                and current_group is None
                and not part.items
                and part.preamble_blocks
            ):
                current_group = Group(
                    kind="part_passage",
                    shared_blocks=list(part.preamble_blocks),
                    line=part.preamble_blocks[0].line,
                )
                part.preamble_blocks.clear()
                group_start_idx = (part_start_idx + 1) if part_start_idx is not None else idx

            _finalize_question(idx - 1)

            q_colon = _Q_CAU_COLON_RE.match(txt)
            q_dot = _Q_CAU_DOT_RE.match(txt)
            q_eng = _Q_QUESTION_RE.match(txt)
            q_unbold = _Q_UNBOLDED_RE.match(txt)
            q_hsa = _Q_HSA_RAW_RE.match(txt)

            label_word = "Câu"
            number = len(exam.all_questions()) + len(part.questions) + 1
            has_tf_tag = False
            stem = ""

            if q_colon:
                label_word = "Câu"
                number = int(q_colon.group(1))
                has_tf_tag = q_colon.group(2) is not None
                stem = (q_colon.group(3) or "").strip()
            elif q_dot:
                label_word = "Câu"
                number = int(q_dot.group(1))
                has_tf_tag = q_dot.group(2) is not None
                stem = (q_dot.group(3) or "").strip()
                problems.append(
                    Problem(
                        line=blk.line,
                        key="azota_question_missing_colon",
                        message=message("platforms.problem.azota_question_missing_colon", number=number),
                    )
                )
            elif q_eng:
                label_word = "Question"
                number = int(q_eng.group(1))
                has_tf_tag = q_eng.group(3) is not None
                stem = (q_eng.group(4) or "").strip()
                # The English label keeps the period on Azota (azota/platform.md 2): `Question 1.`.
                if q_eng.group(2) == ":":
                    problems.append(
                        Problem(
                            line=blk.line,
                            key="azota_question_colon_english",
                            message=message("platforms.problem.azota_question_colon_english", number=number),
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

            if has_tf_tag:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="olm_tf_tag_in_azota",
                        message=message("platforms.problem.olm_tf_tag_in_azota", number=number),
                    )
                )

            part_is_tf = is_true_false_part_title(part.title)
            q_kind = "true_false" if (has_tf_tag or part_is_tf) else "mcq"
            if is_short_answer_part_title(part.title):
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
            q_has_star_answer = False
            q_has_line_answer = False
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

        # Solution & answer lines
        if _LOI_GIAI_RE.match(txt):
            if not in_solution:
                in_solution = True
                sol_start_idx = idx
                sol_candidate = Solution(line=blk.line)
                sol_section = "explanation"
            saw_loi_giai = True
            sol_answer_slot = True
            continue

        dap_an_bold = _DAP_AN_BOLDED_RE.match(txt)
        dap_an_plain = _DAP_AN_PLAIN_RE.match(txt)
        # Outside a solution the line stands in place of the missing `**Lời giải**` block.
        if (dap_an_bold or dap_an_plain) and (sol_answer_slot or not in_solution):
            if not in_solution:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="azota_missing_loi_giai",
                        message=message("platforms.problem.azota_missing_loi_giai"),
                    )
                )
                in_solution = True
                sol_start_idx = idx
                sol_candidate = Solution(line=blk.line)
                sol_section = "explanation"
                sol_answer_slot = True
            elif not saw_loi_giai:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="azota_missing_loi_giai",
                        message=message("platforms.problem.azota_missing_loi_giai"),
                    )
                )

            if dap_an_bold:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="azota_answer_bolded",
                        message=message("platforms.problem.azota_answer_bolded"),
                    )
                )
                raw_val = dap_an_bold.group(1).strip()
            else:
                assert dap_an_plain is not None
                raw_val = dap_an_plain.group(1).strip()

            _apply_azota_answer_line(
                blk.line,
                raw_val,
                current_q,
                has_star_answer=q_has_star_answer,
                problems=problems,
            )
            q_has_line_answer = True
            continue
        sol_answer_slot = False

        sum_match = _SUMMARY_HEADING_RE.match(txt)
        if sum_match:
            if not in_solution:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="azota_missing_loi_giai",
                        message=message("platforms.problem.azota_missing_loi_giai"),
                    )
                )
                in_solution = True
                sol_start_idx = idx
                sol_candidate = Solution(line=blk.line)
            assert sol_candidate is not None
            sol_section = "summary"
            inline_sum = (sum_match.group(1) or "").strip()
            problems.extend(html_problems(inline_sum, blk.line))
            if inline_sum:
                sol_candidate.summary_blocks.append(Block(kind="paragraph", text=inline_sum, line=blk.line))
            continue

        giai_thich_match = _GIAI_THICH_RE.match(txt)
        if giai_thich_match:
            if not in_solution:
                problems.append(
                    Problem(
                        line=blk.line,
                        key="azota_missing_loi_giai",
                        message=message("platforms.problem.azota_missing_loi_giai"),
                    )
                )
                in_solution = True
                sol_start_idx = idx
                sol_candidate = Solution(line=blk.line)
            assert sol_candidate is not None
            sol_section = "explanation"
            inline_exp = (giai_thich_match.group(1) or "").strip()
            problems.extend(html_problems(inline_exp, blk.line))
            if inline_exp:
                sol_candidate.blocks.append(Block(kind="paragraph", text=inline_exp, line=blk.line))
            continue

        hdg_match = _OLM_HDG_RE.match(txt)
        if hdg_match:
            problems.append(
                Problem(
                    line=blk.line,
                    key="olm_syntax_in_azota",
                    message=message("platforms.problem.olm_syntax_in_azota", snippet="**[HDG] Giải thích:**"),
                )
            )
            if not in_solution:
                in_solution = True
                sol_start_idx = idx
                sol_candidate = Solution(line=blk.line)
            sol_section = "explanation"
            inline_hdg = (hdg_match.group(1) or "").strip()
            problems.extend(html_problems(inline_hdg, blk.line))
            if inline_hdg and sol_candidate is not None:
                sol_candidate.blocks.append(Block(kind="paragraph", text=inline_hdg, line=blk.line))
            continue

        if in_solution and sol_candidate is not None:
            if blk.kind != "code":
                for html_line, tag in find_raw_html_tags(txt, blk.line):
                    problems.append(
                        Problem(
                            line=html_line,
                            key="raw_html_tag",
                            message=message("platforms.problem.raw_html_tag", tag=tag),
                        )
                    )
            if EQUIVALENT_HEADING_RE.match(txt):
                sol_section = "equivalent"
            model_blk = raw_block_to_model(blk)
            if sol_section == "summary":
                sol_candidate.summary_blocks.append(model_blk)
            elif sol_section == "equivalent":
                sol_candidate.equivalent_blocks.append(model_blk)
            else:
                sol_candidate.blocks.append(model_blk)
            continue

        # OLM short answer in Azota
        olm_short = _OLM_SHORT_ANS_RE.match(txt)
        if olm_short:
            problems.append(
                Problem(
                    line=blk.line,
                    key="olm_syntax_in_azota",
                    message=message("platforms.problem.olm_syntax_in_azota", snippet="**Trả lời:**"),
                )
            )
            current_q.kind = "short_answer"
            q_answer_started = True
            payload = olm_short.group(1).strip()
            problems.extend(html_problems(payload, blk.line))
            if payload.startswith("[[") and payload.endswith("]]"):
                inner = payload[2:-2]
                current_q.short_answers.extend(p.strip() for p in inner.split("||") if p.strip())
            elif payload:
                current_q.short_answers.append(payload)
            continue

        # Options / statements
        opt_result = _parse_azota_option(blk, current_q, problems)
        if opt_result is not None:
            opt_obj, used_star = opt_result
            problems.extend(html_problems(opt_obj.text, blk.line))
            if used_star:
                q_has_star_answer = True
                if q_has_line_answer:
                    problems.append(
                        Problem(
                            line=current_q.line,
                            key="azota_mixed_answer_styles",
                            message=message("platforms.problem.azota_mixed_answer_styles", number=current_q.number),
                        )
                    )
            if opt_obj.label.endswith(")"):
                current_q.kind = "true_false"
                opt_obj.label = opt_obj.label[:-1]
            else:
                opt_obj.label = opt_obj.label[:-1]
                if current_q.kind == "true_false":
                    problems.append(
                        Problem(
                            line=blk.line,
                            key="azota_tf_uppercase_option",
                            message=message("platforms.problem.azota_tf_uppercase_option", label=f"{opt_obj.label}."),
                        )
                    )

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

        # Plain unbolded `a)...` inside an arrangement/MCQ body (AZO-05)
        arr_match = _ARRANGEMENT_TF_LIKE_RE.match(txt)
        if arr_match and current_q.kind != "true_false" and not current_q.options:
            problems.append(
                Problem(
                    line=blk.line,
                    key="arrangement_uses_tf_label",
                    message=message("platforms.problem.arrangement_uses_tf_label", label=arr_match.group(1)),
                )
            )

        # After the options a writer would move this block above them, so it must follow
        # `**Lời giải**`.
        if q_answer_started:
            problems.append(
                Problem(
                    line=blk.line,
                    key="content_after_options",
                    message=message("platforms.problem.content_after_options", heading="**Lời giải**"),
                )
            )
        problems.extend(block_html_problems(blk))
        current_q.body_blocks.append(raw_block_to_model(blk))

    if current_part is not None:
        _finalize_part(len(raw_blocks) - 1)

    if not exam.all_questions() and not any(p.key == "empty_exam" for p in problems):
        problems.append(
            Problem(line=1, key="empty_exam", message=message("platforms.problem.empty_exam"))
        )

    exam.capture_source(normalized)
    return ReadResult(exam=exam, problems=problems)


def _apply_azota_answer_line(
    line_no: int,
    raw_val: str,
    question: Question,
    *,
    has_star_answer: bool,
    problems: list[Problem],
) -> None:
    if not raw_val:
        problems.append(
            Problem(
                line=line_no,
                key="azota_answer_empty",
                message=message("platforms.problem.azota_answer_empty"),
            )
        )
        return

    if question.kind == "true_false":
        problems.append(
            Problem(
                line=line_no,
                key="azota_tf_has_answer_line",
                message=message("platforms.problem.azota_tf_has_answer_line"),
            )
        )
        return

    if question.options:
        if has_star_answer:
            problems.append(
                Problem(
                    line=question.line,
                    key="azota_mixed_answer_styles",
                    message=message("platforms.problem.azota_mixed_answer_styles", number=question.number),
                )
            )
        letter = raw_val.upper()
        matched = [opt for opt in question.options if opt.label.upper() == letter]
        if matched and len(letter) == 1 and letter.isalpha():
            matched[0].is_correct = True
        else:
            problems.append(
                Problem(
                    line=line_no,
                    key="azota_invalid_answer_letter",
                    message=message("platforms.problem.azota_invalid_answer_letter", value=raw_val),
                )
            )
        return

    question.kind = "short_answer"
    if "||" in raw_val:
        problems.append(
            Problem(
                line=line_no,
                key="azota_short_answer_double_pipe",
                message=message("platforms.problem.azota_short_answer_double_pipe"),
            )
        )
        question.short_answers.extend(part.strip() for part in raw_val.split("||") if part.strip())
    else:
        question.short_answers.extend(part.strip() for part in raw_val.split("|") if part.strip())


def _parse_azota_option(
    blk: RawBlock,
    question: Question,
    problems: list[Problem],
) -> tuple[Option, bool] | None:
    txt = blk.text

    m = _OPT_AZOTA_STAR_VALID_RE.match(txt)
    if m:
        raw_lbl, rest = m.group(1), m.group(2)
        if rest and not rest.startswith(" "):
            problems.append(
                Problem(
                    line=blk.line,
                    key="option_missing_space",
                    message=message("platforms.problem.option_missing_space", label=f"\\***{raw_lbl}**"),
                )
            )
        return Option(label=raw_lbl, text=strip_single_leading_space(rest), is_correct=True, line=blk.line), True

    m = _OPT_AZOTA_PLAIN_RE.match(txt)
    if m:
        raw_lbl, rest = m.group(1), m.group(2)
        if rest and not rest.startswith(" "):
            problems.append(
                Problem(
                    line=blk.line,
                    key="option_missing_space",
                    message=message("platforms.problem.option_missing_space", label=f"**{raw_lbl}**"),
                )
            )
        return Option(label=raw_lbl, text=strip_single_leading_space(rest), is_correct=False, line=blk.line), False

    m = _OPT_AZOTA_HTML_STAR_RE.match(txt)
    if m:
        raw_lbl, rest = m.group(1), m.group(2)
        problems.append(
            Problem(
                line=blk.line,
                key="azota_html_star_label",
                message=message("platforms.problem.azota_html_star_label", label=raw_lbl),
            )
        )
        return Option(label=raw_lbl, text=strip_single_leading_space(rest), is_correct=True, line=blk.line), True

    m = _OPT_AZOTA_UNESCAPED_STAR_RE.match(txt)
    if m:
        raw_lbl, rest = m.group(1), m.group(2)
        problems.append(
            Problem(
                line=blk.line,
                key="azota_unescaped_star_label",
                message=message("platforms.problem.azota_unescaped_star_label", label=raw_lbl),
            )
        )
        return Option(label=raw_lbl, text=strip_single_leading_space(rest), is_correct=True, line=blk.line), True

    m = _OPT_OLM_CORRECT_RE.match(txt)
    if m:
        letter, rest = m.group(1), m.group(4)
        problems.append(
            Problem(
                line=blk.line,
                key="olm_syntax_in_azota",
                message=message("platforms.problem.olm_syntax_in_azota", snippet=txt.split(" ", 1)[0]),
            )
        )
        return Option(label=f"{letter}.", text=strip_single_leading_space(rest), is_correct=True, line=blk.line), False

    m = _OPT_HTML_UNDERLINE_RE.match(txt)
    if m:
        letter, rest = m.group(1), m.group(4)
        problems.append(
            Problem(
                line=blk.line,
                key="olm_syntax_in_azota",
                message=message("platforms.problem.olm_syntax_in_azota", snippet=f"<u>{letter}</u>"),
            )
        )
        return Option(label=f"{letter}.", text=strip_single_leading_space(rest), is_correct=True, line=blk.line), False

    m = _OPT_HSA_RAW_RE.match(txt)
    if m:
        letter, rest = m.group(1), m.group(2)
        problems.append(
            Problem(
                line=blk.line,
                key="hsa_raw_option_label",
                message=message("platforms.problem.hsa_raw_option_label", label=f"({letter})"),
            )
        )
        return Option(label=f"{letter}.", text=rest, is_correct=False, line=blk.line), False

    return None


def write(
    exam: Exam,
    *,
    numbering: str | None = None,
    groups: str | None = None,
    answer_style: int | None = None,
) -> str:
    """Serialize `exam` to Azota Markdown, preserving untouched source text verbatim.

    `answer_style` None keeps the style each Azota question was written in; questions without
    one (new questions, or an exam from another platform) use the exam's style, else Cách 1.
    """
    if (
        exam.source_platform == "azota"
        and numbering is None
        and groups is None
        and exam.is_unchanged()
        and all(_keeps_source_style(q, answer_style) for q in exam.all_questions())
    ):
        assert exam._raw_source is not None
        return exam._raw_source

    default_style = answer_style if answer_style is not None else _exam_source_style(exam)
    eff_numbering = numbering if numbering is not None else ("platform" if exam.source_platform != "azota" else None)
    eff_groups = groups if groups is not None else ("platform" if exam.source_platform != "azota" else None)

    target = (
        prepare_exam_for_write(exam, "azota", numbering=eff_numbering, groups=eff_groups)
        if (eff_numbering is not None or eff_groups is not None)
        else exam
    )
    style = _StyleChoice(forced=answer_style, default=default_style)
    from_azota = target.source_platform == "azota"
    roman_parts = _use_roman_part_numbers(target)

    chunks: list[str] = []
    for blk in target.preamble_blocks:
        chunks.append(blk.text)

    group_counter = 0
    seen_group_titles: set[str] = set()

    for part in target.parts:
        if (
            from_azota
            and part.is_unchanged()
            and part._raw_source is not None
            and all(_keeps_source_style(q, answer_style) for q in part.questions)
        ):
            chunks.append(part._raw_source)
            for grp in part.groups:
                if grp.title:
                    seen_group_titles.add(grp.title.casefold())
            continue

        if part.has_heading:
            if part.kind == "part" and part.number is not None:
                chunks.append(f"# PART {part.number}: {part.title}" if part.title else f"# PART {part.number}")
            elif part.number is not None:
                num_str = _part_number_text(part, from_azota=from_azota, roman_parts=roman_parts)
                chunks.append(f"# PHẦN {num_str}: {part.title}" if part.title else f"# PHẦN {num_str}")
            elif part.title:
                chunks.append(f"# {part.title}")

        for blk in part.preamble_blocks:
            chunks.append(blk.text)

        for item in part.items:
            if isinstance(item, Block):
                chunks.append(item.text)
            elif isinstance(item, Group):
                if item.kind == "part_passage" or part.kind == "part":
                    for blk in item.shared_blocks:
                        chunks.append(blk.text)
                    for q in item.questions:
                        chunks.append(_render_question(q, from_azota=from_azota, style=style))
                else:
                    group_counter += 1
                    group_title = item.title
                    if not group_title or group_title.casefold() in seen_group_titles or item.kind != "azota_group":
                        while True:
                            candidate = f"Câu hỏi chùm {group_counter}."
                            if candidate.casefold() not in seen_group_titles:
                                group_title = candidate
                                break
                            group_counter += 1
                    seen_group_titles.add(group_title.casefold())
                    chunks.append(
                        _render_group(
                            item,
                            group_title=group_title,
                            from_azota=from_azota,
                            style=style,
                        )
                    )
            else:
                chunks.append(_render_question(item, from_azota=from_azota, style=style))

    if not chunks:
        return ""
    return "\n\n".join(chunks) + "\n"


@dataclass(frozen=True)
class _StyleChoice:
    """The answer style asked for (`forced`), or the fallback for questions that have none."""

    forced: int | None
    default: int

    def for_question(self, question: Question) -> int:
        if self.forced is not None:
            return self.forced
        return question._source_answer_style or self.default


def _keeps_source_style(question: Question, answer_style: int | None) -> bool:
    """True when writing `question` with `answer_style` needs no change to its answer marks."""
    if answer_style is None or question.kind != "mcq" or question._source_answer_style is None:
        return True
    return question._source_answer_style == answer_style


def _exam_source_style(exam: Exam) -> int:
    for question in exam.all_questions():
        if question._source_answer_style is not None:
            return question._source_answer_style
    return 1


def _use_roman_part_numbers(exam: Exam) -> bool:
    # Mixed (GDPT 2025) parts are named after their question type ("TRẮC NGHIỆM...") and take Roman
    # numerals on Azota; HSA and V-ACT parts are named after a subject and keep 1, 2, 3.
    return any(
        part.kind == "phan" and "trắc nghiệm" in part.title.casefold() for part in exam.parts
    )


def _part_number_text(part: Part, *, from_azota: bool, roman_parts: bool) -> str:
    assert part.number is not None
    use_roman = part.number_is_roman if from_azota else roman_parts
    if use_roman and 1 <= part.number <= 3999:
        return int_to_roman(part.number)
    return str(part.number)


def _render_group(
    group: Group,
    *,
    group_title: str,
    from_azota: bool,
    style: _StyleChoice,
) -> str:
    if (
        from_azota
        and group.is_unchanged()
        and group._raw_source is not None
        and all(_keeps_source_style(q, style.forced) for q in group.questions)
    ):
        return group._raw_source

    chunks: list[str] = [f"# {group_title}"]
    for blk in group.shared_blocks:
        chunks.append(blk.text)
    for q in group.questions:
        chunks.append(_render_question(q, from_azota=from_azota, style=style))
    return "\n\n".join(chunks)


def _render_question(question: Question, *, from_azota: bool, style: _StyleChoice) -> str:
    if (
        from_azota
        and question.is_unchanged()
        and question._raw_source is not None
        and _keeps_source_style(question, style.forced)
    ):
        return question._raw_source

    answer_style = style.for_question(question)
    use_colon = question.label_word != "Question"
    heading = render_question_heading_text(
        question.label_word,
        question.number,
        colon=use_colon,
        tf_tag=False,
    )
    if question.stem:
        heading = f"{heading} {question.stem}"
    chunks: list[str] = [heading]

    for blk in question.body_blocks:
        chunks.append(blk.text)

    correct_letter: str | None = None
    if question.kind == "true_false":
        for opt in question.options:
            lbl = opt.label.lower()
            prefix = f"\\***{lbl})**" if opt.is_correct else f"**{lbl})**"
            chunks.append(f"{prefix} {opt.text}" if opt.text else prefix)
    elif question.kind == "mcq":
        for opt in question.options:
            lbl = opt.label.upper()
            if opt.is_correct and correct_letter is None:
                correct_letter = lbl
            if answer_style == 2 and opt.is_correct:
                prefix = f"\\***{lbl}.**"
            else:
                prefix = f"**{lbl}.**"
            chunks.append(f"{prefix} {opt.text}" if opt.text else prefix)

    chunks.append(
        _render_solution(
            question,
            correct_letter=correct_letter,
            answer_style=answer_style,
            from_azota=from_azota,
        )
    )
    for blk in question.trailing_blocks:
        chunks.append(blk.text)

    return "\n\n".join(chunks)


def _can_reuse_solution_raw(question: Question, *, answer_style: int, from_azota: bool) -> bool:
    # On Azota the `Đáp án:` line sits inside the solution text, so the raw text is reusable
    # only while the answer and the answer style are the ones the source was written with.
    sol = question.solution
    if not from_azota or sol is None or sol._raw_source is None or not sol.is_unchanged():
        return False
    if not question.answer_unchanged():
        return False
    return question.kind != "mcq" or question._source_answer_style == answer_style


def _render_solution(
    question: Question,
    *,
    correct_letter: str | None,
    answer_style: int,
    from_azota: bool,
) -> str:
    sol = question.solution
    if _can_reuse_solution_raw(question, answer_style=answer_style, from_azota=from_azota):
        assert sol is not None and sol._raw_source is not None
        return sol._raw_source

    # Every Azota question carries `**Lời giải**`, even with no answer line or explanation.
    chunks: list[str] = ["**Lời giải**"]
    if question.kind == "short_answer":
        chunks.append(f"Đáp án: {' | '.join(question.short_answers)}")
    elif question.kind == "mcq" and answer_style == 1 and correct_letter is not None:
        chunks.append(f"Đáp án: {correct_letter}")

    if sol is not None:
        if sol.summary_blocks:
            chunks.append("**Tóm tắt:**")
            for blk in sol.summary_blocks:
                chunks.append(blk.text)
        if sol.blocks:
            chunks.append("**Giải thích:**")
            for blk in sol.blocks:
                chunks.append(blk.text)
        for blk in sol.equivalent_blocks:
            chunks.append(blk.text if from_azota else restyle_equivalent_label(blk.text, bold=True))

    return "\n\n".join(chunks)
