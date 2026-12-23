"""Themes of the Testywhere page and the `theme` command.

    theme check <folder |.zip | name>
    theme list
    theme new <name> [--out <folder>]
    theme install <folder |.zip> [--name <name>] [--replace]
    theme remove <name>

The format is the one of the Template-To-Test (TTT) Testywhere packs
(`Template-To-Test/Local_Test/Goi_Giao_Dien/HUONG_DAN_GOI_GIAO_DIEN.md`, `format: 1`), so a pack made
for TTT works unchanged as a theme. A theme is a folder or a .zip holding:

    theme.json required: name, colors (light / dark), style, fonts, background, icons, result, sounds
    theme.png the theme's picture
    images/ background, logo, cover, result pictures; each may have a _light / _dark version
    icons/ button icons
    README.txt optional notes for people (any .txt or .md file is skipped)
    fonts/ body, body_bold, body_italic, body_bold_italic, heading, mono
    sounds/ click, select, correct, wrong, start, submit, result..., time_warning, music
    strings.json optional, added by the plugin: interface text by key (keys of
                 themes/default/subthemes/testmation/strings.json)

Reading follows the page code of TTT (its `PK` block): file names are matched without regard to case,
`.txt` and `.md` notes and files the system adds are skipped, a file with a wrong name or in a wrong
folder is left out with a warning, invalid colors are left out and numbers outside their range are
clamped, with a warning. On top of TTT, a theme never holds code or a network address:
`check_theme` refuses CSS files, files that run, SVG pictures with code or links outside the picture,
and network addresses or markup in theme.json and strings.json, with the reason.

TTT names its files pack.json, pack.png and icons/packs.*; those names are read as theme.json,
theme.png and icons/themes.* when the new name is absent (the new name wins when both exist).

A theme may hold sub-themes: subthemes/<id>/ folders, each a whole theme. Its top theme.json gives
only name, description, author, version and `subthemes` (their order), and at the top only
theme.png is used. `<theme>/<sub-theme>` names one (the_world/the_end); the theme alone means its
first. The page carries every sub-theme of the theme it is built with, and the student picks one.

The plugin's own themes are folders in <plugin>/themes/; a user's theme is <data folder>/themes/<name>.zip.
`find_theme` looks for a name in that order, so making an exam only needs the theme name.
`load_theme` gives the checked theme to `testywhere build`, which embeds it into the page; the
student switches between its sub-themes and adds theme packs in the page's "Gói giao diện" window. `Theme.page_data()` has the shape of a theme record of the TTT
page, so the page's own theme code can apply it.

Managing themes: `list_themes` gives the built-in and installed themes with their dark
support, `new_theme` copies the default theme into a new folder to edit, `install_theme` checks a theme
folder or.zip and puts it into the data folder as <name>.zip, and `remove_theme` removes an installed
theme, putting `testywhere.theme` back to `default` when it named that theme. A user's theme never takes
the name of a built-in theme.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import json
import math
import os
import re
import secrets
import shutil
import stat
import sys
import time
import unicodedata
import xml.etree.ElementTree as ElementTree
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path

from testmation.core import paths
from testmation.templates import template_store
from testmation.cli import ExitCode
from testmation.i18n import message
from testmation.testywhere.theme_names import canonical_spec, old_builtin_names as _old_builtin_names

THEME_FORMAT = 1
THEMES_DIRNAME = "themes"
DEFAULT_THEME = "default"
# The first sub-theme of `default`: the page's own look; its strings.json lists every interface text
DEFAULT_REFERENCE = "testmation"
# `theme new` copies this sub-theme of `default` (it has every picture, icon and sound), with the full strings.json
NEW_THEME_BASE = "leaf"
ZIP_SUFFIX = ".zip"
THEME_JSON = "theme.json"
# The names Template-To-Test (TTT) gives these files; read when the new name is absent.
LEGACY_THEME_JSON = "pack.json"
_LEGACY_PICTURE = "pack"
_LEGACY_ICON_NAMES = {"packs": "themes"}
STRINGS_JSON = "strings.json"
# The same texts in English, used when the page is made in English (`testywhere build --language en`)
STRINGS_EN_JSON = "strings.en.json"
# The languages of the page's interface text; the page itself is written in Vietnamese.
PAGE_LANGUAGES = ("vi", "en")
# A theme may hold sub-themes, each one a complete theme in subthemes/<id>/ (The World: Overworld,
# The End, The Nether). `<theme>/<id>` names one of them; `<theme>` alone is its first one.
SUBTHEMES_DIRNAME = "subthemes"
SUBTHEME_SEPARATOR = "/"
MAX_SUBTHEMES = 12
_SUBTHEME_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
_SUBTHEME_MANIFEST_RE = re.compile(r"^subthemes/([^/]+)/(?:theme|pack)\.json$", re.IGNORECASE)
# theme.json keys of a look: at the top of a theme with sub-themes they are not used (each sub-theme has its own)
_LOOK_KEYS = ("colors", "style", "fonts", "background", "icons", "result", "sounds")
# Names of older versions and the built-in theme they mean today (theme_names): a saved choice is
# rewritten at startup (core.settings) and an old name typed by hand still finds the theme.

# Limits of the TTT guide, section 8.
MEGABYTE = 1024 * 1024
MAX_ZIP_BYTES = 80 * MEGABYTE
MAX_FILE_BYTES = 40 * MEGABYTE
MAX_FILES = 600
MAX_TOTAL_BYTES = 120 * MEGABYTE

# File names and extensions a theme may use (TTT page code, constants of `PK`).
IMAGE_EXTENSIONS = ("png", "jpg", "jpeg", "webp", "gif", "svg", "avif")
SOUND_EXTENSIONS = ("mp3", "ogg", "wav", "m4a", "aac", "opus", "webm", "flac")
FONT_EXTENSIONS = ("woff2", "woff", "ttf", "otf")
IMAGE_SLOTS = ("background", "logo", "cover", "result", "result_high", "result_mid", "result_low")
ICON_NAMES = ("search", "home", "reset", "keyboard", "bulb", "menu", "grid", "eye", "shuffle", "moon", "sun",
              "phone", "desktop", "passage", "play", "clock", "retry", "themes", "sound_on", "sound_off")
FONT_SLOTS = ("body", "body_bold", "body_italic", "body_bold_italic", "heading", "mono")
SOUND_SLOTS = ("click", "select", "correct", "wrong", "start", "submit", "result", "result_high", "result_mid",
               "result_low", "time_warning", "music")
# Color keys as the page's CSS variables; theme.json may write `_` for `-` and any case.
COLOR_KEYS = ("bg", "surface", "surface2", "text", "muted", "line", "primary", "primary-soft", "primary-ink",
              "on-primary", "accent", "pick", "pick-soft", "on-pick", "ok", "ok-soft", "bad", "bad-soft",
              "part", "part-soft")
SCHEMES = ("light", "dark")
MIME_TYPES = {
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif",
    "svg": "image/svg+xml", "avif": "image/avif",
    "mp3": "audio/mpeg", "ogg": "audio/ogg", "wav": "audio/wav", "m4a": "audio/mp4", "aac": "audio/aac",
    "opus": "audio/ogg", "webm": "audio/webm", "flac": "audio/flac",
    "woff2": "font/woff2", "woff": "font/woff", "ttf": "font/ttf", "otf": "font/otf",
}
_FOLDER_EXTENSIONS = {"images": IMAGE_EXTENSIONS, "icons": IMAGE_EXTENSIONS, "fonts": FONT_EXTENSIONS,
                      "sounds": SOUND_EXTENSIONS}
_FOLDER_NAMES = {"images": IMAGE_SLOTS, "icons": ICON_NAMES, "fonts": FONT_SLOTS, "sounds": SOUND_SLOTS}
_FOLDER_KIND = {"images": "img", "icons": "icon", "fonts": "font", "sounds": "snd"}
_SLOT_RE = re.compile(r"^(?:(images|icons|fonts|sounds)/)?([a-z0-9_-]+)\.([a-z0-9]+)$")
_SCHEME_SUFFIX_RE = re.compile(r"_(light|dark)$")

# Files refused wherever they are: styles (a theme has no CSS) and anything that runs.
CSS_SUFFIXES = frozenset({".css", ".scss", ".sass", ".less"})
PROGRAM_SUFFIXES = frozenset({
    ".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx", ".html", ".htm", ".xhtml", ".shtml", ".svgz", ".php",
    ".py", ".pyw", ".pyc", ".rb", ".pl", ".ps1", ".psm1", ".psd1", ".bat", ".cmd", ".vbs", ".vbe", ".wsf",
    ".wsh", ".hta", ".exe", ".dll", ".com", ".scr", ".msi", ".msp", ".sh", ".jar", ".class", ".wasm", ".swf",
    ".htc", ".xbl", ".lnk", ".url", ".reg", ".jse", ".cpl", ".appx", ".msix", ".app", ".apk", ".deb", ".rpm",
    # Also run on a double click on Windows (ShellExecute, PATHEXT) or macOS.
    ".pif", ".ws", ".wsc", ".msc", ".gadget", ".inf", ".application", ".appref-ms", ".psc1", ".psc2", ".ps1xml",
    ".ps2", ".ps2xml", ".chm", ".hlp", ".ocx", ".sys", ".drv", ".settingcontent-ms", ".library-ms", ".vb",
    ".command", ".tool", ".scpt", ".applescript", ".workflow", ".pkg", ".dmg", ".run",
    # Shells, server pages and other script kinds.
    ".bash", ".zsh", ".csh", ".ksh", ".fish", ".tcsh", ".cgi", ".asp", ".aspx", ".ashx", ".jsp", ".jspx",
    ".php3", ".php4", ".php5", ".php7", ".php8", ".phtml", ".phar", ".lua", ".tcl",
    # Web pages that can hold script, and style sheets that turn XML into such pages.
    ".mht", ".mhtml", ".xht", ".xsl", ".xslt",
    # Launchers and shell command files (Java Web Start, Explorer, pinned sites, Linux desktops, searches).
    ".jnlp", ".scf", ".website", ".desktop", ".search-ms", ".searchconnector-ms", ".rdp", ".sct", ".shs",
    ".shb", ".ins", ".isp", ".mst", ".grp", ".xbap", ".appimage", ".pyz", ".pyzw", ".war", ".ear", ".xpi",
    ".crx", ".vsix", ".diagcab",
    # Office files with macros or add-in code, and spreadsheets that load data from outside when opened.
    ".xll", ".xla", ".xlam", ".xlsm", ".xltm", ".xlsb", ".xlm", ".docm", ".dotm", ".wll", ".pptm", ".potm",
    ".ppam", ".ppsm", ".sldm", ".mdb", ".mde", ".mda", ".accdb", ".accde", ".accdr", ".ade", ".adp", ".iqy",
    ".slk", ".dqy", ".oqy", ".rqy",
    # Libraries other programs load and run.
    ".so", ".dylib", ".bundle", ".kext",
})
_NOTE_SUFFIXES = (".txt", ".md")
_SYSTEM_FILES = frozenset({"thumbs.db", "desktop.ini"})
_MACOS_FOLDER = "__macosx"

# theme.json, as the TTT page reads it: (key, low, high) for numbers.
_TEXT_LIMITS = {"name": 60, "description": 240, "author": 60, "version": 20}
_TOP_KEYS = frozenset({"format", *_TEXT_LIMITS, *_LOOK_KEYS, "subthemes"})
_STYLE_RANGES = {"radius": (0, 40), "font_size": (12, 26), "font_size_mobile": (12, 24)}
_BACKGROUND_RANGES = {"opacity_light": (0, 1), "opacity_dark": (0, 1), "blur": (0, 40)}
_BACKGROUND_FITS = ("cover", "contain", "tile")
_RESULT_RANGES = {"high": (0, 10), "mid": (0, 10)}
_WARNING_RANGE = (1, 86400)
_MAX_WARNINGS_AT = 6
MAX_STRING = 500
MAX_JSON_DEPTH = 32

# Colors the page accepts: #hex, rgb()/hsl() or a CSS color name; never any other CSS text.
# rgb()/hsl() take the comma form (1, 2, 3[, a]) or the space form (1 2 3[ / a]), never a mix (CSS Color 4).
_COLOR_NUMBER = r"-?(?:\d+\.?\d*|\.\d+)(?:%|deg)?"
_COLOR_RE = re.compile(
    r"^(?:#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})"
    rf"|(?:rgb|hsl)a?\(\s*{_COLOR_NUMBER}(?:\s*,\s*{_COLOR_NUMBER}){{2,3}}\s*\)"
    rf"|(?:rgb|hsl)a?\(\s*{_COLOR_NUMBER}(?:\s+{_COLOR_NUMBER}){{2}}(?:\s*/\s*{_COLOR_NUMBER})?\s*\)"
    r"|[a-z]{3,24})$",
    re.IGNORECASE,
)
CSS_COLOR_NAMES = frozenset("""
aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown burlywood
cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod
darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon
darkseagreen darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray
dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green
greenyellow grey honeydew hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon
lightblue lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon
lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen magenta
maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen mediumslateblue mediumspringgreen
mediumturquoise mediumvioletred midnightblue mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab
orange orangered orchid palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna
silver skyblue slateblue slategray slategrey snow springgreen steelblue tan teal thistle tomato turquoise violet
wheat white whitesmoke yellow yellowgreen transparent currentcolor
""".split())

# A network address. Every alternative starts at a fixed token, so the search takes linear time:
# - the last letter of any scheme followed by:// (the excerpt walks back to the scheme's start);
# - a protocol-relative //host.name, //host:port or //host/path (a share on the local network);
# - a www. host;
# - a scheme that reaches out without // (mailto:, tel:, http:x), not inside a word and not before a
#   space (Tel: 0909);
# - a numeric host with a port or a path (192.168.1.10:8080, 10.0.0.1/de);
# - a Windows network share (\\server\share).
# A bare IP address (192.168.1.10) is _BARE_IP_RE: SVG path data such as "1.5.5.5" looks the same.
_NETWORK_RE = re.compile(
    r"[a-z0-9+.\-]://"
    r"|(?<![\w:/])//(?:[a-z0-9\-]+\.[a-z]|[a-z0-9\-.]+:[0-9])"
    # A share host needs a letter (//2026/12 is a date) and is not inside base64, which uses + and =.
    r"|(?<![\w:/+=])//[0-9\-]*[a-z][a-z0-9\-]*/"
    r"|\bwww\.[a-z0-9\-]+\.[a-z]"
    r"|(?<![\w.\-#])(?:https?|ftps?|wss?|mailto|sftp|smb|tel):(?=[^\s;,{}])"
    r"|(?<![\w.])[0-9]{1,3}(?:\.[0-9]{1,3}){3}(?::[0-9]|/)"
    r"|(?<![\w\\])\\\\[\w.$?\-]+\\",
    re.IGNORECASE,
)
_IP_OCTET = r"(?:25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])"
# Four numbers 0-255, not part of a longer dotted number (1.2.3.4.5); a full stop may end the sentence.
_BARE_IP_RE = re.compile(rf"(?<![\w.]){_IP_OCTET}(?:\.{_IP_OCTET}){{3}}(?!\w|\.[0-9])")
_SCHEME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+.-")
_MAX_SCHEME = 32
# The page puts text into HTML: a tag or a script address would run there.
_MARKUP_RE = re.compile(r"<[a-z!/?]|javascript:|vbscript:", re.IGNORECASE)
_PLACEHOLDER_RE = re.compile(r"\{[a-z_][a-z0-9_]*\}")

# SVG: elements that hold code or another document, and how a picture reaches outside itself.
_SVG_CODE_ELEMENTS = frozenset({"script", "foreignobject", "iframe", "embed", "object", "handler", "listener"})
_SVG_ANIMATION_ELEMENTS = frozenset({"set", "animate", "animatemotion", "animatetransform", "animatecolor",
                                     "discard"})
_SVG_SCRIPT_TOKENS = ("javascript:", "vbscript:")
_CSS_URL_RE = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)"'\s]*))\s*\)""", re.IGNORECASE)
# image-set() (also -webkit-image-set()) loads plain strings as well as url(); its list ends before; { }.
_CSS_IMAGE_SET_RE = re.compile(r"image-set\s*\(([^;{}]*)", re.IGNORECASE)
_CSS_STRING_RE = re.compile(r""""([^"]*)"|'([^']*)'""")
# A CSS escape (CSS Syntax 3): up to six hex digits and one optional space, an escaped line break (a line
# continuation in a string) or any other escaped character. u\72l( is url( and \3a\2f\2f is "://".
_CSS_ESCAPE_RE = re.compile(r"\\(?:([0-9a-f]{1,6})(?:\r\n|[ \t\r\n\f])?|(\r\n|[\r\n\f])|(.))",
                            re.IGNORECASE | re.DOTALL)
