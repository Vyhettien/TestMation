"""The metadata block at the top of an exam `.md` (template section 1 "Metadata").

An exam file starts with a flat YAML block:

    ---
    template: olm
    version: 1.0.0
    platform: olm
    exam: mixed
    subject: [Toán, Vật lí]
    grade: 12
    description: "Đề khảo sát Toán và Vật lí lớp 12, 40 câu, có lời giải chi tiết."
    status: draft
    lang: vi
    ---

Pandoc reads it as document metadata, so it never becomes a paragraph of the Word file;
`build` turns it into the properties of the Word file (docx_properties).
The line-based readers of the plugin (platform readers, `check`, `sync`) must not read it
as exam text: `split` returns the text with the block's lines blanked, so every later line
keeps its number. `render` writes a block back, for the writers of `convert` and `sync`.

Only flat `key: value` lines are accepted: the keys of KEYS. Any other key could be one
Pandoc prints in the Word file (`title`, `date`, `abstract`); `author`, which Pandoc would
print too, is taken out before Pandoc sees the block. `subject` may name several subjects, as
a list (`[Toán, Vật lí]`) or a comma-separated value; `fields` holds them joined by ", ".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from testmation.exam.platforms._common import SUPPORTED

KEYS: tuple[str, ...] = (
    "template", "version", "platform", "exam", "subject", "grade", "author", "description", "status", "lang",
)
REQUIRED: tuple[str, ...] = ("template", "platform", "exam", "subject", "description")
# Keys an older version wrote; an exam that still has one is told to drop it (META-02).
LEGACY_KEYS: tuple[str, ...] = ("stage", "code")
EXAM_IDS: tuple[str, ...] = ("mixed", "mixed_en", "hsa", "vact")
STATUSES: tuple[str, ...] = ("draft", "approved")
LANGS: tuple[str, ...] = ("vi", "en")
DEFAULT_STATUS = "draft"
# The key whose value may be a list, and how fields holds its items.
LIST_KEY = "subject"
LIST_SEPARATOR = ", "
# Free text the template says to write in double quotes always; render keeps them quoted.
ALWAYS_QUOTED: tuple[str, ...] = ("author", "description")

_OPEN = "---"
_CLOSE = ("---", "...")
# A block longer than this is not a metadata block (a rule line far down is ordinary text).
_MAX_LINES = 40
_LINE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):[ \t]*(.*?)[ \t]*$")
# A value YAML (and so Pandoc) reads as the same text without quotes: letters and digits of any
# language, spaces and a few signs inside, no `:` or `#` (which start a mapping or a comment).
_PLAIN_RE = re.compile(r"^[^\W_](?:[\w .,()/+\-]*[\w.)])?$")
_DOUBLE_QUOTED_RE = re.compile(r'^"(?:[^"\\]|\\["\\])*"$')
_SINGLE_QUOTED_RE = re.compile(r"^'(?:[^']|'')*'$")
# A YAML flow list on one line: `[Toán, "Vật lí"]`.
_FLOW_LIST_RE = re.compile(r"^\[(.*)\]$")
_LIST_ITEM_RE = re.compile(r"""\s*("(?:[^"\\]|\\["\\])*"|'(?:[^']|'')*'|[^,"'\[\]]+?)\s*(?:,|$)""")
_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
_TEMPLATE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


def block_end(lines: list[str]) -> int | None:
    """0-based index of the line that closes the metadata block of `lines`, None without one.

    Like Pandoc: line 1 is `---`, the next line is not blank (a `---` and a blank line is a
    rule), and a `---` or `...` line closes it within _MAX_LINES.
    """
    if len(lines) < 2 or lines[0].rstrip() != _OPEN or not lines[1].strip():
        return None
    return next(
        (index for index in range(1, min(len(lines), _MAX_LINES + 1)) if lines[index].rstrip() in _CLOSE),
        None,
    )


@dataclass
class FrontMatter:
    """The metadata block of one exam `.md`."""

    fields: dict[str, str] = field(default_factory=dict)
    line_of: dict[str, int] = field(default_factory=dict)  # 1-based line of each key
    end_line: int = 0  # 1-based line of the closing `---`
    # (1-based line, detail) of each line that is not a `key: value` of KEYS, or a repeated key.
    bad_lines: list[tuple[int, str]] = field(default_factory=list)
    # (1-based line, key) of each line of a key an older version wrote (LEGACY_KEYS).
    legacy_lines: list[tuple[int, str]] = field(default_factory=list)
    # (1-based line, `key: value`) of each value Pandoc would not read as written: it needs quotes.
    unquoted_lines: list[tuple[int, str]] = field(default_factory=list)


def split(text: str) -> tuple[FrontMatter | None, str]:
    """The metadata block of `text` and `text` with the block's lines made empty.

    Line breaks may be `\\n`, `\\r\\n` or `\\r`; the body comes back with `\\n`. Without a block
    (see block_end), returns (None, text) unchanged.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    end = block_end(lines)
    if end is None:
        return None, text
    front = FrontMatter(end_line=end + 1)
    for index in range(1, end):
        line = lines[index]
        if not line.strip():
            continue
        match = _LINE_RE.match(line)
        if match is None:
            front.bad_lines.append((index + 1, line.strip()))
            continue
        key, written = match.group(1), match.group(2)
        if key in LEGACY_KEYS and key not in front.line_of:
            front.legacy_lines.append((index + 1, key))
            front.line_of[key] = index + 1
            continue
        if key not in KEYS or key in front.fields:
            front.bad_lines.append((index + 1, key))
            continue
        if key == LIST_KEY and written and _FLOW_LIST_RE.match(written):
            items = _list_items(written)
            if items is None:
                front.bad_lines.append((index + 1, f"{key}: {written}"))
                continue
            front.fields[key] = LIST_SEPARATOR.join(items)
            front.line_of[key] = index + 1
            continue
        if written and not _is_scalar(written):
            # Pandoc could stop with a YAML error (`Toán: Đại số`, `- x`, `"open`) or read
            # another value: the value goes in double quotes.
            front.unquoted_lines.append((index + 1, f"{key}: {written}"))
            continue
        value = _unquote(written)
        if key == LIST_KEY:
            value = LIST_SEPARATOR.join(split_list(value))
        front.fields[key] = value
        front.line_of[key] = index + 1
    body = [""] * (end + 1) + lines[end + 1 :]
    return front, "\n".join(body)


