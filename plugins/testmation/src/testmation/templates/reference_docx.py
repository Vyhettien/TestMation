"""Checks on a Word reference document.

Pandoc copies the paragraph styles of the reference document into every exam. When a
style the plugin uses is missing, Pandoc says nothing and invents a plain one, so
`build` and `template check` look for the five styles first.
"""

from __future__ import annotations

import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree

# In the order of D-29; `build` names the first missing one in its error.
REQUIRED_STYLES = ("Heading 1", "Heading 2", "TM Center", "TM Right", "TM Code")
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_ENCRYPTED_FLAG = 0x1


class NotAWordDocument(ValueError):
    """The file is not a .docx with a style list."""


def paragraph_style_names(path: Path) -> set[str]:
    """Names of the paragraph styles in a .docx, lower-cased (Word saves "heading 1")."""
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo("word/styles.xml")
            # Word never encrypts one part of a document; zipfile would ask for a password.
            if info.flag_bits & _ENCRYPTED_FLAG:
                raise NotAWordDocument(str(path))
            styles = archive.read(info)
    except (zipfile.BadZipFile, KeyError, NotImplementedError, zlib.error, EOFError) as error:
        # NotImplementedError: a compression method zipfile cannot read; zlib.error and
        # EOFError: compressed bytes that are damaged or cut short.
        raise NotAWordDocument(str(path)) from error
    try:
        root = ElementTree.fromstring(styles)
    except ElementTree.ParseError as error:
        raise NotAWordDocument(str(path)) from error
    names: set[str] = set()
    for style in root.iter(f"{_W}style"):
        name = style.find(f"{_W}name")
        if style.get(f"{_W}type") == "paragraph" and name is not None:
            names.add((name.get(f"{_W}val") or "").lower())
    return names


def missing_styles(path: Path) -> list[str]:
    """The required paragraph styles a reference document lacks, in the order of D-29."""
    present = paragraph_style_names(path)
    return [name for name in REQUIRED_STYLES if name.lower() not in present]