_MAX_CODE_POINT = 0x10FFFF
_RASTER_DATA_RE = re.compile(r"^data:image/(?:png|jpeg|jpg|gif|webp|avif)[;,]")
# What url() may embed besides a raster picture: a font, as drawing programs write in @font-face.
_FONT_DATA_RE = re.compile(r"^data:(?:font/[a-z0-9.+\-]+|application/(?:x-)?font-[a-z0-9.+\-]+)[;,]")
# The base64 bytes of an embedded picture or font are data, not text: "+//abc/" occurs there by chance.
_EMBEDDED_PAYLOAD_RE = re.compile(
    r"(data:(?:image/(?:png|jpeg|jpg|gif|webp|avif)|font/[a-z0-9.+\-]+|application/(?:x-)?font-[a-z0-9.+\-]+)"
    # No spaces in the payload: "AAAA http://x" must keep its address for the scan.
    r"[^,\"'()\s]*;base64,)[a-z0-9+/=]*",
    re.IGNORECASE,
)
# Namespace names are identifiers, never loaded, so they are not network addresses.
_XMLNS_RE = re.compile(r"""xmlns(?::[\w.\-]+)?\s*=\s*(["'])[^"']*\1""")
_XML_STYLESHEET = b"<?xml-stylesheet"
_ZIP_UTF8_FLAG = 0x800
_ZIP_ENCRYPTED_FLAG = 0x1
_CHUNK = 1024 * 1024


class ThemeError(Exception):
    """A theme cannot be found or read, or is refused; `message` says why, ready for the user."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.message = text


class _Refusal(Exception):
    """Reading the theme's files stopped: the whole theme is refused for this reason."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class ThemeFile:
    """One file of a theme that fills a place on the page; `path` is relative to the theme, lowercase."""

    path: str
    mime: str
    data: bytes

    def data_uri(self) -> str:
        return f"data:{self.mime};base64,{base64.b64encode(self.data).decode('ascii')}"


@dataclass
class ThemeCheck:
    """The result of `check_theme`: errors refuse the theme, warnings are notes for its author.

    `manifest` is theme.json as the page reads it (see `_clean_manifest`), `files` the files the page
    uses by place ("img:logo", "icon:search", "font:body", "snd:click", "theme:icon"), `strings` the
    interface text the theme changes, `strings_en` the same in English (strings.en.json).

    A theme with sub-themes has them in `subthemes` (id -> the check of that sub-theme, in the
    theme's order); its own `manifest` then holds only the texts and `subthemes`, its `files` only
    its picture, and each sub-theme's errors and warnings are in `errors` and `warnings`, prefixed
    with the sub-theme's id.
    """

    source: Path
    manifest: dict = field(default_factory=dict)
    files: dict[str, ThemeFile] = field(default_factory=dict)
    strings: dict[str, str] = field(default_factory=dict)
    strings_en: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    subthemes: dict[str, ThemeCheck] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def dark(self) -> bool:
        """The theme supports the dark scheme: theme.json (or a sub-theme's) has usable `colors.dark`."""
        if self.subthemes:
            return any(sub.dark for sub in self.subthemes.values())
        return bool(self.manifest.get("colors", {}).get("dark"))


@dataclass(frozen=True)
class Subtheme:
    """One complete theme inside a theme (subthemes/<id>/)."""

    id: str
    manifest: dict
    files: dict[str, ThemeFile]
    strings: dict[str, str]
    strings_en: dict[str, str] = field(default_factory=dict)

    @property
    def title(self) -> str:
        return self.manifest["name"]

    @property
    def dark(self) -> bool:
        return bool(self.manifest["colors"]["dark"])


