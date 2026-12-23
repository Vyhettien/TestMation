"""Unified entry point for platform readers and writers."""

from __future__ import annotations

from testmation.exam import front_matter
from testmation.exam.model import Exam
from testmation.exam.platforms import azota, olm
from testmation.exam.platforms._common import (
    PLATFORM_DEFAULTS,
    SUPPORTED,
    Limitation,
    Problem,
    ReadResult,
    analyze_limitations,
    detect_platform,
    prepare_exam_for_write,
    resolve_write_options,
    validate_platform,
)

__all__ = [
    "PLATFORM_DEFAULTS",
    "SUPPORTED",
    "Limitation",
    "Problem",
    "ReadResult",
    "conversion_limitations",
    "detect_platform",
    "read",
    "write",
]


def read(platform: str, text: str) -> ReadResult:
    """Parse `text` using the reader for `platform` (`'olm'` or `'azota'`)."""
    validate_platform(platform)
    # The metadata block is not exam text: the readers get its lines blank, so every
    # line number they report is still the line of the file.
    front, body = front_matter.split(text)
    result = olm.read(body) if platform == "olm" else azota.read(body)
    if front is not None:
        result.exam.metadata = dict(front.fields)
    return result


def write(platform: str, exam: Exam, **options: object) -> str:
    """Serialize `exam` using the writer for `platform` (`'olm'` or `'azota'`).

    Supported options:
    - `numbering`: `'platform'`, `'continuous'`, or `'per_part'`
    - `groups`: `'platform'`, `'on'`, or `'off'`
    - `answer_style` / `azota_answer_style` (Azota only): `1` or `2`
    """
    numbering, groups, answer_style = resolve_write_options(platform, options)
    if platform == "olm":
        if exam.source_platform != "olm":
            eff_num = numbering if numbering is not None else "platform"
            eff_grp = groups if groups is not None else "platform"
            prepared = prepare_exam_for_write(exam, "olm", numbering=eff_num, groups=eff_grp)
            text = olm.write(prepared)
        else:
            text = olm.write(exam, numbering=numbering, groups=groups)
    else:
        text = azota.write(exam, numbering=numbering, groups=groups, answer_style=answer_style)
    return _with_metadata(text, exam, platform)


def _with_metadata(text: str, exam: Exam, platform: str) -> str:
    """`text` headed by the metadata block the exam was read with, now naming `platform`.

    `template` and `version` stay: they name the template the exam was written by.
    """
    if not exam.metadata:
        return text
    fields = dict(exam.metadata)
    fields["platform"] = platform
    return front_matter.render(fields) + text.lstrip("\n")


def conversion_limitations(
    source_platform: str,
    target_platform: str,
    exam: Exam,
    *,
    groups: str | None = None,
) -> list[Limitation]:
    """Return source features in `exam` that `target_platform` cannot express."""
    return analyze_limitations(source_platform, target_platform, exam, groups=groups)
