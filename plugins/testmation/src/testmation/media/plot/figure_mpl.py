"""Matplotlib renderer of the `figure` command: a `.py` script becomes a `.png`.

the image is written next to the script, inside or outside an exam
folder alike; the background is solid white unless `--transparent` is given; no `.jpg` copy
is made (`build` converts to JPEG when the image goes into a file).

The script is untrusted in the sense that it may be wrong: it runs in a child Python process
(this interpreter, so the plugin's Matplotlib), from its own folder, as `python script.py`
would run it. Whatever the script does (raise, call `sys.exit`, kill its process, loop for
ever), the plugin process only reports it: the error line is shown, the previous image is
kept, and the next figure renders as usual.

The child is this module run with `-m`: `_child_main` runs the script, saves the current
figure into a temporary file next to the target and writes a small JSON report; the parent
turns the report into catalog messages and moves the image into place.
"""

from __future__ import annotations

import importlib.util
import io
import json
import linecache
import os
import runpy
import secrets
import subprocess
import sys
import tempfile
import traceback
from collections.abc import Mapping
from pathlib import Path

from testmation.cli import ExitCode
from testmation.i18n import message

# A figure script that runs longer than this is stopped (an endless loop, a blocking call).
TIMEOUT_SECONDS = 120

# 200 dpi gives 1280 x 960 px for Matplotlib's default 6.4 x 4.8 in figure: sharp in Word,
# under the 1600 px JPEG width of F25.
DPI = 200

WHITE = (255, 255, 255)


def render(source: Path, transparent: bool = False) -> int:
    """`figure` for a `.py` file: write `source.with_suffix(".png")` and announce it."""
    target = Path(os.path.abspath(source)).with_suffix(".png")
    result = draw(source, target, transparent=transparent)
    if result == ExitCode.OK:
        print(message("figure.mpl.saved", path=str(target)))
    return result


def draw(
    source: Path,
    target: Path,
    *,
    transparent: bool = False,
    extra_env: Mapping[str, str] | None = None,
) -> int:
    """Run the Matplotlib script `source` and save its current figure as the PNG `target`.

    `extra_env` adds environment variables for the script (`animate` passes TM_FRAME and
    TM_FRAMES). Errors are printed to stderr; `target` is replaced only on success. Returns
    an ExitCode and prints nothing on success, so callers word their own result.
    """
    source = Path(os.path.abspath(source))
    target = Path(os.path.abspath(target))
    if importlib.util.find_spec("matplotlib") is None:
        print(message("figure.mpl.no_matplotlib", path=str(source)), file=sys.stderr)
        return ExitCode.ERROR

    # Same folder as the target, so the final move is an atomic rename on the same disk.
    partial = target.with_name(f".{target.stem}.{secrets.token_hex(4)}.part")
    try:
        # A process the script started may still hold the output files open (Windows), so
        # an undeletable leftover in the temp folder must not turn a success into an error.
        with tempfile.TemporaryDirectory(prefix="tm-figure-", ignore_cleanup_errors=True) as work:
            report = _run_child(source, partial, Path(work), transparent, extra_env)
        if report is None:
            _say_old_image_kept(target)
            return ExitCode.ERROR
        if report["status"] != "ok":
            _print_failure(source, target, report)
            _say_old_image_kept(target)
            return ExitCode.ERROR
        return _move_into_place(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def _run_child(
    source: Path,
    partial: Path,
    work: Path,
    transparent: bool,
    extra_env: Mapping[str, str] | None,
) -> dict | None:
    """Run the script in a child process; return its report, or None after printing why there is none.

    The child's output goes to files, not pipes: a process the script leaves running (a
    viewer, a server) inherits them, and waiting for pipes to close would wait for it too.
    """
    env = dict(os.environ)
    env.update(extra_env or {})
    env["MPLBACKEND"] = "Agg"
    env["PYTHONIOENCODING"] = "utf-8"
    report_path = work / "report.json"
    command = [
        sys.executable,
        "-P",  # never import from the script's folder before the runner is loaded
        "-X", "utf8",  # open() in the script reads UTF-8 (Vietnamese data files)
        "-m", "testmation.media.plot.figure_mpl",
        str(source), str(partial), str(report_path), "1" if transparent else "0",
    ]
    stdout_path, stderr_path = work / "stdout.txt", work / "stderr.txt"
    with open(stdout_path, "wb") as stdout, open(stderr_path, "wb") as stderr:
        child = subprocess.Popen(
            command,
            cwd=source.parent,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            start_new_session=os.name != "nt",  # its own process group, see _stop_process_tree
        )
        try:
            returncode = child.wait(timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            _stop_process_tree(child)
            returncode = None
    _forward(stdout_path.read_bytes(), stderr_path.read_bytes())
    if returncode is None:
        print(message("figure.mpl.timeout", path=str(source), seconds=TIMEOUT_SECONDS), file=sys.stderr)
        return None
    if not report_path.is_file():
        # The process ended before reporting: os._exit, a crash, or Ctrl+C in the script.
        print(message("figure.mpl.crashed", path=str(source), status=returncode), file=sys.stderr)
        return None
    return json.loads(report_path.read_text(encoding="utf-8"))


def _stop_process_tree(child: subprocess.Popen) -> None:
    """Stop the child and every process the script started from it, then reap the child."""
    if os.name == "nt":
        # /T also ends the processes the child started; the child is still alive here, so
        # Windows still knows which processes are its descendants.
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(child.pid)],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,  # the kill() below still ends the child if taskkill could not
        )
        child.kill()
    else:
        import signal

        os.killpg(child.pid, signal.SIGKILL)
    child.wait()