@dataclass(frozen=True)
class Theme:
    """A checked theme, ready for the Testywhere page.

    For a theme with sub-themes, `manifest`, `files` and `strings` are those of the chosen sub-theme
    (`subtheme`), so the page shows it as it shows a theme without sub-themes; `pack` is the
    theme's own theme.json and `subthemes` all its sub-themes, for the page to switch between.
    """

    name: str
    source: Path
    manifest: dict
    files: dict[str, ThemeFile]
    strings: dict[str, str]
    warnings: tuple[str, ...]
    subthemes: tuple[Subtheme, ...] = ()
    subtheme: str | None = None
    pack: dict | None = None
    strings_en: dict[str, str] = field(default_factory=dict)

    @property
    def title(self) -> str:
        """The name shown to people (theme.json `name`); `name` is the one used to find the theme."""
        return (self.pack or self.manifest)["name"]

    @property
    def dark(self) -> bool:
        return bool(self.manifest["colors"]["dark"])

    @property
    def spec(self) -> str:
        """`<name>` or `<name>/<sub-theme>`: what `load_theme` takes to give this theme again."""
        return f"{self.name}{SUBTHEME_SEPARATOR}{self.subtheme}" if self.subtheme else self.name

    def in_language(self, language: str) -> Theme:
        """This theme for a page in `language`. Vietnamese is the page's own language: the theme as
        it is. English: every interface text in English (default_strings_en), with the theme's own
        English texts (strings.en.json) on top; its Vietnamese texts are left out, so no Vietnamese
        shows on an English page."""
        if language == "vi":
            return self
        if language != "en":
            raise ThemeError(message("theme.error.bad_language", language=language,
                                     languages=", ".join(PAGE_LANGUAGES)))
        defaults = default_strings_en()
        subthemes = tuple(replace(sub, strings={**defaults, **sub.strings_en}) for sub in self.subthemes)
        return replace(self, strings={**defaults, **self.strings_en}, subthemes=subthemes)

    def page_data(self) -> dict:
        """Everything the page needs, as JSON: the shape of a theme record of the TTT page, with each
        file's content in base64 instead of an ArrayBuffer.

        A theme with sub-themes adds `pack`, `subtheme` and `subthemes` (each with its id, dark,
        manifest, strings and files). A sub-theme's file with the same bytes as the chosen sub-theme's
        file of that place is written `{"path", "type", "same": true}`: the page takes the chosen
        one's, so a font the worlds share is in the page once.
        """
        data = {
            "name": self.name,
            "dark": self.dark,
            "manifest": self.manifest,
            "strings": dict(self.strings),
            "files": {slot: _file_json(item) for slot, item in self.files.items()},
        }
        if self.subthemes:
            data["pack"] = self.pack
            data["subtheme"] = self.subtheme
            data["subthemes"] = [self._sub_page_data(sub) for sub in self.subthemes]
        return data

    def _sub_page_data(self, sub: Subtheme) -> dict:
        if sub.id == self.subtheme:
            # The chosen one is what this Theme shows (its manifest, files and text), all in the page already
            return {"id": sub.id, "dark": self.dark, "manifest": self.manifest, "strings": dict(self.strings),
                    "files": {slot: {"path": item.path, "type": item.mime, "same": True} for slot, item in self.files.items()}}
        return {
            "id": sub.id,
            "dark": sub.dark,
            "manifest": sub.manifest,
            "strings": dict(sub.strings),
            "files": {slot: ({"path": item.path, "type": item.mime, "same": True}
                             if slot in self.files and self.files[slot].data == item.data else _file_json(item))
                      for slot, item in sub.files.items()},
        }


def _file_json(item: ThemeFile) -> dict:
    return {"path": item.path, "type": item.mime, "data": base64.b64encode(item.data).decode("ascii")}


# --- where themes live ---


def builtin_themes_dir() -> Path:
    """The plugin's own themes: <plugin>/themes/<name>/."""
    return paths.themes_dir()


def user_themes_dir() -> Path:
    """The user's themes: <data folder>/themes/<name>.zip."""
    return paths.data_home() / THEMES_DIRNAME


def find_theme(name: str) -> Path:
    """The folder or.zip of the theme called `name`: the plugin's themes first, then the user's.

    A user's.zip with the name of a built-in theme is never used (names may not clash).
    """
    if not paths.is_safe_folder_name(name):
        raise ThemeError(message("theme.error.bad_name", name=name))
    builtin = builtin_themes_dir() / name
    if _is_real_folder(builtin):
        return builtin
    user = _installed_file(name)
    if user is not None:
        return user
    raise ThemeError(message("theme.error.not_found", name=name, builtin=str(builtin_themes_dir()),
                            user=str(user_themes_dir())))


def _is_real_folder(path: Path) -> bool:
    try:
        status = os.lstat(path)
    except FileNotFoundError:
        return False
    return stat.S_ISDIR(status.st_mode) and not template_store.is_link(status)


def is_subtheme_id(text: str) -> bool:
    """1 to 32 lowercase letters, digits, - or _, starting with a letter or digit."""
    return bool(_SUBTHEME_ID_RE.match(text))


def split_theme_spec(spec: str) -> tuple[str, str | None]:
    """`<theme>` or `<theme>/<sub-theme>` as (theme, sub-theme or None); raises ThemeError when the
    sub-theme part is there but either part is badly written. The theme part alone is checked by
    `find_theme`."""
    name, separator, sub = spec.partition(SUBTHEME_SEPARATOR)
    if not separator:
        return name, None
    if not paths.is_safe_folder_name(name) or not is_subtheme_id(sub):
        raise ThemeError(message("theme.error.bad_spec", spec=spec))
    return name, sub




def load_theme(spec: str) -> Theme:
    """Find the theme `spec` (`<theme>` or `<theme>/<sub-theme>`), check it and return it for the
    page; raises ThemeError when refused. A theme with sub-themes alone gives its first one."""
    name, sub = split_theme_spec(canonical_spec(spec))
    source = find_theme(name)
    result = check_theme(source)
    if result.errors:
        raise ThemeError("\n".join([message("theme.check.failed", path=str(source)),
                                   *(message("theme.check.item", problem=error) for error in result.errors)]))
    if not result.subthemes:
        if sub is not None:
            raise ThemeError(message("theme.error.not_a_pack", name=name, sub=sub))
        return Theme(name=name, source=source, manifest=result.manifest, files=dict(result.files),
                    strings=dict(result.strings), warnings=tuple(result.warnings),
                    strings_en=dict(result.strings_en))
    chosen = sub or next(iter(result.subthemes))
    if chosen not in result.subthemes:
        raise ThemeError(message("theme.error.no_subtheme", name=name, sub=chosen, subs=", ".join(result.subthemes)))
    # A sub-theme without a picture of its own shows the theme's picture
    shared = {slot: item for slot, item in result.files.items() if slot == "theme:icon"}
    subthemes = tuple(Subtheme(id=key, manifest=check.manifest, files={**shared, **check.files},
                               strings=dict(check.strings), strings_en=dict(check.strings_en))
                      for key, check in result.subthemes.items())
    picked = next(item for item in subthemes if item.id == chosen)
    return Theme(name=name, source=source, manifest=picked.manifest, files=dict(picked.files),
                strings=dict(picked.strings), warnings=tuple(result.warnings), subthemes=subthemes,
                subtheme=chosen, pack=result.manifest, strings_en=dict(picked.strings_en))


def default_reference_dir() -> Path:
    """The folder of the theme every interface text and every new theme starts from:
    themes/default/subthemes/testmation/, a whole theme of its own."""
    return builtin_themes_dir() / DEFAULT_THEME / SUBTHEMES_DIRNAME / DEFAULT_REFERENCE


def default_strings() -> dict[str, str]:
    """Every interface text the page knows, with its default (default_reference_dir()/strings.json)."""
    return _reference_strings(STRINGS_JSON)


def default_strings_en() -> dict[str, str]:
    """Every interface text the page knows, in English (default_reference_dir()/strings.en.json)."""
    return _reference_strings(STRINGS_EN_JSON)


def _reference_strings(file_name: str) -> dict[str, str]:
    path = default_reference_dir() / file_name
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as error:
        raise ThemeError(message("theme.error.default_missing", path=str(path))) from error
    except (OSError, ValueError) as error:
        raise ThemeError(message("theme.error.default_broken", path=str(path), reason=str(error))) from error
    if not isinstance(data, dict) or not all(isinstance(value, str) for value in data.values()):
        raise ThemeError(message("theme.error.default_broken", path=str(path), reason=message("theme.reason.not_text")))
    return {key: value for key, value in data.items() if not key.startswith("_")}


# --- checking ---


def check_theme(source: Path) -> ThemeCheck:
    """Check a theme folder or.zip; raises ThemeError only when `source` is not a folder or a .zip."""
    source = Path(source)
    result = ThemeCheck(source=source)
    try:
        entries = _read_source(source)
    except _Refusal as refusal:
        result.errors.append(refusal.reason)
        return result
    _check_entries(result, entries)
    result.warnings = list(dict.fromkeys(result.warnings))
    return result


def _check_entries(result: ThemeCheck, entries: dict[str, bytes], *, sub_id: str | None = None) -> None:
    """Check the files of a theme; `sub_id` is set for the files of one sub-theme (a sub-theme
    holds no sub-themes, and its forbidden files were already refused with the whole theme)."""
    if sub_id is None:
        for path in sorted(entries, key=str.lower):
            _check_file_kind(result, path)
    theme_json = _manifest_path(entries)
    if theme_json is None:
        result.errors.append(message("theme.check.no_theme_json"))
        return
    root, _, manifest_name = theme_json.rpartition("/")
    root = root + "/" if root else ""
    if sub_id is None:
        folders, bad = _subtheme_folders(entries, root)
        if folders or bad:
            _check_pack(result, entries, theme_json, root, folders, bad)
            return
    raw = _load_json(result, manifest_name.lower(), entries[theme_json])
    if raw is not None:
        result.manifest = _clean_manifest(result, raw, sub_id or _source_name(result.source))
        listed = raw.get("subthemes")
        for item in listed if isinstance(listed, list) else []:
            result.warnings.append(message("theme.warn.subtheme_not_found", id=str(item)))
    strings_path = next((path for path in entries if path.lower() == (root + STRINGS_JSON).lower()), None)
    if strings_path is not None:
        _check_strings(result, entries[strings_path])
    strings_en_path = next((path for path in entries if path.lower() == (root + STRINGS_EN_JSON).lower()), None)
    if strings_en_path is not None:
        _check_strings(result, entries[strings_en_path], english=True)
    # A TTT name (pack.png, icons/packs.svg) comes last, so the new name fills the place when both exist.
    for path in sorted(entries, key=lambda item: (_is_legacy_name(item), item.lower(), item)):
        if path not in (theme_json, strings_path, strings_en_path):
            _check_entry(result, path, root, entries[path])
    if result.manifest and not _has_content(result):
        result.errors.append(message("theme.check.empty_theme"))


def _subtheme_folders(entries: dict[str, bytes], root: str) -> tuple[dict[str, str], list[str]]:
    """The sub-theme folders of the theme at `root`: {id: the folder's path as written, with a final
    /} for each subthemes/<id>/ that has a theme.json (or pack.json), and the folder names that are
    no sub-theme id."""
    folders: dict[str, str] = {}
    bad: list[str] = []
    for path in sorted(entries, key=lambda item: (item.lower(), item)):
        if not path.lower().startswith(root.lower()):
            continue
        match = _SUBTHEME_MANIFEST_RE.match(path[len(root):])
        if match is None:
            continue
        folder = match.group(1)
        prefix = path[:len(root) + len(SUBTHEMES_DIRNAME) + 1 + len(folder) + 1]
        key = folder.lower()
        if not is_subtheme_id(key):
            if folder not in bad:
                bad.append(folder)
        elif key not in folders:
            folders[key] = prefix
    return folders, bad


def _subtheme_order(result: ThemeCheck, raw: dict | None, folders: dict[str, str]) -> list[str]:
    """The sub-themes in the order theme.json `subthemes` lists them, then the others by id."""
    order: list[str] = []
    listed = raw.get("subthemes", []) if isinstance(raw, dict) else []
    if not isinstance(listed, list) or not all(isinstance(item, str) for item in listed):
        result.warnings.append(message("theme.warn.bad_value", key="subthemes"))
        listed = []
    for item in listed:
        key = item.lower()
        if key not in folders:
            result.warnings.append(message("theme.warn.subtheme_not_found", id=item))
        elif key not in order:
            order.append(key)
    return order + sorted(key for key in folders if key not in order)