def strip(text: str) -> str:
    """`text` with its metadata block's lines made empty (line numbers kept)."""
    return split(text)[1]


def _is_scalar(written: str) -> bool:
    """A value written as a plain word run or as a well-formed quoted string."""
    return bool(_PLAIN_RE.match(written) or _DOUBLE_QUOTED_RE.match(written) or _SINGLE_QUOTED_RE.match(written))


def _list_items(written: str) -> list[str] | None:
    """The items of a one-line flow list (`[Toán, "Vật lí"]`), None when it is malformed, holds
    an unquoted empty item or no item at all. A quoted empty item is dropped. Items are later
    joined by ", ", so a comma inside a quoted item splits it in two."""
    inner = _FLOW_LIST_RE.match(written)
    if inner is None:
        return None
    rest = inner.group(1).strip()
    items: list[str] = []
    while rest:
        match = _LIST_ITEM_RE.match(rest)
        if match is None or not match.group(1).strip():
            return None
        item = match.group(1).strip()
        if not _is_scalar(item):
            return None
        items.append(_unquote(item))
        rest = rest[match.end():].strip()
    return [item for item in items if item.strip()] or None


def split_list(value: str) -> list[str]:
    """The items of a list value as fields holds it (`Toán, Vật lí`), blanks dropped."""
    return [item.strip() for item in value.split(",") if item.strip()]


