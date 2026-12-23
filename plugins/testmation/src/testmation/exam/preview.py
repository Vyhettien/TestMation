"""`preview`: one image per page of a .docx, so the agent can look for content that
runs off the page; for a Testywhere page (.html), images
of the page on a phone (375 px) and on a computer (1280 px).

.docx -> PDF with a hidden Word of our own (Windows) or, without Word, LibreOffice;
PDF -> one .png per page with pypdfium2. The images are working files: for a .docx in an
exam folder they go to `.testmation/preview/` of that folder, for any other .docx next to
it; `--out` names another folder. A Testywhere page goes the same
way: a headless Microsoft Edge or Google Chrome already on the machine draws a copy of it
with the whole exam shown (every question, its answer and its explanation), offline.

A Word or LibreOffice that the user has open is never used, changed or closed: the
converter always works in its own process, on a copy of the file in a temporary folder.
The browser, too, runs as a process of its own with a new, empty profile.
"""

from __future__ import annotations

import argparse
import contextlib
import errno
import functools
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from testmation.core import machine
from testmation.exam import project
from testmation.cli import ExitCode
from testmation.i18n import message
from testmation.core.setup import windows_powershell

if TYPE_CHECKING:
    import pypdfium2
    from PIL import Image

# Pixels per inch of the page images: a whole page stays readable for an agent that looks at it.
RENDER_DPI = 150
# Word needs a few seconds for an exam; a cold start on a slow machine can take far longer.
CONVERT_TIMEOUT_SECONDS = 180
# For the small clean-up commands that run after a converter was stopped.
STOP_TIMEOUT_SECONDS = 30
# Folder of the page images under `.testmation/` of an exam folder.
PREVIEW_DIR = "preview"

# Windows API values for CreateFileW (see _is_kept_from_writers).
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_SHARE_ALL = 0x00000007  # read, write and delete: this probe itself keeps nobody out
_OPEN_EXISTING = 3
_ERROR_SHARING_VIOLATION = 32
_PDF_POINTS_PER_INCH = 72
_WORD_PID_LINE = re.compile(r"^word-pid (\d+) (\d+)\s*$", re.MULTILINE)
# Written by the Word script when its Word may still be running ("?": process unknown),
# or was left because it shows a window.
_WORD_LEFT_LINE = re.compile(r"^word-(left|shown) (\d+|\?)\s*$", re.MULTILINE)
# Exit code of the clean-up command when the named Word shows a window and is left alone.
STOP_REFUSED_SHOWN = 3

# Run by Windows PowerShell with -File. ASCII only: without a byte-order mark Windows
# PowerShell reads a script in the ANSI code page.
WORD_TO_PDF_PS1 = r"""# TestMation preview: one .docx -> PDF with a hidden Word of our own.
param([string]$Source, [string]$Target)
$ErrorActionPreference = 'Stop'
# So that preview.py reads Word's error text, and paths with Vietnamese letters, correctly.
# preview.py starts this script with a console of its own, so this cannot fail.
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false

# A line read by preview.py, written at once: this script may be stopped at any moment.
function Write-Note([string]$text) {
    [Console]::Out.WriteLine($text)
    [Console]::Out.Flush()
}

# 'idle' (hidden, no document), 'in-use' (shown, or holding a document) or 'unknown'.
# Windows PowerShell turns a property read that fails (a busy Word rejects the call)
# into $null, without an error. So every answer is checked for its type: a failed read
# is never taken for "hidden" or for "no document".
function Get-WordState($word) {
    $visible = $word.Visible
    $documents = $word.Documents
    $count = $null
    if ($null -ne $documents) { $count = $documents.Count }
    if ($visible -isnot [bool] -or $count -isnot [int]) { return 'unknown' }
    if ($visible -or $count -gt 0) { return 'in-use' }
    return 'idle'
}

# Which WINWORD.EXE is ours: the one that appears while Word.Application starts.
# New-Object always starts a new Word; it never hands out one that is already running.
$before = @(Get-Process -Name WINWORD -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$word = New-Object -ComObject Word.Application
# From here on everything runs inside the try, so a Word started here is always dealt with.
$own = $null
$ours = $false
$quit = $false
$handedOver = $false
$exitCode = 1
try {
    # Named first, before any call into Word (which can hang): when this script is stopped
    # for running too long, preview.py stops this Word by its id and start time.
    $started = @(Get-Process -Name WINWORD -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Id })
    # More than one new Word (another program started one meanwhile): ours is unknown,
    # and then no process is ever stopped by force.
    if ($started.Count -eq 1) {
        $own = $started[0]
        Write-Note "word-pid $($own.Id) $($own.StartTime.Ticks)"
    }
    # A Word started for automation is hidden and has no document. A Word that is shown
    # or holds a document is somebody's: leave it exactly as it is.
    $state = Get-WordState $word
    if ($state -eq 'in-use') { throw 'Word.Application returned a Word that is already in use.' }
    $ours = $true
    if ($state -ne 'idle') { throw 'Word does not answer: its state could not be read.' }
    $word.DisplayAlerts = 0
    # A Word started for automation runs every macro (msoAutomationSecurityLow), and the
    # working copy has lost the file's Mark of the Web: no macro, of the file or of a
    # template it names, may run (3 = msoAutomationSecurityForceDisable; our own Word,
    # so nothing needs restoring).
    $word.AutomationSecurity = 3
    # Open(FileName, ConfirmConversions, ReadOnly, AddToRecentFiles, PasswordDocument): a
    # password given up front makes a protected file fail at once instead of asking for one.
    $document = $word.Documents.Open($Source, $false, $true, $false, 'none')
    try {
        $document.ExportAsFixedFormat($Target, 17)
    } finally {
        $document.Close([ref]0)
    }
    $exitCode = 0
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
} finally {
    # A failure from here on does not undo a PDF already made: it is reported, and
    # preview.py is told when this Word may still be running.
    if ($ours) {
        # Read again: a document may have landed in this Word meanwhile (the user opened
        # one, and Windows gave it to the Word already running).
        $state = Get-WordState $word
        try {
            if ($state -eq 'idle') {
                $word.Quit([ref]0)
                $quit = $true
            } elseif ($state -eq 'in-use') {
                # Show the Word and leave it to the user.
                $handedOver = $true
                $word.DisplayAlerts = -1
                $word.Visible = $true
            } else {
                # Neither quit (it may hold the user's document) nor shown (it may hold
                # nothing but our copy).
                [Console]::Error.WriteLine('Word does not answer: its state could not be read.')
            }
        } catch {
            [Console]::Error.WriteLine($_.Exception.Message)
        }
    }
    if ([Runtime.InteropServices.Marshal]::IsComObject($word)) {
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
    }
    if ($ours -and -not $handedOver) {
        if ($null -eq $own) {
            # Which process is ours is unknown, so none is ever stopped by force.
            if (-not $quit) { Write-Note 'word-left ?' }
        } elseif (-not $own.WaitForExit(15000)) {
            # Quit returns before Word is gone. A Word still there after 15 seconds is
            # ended, but only while it shows no window: a shown one may hold the user's document.
            $own.Refresh()
            if ($own.MainWindowHandle -ne [IntPtr]::Zero) {
                Write-Note "word-shown $($own.Id)"
            } else {
                try {
                    $own.Kill()
                } catch {
                    [Console]::Error.WriteLine($_.Exception.Message)
                    Write-Note "word-left $($own.Id)"
                }
            }
        }
    }
}
exit $exitCode
"""


