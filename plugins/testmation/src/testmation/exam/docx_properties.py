"""The properties of the Word file `build` writes, from the exam's metadata block.

What Word shows in File → Info → Properties comes from the metadata block (front_matter):

- Subject     <- `subject` (several subjects joined by ", ")
- Author      <- `author`
- Comments    <- `description`
- Status      <- `status`, as a label in the exam's language ("Bản nháp", "Approved", ...)
- Language    <- `lang`, else the language of the exam type
- Custom      <- `template`, `version`, `platform`, `exam`, `grade`

Pandoc writes the properties it knows from the document metadata: `subject`, `description`
and `lang` go to docProps/core.xml, any other key to docProps/custom.xml. It would also print
`author` above the exam, and has no field for the status, so these two are left out of the
metadata Pandoc gets and written into docProps/core.xml afterwards (`write_core`).
Every value is handed to Pandoc as a MetaString, so it is never read as Markdown.
"""

from __future__ import annotations

import os
import re
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from testmation.exam import front_matter

CORE_XML = "docProps/core.xml"
# Keys Pandoc gets: the core properties it writes and the custom ones.
PANDOC_KEYS: tuple[str, ...] = ("template", "version", "platform", "exam", "subject", "grade", "description")
STATUS_LABELS: dict[str, dict[str, str]] = {
    "vi": {"draft": "Bản nháp", "approved": "Đã duyệt"},
    "en": {"draft": "Draft", "approved": "Approved"},
}


def pandoc_meta(fields: dict[str, str]) -> dict[str, object]:
    """The `meta` of the Pandoc AST for an exam with the metadata `fields`."""
    meta: dict[str, object] = {
        key: {"t": "MetaString", "c": fields[key]} for key in PANDOC_KEYS if fields.get(key)
    }
    meta["lang"] = {"t": "MetaString", "c": front_matter.language_of(fields)}
    return meta


def status_label(fields: dict[str, str]) -> str:
    """What Word shows as the Status of the exam, in the exam's language."""
    return STATUS_LABELS[front_matter.language_of(fields)][front_matter.status_of(fields)]


def write_core(docx: Path, fields: dict[str, str]) -> None:
    """Write Author and Status into the core properties of `docx` (a file Pandoc just wrote).

    The archive is written again with its entries in the same order and with the same
    compression, then put in place of `docx`.
    """
    with zipfile.ZipFile(docx) as archive:
        entries = [(info, archive.read(info.filename)) for info in archive.infolist()]
    names = [info.filename for info, _ in entries]
    if CORE_XML not in names:
        raise ValueError(f"{docx} has no {CORE_XML}")
    # `docx` is build's temp file (`.<exam>.docx.<random>.tmp`): a name that starts with it and
    # ends in `.tmp` is one build removes when a killed run left it behind.
    fd, tmp_name = tempfile.mkstemp(dir=docx.parent, prefix=f"{docx.name}.", suffix=".props.tmp")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        with zipfile.ZipFile(tmp, "w") as archive:
            for info, data in entries:
                if info.filename == CORE_XML:
                    data = with_core_values(
                        data.decode("utf-8"),
                        creator=fields.get("author", ""),
                        status=status_label(fields),
                    ).encode("utf-8")
                archive.writestr(info, data)
        os.replace(tmp, docx)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def with_core_values(core_xml: str, *, creator: str, status: str) -> str:
    """`core_xml` with `dc:creator` and `cp:contentStatus` holding `creator` and `status`."""
    core_xml = _set_element(core_xml, "dc:creator", creator)
    return _set_element(core_xml, "cp:contentStatus", status)


def _set_element(xml: str, tag: str, value: str) -> str:
    element = f"<{tag}>{escape(value)}</{tag}>"
    pattern = re.compile(rf"<{re.escape(tag)}\s*/>|<{re.escape(tag)}>.*?</{re.escape(tag)}>", re.DOTALL)
    if pattern.search(xml):
        return pattern.sub(lambda _match: element, xml, count=1)
    closing = "</cp:coreProperties>"
    if closing not in xml:
        raise ValueError("docProps/core.xml has no </cp:coreProperties>")
    return xml.replace(closing, element + closing, 1)