def _check_pack(result: ThemeCheck, entries: dict[str, bytes], theme_json: str, root: str,
                folders: dict[str, str], bad: list[str]) -> None:
    """A theme with sub-themes: its theme.json gives the texts and the order, each sub-theme is
    checked as a theme of its own, and only the theme's picture is used at its top."""
    raw = _load_json(result, theme_json.rpartition("/")[2].lower(), entries[theme_json])
    if raw is not None:
        result.manifest = _clean_manifest(result, raw, _source_name(result.source))
        result.warnings.extend(message("theme.warn.pack_root_key", key=key) for key in _LOOK_KEYS if key in raw)
    result.warnings.extend(message("theme.warn.bad_subtheme_id", id=folder) for folder in bad)
    order = _subtheme_order(result, raw, folders)
    if len(order) > MAX_SUBTHEMES:
        result.errors.append(message("theme.check.too_many_subthemes", count=len(order), limit=MAX_SUBTHEMES))
        return
    if not order:
        result.errors.append(message("theme.check.no_subthemes"))
    for key in order:
        prefix = folders[key].lower()
        sub = ThemeCheck(source=result.source)
        _check_entries(sub, {path[len(prefix):]: content for path, content in entries.items()
                             if path.lower().startswith(prefix)}, sub_id=key)
        result.subthemes[key] = sub
        result.errors.extend(message("theme.check.in_subtheme", id=key, problem=error) for error in sub.errors)
        result.warnings.extend(message("theme.check.in_subtheme", id=key, problem=warning)
                               for warning in dict.fromkeys(sub.warnings))
    if result.manifest:
        result.manifest["subthemes"] = list(order)
    # The theme's own files: only its picture is used; a sub-theme's files are in its folder
    taken = tuple(folders[key].lower() for key in order) + tuple(
        (root + SUBTHEMES_DIRNAME + "/" + folder + "/").lower() for folder in bad)
    for path in sorted(entries, key=lambda item: (_is_legacy_name(item), item.lower(), item)):
        low = path.lower()
        if path == theme_json or low.startswith(taken):
            continue
        relative = path[len(root):] if low.startswith(root.lower()) else path
        if _is_skipped(relative) or _is_forbidden(path):
            continue
        if low.startswith(root.lower()) and slot_of(relative) == "theme:icon":
            _check_entry(result, path, root, entries[path])
        elif low.startswith((root + SUBTHEMES_DIRNAME + "/").lower()):
            result.warnings.append(message("theme.warn.unused_file", file=relative))
        else:
            result.warnings.append(message("theme.warn.pack_root_file", file=relative))


def _manifest_path(entries: dict[str, bytes]) -> str | None:
    """The theme.json of the theme (else TTT's pack.json): at the root, or in one folder around it
    (a .zip of the theme folder), as in TTT. The shallowest one is the theme's own, whatever its name,
    so a theme whose top manifest is a pack.json is not taken for one of its sub-themes; in one
    folder theme.json wins."""
    names = (THEME_JSON, LEGACY_THEME_JSON)
    candidates = [path for path in entries if path.rsplit("/", 1)[-1].lower() in names]
    if not candidates:
        return None
    return min(candidates, key=lambda path: (path.count("/"), names.index(path.rsplit("/", 1)[-1].lower()), len(path), path))


def _is_legacy_name(path: str) -> bool:
    """pack.* or icons/packs.*: a file named the TTT way."""
    parts = _parts(path)
    stem = parts[-1].rsplit(".", 1)[0]
    return stem == _LEGACY_PICTURE or (len(parts) > 1 and parts[-2] == "icons" and stem in _LEGACY_ICON_NAMES)


def _source_name(source: Path) -> str:
    return source.stem if source.suffix.lower() == ZIP_SUFFIX and not source.is_dir() else source.name


def _parts(path: str) -> list[str]:
    return path.lower().split("/")


def _check_file_kind(result: ThemeCheck, path: str) -> None:
    """CSS files and files that run are refused wherever they are."""
    parts = _parts(path)
    if _MACOS_FOLDER in parts[:-1] and parts[-1].startswith("._"):
        return  # resource forks that macOS adds to a .zip ("._name"): metadata, never used
    suffix = Path(parts[-1]).suffix
    if suffix in CSS_SUFFIXES:
        result.errors.append(message("theme.check.forbidden_css", file=path))
    elif suffix in PROGRAM_SUFFIXES:
        result.errors.append(message("theme.check.forbidden_program", file=path))


def _is_skipped(relative: str) -> bool:
    """Notes and files the system adds: skipped without a warning, as in TTT."""
    parts = _parts(relative)
    return (any(part.startswith(".") for part in parts) or _MACOS_FOLDER in parts[:-1]
            or parts[-1] in _SYSTEM_FILES or parts[-1].endswith(_NOTE_SUFFIXES))


def _is_forbidden(path: str) -> bool:
    return Path(path.lower()).suffix in CSS_SUFFIXES | PROGRAM_SUFFIXES


def slot_of(relative: str) -> str | None:
    """The place a file fills on the page ("img:logo_dark", "icon:search",...), or None (TTT `slotOf`)."""
    match = _SLOT_RE.match(relative.lower())
    if match is None:
        return None
    folder, base, extension = match.groups()
    if folder is None:
        is_picture = base in ("theme", _LEGACY_PICTURE) and extension in IMAGE_EXTENSIONS
        return "theme:icon" if is_picture else None
    if extension not in _FOLDER_EXTENSIONS[folder]:
        return None
    if folder == "icons":
        base = _LEGACY_ICON_NAMES.get(base, base)
    name = _SCHEME_SUFFIX_RE.sub("", base) if folder == "images" else base
    return f"{_FOLDER_KIND[folder]}:{base}" if name in _FOLDER_NAMES[folder] else None


def _check_entry(result: ThemeCheck, path: str, root: str, content: bytes) -> None:
    inside = path.lower().startswith(root.lower())
    relative = path[len(root):] if inside else path
    if _is_skipped(relative) or _is_forbidden(path):
        return
    slot = slot_of(relative) if inside else None
    is_svg = relative.lower().endswith(".svg")
    unreadable = _check_svg(result, relative, content) if is_svg else None
    if slot is None:
        result.warnings.append(message("theme.warn.unused_file", file=relative))
        return
    if slot in result.files:
        result.warnings.append(message("theme.warn.duplicate", file=relative, used=result.files[slot].path))
        return
    if unreadable is not None:
        result.warnings.append(message("theme.warn.svg_unreadable", file=relative, reason=unreadable))
        return
    extension = relative.lower().rsplit(".", 1)[-1]
    result.files[slot] = ThemeFile(path=relative.lower(), mime=MIME_TYPES[extension], data=content)


def _has_content(result: ThemeCheck) -> bool:
    """TTT refuses a theme with no color, no style value and no file but theme.png."""
    manifest = result.manifest
    has_options = any(manifest["colors"][scheme] for scheme in SCHEMES) or any(
        value is not None for value in manifest["style"].values())
    return has_options or any(slot != "theme:icon" for slot in result.files)


# --- theme.json and strings.json ---


def _json_nesting(text: str) -> int:
    """The deepest nesting of [ and { outside JSON strings, counted without parsing."""
    depth = deepest = 0
    in_string = escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            deepest = max(deepest, depth)
        elif char in "]}":
            depth -= 1
    return deepest


def _json_texts(value: object) -> list[str]:
    """Every key and string value inside a JSON value."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for key, item in value.items() for text in (str(key), *_json_texts(item))]
    if isinstance(value, list):
        return [text for item in value for text in _json_texts(item)]
    return []


def _find_network(text: str) -> str | None:
    found = _NETWORK_RE.search(text)
    if found is None:
        return None
    start = found.start()
    if text.startswith("://", found.start() + 1):
        # The match is the last letter of a scheme: show the address from the scheme's first letter.
        while start > 0 and found.start() - start < _MAX_SCHEME and text[start - 1] in _SCHEME_CHARS:
            start -= 1
    # The address ends where a space, a quote or markup begins.
    return re.split(r"""[\s"'<>]""", text[start:start + 60], maxsplit=1)[0]


class _NotJsonConstant(ValueError):
    def __init__(self, value: str) -> None:
        super().__init__(value)
        self.value = value


def _refuse_constant(value: str) -> None:
    """Python reads NaN and Infinity as numbers; they are not JSON and the page's JSON.parse refuses them."""
    raise _NotJsonConstant(value)