def _forward(stdout: bytes, stderr: bytes) -> None:
    """Pass on what the script printed (its own output, Matplotlib warnings)."""
    if stdout:
        sys.stdout.write(stdout.decode("utf-8", errors="replace"))
    if stderr:
        sys.stderr.write(stderr.decode("utf-8", errors="replace"))


def _print_failure(source: Path, target: Path, report: dict) -> None:
    status = report["status"]
    if status == "no_figure":
        print(message("figure.mpl.no_figure", path=str(source)), file=sys.stderr)
    elif status == "write_failed":
        print(message("figure.mpl.write_failed", path=str(target), reason=report["reason"]), file=sys.stderr)
    elif report.get("line") is not None:
        print(
            message(
                "figure.mpl.error_at_line",
                path=str(source),
                line=report["line"],
                line_text=report["line_text"],
                error=report["error"],
            ),
            file=sys.stderr,
        )
    else:
        print(message("figure.mpl.error", path=str(source), error=report["error"]), file=sys.stderr)


def _say_old_image_kept(target: Path) -> None:
    if target.is_file():
        print(message("figure.mpl.kept_old", path=str(target)), file=sys.stderr)


def _move_into_place(partial: Path, target: Path) -> int:
    try:
        os.replace(partial, target)
    except OSError as error:
        # For example the old image is open in a viewer that locks it (Windows).
        print(message("figure.mpl.save_failed", path=str(target), reason=error.strerror or str(error)), file=sys.stderr)
        _say_old_image_kept(target)
        return ExitCode.ERROR
    return ExitCode.OK


# ---------------------------------------------------------------------------
# Child process: python -m testmation.figure_mpl <source> <image> <report> <0|1>


def _child_main(argv: list[str]) -> None:
    source, image_path, report_path, transparent_flag = argv
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Loaded now, before bytecode writing is turned off for the script (see _run_script).
    import PIL.Image  # noqa: F401

    # Agg cannot show a window; scripts written for a desktop often end with plt.show().
    plt.show = _ignore_show
    script = Path(source)
    formulas = _FormulaLines(script)
    formulas.watch_labels()
    report, script_globals = _run_script(script)
    if report is None:
        report = _save_figure(plt, script_globals, script, formulas, Path(image_path), transparent_flag == "1")
    Path(report_path).write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")


def _ignore_show(*args: object, **kwargs: object) -> None:
    return None


def _run_script(script: Path) -> tuple[dict | None, dict]:
    """Run the script as `__main__`, like `python script.py`.

    Returns (error report or None when it finished normally, the script's global names).
    """
    # Matplotlib is loaded (and its bytecode cached as usual) by now; helper modules next to
    # the script must not leave a __pycache__ folder in the user's (exam) folder.
    sys.dont_write_bytecode = True
    sys.argv = [str(script)]
    sys.path.insert(0, str(script.parent))
    try:
        script_globals = runpy.run_path(str(script), run_name="__main__")
    except SystemExit as stop:
        if stop.code in (None, 0):
            return None, {}
        return _error_report(stop, script), {}
    except Exception as error:  # reported to the parent with its line, never swallowed
        return _error_report(error, script), {}
    return None, script_globals


def _figure_to_save(plt, script_globals: dict):
    """pyplot's current figure; else the one Figure the script built without pyplot; else None."""
    if plt.get_fignums():
        return plt.gcf()
    from matplotlib.figure import Figure

    # `fig = Figure()` (the object-oriented style) never registers with pyplot, so it has no
    # pyplot number. A pyplot figure the script closed keeps its number and stays closed.
    built = {
        id(value): value
        for value in script_globals.values()
        if isinstance(value, Figure) and getattr(value, "number", None) is None
    }
    if len(built) == 1:
        return next(iter(built.values()))
    return None


