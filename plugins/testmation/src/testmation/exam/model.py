"""Platform-neutral exam structure and source-preservation snapshots."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

QuestionKind = Literal["mcq", "true_false", "short_answer"]
PartKind = Literal["phan", "part"]
GroupKind = Literal["div", "div_fix", "azota_group", "part_passage"]
BlockKind = Literal["paragraph", "image", "table", "code", "math", "styled", "defect"]

_ROMAN_PAIRS: tuple[tuple[int, str], ...] = (
    (1000, "M"),
    (900, "CM"),
    (500, "D"),
    (400, "CD"),
    (100, "C"),
    (90, "XC"),
    (50, "L"),
    (40, "XL"),
    (10, "X"),
    (9, "IX"),
    (5, "V"),
    (4, "IV"),
    (1, "I"),
)
_ROMAN_VALUES: dict[str, int] = {
    "I": 1,
    "V": 5,
    "X": 10,
    "L": 50,
    "C": 100,
    "D": 500,
    "M": 1000,
}


def int_to_roman(value: int) -> str:
    """Convert a positive integer (1..3999) to an uppercase Roman numeral."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 1 or value > 3999:
        raise ValueError(f"Roman numeral requires integer in 1..3999, got {value!r}")
    remaining = value
    out: list[str] = []
    for arabic, symbol in _ROMAN_PAIRS:
        while remaining >= arabic:
            out.append(symbol)
            remaining -= arabic
    return "".join(out)


def roman_to_int(text: str) -> int | None:
    """Parse a strict canonical Roman numeral; return None if invalid."""
    upper = text.strip().upper()
    if not upper or any(ch not in _ROMAN_VALUES for ch in upper):
        return None
    total = 0
    prev = 0
    for ch in reversed(upper):
        val = _ROMAN_VALUES[ch]
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    if total < 1 or total > 3999 or int_to_roman(total) != upper:
        return None
    return total


def is_true_false_part_title(title: str) -> bool:
    """Return True if a part title describes True/False questions (Đúng – Sai)."""
    folded = title.casefold()
    return "đúng" in folded and "sai" in folded


def is_short_answer_part_title(title: str) -> bool:
    """Return True if a part title describes Short Answer questions (Trả lời ngắn)."""
    folded = title.casefold()
    return "trả lời ngắn" in folded


def looks_like_gap_fill(part_title: str, shared_blocks: list[Block]) -> bool:
    """Return True if an English PART or its passage appears to be a gap-fill exercise."""
    title_folded = part_title.casefold()
    if "numbered blank" in title_folded or "gap" in title_folded or "cloze" in title_folded:
        return True
    for block in shared_blocks:
        if "______" in block.text and "(1)" in block.text:
            return True
    return False


@dataclass
class Block:
    """A single free block (paragraph, image, table, fenced code, math, styled div, defect)."""

    kind: BlockKind
    text: str
    line: int = 0

    def _semantic_snapshot(self) -> tuple[str, str]:
        return (self.kind, self.text)


@dataclass
class Option:
    """A multiple-choice option or True/False statement."""

    label: str
    text: str
    is_correct: bool = False
    line: int = 0
    _raw_source: str | None = field(default=None, repr=False, compare=False)
    _source_snapshot: object = field(default=None, repr=False, compare=False)

    def _semantic_snapshot(self) -> tuple[str, str, bool]:
        return (self.label, self.text, self.is_correct)

    def capture_source(self, raw: str) -> None:
        self._raw_source = raw
        self._source_snapshot = self._semantic_snapshot()

    def is_unchanged(self) -> bool:
        return self._raw_source is not None and self._semantic_snapshot() == self._source_snapshot


@dataclass
class Solution:
    """Explanation / solution block attached to a question."""

    summary_blocks: list[Block] = field(default_factory=list)
    blocks: list[Block] = field(default_factory=list)
    equivalent_blocks: list[Block] = field(default_factory=list)
    line: int = 0
    _raw_source: str | None = field(default=None, repr=False, compare=False)
    _source_snapshot: object = field(default=None, repr=False, compare=False)

    def _semantic_snapshot(self) -> tuple[object, ...]:
        return (
            tuple(b._semantic_snapshot() for b in self.summary_blocks),
            tuple(b._semantic_snapshot() for b in self.blocks),
            tuple(b._semantic_snapshot() for b in self.equivalent_blocks),
        )

    def capture_source(self, raw: str) -> None:
        self._raw_source = raw
        self._source_snapshot = self._semantic_snapshot()

    def is_unchanged(self) -> bool:
        return self._raw_source is not None and self._semantic_snapshot() == self._source_snapshot