def _load_json(result: ThemeCheck, file_name: str, content: bytes) -> dict | None:
    """Parse theme.json or strings.json; refuse bad syntax, a non-object, network addresses and markup."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        result.errors.append(message("theme.check.bad_json", file=file_name, reason=message("theme.reason.not_utf8")))
        return None
    if _json_nesting(text) > MAX_JSON_DEPTH:
        # Deep nesting is never needed and would exhaust the parser's call stack.
        result.errors.append(message("theme.check.bad_json", file=file_name,
                                     reason=message("theme.reason.json_too_deep", levels=MAX_JSON_DEPTH)))
        return None
    try:
        data = json.loads(text, parse_constant=_refuse_constant)
    except _NotJsonConstant as constant:
        result.errors.append(message("theme.check.bad_json", file=file_name,
                                     reason=message("theme.reason.not_json_constant", value=constant.value)))
        return None
    except ValueError as error:
        result.errors.append(message("theme.check.bad_json", file=file_name, reason=str(error)))
        return None
    if not isinstance(data, dict):
        result.errors.append(message("theme.check.not_object", file=file_name))
        return None
    texts = _json_texts(data)
    # A four-part version number ("1.0.0.1") looks like an IP address.
    ip_texts = _json_texts({key: value for key, value in data.items() if key != "version"}) \
        if file_name not in (STRINGS_JSON, STRINGS_EN_JSON) else texts
    excerpts = [*(_find_network(text_value) for text_value in texts),
                *(found.group(0) for text_value in ip_texts if (found := _BARE_IP_RE.search(text_value)))]
    excerpt = next((item for item in excerpts if item is not None), None)
    if excerpt is not None:
        result.errors.append(message("theme.check.network", file=file_name, excerpt=excerpt))
    for text_value in texts:
        if _MARKUP_RE.search(text_value):
            result.errors.append(message("theme.check.markup", file=file_name, excerpt=text_value[:60]))
            break
    return data


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _clean_manifest(result: ThemeCheck, raw: dict, fallback_name: str) -> dict:
    """theme.json as the TTT page reads it (`cleanManifest`): unset options are None, invalid values
    are left out and numbers are clamped into range, each with a warning."""
    reader = _ManifestReader(result.warnings)
    _check_format(result, raw)
    reader.unknown_keys(raw, _TOP_KEYS, "")
    manifest: dict = {"format": THEME_FORMAT}
    for key, limit in _TEXT_LIMITS.items():
        manifest[key] = reader.text(raw, key, limit)
    if not manifest["name"]:
        manifest["name"] = fallback_name[:_TEXT_LIMITS["name"]]
        result.warnings.append(message("theme.warn.no_name", name=manifest["name"]))
    manifest["colors"] = reader.colors(raw)
    style = reader.group(raw, "style", set(_STYLE_RANGES))
    manifest["style"] = {key: reader.number(style, f"style.{key}", key, *limits)
                         for key, limits in _STYLE_RANGES.items()}
    fonts = reader.group(raw, "fonts", {"variable"})
    manifest["fonts"] = {"variable": reader.flag(fonts, "fonts.variable", "variable") is True}
    background = reader.group(raw, "background", {*_BACKGROUND_RANGES, "animate", "fit"})
    cleaned_background: dict = {key: reader.number(background, f"background.{key}", key, *limits)
                                for key, limits in _BACKGROUND_RANGES.items()}
    cleaned_background["animate"] = reader.flag(background, "background.animate", "animate")
    cleaned_background["fit"] = reader.choice(background, "background.fit", "fit", _BACKGROUND_FITS)
    manifest["background"] = cleaned_background
    icons = reader.group(raw, "icons", {"tint"})
    manifest["icons"] = {"tint": reader.flag(icons, "icons.tint", "tint") is not False}
    score = reader.group(raw, "result", set(_RESULT_RANGES))
    manifest["result"] = {key: reader.number(score, f"result.{key}", key, *limits)
                          for key, limits in _RESULT_RANGES.items()}
    manifest["sounds"] = reader.sounds(raw)
    return manifest


def _check_format(result: ThemeCheck, raw: dict) -> None:
    if "format" not in raw:
        result.warnings.append(message("theme.warn.no_format"))
        return
    value = raw["format"]
    if not (_is_number(value) and value == THEME_FORMAT):
        result.errors.append(message("theme.check.bad_format", found=json.dumps(value, ensure_ascii=False)))


class _ManifestReader:
    """Reads the parts of theme.json, adding a warning for each value it leaves out or changes."""

    def __init__(self, warnings: list[str]) -> None:
        self.warnings = warnings

    def unknown_keys(self, values: dict, known: set[str] | frozenset[str], prefix: str) -> None:
        for key in values:
            if key not in known and not str(key).startswith("_"):
                self.warnings.append(message("theme.warn.unknown_key", key=f"{prefix}{key}"))

    def group(self, raw: dict, key: str, known: set[str]) -> dict:
        value = raw.get(key, {})
        if not isinstance(value, dict):
            self.warnings.append(message("theme.warn.bad_value", key=key))
            return {}
        self.unknown_keys(value, known, f"{key}.")
        return value

    def text(self, raw: dict, key: str, limit: int) -> str:
        value = raw.get(key)
        if value is None:
            return ""
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            self.warnings.append(message("theme.warn.bad_value", key=key))
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        cleaned = " ".join(str(value).split())
        if len(cleaned) > limit:
            self.warnings.append(message("theme.warn.truncated", key=key, limit=limit))
        return cleaned[:limit]

    def number(self, values: dict, label: str, key: str, low: float, high: float) -> float | None:
        if key not in values:
            return None
        value = values[key]
        if not _is_number(value):
            self.warnings.append(message("theme.warn.bad_value", key=label))
            return None
        clamped = min(high, max(low, value))
        if clamped != value:
            self.warnings.append(message("theme.warn.out_of_range", key=label, low=low, high=high))
        return clamped

    def flag(self, values: dict, label: str, key: str) -> bool | None:
        if key not in values:
            return None
        if not isinstance(values[key], bool):
            self.warnings.append(message("theme.warn.bad_value", key=label))
            return None
        return values[key]

    def choice(self, values: dict, label: str, key: str, choices: tuple[str, ...]) -> str | None:
        if key not in values:
            return None
        if values[key] not in choices:
            self.warnings.append(message("theme.warn.bad_value", key=label))
            return None
        return values[key]

    def colors(self, raw: dict) -> dict[str, dict[str, str]]:
        colors = self.group(raw, "colors", set(SCHEMES))
        cleaned: dict[str, dict[str, str]] = {}
        for scheme in SCHEMES:
            values = colors.get(scheme, {})
            if not isinstance(values, dict):
                self.warnings.append(message("theme.warn.bad_value", key=f"colors.{scheme}"))
                values = {}
            cleaned[scheme] = {}
            for key, value in values.items():
                if key.startswith("_"):
                    continue  # a note of the theme's author
                name = key.lower().replace("_", "-")
                if name not in COLOR_KEYS:
                    self.warnings.append(message("theme.warn.unknown_color", key=key, scheme=scheme))
                elif not (isinstance(value, str) and _is_color(value.strip())):
                    self.warnings.append(message("theme.warn.bad_color", key=key, scheme=scheme))
                else:
                    cleaned[scheme][name] = value.strip()
        return cleaned

    def sounds(self, raw: dict) -> dict:
        sounds = self.group(raw, "sounds", {"time_warning_at", "volume"})
        warning_at = None
        if "time_warning_at" in sounds:
            items = sounds["time_warning_at"]
            if not isinstance(items, list):
                self.warnings.append(message("theme.warn.bad_value", key="sounds.time_warning_at"))
                items = []
            numbers = [self.number({"at": item}, "sounds.time_warning_at", "at", *_WARNING_RANGE)
                       for item in items]
            numbers = [number for number in numbers if number is not None]
            if len(numbers) > _MAX_WARNINGS_AT:
                self.warnings.append(message("theme.warn.truncated", key="sounds.time_warning_at",
                                             limit=_MAX_WARNINGS_AT))
            warning_at = numbers[:_MAX_WARNINGS_AT] or None
        volume: dict[str, float] = {}
        levels = sounds.get("volume", {})
        if not isinstance(levels, dict):
            self.warnings.append(message("theme.warn.bad_value", key="sounds.volume"))
            levels = {}
        for key in levels:
            if str(key).startswith("_"):
                continue
            if key not in SOUND_SLOTS:
                self.warnings.append(message("theme.warn.unknown_key", key=f"sounds.volume.{key}"))
                continue
            level = self.number(levels, f"sounds.volume.{key}", key, 0, 1)
            if level is not None:
                volume[key] = level
        return {"time_warning_at": warning_at, "volume": volume}


def _is_color(value: str) -> bool:
    if not _COLOR_RE.fullmatch(value):
        return False
    return not value.isalpha() or value.lower() in CSS_COLOR_NAMES


def _check_strings(result: ThemeCheck, content: bytes, *, english: bool = False) -> None:
    """strings.json (or strings.en.json): interface text by key; anything not usable is left out
    with a warning. The keys and {placeholders} are those of the default texts in either language."""
    file_name = STRINGS_EN_JSON if english else STRINGS_JSON
    data = _load_json(result, file_name, content)
    if data is None:
        return
    defaults = default_strings()
    for key, value in data.items():
        if key.startswith("_"):
            continue  # a note of the theme's author
        if key not in defaults:
            result.warnings.append(message("theme.warn.unknown_string", file=file_name, key=key))
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > MAX_STRING:
            result.warnings.append(message("theme.warn.bad_string", file=file_name, key=key, limit=MAX_STRING))
            continue
        expected = sorted(set(_PLACEHOLDER_RE.findall(defaults[key])))
        if sorted(set(_PLACEHOLDER_RE.findall(value))) != expected:
            result.warnings.append(message("theme.warn.string_placeholders", file=file_name, key=key,
                                           placeholders=" ".join(expected) or "-"))
            continue
        (result.strings_en if english else result.strings)[key] = value


# --- SVG ---


def _local_name(name: str) -> str:
    return name.rsplit("}", 1)[-1].rsplit(":", 1)[-1].lower()


def _url_targets(css: str) -> list[str]:
    return [next(group for group in match.groups() if group is not None).strip()
            for match in _CSS_URL_RE.finditer(css)]


def _image_set_targets(css: str) -> list[str]:
    return [next(group for group in string.groups() if group is not None).strip()
            for image_set in _CSS_IMAGE_SET_RE.finditer(css) for string in _CSS_STRING_RE.finditer(image_set.group(1))]


def _squeezed(value: str) -> str:
    # Browsers drop tabs and line breaks inside a URL, so java&#9;script: still runs.
    return re.sub(r"[\x00-\x20]", "", value).lower()


def _stays_inside(target: str) -> bool:
    """A CSS target that loads nothing: a part of the picture itself or an embedded picture or font."""
    squeezed = _squeezed(target)
    return squeezed.startswith("#") or bool(_RASTER_DATA_RE.match(squeezed) or _FONT_DATA_RE.match(squeezed))


def _css_escape_value(match: re.Match[str]) -> str:
    hex_digits, line_break, character = match.groups()
    if line_break is not None:
        return ""
    if character is not None:
        return character
    code_point = int(hex_digits, 16)
    # As the browser reads it: zero, a surrogate or a number past Unicode is the replacement character.
    if code_point == 0 or 0xD800 <= code_point <= 0xDFFF or code_point > _MAX_CODE_POINT:
        return "\ufffd"
    return chr(code_point)


def _css_unescaped(css: str) -> str:
    """CSS text with its escapes read, as the browser reads names and strings."""
    return _CSS_ESCAPE_RE.sub(_css_escape_value, css)


def _css_links(css: str) -> list[str]:
    """How a piece of CSS in an SVG reaches outside the picture, written plainly or with CSS escapes."""
    links: list[str] = []
    for text in dict.fromkeys((css, _css_unescaped(css))):
        links += [f"url({target[:60]})" for target in _url_targets(text) if not _stays_inside(target)]
        links += [f"image-set({target[:60]})" for target in _image_set_targets(text) if not _stays_inside(target)]
    return links


def _check_svg(result: ThemeCheck, relative: str, content: bytes) -> str | None:
    """An SVG is a picture only: refuse code and links that reach outside the picture.

    Returns why the picture cannot be read (it is then left out, as TTT does), or None.
    """
    lowered = content.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        # A document type can define entities that expand without end; pictures never need one.
        result.errors.append(message("theme.check.svg_code", file=relative, what="<!DOCTYPE>"))
        return None
    try:
        text = content.decode("utf-8-sig")
        root = ElementTree.fromstring(text)
    except UnicodeDecodeError:
        return message("theme.reason.not_utf8")
    except ElementTree.ParseError as error:
        return str(error)
    if _local_name(root.tag) != "svg":
        return message("theme.reason.svg_root")
    code: list[str] = []
    # The parser drops processing instructions, so look for a stylesheet instruction in the text.
    links: list[str] = ["<?xml-stylesheet?>"] if _XML_STYLESHEET in lowered else []
    parsed_texts: list[str] = []
    for element in root.iter():
        tag = _local_name(element.tag) if isinstance(element.tag, str) else ""
        if tag in _SVG_CODE_ELEMENTS:
            code.append(f"<{tag}>")
        if tag in _SVG_ANIMATION_ELEMENTS and _local_name(element.get("attributeName", "")) == "href":
            # An animation can turn a safe #link into any address once the picture runs.
            code.append(f"<{tag} attributeName=href>")
        texts = [part for part in (element.text, element.tail) if part]
        for attribute, value in element.attrib.items():
            name = _local_name(attribute)
            texts.append(value)
            if name.startswith("on"):
                code.append(f"{name}=")
            elif name == "href":
                target = _squeezed(value)
                if not (target.startswith("#") or _RASTER_DATA_RE.match(target)):
                    links.append(f"href={value.strip()[:60]}")
            else:
                links += _css_links(value)
        if tag == "style" and element.text:
            links += _css_links(element.text)
            if "@import" in _css_unescaped(element.text).lower():
                links.append("@import")
        # Text that a browser reads as CSS may hide an address or a script in escapes (\3a is ":").
        texts += [unescaped for part in texts if (unescaped := _css_unescaped(part)) != part]
        for part in texts:
            code += [token for token in _SVG_SCRIPT_TOKENS if token in _squeezed(part)]
        parsed_texts += texts
    if not links:
        # Any other network address, in the text as written or with its entities read (&#58; is ":").
        scanned = (_EMBEDDED_PAYLOAD_RE.sub(r"\1", item) for item in (*parsed_texts, _XMLNS_RE.sub("", text)))
        found = (_find_network(item) for item in scanned)
        links += [excerpt for excerpt in found if excerpt is not None][:1]
    for what in dict.fromkeys(code):
        result.errors.append(message("theme.check.svg_code", file=relative, what=what))
    for what in dict.fromkeys(links):
        result.errors.append(message("theme.check.svg_link", file=relative, what=what))
    return None


# --- reading a folder or a .zip into memory ---


def _read_source(source: Path) -> dict[str, bytes]:
    """Every file of a theme folder or.zip, by POSIX path inside it."""
    if not source.exists():
        raise ThemeError(message("theme.error.source_missing", path=str(source)))
    if source.is_dir():
        return _read_folder(source)
    if source.suffix.lower() == ZIP_SUFFIX:
        return _read_zip(source)
    raise ThemeError(message("theme.error.not_a_theme", path=str(source)))


def _io_refusal(path: Path, error: OSError) -> _Refusal:
    return _Refusal(message("theme.check.io", path=str(error.filename or path), reason=error.strerror or str(error)))


class _Budget:
    """Counts files and bytes against the limits of the guide."""

    def __init__(self) -> None:
        self.files = 0
        self.total = 0

    def add_file(self) -> None:
        self.files += 1
        if self.files > MAX_FILES:
            raise _Refusal(message("theme.check.too_many_files", limit=MAX_FILES))

    def check_file(self, relative: str, size: int) -> None:
        if size > MAX_FILE_BYTES:
            raise _Refusal(message("theme.check.file_too_large", file=relative, megabytes=MAX_FILE_BYTES // MEGABYTE))

    def add_bytes(self, size: int) -> None:
        self.total += size
        if self.total > MAX_TOTAL_BYTES:
            raise _Refusal(message("theme.check.total_too_large", megabytes=MAX_TOTAL_BYTES // MEGABYTE))


def _read_folder(source: Path) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    budget = _Budget()
    pending: list[tuple[Path, list[str]]] = [(source, [])]
    while pending:
        folder, prefix = pending.pop()
        try:
            entries = sorted(folder.iterdir())
        except OSError as error:
            raise _io_refusal(folder, error) from error
        for entry in entries:
            parts = [*prefix, unicodedata.normalize("NFC", entry.name)]
            relative = "/".join(parts)
            try:
                status = os.lstat(entry)
            except OSError as error:
                raise _io_refusal(entry, error) from error
            if template_store.is_link(status) or not (stat.S_ISDIR(status.st_mode) or stat.S_ISREG(status.st_mode)):
                raise _Refusal(message("theme.check.link_entry", entry=relative))
            if stat.S_ISDIR(status.st_mode):
                pending.append((entry, parts))
                continue
            if any(part.startswith(".") for part in parts):
                # Hidden files (.git/,.DS_Store) are skipped, so they neither count nor get read; their
                # names are still checked for CSS and programs.
                files[relative] = b""
                continue
            budget.add_file()
            budget.check_file(relative, status.st_size)
            budget.add_bytes(status.st_size)
            try:
                files[relative] = entry.read_bytes()
            except OSError as error:
                raise _io_refusal(entry, error) from error
    return files


def _zip_entry_name(info: zipfile.ZipInfo) -> str:
    """The entry name, also for zip tools that write UTF-8 names without saying so."""
    name = info.filename
    if info.flag_bits & _ZIP_UTF8_FLAG or name.isascii():
        return name
    try:
        return name.encode("cp437").decode("utf-8")
    except UnicodeError:
        return name


def _is_unsafe_entry(name: str) -> bool:
    parts = name.replace("\\", "/").split("/")
    drive = len(parts[0]) >= 2 and parts[0][1] == ":"
    return parts[0] == "" or drive or any(part in ("", "..") for part in parts)


def _read_zip(source: Path) -> dict[str, bytes]:
    try:
        size = source.stat().st_size
    except OSError as error:
        raise _io_refusal(source, error) from error
    if size > MAX_ZIP_BYTES:
        raise _Refusal(message("theme.check.zip_too_large", megabytes=MAX_ZIP_BYTES // MEGABYTE))
    try:
        archive = zipfile.ZipFile(source)
    except (zipfile.BadZipFile, NotImplementedError, ValueError) as error:
        # A damaged directory can name an unknown zip version (NotImplementedError) or flag a name as
        # UTF-8 that is not (UnicodeDecodeError, a ValueError).
        raise _Refusal(message("theme.check.bad_zip", path=str(source), reason=str(error))) from error
    except OSError as error:
        raise _io_refusal(source, error) from error
    with archive:
        planned = _plan_zip(archive)
        files: dict[str, bytes] = {}
        budget = _Budget()
        for info, name in planned:
            files[name] = _read_zip_entry(source, archive, info, name, budget)
    return files


def _plan_zip(archive: zipfile.ZipFile) -> list[tuple[zipfile.ZipInfo, str]]:
    """The file entries to read, after the checks that need no reading."""
    planned: list[tuple[zipfile.ZipInfo, str]] = []
    seen: set[str] = set()
    budget = _Budget()
    for info in archive.infolist():
        if info.is_dir():
            continue
        name = _zip_entry_name(info)
        budget.add_file()
        if _is_unsafe_entry(name):
            raise _Refusal(message("theme.check.unsafe_entry", entry=name))
        if stat.S_ISLNK(info.external_attr >> 16):
            raise _Refusal(message("theme.check.link_entry", entry=name))
        if info.flag_bits & _ZIP_ENCRYPTED_FLAG:
            raise _Refusal(message("theme.check.encrypted", entry=name))
        budget.check_file(name, info.file_size)
        budget.add_bytes(info.file_size)
        path = unicodedata.normalize("NFC", name.replace("\\", "/"))
        if path in seen:
            # Only one copy could be checked, and tools disagree on which copy they use.
            raise _Refusal(message("theme.check.duplicate_entry", entry=path))
        seen.add(path)
        planned.append((info, path))
    return planned


def _read_zip_entry(source: Path, archive: zipfile.ZipFile, info: zipfile.ZipInfo, name: str,
                    budget: _Budget) -> bytes:
    chunks: list[bytes] = []
    read = 0
    try:
        with archive.open(info) as reader:
            # The sizes written in a .zip can lie: count the bytes actually read.
            while chunk := reader.read(_CHUNK):
                read += len(chunk)
                budget.check_file(name, read)
                budget.add_bytes(len(chunk))
                chunks.append(chunk)
    except (zipfile.BadZipFile, NotImplementedError, zlib.error, EOFError, ValueError, OSError) as error:
        # A damaged header can point before the start of the file (OSError from the seek) or hold a
        # name that is not text (UnicodeDecodeError, a ValueError).
        raise _Refusal(message("theme.check.bad_zip", path=str(source), reason=str(error))) from error
    return b"".join(chunks)


# --- managing themes: list, new, install, remove ---

TESTYWHERE_THEME_KEY = "testywhere.theme"
# Work folders of `theme new` and `theme install` start with a dot, so `theme list` and theme check skip them.
_NEW_STAGING_PREFIX = ".tm-new-"
_INSTALL_STAGING_PREFIX = ".tm-install-"
# A work folder of `theme install` this old was left by an install that was killed: none takes an hour.
_STALE_STAGING_SECONDS = 3600
_SUGGESTED_FALLBACK = "my-theme"
_NAME_LIMIT = 32


@dataclass(frozen=True)
class ThemeEntry:
    """A theme `find_theme` can find, as `theme list` shows it; `title` is theme.json `name`."""

    name: str
    path: Path
    builtin: bool
    title: str
    dark: bool
    ok: bool
    subthemes: tuple[tuple[str, str], ...] = ()     # (id, title) of each sub-theme, in the theme's order


@dataclass(frozen=True)
class InstalledTheme:
    """What `install_theme` did; `warnings` are those of the theme check, then the notes of clean-up."""

    name: str
    path: Path
    replaced: bool
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class RemovedTheme:
    """What `remove_theme` did; `reset_selection` is True when `testywhere.theme` went back to default."""

    name: str
    path: Path
    reset_selection: bool


def list_themes() -> list[ThemeEntry]:
    """The built-in themes, then the installed ones, each by name and checked for its dark support.

    Only themes that a name can reach are listed: an installed.zip named like a built-in theme, or
    with a file name that is not exactly <theme name>.zip, is never used (see `theme list`).
    """
    builtin = [_entry(name, path, builtin=True) for name, path in _builtin_folders()]
    # An old built-in name (minecraft) also means a built-in theme, never an installed file
    builtin_names = {entry.name for entry in builtin} | _old_builtin_names()
    installed = [_entry(path.stem, path, builtin=False) for path in _user_zips()
                 if _is_theme_file_name(path) and path.stem not in builtin_names]
    return builtin + installed


def new_theme(name: str, out: Path | None = None) -> Path:
    """Copy the default theme's sub-theme Leaf (every picture, icon and sound) with every interface
    text (default_strings) into <out or the working folder>/<name>/ and write `name` into its
    theme.json; returns the new folder. Raises ThemeError when the name is taken or not a theme name."""
    _require_theme_name(name)
    _refuse_builtin_name(name)
    installed = _installed_file(name)
    if installed is not None:
        raise ThemeError(message("theme.new.installed", name=name, path=str(installed)))
    parent = Path(out).expanduser() if out is not None else Path.cwd()
    if parent.exists() and not parent.is_dir():
        raise ThemeError(message("theme.new.out_not_folder", path=str(parent)))
    target = parent / name
    if target.exists() or target.is_symlink():
        raise ThemeError(message("theme.new.exists", path=str(target)))
    default = builtin_themes_dir() / DEFAULT_THEME / SUBTHEMES_DIRNAME / NEW_THEME_BASE
    if not _is_real_folder(default) or not (default_reference_dir() / STRINGS_JSON).is_file():
        raise ThemeError(message("theme.error.default_theme_missing", path=str(default)))
    try:
        parent.mkdir(parents=True, exist_ok=True)
        # Build the copy beside the target and rename it, so a failed copy never leaves half a theme.
        staging = parent / f"{_NEW_STAGING_PREFIX}{name}-{secrets.token_hex(4)}"
        try:
            shutil.copytree(default, staging)
            shutil.copy2(default_reference_dir() / STRINGS_JSON, staging / STRINGS_JSON)
            _write_theme_name(staging / THEME_JSON, name)
            staging.rename(target)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
    except OSError as error:
        raise _write_error(target, error) from error
    return target


def install_theme(source: Path, *, name: str | None = None, replace: bool = False) -> InstalledTheme:
    """Check a theme folder or.zip, then install it as <data folder>/themes/<name>.zip.

    `name` defaults to the folder or.zip file name. A folder is zipped; a .zip is copied as it is.
    A theme that fails `check_theme` is not installed; an installed theme of the same name is replaced
    only with `replace`; the name of a built-in theme is always refused. Raises ThemeError with every
    reason.
    """
    source = Path(source).expanduser()
    if not source.exists():
        raise ThemeError(message("theme.error.source_missing", path=str(source)))
    if not (source.is_dir() or source.suffix.lower() == ZIP_SUFFIX):
        # Before the name: a hint to rename a file that is no theme would only lead to this refusal.
        raise ThemeError(message("theme.error.not_a_theme", path=str(source)))
    theme_name = _install_name(source, name)
    _refuse_builtin_name(theme_name)
    _refuse_case_twin(theme_name)
    target = _installed_path(theme_name)
    if _installed_file(theme_name) is not None and not replace:
        raise ThemeError(message("theme.install.exists", name=theme_name, path=str(target)))
    result = check_theme(source)
    if result.errors:
        raise ThemeError(_refusal_text(message("theme.check.failed", path=str(source)), result.errors,
                                      message("theme.install.not_installed")))
    try:
        replaced, cleanup_notes = _stage_and_install(source, target, replace)
    except OSError as error:
        raise _write_error(target, error) from error
    return InstalledTheme(name=theme_name, path=target, replaced=replaced,
                         warnings=(*result.warnings, *cleanup_notes))


def remove_theme(name: str) -> RemovedTheme:
    """Remove the installed theme `name`; a built-in theme is refused. When `testywhere.theme` named
    the theme, it is put back to `default`."""
    _require_theme_name(name)
    if _is_builtin(name):
        raise ThemeError(message("theme.remove.builtin", name=name))
    target = _installed_path(name)
    with _data_lock():
        if _installed_file(name) is None:
            raise ThemeError(message("theme.remove.not_installed", name=name, path=str(user_themes_dir())))
        # The selection is reset before the theme is deleted: if the settings cannot be written, the
        # theme is still installed and the same command can be run again, so testywhere.theme never
        # names a theme that is gone.
        reset = _selected_name() == name
        if reset:
            _write_selected_theme(DEFAULT_THEME)
        try:
            target.unlink()
        except OSError as error:
            # A.zip held open by another program cannot be deleted on Windows: the theme stays, so
            # the selection goes back to it.
            failure = _write_error(target, error)
            if reset:
                _restore_selection(name, failure)
            raise failure from error
    return RemovedTheme(name=name, path=target, reset_selection=reset)


def _restore_selection(name: str, failure: ThemeError) -> None:
    """Write `name` back into testywhere.theme after a failed delete; if that fails too, the error
    says testywhere.theme is now default, so the change is never silent."""
    try:
        _write_selected_theme(name)
    except ThemeError as restore_error:
        raise ThemeError("\n".join([failure.message, restore_error.message,
                                   message("theme.remove.reset", name=name)])) from restore_error


def suggest_theme_name(text: str) -> str:
    """A valid theme name made from `text` ("Gói Xanh Lá" -> "goi-xanh-la"), for the hint of install."""
    folded = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    plain = "".join(char for char in folded if not unicodedata.combining(char)).lower()
    dashed = re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9_-]+", "-", plain))
    candidate = dashed.lstrip("_-")[:_NAME_LIMIT].rstrip("-")
    return candidate if paths.is_safe_folder_name(candidate) else _SUGGESTED_FALLBACK


# list_themes runs on every dashboard refresh, and checking a theme reads each of its pictures (over
# a second for the built-in ones). A theme is checked again only when one of its files changes.
_ENTRY_CACHE: dict[tuple[str, str, bool], tuple[tuple, ThemeEntry]] = {}


def _files_signature(path: Path) -> tuple:
    """Name, size and change time of every file of a theme folder (or of the .zip): any edit changes it."""
    try:
        if not path.is_dir():
            info = path.stat()
            return (info.st_size, info.st_mtime_ns)
        found = []
        for folder, _dirs, files in os.walk(path):
            for file_name in files:
                info = os.stat(os.path.join(folder, file_name))
                found.append((os.path.relpath(os.path.join(folder, file_name), path), info.st_size, info.st_mtime_ns))
        return tuple(sorted(found))
    except OSError:
        return ()


def _entry(name: str, path: Path, *, builtin: bool) -> ThemeEntry:
    key = (name, str(path), builtin)
    signature = _files_signature(path)
    cached = _ENTRY_CACHE.get(key)
    if signature and cached is not None and cached[0] == signature:
        return cached[1]
    entry = _checked_entry(name, path, builtin=builtin)
    if signature:
        _ENTRY_CACHE[key] = (signature, entry)
    return entry


def _checked_entry(name: str, path: Path, *, builtin: bool) -> ThemeEntry:
    result = check_theme(path)
    title = result.manifest.get("name") or name
    subthemes = tuple((key, sub.manifest.get("name") or key) for key, sub in result.subthemes.items())
    return ThemeEntry(name=name, path=path, builtin=builtin, title=title, dark=result.dark, ok=result.ok,
                      subthemes=subthemes)


def _builtin_folders() -> list[tuple[str, Path]]:
    folder = builtin_themes_dir()
    if not folder.is_dir():
        return []
    return [(entry.name, entry) for entry in sorted(folder.iterdir())
            if paths.is_safe_folder_name(entry.name) and _is_real_folder(entry)]


def _user_zips() -> list[Path]:
    """The.zip files directly in the user's theme folder, without work folders or links."""
    folder = user_themes_dir()
    if not folder.is_dir():
        return []
    found = []
    for entry in sorted(folder.iterdir()):
        if entry.name.startswith(".") or entry.suffix.lower() != ZIP_SUFFIX:
            continue
        status = os.lstat(entry)
        if stat.S_ISREG(status.st_mode) and not template_store.is_link(status):
            found.append(entry)
    return found