def _save_figure(
    plt, script_globals: dict, script: Path, formulas: _FormulaLines, image_path: Path, transparent: bool
) -> dict:
    figure = _figure_to_save(plt, script_globals)
    if figure is None:
        return {"status": "no_figure"}
    try:
        png = _render_png(figure, transparent)
    except Exception as error:  # a bad label fails only when drawn; reported like a script error
        report = _error_report(error, script)
        if report["line"] is None:
            line = formulas.line_of_bad_formula(figure)
            if line is not None:
                report.update(line=line, line_text=linecache.getline(str(script), line).strip())
        return report
    try:
        image_path.write_bytes(png)
    except OSError as error:  # the target folder, not the script: missing, full or read-only
        return {"status": "write_failed", "reason": error.strerror or str(error)}
    return {"status": "ok"}


class _FormulaLines:
    """Remembers the script line that set each label holding a formula (`$...$`).

    A bad formula only fails when the figure is drawn, after the script has ended, so the
    traceback holds no line of the script; this names the line that set the label instead.
    """

    def __init__(self, script: Path) -> None:
        from weakref import WeakKeyDictionary

        self._script = script
        self._lines: WeakKeyDictionary = WeakKeyDictionary()  # Text -> line in the script
        self._is_script_file: dict[str, bool] = {}

    def watch_labels(self) -> None:
        """Wrap Text.set_text, which every way of setting a label goes through (also Text())."""
        from matplotlib import cbook
        from matplotlib.text import Text

        original_set_text = Text.set_text
        lines = self

        def set_text(text, s):
            original_set_text(text, s)
            if cbook.is_math_text(text.get_text()):
                lines._remember(text)
            else:
                lines._lines.pop(text, None)

        Text.set_text = set_text

    def _remember(self, text) -> None:
        # The innermost frame in the script: the line itself, or the line that called a helper.
        frame = sys._getframe(1)
        while frame is not None:
            if self._in_script(frame.f_code.co_filename):
                self._lines[text] = frame.f_lineno
                return
            frame = frame.f_back

    def _in_script(self, filename: str) -> bool:
        if filename not in self._is_script_file:
            self._is_script_file[filename] = _same_file(filename, self._script)
        return self._is_script_file[filename]

    def line_of_bad_formula(self, figure) -> int | None:
        """The script line of the first label in `figure` whose formula cannot be parsed."""
        from matplotlib.mathtext import MathTextParser
        from matplotlib.text import Text

        parser = MathTextParser("path")
        for text in figure.findobj(Text):
            line = self._lines.get(text)
            # Settings given after the text (usetex=, parse_math=) decide whether it is a formula.
            if line is None or text.get_usetex() or not text.get_parse_math():
                continue
            try:
                parser.parse(text.get_text(), 72, text.get_fontproperties())
            except ValueError:  # the parse error itself is already in the report
                return line
        return None


def _render_png(figure, transparent: bool) -> bytes:
    """Draw the figure as PNG bytes; written to disk separately, so a drawing error and a
    write error are told apart."""
    buffer = io.BytesIO()
    if transparent:
        figure.savefig(buffer, format="png", dpi=DPI, bbox_inches="tight", transparent=True)
        return buffer.getvalue()
    figure.savefig(buffer, format="png", dpi=DPI, bbox_inches="tight")
    return _flatten_on_white(buffer.getvalue())


def _flatten_on_white(png: bytes) -> bytes:
    """An RGB PNG: whatever the script made see-through lands on white."""
    from PIL import Image

    with Image.open(io.BytesIO(png)) as drawn:
        rgba = drawn.convert("RGBA")
    flat = Image.new("RGB", rgba.size, WHITE)
    flat.paste(rgba, mask=rgba.getchannel("A"))
    result = io.BytesIO()
    flat.save(result, format="PNG")
    return result.getvalue()


def _error_report(error: BaseException, script: Path) -> dict:
    """The error and the line of the script where it happened (the last frame in the script)."""
    line: int | None = None
    line_text = ""
    if isinstance(error, SyntaxError) and error.filename and _same_file(error.filename, script):
        line, line_text = error.lineno, (error.text or "").strip()
        error_text = f"{type(error).__name__}: {error.msg}"  # IndentationError is a SyntaxError too
    else:
        for frame in traceback.extract_tb(error.__traceback__):
            if _same_file(frame.filename, script):
                line, line_text = frame.lineno, (frame.line or "").strip()
        detail = str(error)
        error_text = f"{type(error).__name__}: {detail}" if detail else type(error).__name__
    return {"status": "error", "line": line, "line_text": line_text, "error": error_text}


def _same_file(name: str, script: Path) -> bool:
    return os.path.normcase(os.path.abspath(name)) == os.path.normcase(str(script))


if __name__ == "__main__":
    _child_main(sys.argv[1:])