@dataclass
class Question:
    """A single exam question (multiple choice, true/false, or short answer)."""

    number: int
    label_word: str = "Câu"
    kind: QuestionKind = "mcq"
    stem: str = ""
    body_blocks: list[Block] = field(default_factory=list)
    options: list[Option] = field(default_factory=list)
    short_answers: list[str] = field(default_factory=list)
    solution: Solution | None = None
    has_tf_tag: bool = False
    trailing_blocks: list[Block] = field(default_factory=list)
    line: int = 0
    _raw_source: str | None = field(default=None, repr=False, compare=False)
    _source_snapshot: object = field(default=None, repr=False, compare=False)
    _source_answer_state: object = field(default=None, repr=False, compare=False)
    # Azota only: 1 when the source marked the MCQ answer with `Đáp án:`, 2 with `\***A.**`.
    _source_answer_style: int | None = field(default=None, repr=False, compare=False)

    def _semantic_snapshot(self) -> tuple[object, ...]:
        return (
            self.number,
            self.label_word,
            self.kind,
            self.stem,
            self.has_tf_tag,
            tuple(b._semantic_snapshot() for b in self.body_blocks),
            tuple(opt._semantic_snapshot() for opt in self.options),
            tuple(self.short_answers),
            self.solution._semantic_snapshot() if self.solution is not None else None,
            tuple(b._semantic_snapshot() for b in self.trailing_blocks),
        )

    def _answer_state(self) -> tuple[object, ...]:
        return (
            self.kind,
            tuple((opt.label.upper(), opt.is_correct) for opt in self.options),
            tuple(self.short_answers),
        )

    def capture_source(self, raw: str) -> None:
        self._raw_source = raw
        self._source_snapshot = self._semantic_snapshot()
        self._source_answer_state = self._answer_state()

    def is_unchanged(self) -> bool:
        return self._raw_source is not None and self._semantic_snapshot() == self._source_snapshot

    def answer_unchanged(self) -> bool:
        """True when the kind, correct options and short answers match the source text."""
        return self._raw_source is not None and self._answer_state() == self._source_answer_state


@dataclass
class Group:
    """A cluster of questions sharing stimulus blocks (passage, context, table, figure)."""

    kind: GroupKind = "div"
    title: str = ""
    shared_blocks: list[Block] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    line: int = 0
    _raw_source: str | None = field(default=None, repr=False, compare=False)
    _source_snapshot: object = field(default=None, repr=False, compare=False)

    def _semantic_snapshot(self) -> tuple[object, ...]:
        return (
            self.kind,
            self.title,
            tuple(b._semantic_snapshot() for b in self.shared_blocks),
            tuple(q._semantic_snapshot() for q in self.questions),
        )

    def capture_source(self, raw: str) -> None:
        self._raw_source = raw
        self._source_snapshot = self._semantic_snapshot()

    def is_unchanged(self) -> bool:
        return self._raw_source is not None and self._semantic_snapshot() == self._source_snapshot


@dataclass
class Part:
    """A top-level section (`# PHẦN...` or `# PART...`), or an implicit headerless section."""

    kind: PartKind = "phan"
    number: int | None = None
    number_is_roman: bool = False
    title: str = ""
    has_heading: bool = True
    preamble_blocks: list[Block] = field(default_factory=list)
    items: list[Question | Group | Block] = field(default_factory=list)
    line: int = 0
    _raw_source: str | None = field(default=None, repr=False, compare=False)
    _source_snapshot: object = field(default=None, repr=False, compare=False)

    @property
    def questions(self) -> list[Question]:
        """Return all questions in this part in document order (flattening groups)."""
        result: list[Question] = []
        for item in self.items:
            if isinstance(item, Question):
                result.append(item)
            elif isinstance(item, Group):
                result.extend(item.questions)
        return result

    @property
    def groups(self) -> list[Group]:
        """Return all groups in this part in document order."""
        return [item for item in self.items if isinstance(item, Group)]

    def _semantic_snapshot(self) -> tuple[object, ...]:
        return (
            self.kind,
            self.number,
            self.number_is_roman,
            self.title,
            self.has_heading,
            tuple(b._semantic_snapshot() for b in self.preamble_blocks),
            tuple(
                ("question", item._semantic_snapshot())
                if isinstance(item, Question)
                else ("group", item._semantic_snapshot())
                if isinstance(item, Group)
                else ("block", item._semantic_snapshot())
                for item in self.items
            ),
        )

    def capture_source(self, raw: str) -> None:
        self._raw_source = raw
        self._source_snapshot = self._semantic_snapshot()

    def is_unchanged(self) -> bool:
        return self._raw_source is not None and self._semantic_snapshot() == self._source_snapshot


@dataclass
class Exam:
    """Platform-neutral representation of a complete exam `.md` document."""

    source_platform: str | None = None
    preamble_blocks: list[Block] = field(default_factory=list)
    parts: list[Part] = field(default_factory=list)
    # The metadata block of the file (`front_matter.KEYS`), {} when it has none.
    metadata: dict[str, str] = field(default_factory=dict, compare=False)
    _raw_source: str | None = field(default=None, repr=False, compare=False)
    _source_snapshot: object = field(default=None, repr=False, compare=False)

    def all_questions(self) -> list[Question]:
        """Return every question across all parts in document order."""
        result: list[Question] = []
        for part in self.parts:
            result.extend(part.questions)
        return result

    def all_groups(self) -> list[Group]:
        """Return every question group across all parts in document order."""
        result: list[Group] = []
        for part in self.parts:
            result.extend(part.groups)
        return result

    def _semantic_snapshot(self) -> tuple[object, ...]:
        return (
            self.source_platform,
            tuple(b._semantic_snapshot() for b in self.preamble_blocks),
            tuple(p._semantic_snapshot() for p in self.parts),
        )

    def capture_source(self, raw: str) -> None:
        self._raw_source = raw
        self._source_snapshot = self._semantic_snapshot()

    def is_unchanged(self) -> bool:
        return self._raw_source is not None and self._semantic_snapshot() == self._source_snapshot