def _unusable_user_files(builtin_names: set[str]) -> list[str]:
    """Installed.zip files no name reaches, each as the `theme list` line that says why."""
    unusable = []
    for path in _user_zips():
        if not paths.is_safe_folder_name(path.stem):
            unusable.append(message("theme.list.bad_file_name", file=path.name))
        elif path.stem in builtin_names:
            unusable.append(message("theme.list.shadowed", file=path.name))
        elif not _is_theme_file_name(path):
            unusable.append(message("theme.list.bad_extension", file=path.name, name=path.stem))
    return unusable


def _is_theme_file_name(path: Path) -> bool:
    """Exactly <theme name>.zip, as `_installed_file` requires: xanh.ZIP is not the theme xanh."""
    return paths.is_safe_folder_name(path.stem) and path.suffix == ZIP_SUFFIX


def _installed_path(name: str) -> Path:
    return user_themes_dir() / f"{name}{ZIP_SUFFIX}"


def _user_folder_names() -> list[str]:
    """The entry names of the user's theme folder, as they are written on disk."""
    folder = user_themes_dir()
    if not folder.is_dir():
        return []
    try:
        return os.listdir(folder)
    except OSError as error:
        raise ThemeError(message("theme.check.io", path=str(folder), reason=error.strerror or str(error))) from error