def _unquote(written: str) -> str:
    if _DOUBLE_QUOTED_RE.match(written):
        return re.sub(r'\\(["\\])', r"\1", written[1:-1])
    if _SINGLE_QUOTED_RE.match(written):
        return written[1:-1].replace("''", "'")
    return written


def render(fields: dict[str, str]) -> str:
    """The block for `fields` (keys in KEYS order), followed by one blank line."""
    lines = [_OPEN]
    for key in KEYS:
        value = fields.get(key)
        if not value:
            continue
        if key == LIST_KEY and len(split_list(value)) > 1:
            items = ", ".join(_quoted(item, in_list=True) for item in split_list(value))
            lines.append(f"{key}: [{items}]")
        else:
            lines.append(f"{key}: {_quoted(value, always=key in ALWAYS_QUOTED)}")
    lines.append(_OPEN)
    return "\n".join(lines) + "\n\n"


def _quoted(value: str, *, in_list: bool = False, always: bool = False) -> str:
    """`value` as split reads it back: plain when that is safe and not `always`, else
    double-quoted."""
    # A leading zero is quoted too: YAML would read `007` as the number 7. Inside a list a
    # comma would split the item.
    plain = _PLAIN_RE.match(value) and not (in_list and "," in value)
    if plain and not always and not (value[:1] == "0" and value.isdigit() and len(value) > 1):
        return value
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def with_platform(text: str, platform: str) -> str:
    """`text` (an exam `.md` written by a platform writer) with `platform` in its block."""
    front, body = split(text)
    if front is None:
        return text
    fields = dict(front.fields)
    fields["platform"] = platform
    return render(fields) + body.lstrip("\n")


@dataclass(frozen=True)
class Problem:
    """One problem of a metadata block: its line, its code and what is wrong."""

    line: int
    code: str  # META-01, META-02 or META-03
    kind: str  # catalog suffix: missing_block, bad_line, legacy_key, needs_quotes, missing_key, bad_value, platform
    detail: str = ""


def problems(front: FrontMatter | None, platform: str, *, required: bool) -> list[Problem]:
    """What is wrong with `front` for an exam checked with `platform`.

    `required`: a missing block is a problem (META-01); otherwise only a block that is
    there is checked.
    """
    if front is None:
        return [Problem(1, "META-01", "missing_block")] if required else []
    found = [Problem(line, "META-02", "bad_line", detail) for line, detail in front.bad_lines]
    found.extend(Problem(line, "META-02", "legacy_key", key) for line, key in front.legacy_lines)
    found.extend(Problem(line, "META-02", "needs_quotes", detail) for line, detail in front.unquoted_lines)
    for key in REQUIRED:
        if not front.fields.get(key):
            found.append(Problem(front.end_line, "META-02", "missing_key", key))
    checks = {
        "version": lambda value: bool(_VERSION_RE.match(value)),
        "template": lambda value: bool(_TEMPLATE_RE.match(value)),
        "platform": lambda value: value in SUPPORTED,
        "exam": lambda value: value in EXAM_IDS,
        "status": lambda value: value in STATUSES,
        "lang": lambda value: value in LANGS,
    }
    for key, valid in checks.items():
        value = front.fields.get(key)
        if value and not valid(value):
            found.append(Problem(front.line_of[key], "META-02", "bad_value", f"{key}: {value}"))
    written = front.fields.get("platform")
    if written in SUPPORTED and written != platform:
        found.append(Problem(front.line_of["platform"], "META-03", "platform", written))
    return found


def language_of(fields: dict[str, str]) -> str:
    """The language of the exam: `lang`, else the language of its exam type."""
    written = fields.get("lang")
    if written in LANGS:
        return written
    return "en" if fields.get("exam") == "mixed_en" else "vi"


def status_of(fields: dict[str, str]) -> str:
    """The review status of the exam: `status`, else DEFAULT_STATUS."""
    written = fields.get("status")
    return written if written in STATUSES else DEFAULT_STATUS