class PreviewError(Exception):
    """A problem to tell the user about; `message` is already in the user's language."""

    def __init__(self, text: str, exit_code: int = ExitCode.ERROR) -> None:
        super().__init__(text)
        self.message = text
        self.exit_code = exit_code


@dataclass(frozen=True)
class Converter:
    """The program that turns a .docx into a PDF: "Word" or "LibreOffice"."""

    program: str
    path: Path


def register(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("docx", help=message("preview.help.docx"))
    parser.add_argument("--out", default=None, help=message("preview.help.out"))


def run(args: argparse.Namespace) -> int:
    warnings: list[str] = []
    source, out = Path(args.docx), None if args.out is None else Path(args.out)
    try:
        pages = page_screenshots(source, out) if is_page(source) else page_images(source, out, warnings)
    except PreviewError as problem:
        print(problem.message, file=sys.stderr)
        return problem.exit_code
    for warning in warnings:
        print(warning, file=sys.stderr)
    for page in pages:
        print(page)
    return ExitCode.OK


def page_images(docx: Path, out: Path | None = None, warnings: list[str] | None = None) -> list[Path]:
    """Write one .png per page of `docx` and return the paths in page order.

    Raises PreviewError when the file cannot be used, when neither Word nor LibreOffice
    is installed, or when the conversion fails. Messages about a success that left
    something behind (a hidden Word still running) are appended to `warnings`.
    """
    import pypdfium2

    source = checked_docx(docx)
    folder = output_folder(source, out)
    converter = find_converter()
    # ignore_cleanup_errors: a Word that was stopped by force may hold its files for a
    # moment longer. The outcome is decided by then; a copy left in the system's temp
    # folder harms nothing and must not turn that outcome into a crash.
    with tempfile.TemporaryDirectory(prefix="tm-preview-", ignore_cleanup_errors=True) as work:
        pdf = docx_to_pdf(converter, source, Path(work), warnings)
        try:
            return pdf_to_pngs(pdf, folder, source.stem)
        except pypdfium2.PdfiumError as error:  # a PDF cut off when the converter crashed
            raise PreviewError(
                message("preview.error.bad_pdf", program=converter.program, path=str(source), reason=str(error).rstrip("."))
            ) from error


def checked_docx(docx: Path) -> Path:
    """The absolute path of a .docx that exists, is a Word document and is open nowhere."""
    # abspath, not resolve(): the pages go next to the path the agent named, links included.
    source = Path(os.path.abspath(docx.expanduser()))
    if source.suffix.lower() != ".docx":
        raise PreviewError(message("preview.error.not_docx", path=str(source)), ExitCode.USAGE)
    if not source.is_file():
        raise PreviewError(message("preview.error.missing", path=str(source)))
    if is_open_elsewhere(source):
        raise PreviewError(message("preview.error.in_use", path=str(source)))
    try:
        is_word_document = _has_word_document(source)
    except OSError as error:
        reason = error.strerror or str(error)
        raise PreviewError(message("preview.error.unreadable", path=str(source), reason=reason)) from error
    if not is_word_document:
        raise PreviewError(message("preview.error.not_word", path=str(source)))
    return source


def is_open_elsewhere(path: Path) -> bool:
    """True when Word or LibreOffice has the file open for editing.

    The pages are made from the file on disk; while it is open elsewhere they would miss
    the changes not saved yet, and the next `build` could not write the file anyway.
    """
    if (path.parent / f".~lock.{path.name}#").exists():  # LibreOffice's lock file, on every system
        return True
    return os.name == "nt" and _is_kept_from_writers(path)


def _is_kept_from_writers(path: Path) -> bool:
    """Windows: True when another program has the file open and lets nobody write it.

    Word does that with a document it has open: others may read the file (so copying it
    works) but not write it. The file is opened for reading and writing and closed at
    once, never written. Python's own open() cannot tell this refusal ("sharing
    violation") from the one a read-only file gives ("access denied"); CreateFileW can.
    """
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.CreateFileW(
        str(path), _GENERIC_READ | _GENERIC_WRITE, _FILE_SHARE_ALL, None, _OPEN_EXISTING, 0, None
    )
    if handle == wintypes.HANDLE(-1).value:  # INVALID_HANDLE_VALUE
        return ctypes.get_last_error() == _ERROR_SHARING_VIOLATION
    kernel32.CloseHandle(handle)
    return False


def _has_word_document(path: Path) -> bool:
    try:
        with zipfile.ZipFile(path) as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def output_folder(source: Path, out: Path | None) -> Path:
    """Where the page images of `source` go (decided by where the .docx is, not by
    the current folder)."""
    if out is not None:
        folder = Path(os.path.abspath(out.expanduser()))
    else:
        exam_folder = project.find_project(source)
        if exam_folder is None:
            folder = source.parent
        else:
            # The.docx's own subfolder is kept (raw/ may hold an old file of the same
            # name), so the pages of two files never replace each other.
            folder = exam_folder / project.MARKER_DIR / PREVIEW_DIR / source.parent.relative_to(exam_folder)
    # Checked before Word is started, not after the wait.
    if os.path.lexists(folder) and not folder.is_dir():
        raise PreviewError(message("preview.error.write", path=str(folder), reason=os.strerror(errno.ENOTDIR)))
    return folder


def find_converter() -> Converter:
    """Word when it is installed, else LibreOffice; PreviewError when there is neither."""
    viewer = machine.find_docx_viewer()
    if not viewer.found:
        raise PreviewError(message("preview.error.no_viewer"))
    return Converter(viewer.details["program"], Path(viewer.path))


def docx_to_pdf(converter: Converter, source: Path, work: Path, warnings: list[str] | None = None) -> Path:
    """Convert a copy of `source` inside the folder `work`; return the PDF written there.

    When the PDF was made but the hidden Word may still be running, the message about
    that Word is appended to `warnings`.
    """
    # A copy: the user's file is never opened by the converter, and no lock file or
    # temporary file of Word or LibreOffice appears in the user's folder.
    copy = work / "source.docx"
    try:
        shutil.copyfile(source, copy)
    except OSError as error:
        reason = error.strerror or str(error)
        raise PreviewError(message("preview.error.unreadable", path=str(source), reason=reason)) from error
    pdf = work / "source.pdf"
    if converter.program == "Word":
        script = work / "word_to_pdf.ps1"
        script.write_text(WORD_TO_PDF_PS1, encoding="ascii")
        command, env = word_command(script, copy, pdf), windows_powershell_env()
    else:
        command, env = libreoffice_command(converter.path, work, copy), None

    try:
        completed = run_tool(command, CONVERT_TIMEOUT_SECONDS, env)
    except subprocess.TimeoutExpired as expired:
        lines = [message("preview.error.timeout", program=converter.program, seconds=f"{CONVERT_TIMEOUT_SECONDS:g}")]
        if converter.program == "Word":
            lines.extend(stop_word_left_behind(expired.stdout))
        raise PreviewError("\n".join(lines)) from expired
    except OSError as error:
        reason = error.strerror or str(error)
        raise PreviewError(message("preview.error.cannot_run", command=command[0], reason=reason)) from error

    left_behind = _word_left_messages(completed.stdout, _last_lines(completed.stderr))
    if completed.returncode != 0:
        failed = message(
            "preview.error.convert_failed",
            program=converter.program,
            path=str(source),
            returned=completed.returncode,
            reason=_last_lines(completed.stderr) or _last_lines(completed.stdout),
        )
        raise PreviewError("\n".join([failed, *left_behind]))
    if not pdf.is_file():
        no_pdf = message("preview.error.no_pdf", program=converter.program, path=str(source))
        raise PreviewError("\n".join([no_pdf, *left_behind]))
    if warnings is not None:
        warnings.extend(left_behind)
    return pdf


def _word_left_messages(script_output: str | None, reason: str) -> list[str]:
    """What to tell the user about a hidden Word the script could not end."""
    messages = []
    for kind, process in _WORD_LEFT_LINE.findall(script_output or ""):
        if kind == "shown":
            messages.append(message("preview.error.word_shown", process=process))
        elif process == "?":
            messages.append(message("preview.error.word_unknown"))
        else:
            messages.append(message("preview.error.word_left", process=process, reason=reason.rstrip(".")))
    return messages


def word_command(script: Path, source: Path, target: Path) -> list[str]:
    # Full path: a bare name would let a powershell.exe in the current (exam) folder run.
    # -ExecutionPolicy Bypass covers this one process: the default policy refuses script files.
    return [
        str(windows_powershell()), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
        "-File", str(script), "-Source", str(source), "-Target", str(target),
    ]


def windows_powershell_env() -> dict[str, str]:
    # Drop PSModulePath: inherited from a PowerShell 7 terminal it makes Windows
    # PowerShell 5.1 load PowerShell 7 modules, which fail; without it 5.1 uses its own.
    return {key: value for key, value in os.environ.items() if key.upper() != "PSMODULEPATH"}


def libreoffice_command(soffice: Path, work: Path, source: Path) -> list[str]:
    # A profile folder of its own makes this a separate LibreOffice: one the user has open
    # is neither used nor disturbed (with the shared profile, the running one would take
    # the request, or the conversion would silently do nothing).
    profile = (work / "libreoffice-profile").as_uri()
    return [
        str(soffice), "--headless", "--norestore", f"-env:UserInstallation={profile}",
        "--convert-to", "pdf", "--outdir", str(work), str(source),
    ]


def run_tool(
    command: list[str], timeout: float, env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a program without a shell and return its exit code and output.

    When it runs longer than `timeout` seconds it is stopped together with the processes
    it started, and subprocess.TimeoutExpired is raised carrying what it printed so far.
    """
    if os.name == "nt":
        # No console window pops up when the agent itself runs without one.
        own_group: dict[str, object] = {"creationflags": subprocess.CREATE_NO_WINDOW}
    else:
        own_group = {"start_new_session": True}  # its own process group, to stop it as one
    process = subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", env=env, **own_group,
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as expired:
        _stop_with_children(process)
        # Should a survivor still hold the output pipes, this raises TimeoutExpired again,
        # without the output: the caller reports the timeout either way.
        expired.stdout, expired.stderr = process.communicate(timeout=STOP_TIMEOUT_SECONDS)
        raise
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def _stop_with_children(process: subprocess.Popen[str]) -> None:
    # soffice.exe hands the work to soffice.bin; stopping only the first leaves the second.
    try:
        if os.name == "nt":
            taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
            subprocess.run(
                [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=STOP_TIMEOUT_SECONDS,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        else:
            import signal

            with contextlib.suppress(ProcessLookupError):  # already gone
                os.killpg(process.pid, signal.SIGKILL)
    finally:
        process.kill()  # does nothing when the process has ended


def stop_word_left_behind(script_output: str | None) -> list[str]:
    """Stop the hidden Word of a script that was stopped for running too long.

    Word is not a child of the script (Windows starts it), so it survives the script.
    Only the process the script named is stopped, and only while it is still that Word:
    same name and start time, so a reused process id never hits another program. A Word
    the user has open is a different process and is not touched. Nor is the named one
    once it shows a window: a document the user opened meanwhile may have landed in it.
    Returns the messages to show when the Word could not be stopped.
    """
    named = _WORD_PID_LINE.search(script_output or "")
    if named is None:
        # Stopped before it could tell which Word is its own: that Word may still run.
        return [message("preview.error.word_unknown")]
    process_id, start_ticks = named.groups()
    command = [
        str(windows_powershell()), "-NoProfile", "-NonInteractive", "-Command",
        f"$word = Get-Process -Id {process_id} -ErrorAction SilentlyContinue | "
        f"Where-Object {{ $_.ProcessName -eq 'WINWORD' -and $_.StartTime.Ticks -eq {start_ticks} }}; "
        "if ($null -eq $word) { exit 0 }; "
        f"if ($word.MainWindowHandle -ne [IntPtr]::Zero) {{ exit {STOP_REFUSED_SHOWN} }}; "
        "$word | Stop-Process -Force",
    ]
    try:
        completed = run_tool(command, STOP_TIMEOUT_SECONDS, windows_powershell_env())
    except (OSError, subprocess.TimeoutExpired) as error:
        return [message("preview.error.word_left", process=process_id, reason=str(error).rstrip("."))]
    if completed.returncode == STOP_REFUSED_SHOWN:
        return [message("preview.error.word_shown", process=process_id)]
    if completed.returncode != 0:
        return [message("preview.error.word_left", process=process_id, reason=_last_lines(completed.stderr).rstrip("."))]
    return []


def _last_lines(output: str | None, count: int = 5) -> str:
    """The last non-empty lines of a program's output, without the Word script's own lines."""
    lines = [line.strip() for line in (output or "").splitlines()]
    kept = [line for line in lines if line and not _WORD_PID_LINE.match(line) and not _WORD_LEFT_LINE.match(line)]
    return "\n".join(kept[-count:])


def pdf_to_pngs(pdf_path: Path, folder: Path, stem: str) -> list[Path]:
    """Render every page of the PDF to `<folder>/<stem>_page-001.png`,...; return the paths."""
    import pypdfium2

    document = pypdfium2.PdfDocument(pdf_path)
    try:
        count = len(document)
        digits = max(3, len(str(count)))
        targets = [folder / f"{stem}_page-{number:0{digits}d}.png" for number in range(1, count + 1)]
        try:
            folder.mkdir(parents=True, exist_ok=True)
            # Pages of an earlier, longer version must not be taken for pages of this one.
            _remove_earlier_pages(folder, stem)
            for index, target in enumerate(targets):
                _save_page(document, index, target)
        except OSError as error:
            reason = error.strerror or str(error)
            raise PreviewError(message("preview.error.write", path=str(error.filename or folder), reason=reason)) from error
    finally:
        document.close()
    return targets


def _remove_earlier_pages(folder: Path, stem: str) -> None:
    """Delete the page images this command wrote before for the same .docx, nothing else."""
    # Windows file names ignore letter case: `de.docx` and `De.docx` are the same file.
    own_name = re.compile(re.escape(stem) + r"_page-\d{3,}\.png", re.IGNORECASE if os.name == "nt" else 0)
    for entry in folder.iterdir():
        if own_name.fullmatch(entry.name) and entry.is_file():
            entry.unlink()


def _save_page(document: pypdfium2.PdfDocument, index: int, target: Path) -> None:
    page = document[index]
    try:
        bitmap = page.render(scale=RENDER_DPI / _PDF_POINTS_PER_INCH)
        try:
            # The dpi is recorded so that a figure cropped from a page image keeps its size.
            bitmap.to_pil().save(target, format="PNG", dpi=(RENDER_DPI, RENDER_DPI))
        finally:
            bitmap.close()
    finally:
        page.close()


# ---------------------------------------------------------------- Testywhere pages

# Widths of the page images: a phone and a computer screen.
PAGE_WIDTHS = (375, 1280)
# Height in pixels of one page image; a longer page gives several, top to bottom.
PAGE_TILE_HEIGHT = 6000
PAGE_SUFFIXES = (".html", ".htm")
# One run of the browser: it opens a page of a few MB that holds its own formula library.
BROWSER_TIMEOUT_SECONDS = 180
BROWSER_PROBE_SECONDS = 30
# Time inside the page for one run (`--virtual-time-budget`): its waits cost almost nothing.
PAGE_TIME_BUDGET_MS = 60000
# The browser takes its picture when that time is up, ready or not; on a busy machine the page
# may not be. The outer page then lacks its "ready" mark and the run is made again with twice
# the time, at most this many runs in all.
PAGE_ATTEMPTS = 3
# The "ready" mark: a small square of this colour at the top right of the window, beside the
# frame (the window is wider than the frame), so it is never part of an image.
_READY_MARK = (255, 0, 255)
_READY_MARK_SIZE = 8
# A headless browser window is never narrower than this; the page is drawn in a frame of the
# width wanted, at the top left of the window, and the image is cut to that width.
_BROWSER_MIN_WIDTH = 500
# Height of the frame the first time the page is measured.
_FIRST_MEASURE_HEIGHT = 1000
# The height can depend on the frame height (boxes sized by the screen height): measured again
# in a frame of the height found, at most this many times.
_MEASURE_ROUNDS = 4
_EXAM_DATA_RE = re.compile(r'(<script type="application/json" id="tm-exam-data">)(.*?)(</script>)', re.S)
_REPORT_RE = re.compile(r'<pre id="tm-preview-report">(.*?)</pre>', re.S)
_BODY_END_RE = re.compile(r"</body\s*>", re.I)
# No network: every request goes to a closed local port and no host name resolves, so the
# page shows only what it holds.
_OFFLINE_FLAGS = (
    "--proxy-server=http://127.0.0.1:9",
    "--proxy-bypass-list=<-loopback>",
    "--host-resolver-rules=MAP * ~NOTFOUND",
)

# Added to the copy of the page that is drawn. In the frame it starts the test, submits it,
# opens every explanation and tells the outer page how tall the page has become. The page sets
# data-math-ready and data-pack-ready once its formulas and its pack are in place. A failure it
# knows is reported by name (`reason`, see _DRIVER_REASONS), so that it is told in the user's
# language; any other error of the page is passed on as the page wrote it (`error`).
PAGE_DRIVER_JS = """<script>
(async () => {
  if (window.parent === window) return;
  const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
  const root = document.documentElement;
  const report = value => window.parent.postMessage({tmPreview: value}, '*');
  const known = (reason, control) => Object.assign(new Error(reason), {tmReason: {reason, control}});
  const press = async selector => { const el = typeof selector === 'string' ? document.querySelector(selector) : selector;
    if (!el) throw known('missing', String(selector)); el.click(); await pause(80); };
  try {
    const ready = () => root.hasAttribute('data-math-ready') && root.hasAttribute('data-pack-ready');
    for (let i = 0; i < 600 && !ready(); i++) await pause(50);
    if (!ready()) throw known('not_started');
    await press('#modeSeg button[data-v="test"]'); await press('#startBtn'); await pause(300);
    await press('#sideSubmit'); await pause(100); await press('.modal [data-a="1"]'); await pause(300);
    for (const toggle of document.querySelectorAll('#testBody .explain-toggle')) await press(toggle);
    await pause(300); scrollTo(0, 0); await pause(100);
    if (document.fonts) await document.fonts.ready;
    report({height: Math.ceil(root.scrollHeight)});
  } catch (error) {
    report(error && error.tmReason ? error.tmReason : {error: String(error && error.message || error)});
  }
})();
</script>"""
# What the driver reports by name: the catalog message that says it.
_DRIVER_REASONS = {"not_started": "preview.reason.not_started", "missing": "preview.reason.missing_control"}


class PageDrawError(Exception):
    """The browser ran but could not draw the page; `reason` says why, in the user's language
    (or as the page's own script wrote it, for an error of that script)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def is_page(path: Path) -> bool:
    """True for a file `preview` draws as a Testywhere page (by its extension)."""
    return path.suffix.lower() in PAGE_SUFFIXES


def page_screenshots(page: Path, out: Path | None = None) -> list[Path]:
    """Write images of the Testywhere page `page` at each of PAGE_WIDTHS; return their paths.

    The whole exam is shown: every question (a sub-exam page shows all of them), its answer and
    its explanation. Images go where those of a .docx go (`output_folder`), named
    `<page>_375px-001.png`,...; a page taller than PAGE_TILE_HEIGHT gives several per width.
    Raises PreviewError when the file is not a Testywhere page, when no browser works, or when
    the browser cannot draw it.
    """
    source, page_html = checked_page(page)
    folder = output_folder(source, out)
    browser = find_browser()
    if browser is None:
        failures = browser_failures()
        if failures:
            browsers = "; ".join(f"{path}: {reason}" for path, reason in failures)
            raise PreviewError(message("preview.error.browser_failed", path=str(source), browsers=browsers))
        raise PreviewError(message("preview.error.no_browser", path=str(source)))
    whole = whole_exam_page(page_html)
    drawn: list[tuple[int, list]] = []
    for width in PAGE_WIDTHS:
        try:
            drawn.append((width, shoot_page(browser, whole, width)))
        except subprocess.TimeoutExpired as expired:
            raise PreviewError(message("preview.error.browser_timeout", path=str(source),
                                       seconds=f"{BROWSER_TIMEOUT_SECONDS:g}")) from expired
        except PageDrawError as problem:
            raise PreviewError(message("preview.error.page_failed", path=str(source), reason=problem.reason)) from problem
        except OSError as error:
            reason = error.strerror or str(error)
            raise PreviewError(message("preview.error.cannot_run", command=str(browser), reason=reason)) from error
    return _save_page_images(drawn, folder, source.stem)


def checked_page(page: Path) -> tuple[Path, str]:
    """The absolute path and the text of a Testywhere page that `testywhere build` made."""
    from testmation.testywhere import testywhere

    source = Path(os.path.abspath(page.expanduser()))
    if not source.is_file():
        raise PreviewError(message("preview.error.missing", path=str(source)))
    try:
        page_html = source.read_text(encoding="utf-8")
    except OSError as error:
        raise PreviewError(message("preview.error.unreadable", path=str(source), reason=error.strerror or str(error))) from error
    except UnicodeDecodeError as error:
        raise PreviewError(message("preview.error.not_page", path=str(source))) from error
    if testywhere.read_page_data_or_none(page_html) is None:
        raise PreviewError(message("preview.error.not_page", path=str(source)))
    return source, page_html


def whole_exam_page(page_html: str) -> str:
    """The page with every part drawn in full: a sub-exam page would show one random set only."""
    from testmation.testywhere import testywhere, testywhere_data

    data = testywhere.read_page_data(page_html)
    for part in data.get("parts") or []:
        if isinstance(part, dict) and part.get("draw") is not None:
            part["draw"] = None
    # As testywhere_data.fill_page writes it.
    payload = testywhere_data.script_json(data, testywhere_data.newline_of(page_html))
    return _EXAM_DATA_RE.sub(lambda found: found.group(1) + payload + found.group(3), page_html, count=1)


def shoot_page(browser: Path, page_html: str, width: int) -> list[Image.Image]:
    """Images of `page_html` drawn `width` px wide with the whole exam shown, top to bottom."""
    with tempfile.TemporaryDirectory(prefix="tm-preview-page-", ignore_cleanup_errors=True) as work_name:
        work = Path(work_name)
        (work / "page.html").write_text(_with_driver(page_html), encoding="utf-8")
        height = _page_height(browser, work, width)
        tiles = []
        for index, top in enumerate(range(0, height, PAGE_TILE_HEIGHT)):
            view = work / f"view-{index + 1}.html"
            view.write_text(_frame_page(width, height, top), encoding="utf-8")
            tiles.append(_shoot_tile(browser, work, view, width, min(PAGE_TILE_HEIGHT, height - top)))
        return tiles


def _shoot_tile(browser: Path, work: Path, view: Path, width: int, tile_height: int) -> Image.Image:
    """The picture of one tile, taken once the page in the frame is ready (its mark is there)."""
    from PIL import Image

    window_width = _window_width(width)
    for attempt in range(PAGE_ATTEMPTS):
        shot = work / f"{view.stem}-{attempt + 1}.png"
        run_browser(browser, [f"--window-size={window_width},{tile_height}", "--hide-scrollbars", f"--screenshot={shot}"],
                    view.as_uri(), work, budget_ms=PAGE_TIME_BUDGET_MS * 2 ** attempt)
        if not shot.is_file():
            raise PageDrawError(message("preview.reason.no_image"))
        with Image.open(shot) as image:
            picture = image.convert("RGB")
        mark = picture.getpixel((picture.width - _READY_MARK_SIZE // 2, _READY_MARK_SIZE // 2))
        if mark == _READY_MARK:
            return picture.crop((0, 0, width, tile_height))
    raise PageDrawError(message("preview.reason.not_ready"))


def _window_width(width: int) -> int:
    """The browser window: the frame, the column of the ready mark beside it, at least the minimum."""
    return max(width + 2 * _READY_MARK_SIZE, _BROWSER_MIN_WIDTH)


def _with_driver(page_html: str) -> str:
    ends = list(_BODY_END_RE.finditer(page_html))
    if not ends:
        return page_html + PAGE_DRIVER_JS
    last = ends[-1].start()
    return page_html[:last] + PAGE_DRIVER_JS + page_html[last:]


def _frame_page(width: int, frame_height: int, top: int) -> str:
    """The page the browser opens: `page.html` in a frame `width` px wide, moved up by `top` px.

    When the frame reports, the report is written into this page (read by --dump-dom), and once
    the page is ready a mark appears at the top right of the window, beside the frame.
    """
    red, green, blue = _READY_MARK
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;overflow:hidden;background:#fff}'
        f"iframe{{position:absolute;left:0;top:{-top}px;width:{width}px;height:{frame_height}px;border:0}}"
        f"#tm-ready{{position:fixed;right:0;top:0;width:{_READY_MARK_SIZE}px;height:{_READY_MARK_SIZE}px;"
        f"background:rgb({red},{green},{blue})}}</style></head>"
        '<body><iframe src="page.html"></iframe><script>'
        "addEventListener('message', event => { const value = event.data && event.data.tmPreview; if (!value) return;"
        " const report = document.createElement('pre'); report.id = 'tm-preview-report';"
        " report.textContent = JSON.stringify(value); document.body.appendChild(report);"
        " if ('height' in value) { const mark = document.createElement('div'); mark.id = 'tm-ready'; document.body.appendChild(mark); } });"
        "</script></body></html>"
    )


def _page_height(browser: Path, work: Path, width: int) -> int:
    """Height in px of the page with everything shown, in a frame as tall as the page itself."""
    frame_height = _FIRST_MEASURE_HEIGHT
    for _ in range(_MEASURE_ROUNDS):
        view = work / "measure.html"
        view.write_text(_frame_page(width, frame_height, 0), encoding="utf-8")
        report = _measure_report(browser, work, view, width)
        if report.get("reason") in _DRIVER_REASONS:
            raise PageDrawError(message(_DRIVER_REASONS[report["reason"]], control=str(report.get("control"))))
        if "error" in report:
            raise PageDrawError(str(report["error"]))
        height = max(1, int(report["height"]))
        if height == frame_height:
            return height
        frame_height = height
    return frame_height


def _measure_report(browser: Path, work: Path, view: Path, width: int) -> dict:
    """What the page in the frame reported, with more time on each run that ended before it did."""
    for attempt in range(PAGE_ATTEMPTS):
        output = run_browser(browser, [f"--window-size={_window_width(width)},{_FIRST_MEASURE_HEIGHT}", "--dump-dom"],
                             view.as_uri(), work, budget_ms=PAGE_TIME_BUDGET_MS * 2 ** attempt)
        found = _REPORT_RE.search(output)
        if found is not None:
            return json.loads(html.unescape(found.group(1)))
    raise PageDrawError(message("preview.reason.no_report"))


def _save_page_images(drawn: list[tuple[int, list]], folder: Path, stem: str) -> list[Path]:
    targets: list[Path] = []
    try:
        folder.mkdir(parents=True, exist_ok=True)
        # Images of an earlier, longer version must not be taken for images of this one.
        own_name = re.compile(re.escape(stem) + r"_\d+px-\d{3,}\.png", re.IGNORECASE if os.name == "nt" else 0)
        for entry in folder.iterdir():
            if own_name.fullmatch(entry.name) and entry.is_file():
                entry.unlink()
        for width, tiles in drawn:
            for index, tile in enumerate(tiles, start=1):
                target = folder / f"{stem}_{width}px-{index:03d}.png"
                tile.save(target, format="PNG")
                targets.append(target)
    except OSError as error:
        reason = error.strerror or str(error)
        raise PreviewError(message("preview.error.write", path=str(error.filename or folder), reason=reason)) from error
    return targets


def browser_candidates() -> list[Path]:
    """Where Microsoft Edge and Google Chrome are installed on Windows, Edge first."""
    program_files = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
    program_files_x86 = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
    candidates = [
        program_files_x86 / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        program_files / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        program_files / "Google" / "Chrome" / "Application" / "chrome.exe",
        program_files_x86 / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe")
    return candidates


def find_browser() -> Path | None:
    """The first installed Edge or Chrome that draws a page headless, or None."""
    return probe_browsers()[0]


def browser_failures() -> list[tuple[Path, str]]:
    """Each installed browser that find_browser tried and passed over, with why (user's language)."""
    return list(probe_browsers()[1])


@functools.lru_cache(maxsize=1)
def probe_browsers() -> tuple[Path | None, tuple[tuple[Path, str], ...]]:
    """The first installed Edge or Chrome that draws a page headless (or None), and the reason
    each installed one tried before it failed.

    Each one is tried on a tiny page: a browser can be installed and still exit at once
    without drawing anything when it runs headless. One that fails is passed over for the next,
    and its reason kept, so that the user is told why rather than that there is no browser.
    """
    failures: list[tuple[Path, str]] = []
    with tempfile.TemporaryDirectory(prefix="tm-browser-probe-", ignore_cleanup_errors=True) as work_name:
        work = Path(work_name)
        probe = work / "probe.html"
        probe.write_text('<p id="x">0</p><script>document.getElementById("x").textContent = "ran";</script>',
                         encoding="utf-8")
        for candidate in browser_candidates():
            if not candidate.is_file():
                continue
            try:
                output = run_browser(candidate, ["--dump-dom"], probe.as_uri(), work, timeout=BROWSER_PROBE_SECONDS)
            except subprocess.TimeoutExpired:
                failures.append((candidate, message("preview.reason.probe_timeout", seconds=f"{BROWSER_PROBE_SECONDS:g}")))
                continue
            except OSError as error:
                failures.append((candidate, error.strerror or str(error)))
                continue
            if '<p id="x">ran</p>' in output:
                return candidate, tuple(failures)
            failures.append((candidate, message("preview.reason.probe_blank")))
    return None, tuple(failures)


def run_browser(browser: Path, extra: list[str], url: str, work: Path,
                timeout: float = BROWSER_TIMEOUT_SECONDS, budget_ms: int = PAGE_TIME_BUDGET_MS) -> str:
    """Run the browser headless and offline, with a new profile in `work`; return what it printed.

    Output goes to files, not pipes: a helper process of the browser that outlives it would
    keep a pipe open. Every process the browser starts ends with this call. Raises
    subprocess.TimeoutExpired when it runs longer than `timeout` seconds.
    """
    run_folder = Path(tempfile.mkdtemp(prefix="run-", dir=work))
    command = [
        str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
        "--disable-extensions", "--disable-background-networking", f"--user-data-dir={run_folder / 'profile'}",
        *_OFFLINE_FLAGS, f"--virtual-time-budget={budget_ms}", *extra, url,
    ]
    out_path = run_folder / "out.txt"
    group = _ProcessGroup()
    try:
        with out_path.open("wb") as out, (run_folder / "err.txt").open("wb") as err:
            if os.name == "nt":
                own: dict[str, object] = {"creationflags": subprocess.CREATE_NO_WINDOW}
            else:
                own = {"start_new_session": True}
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err, **own)
            try:
                group.add(process)
                process.wait(timeout=timeout)
            except BaseException:  # stopped by time, by a failure or by the user: the browser goes too
                process.kill()
                process.wait()
                raise
    finally:
        group.close()
    return out_path.read_text(encoding="utf-8", errors="replace")


class _ProcessGroup:
    """The browser and every process it starts, ended together on close.

    Windows: a job object that kills its processes when it is closed (browsers leave helper
    processes behind, such as Edge's crash handler). Elsewhere: the browser's own session.
    """

    def __init__(self) -> None:
        self.handle = None
        self.session: int | None = None
        if os.name != "nt":
            return
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32 = kernel32
        self.handle = kernel32.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")

        class _Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class _Io(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in ("r", "w", "o", "rb", "wb", "ob")]

        class _Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", _Basic), ("IoInfo", _Io), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        info = _Extended()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel32.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            error = ctypes.get_last_error()
            kernel32.CloseHandle(self.handle)
            raise OSError(error, "SetInformationJobObject failed")

    def add(self, process: subprocess.Popen) -> None:
        if self.handle is None:
            self.session = process.pid
            return
        import ctypes

        process_handle = self.kernel32.OpenProcess(0x0101, False, process.pid)  # SET_QUOTA | TERMINATE
        if not process_handle:
            raise OSError(ctypes.get_last_error(), "OpenProcess failed")
        try:
            # A browser that has already ended cannot join; only a running one is an error.
            if not self.kernel32.AssignProcessToJobObject(self.handle, process_handle) and process.poll() is None:
                raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject failed")
        finally:
            self.kernel32.CloseHandle(process_handle)

    def close(self) -> None:
        if self.handle is not None:
            self.kernel32.CloseHandle(self.handle)
            self.handle = None
        elif self.session is not None:
            import signal

            with contextlib.suppress(ProcessLookupError):  # nothing of it is left
                os.killpg(self.session, signal.SIGKILL)
            self.session = None