def _installed_file(name: str) -> Path | None:
    """The installed.zip of the theme `name`, or None.

    The entry must be named exactly <name>.zip: Windows file names ignore letter case, so a plain
    `exists()` would also take Goi_Xanh.zip for goi_xanh, which `theme list` says is never used.
    """
    path = _installed_path(name)
    return path if path.name in _user_folder_names() and path.is_file() else None


def _case_twin(name: str) -> str | None:
    """A file in the user's theme folder whose name is <name>.zip in other letter case, if any."""
    wanted = f"{name}{ZIP_SUFFIX}"
    return next((entry for entry in _user_folder_names()
                 if entry != wanted and entry.casefold() == wanted.casefold()), None)


def _refuse_case_twin(name: str) -> None:
    """Installing goi_xanh.zip while Goi_Xanh.zip is there would overwrite that file on Windows."""
    twin = _case_twin(name)
    if twin is not None:
        raise ThemeError(message("theme.install.case_clash", name=name, file=twin, path=str(user_themes_dir())))


def _is_builtin(name: str) -> bool:
    """A built-in theme, or the old name of one (still reserved, so it keeps meaning the same theme)."""
    return name == DEFAULT_THEME or name in _old_builtin_names() or _is_real_folder(builtin_themes_dir() / name)


def _require_theme_name(name: str) -> None:
    if not paths.is_safe_folder_name(name):
        raise ThemeError(message("theme.error.bad_name", name=name))


def _refuse_builtin_name(name: str) -> None:
    """A user's theme never takes the name of a built-in theme: `find_theme` would never use it."""
    if _is_builtin(name):
        raise ThemeError(message("theme.error.builtin_name", name=name))


def _install_name(source: Path, name: str | None) -> str:
    """The name to install under: `--name`, else the folder or.zip file name, which must be a theme name."""
    if name is not None:
        _require_theme_name(name)
        return name
    # resolve() gives "." and ".." their real folder name.
    derived = _source_name(source.resolve())
    if not paths.is_safe_folder_name(derived):
        raise ThemeError("\n".join([message("theme.error.bad_name", name=derived),
                                   message("theme.install.name_hint", suggestion=suggest_theme_name(derived))]))
    return derived


def _write_theme_name(theme_json: Path, name: str) -> None:
    try:
        data = json.loads(theme_json.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ThemeError(message("theme.error.default_theme_missing", path=str(theme_json))) from error
    if not isinstance(data, dict):
        raise ThemeError(message("theme.error.default_theme_missing", path=str(theme_json)))
    data["name"] = name  # the other keys keep their order, so the file stays easy to edit
    theme_json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _stage_and_install(source: Path, target: Path, replace: bool) -> tuple[bool, list[str]]:
    """Put the theme into a work folder beside the installed themes, check that copy (the bytes that get
    installed), then move it into place; returns whether it replaced an installed theme, and the
    notes about old work folders that could not be removed."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with _data_lock():
        cleanup_notes = _remove_stale_staging(target.parent)
    staging = target.parent / f"{_INSTALL_STAGING_PREFIX}{secrets.token_hex(4)}"
    staging.mkdir()
    try:
        staged = staging / target.name  # the same file name, so the check reads the same theme name
        if source.is_dir():
            _zip_theme_folder(source, staged)
            # A folder may hold more bytes than a .zip may, so its .zip can be too large even though
            # the folder passed the check: say so plainly rather than as a change during install.
            if staged.stat().st_size > MAX_ZIP_BYTES:
                raise ThemeError("\n".join([
                    message("theme.install.zip_too_large", path=str(source), megabytes=MAX_ZIP_BYTES // MEGABYTE),
                    message("theme.install.not_installed")]))
        else:
            shutil.copyfile(source, staged)
        result = check_theme(staged)
        if result.errors:
            raise ThemeError(_refusal_text(message("theme.install.changed", path=str(source)), result.errors,
                                          message("theme.install.not_installed")))
        with _data_lock():
            # Another command may have installed this name while the theme was being checked.
            _refuse_case_twin(target.stem)
            replaced = _installed_file(target.stem) is not None
            if replaced and not replace:
                raise ThemeError(message("theme.install.exists", name=target.stem, path=str(target)))
            os.replace(staged, target)
    finally:
        shutil.rmtree(staging)
    return replaced, cleanup_notes


def _remove_stale_staging(folder: Path) -> list[str]:
    """Remove the work folders that killed installs left behind; `theme list` never shows them, so
    without this they would fill the data folder unseen. A recent one may belong to a running install.

    This is housekeeping, not part of the install asked for: a folder that cannot be removed (a
    read-only or open file in it) is returned as a note naming it, and the install goes on.
    """
    oldest_kept = time.time() - _STALE_STAGING_SECONDS
    notes = []
    for entry in folder.iterdir():
        if not entry.name.startswith(_INSTALL_STAGING_PREFIX):
            continue
        status = os.lstat(entry)
        if stat.S_ISDIR(status.st_mode) and not template_store.is_link(status) and status.st_mtime < oldest_kept:
            try:
                shutil.rmtree(entry)
            except OSError as error:
                notes.append(message("theme.install.stale_left", path=str(entry),
                                     reason=error.strerror or str(error)))
    return notes


def _zip_theme_folder(source: Path, target: Path) -> None:
    """Zip the theme folder's files at the root of the .zip, without hidden and system files."""
    try:
        entries = _read_source(source)
    except _Refusal as refusal:
        # The folder passed the check a moment ago, so it changed since.
        raise ThemeError(_refusal_text(message("theme.install.changed", path=str(source)), [refusal.reason],
                                      message("theme.install.not_installed"))) from refusal
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative in sorted(entries):
            if not _is_system_entry(relative):
                archive.writestr(relative, entries[relative])


def _is_system_entry(relative: str) -> bool:
    """Hidden files (.git/,.DS_Store) and files the system adds: never part of a theme."""
    parts = _parts(relative)
    return (any(part.startswith(".") for part in parts) or _MACOS_FOLDER in parts[:-1]
            or parts[-1] in _SYSTEM_FILES)


def _refusal_text(heading: str, reasons: list[str], closing: str) -> str:
    return "\n".join([heading, *(message("theme.check.item", problem=reason) for reason in reasons), closing])


def _write_error(path: Path, error: OSError) -> ThemeError:
    return ThemeError(message("theme.error.write", path=str(error.filename or path), reason=error.strerror or str(error)))


@contextlib.contextmanager
def _data_lock() -> Iterator[None]:
    """The data-folder lock of the settings and templates, so two commands never change themes and
    `testywhere.theme` at the same moment."""
    from testmation.core import settings

    try:
        with settings.shared_lock():
            yield
    except settings.SettingsError as error:
        raise ThemeError(error.message) from error


def _selected_theme() -> object:
    from testmation.core import settings

    try:
        return settings.get_value(TESTYWHERE_THEME_KEY)
    except settings.SettingsError as error:
        raise ThemeError(error.message) from error


def _selected_name() -> object:
    """The theme part of testywhere.theme (the_world for the_world/the_end)."""
    selected = canonical_spec(_selected_theme())
    return selected.partition(SUBTHEME_SEPARATOR)[0] if isinstance(selected, str) else selected


def _write_selected_theme(name: str) -> None:
    from testmation.core import settings

    try:
        settings.write_value(TESTYWHERE_THEME_KEY, name)
    except settings.SettingsError as error:
        raise ThemeError(error.message) from error


# --- the command ---


def register(parser: argparse.ArgumentParser) -> None:
    """Register the actions of `theme`."""
    actions = parser.add_subparsers(dest="subcommand", metavar=message("cli.metavar.subcommand"), required=True)
    actions.add_parser("list", help=message("theme.help.list"), description=message("theme.help.list"))
    check = actions.add_parser("check", help=message("theme.help.check"), description=message("theme.help.check"))
    check.add_argument("source", help=message("theme.help.check_source"))
    new = actions.add_parser("new", help=message("theme.help.new"), description=message("theme.help.new"))
    new.add_argument("name", help=message("theme.help.new_name"))
    new.add_argument("--out", metavar=message("theme.metavar.folder"), help=message("theme.help.new_out"))
    install = actions.add_parser("install", help=message("theme.help.install"),
                                 description=message("theme.help.install"))
    install.add_argument("source", help=message("theme.help.install_source"))
    install.add_argument("--name", metavar=message("theme.metavar.name"), help=message("theme.help.install_name"))
    install.add_argument("--replace", action="store_true", help=message("theme.help.replace"))
    remove = actions.add_parser("remove", help=message("theme.help.remove"), description=message("theme.help.remove"))
    remove.add_argument("name", help=message("theme.help.remove_name"))


def run(args: argparse.Namespace) -> int:
    action = {"list": _run_list, "check": _run_check_action, "new": _run_new, "install": _run_install,
              "remove": _run_remove}[args.subcommand]
    try:
        return action(args)
    except ThemeError as error:
        print(error.message, file=sys.stderr)
        return ExitCode.ERROR


def _is_empty(argument: str, key: str) -> bool:
    """An empty argument is a usage error: Path("") is the working folder, never what was meant."""
    if argument.strip():
        return False
    print(message(key), file=sys.stderr)
    return True


def _run_check_action(args: argparse.Namespace) -> int:
    if _is_empty(args.source, "theme.error.empty_source"):
        return ExitCode.USAGE
    return _run_check(args.source)


def _run_list(_args: argparse.Namespace) -> int:
    selected = canonical_spec(_selected_theme())
    entries = list_themes()
    builtin = [entry for entry in entries if entry.builtin]
    installed = [entry for entry in entries if not entry.builtin]
    unusable = _unusable_user_files({name for name, _ in _builtin_folders()} | _old_builtin_names())
    print(message("theme.list.builtin_header", path=str(builtin_themes_dir())))
    for entry in builtin:
        print(_list_line(entry, selected))
    if not builtin:
        print(message("theme.list.none"))
    print(message("theme.list.user_header", path=str(user_themes_dir())))
    for entry in installed:
        print(_list_line(entry, selected))
    for line in unusable:
        print(line)
    if not installed and not unusable:
        print(message("theme.list.none"))
    return ExitCode.OK


def _list_line(entry: ThemeEntry, selected: object) -> str:
    if not entry.ok:
        return message("theme.list.refused", name=entry.name)
    dark = message("theme.check.dark_yes" if entry.dark else "theme.check.dark_no")
    name_part = selected.partition(SUBTHEME_SEPARATOR)[0] if isinstance(selected, str) else selected
    marker = message("theme.list.selected") if entry.name == name_part else ""
    lines = [message("theme.list.item", name=entry.name, title=entry.title, dark=dark, selected=marker)]
    for index, (key, title) in enumerate(entry.subthemes):
        spec = f"{entry.name}{SUBTHEME_SEPARATOR}{key}"
        # The theme alone shows its first sub-theme
        chosen = selected == spec or (selected == entry.name and index == 0)
        lines.append(message("theme.list.subtheme", spec=spec, title=title,
                             selected=message("theme.list.selected") if chosen else ""))
    return "\n".join(lines)


def _run_new(args: argparse.Namespace) -> int:
    if _is_empty(args.name, "theme.error.empty_name"):
        return ExitCode.USAGE
    if args.out is not None and _is_empty(args.out, "theme.error.empty_out"):
        return ExitCode.USAGE
    created = new_theme(args.name, Path(args.out) if args.out is not None else None)
    print(message("theme.new.created", path=str(created)))
    return ExitCode.OK


def _run_install(args: argparse.Namespace) -> int:
    if _is_empty(args.source, "theme.error.empty_install_source"):
        return ExitCode.USAGE
    if args.name is not None and _is_empty(args.name, "theme.error.empty_name"):
        return ExitCode.USAGE
    installed = install_theme(Path(args.source), name=args.name, replace=args.replace)
    for warning in installed.warnings:
        print(message("theme.check.note", note=warning))
    key = "theme.install.replaced" if installed.replaced else "theme.install.installed"
    print(message(key, name=installed.name, path=str(installed.path)))
    return ExitCode.OK


def _run_remove(args: argparse.Namespace) -> int:
    if _is_empty(args.name, "theme.error.empty_name"):
        return ExitCode.USAGE
    removed = remove_theme(args.name)
    print(message("theme.remove.removed", name=removed.name, path=str(removed.path)))
    if removed.reset_selection:
        print(message("theme.remove.reset", name=removed.name))
    return ExitCode.OK


def _looks_like_a_name(argument: str) -> bool:
    """A word without a folder part or an extension, such as "minecraft" or "Minecraft"."""
    return not any(separator in argument for separator in ("/", "\\")) and not Path(argument).suffix \
        and argument not in (".", "..") and not argument.startswith("~")


def _run_check(argument: str) -> int:
    source = Path(argument).expanduser()
    if not source.exists() and _looks_like_a_name(argument):
        # find_theme explains a name it refuses (lowercase only) or both places it looked in. An old
        # built-in name (minecraft, minecraft_end) checks the theme it means today.
        source = find_theme(str(canonical_spec(argument)).partition(SUBTHEME_SEPARATOR)[0])
    result = check_theme(source)
    for warning in result.warnings:
        print(message("theme.check.note", note=warning))
    if result.errors:
        print(message("theme.check.failed", path=str(source)), file=sys.stderr)
        for error in result.errors:
            print(message("theme.check.item", problem=error), file=sys.stderr)
        return ExitCode.ERROR
    dark = message("theme.check.dark_yes" if result.dark else "theme.check.dark_no")
    print(message("theme.check.ok", title=result.manifest["name"], dark=dark, path=str(source)))
    for key, sub in result.subthemes.items():
        sub_dark = message("theme.check.dark_yes" if sub.dark else "theme.check.dark_no")
        print(message("theme.check.subtheme", id=key, title=sub.manifest["name"], dark=sub_dark))
    return ExitCode.OK
