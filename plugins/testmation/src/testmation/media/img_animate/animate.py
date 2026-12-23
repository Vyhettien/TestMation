"""`animate`: combine frames into an animation, `.gif` by default.

Frames come from one of two places:
- a figure source that draws one frame per run: a `.tex` file is compiled once per frame
  with the macros `\\tmframe` (1... N) and `\\tmframes` (N) defined in front of its first
  line; a `.py` file is run once per frame with the environment variables `TM_FRAME`
  (1... N) and `TM_FRAMES` (N). The renderers of `figure` do the drawing.
  A source that should also work with `figure` defines defaults with
  `\\providecommand{\\tmframe}{1}` or `os.environ.get("TM_FRAME", "1")`.
- a sequence of existing images, such as the `.png` files `tm-tex-img` made: each image is
  one frame, in the order given (a glob pattern is expanded in natural order: 2 before 10).

The `.gif` is made with Pillow, without ffmpeg. An `.mp4` is made only when asked for
(`--format mp4`, an `--out` ending in `.mp4`, or the `figures.animation_format` setting)
and only with ffmpeg, which the command looks for and never installs. ffmpeg builds differ:
the frames are given as raw RGB (no PNG decoder needed) and the first H.264 encoder the
build has is used; when the ffmpeg on PATH has none, the plugin's own copy is tried.

Where the result goes: next to the source file; for a sequence of images next to
the first image, or where `--out` says. Inside an exam folder (decided by where the input
is) the last frame is also written as a JPEG with the animation's name (`hinh01.gif` ->
`hinh01.jpg`) for `build` to put in the `.docx`; outside one it is not.

Every file is built in a temporary folder first and moved into place at the end, so a
failure leaves the previous animation as it was and nothing half-written next to the source.
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from testmation.media import images
from testmation.core import machine, settings
from testmation.exam import project
from testmation.cli import ExitCode
from testmation.i18n import message

if TYPE_CHECKING:
    from PIL import Image

FORMATS = ("gif", "mp4")
SOURCE_SUFFIXES = (".tex", ".py")
FORMAT_SETTING = "figures.animation_format"

DEFAULT_FRAMES = 20
MIN_FRAMES = 2
# Every frame of a .tex or.py source is a full compile or a Python run, and Pillow keeps
# all frames of a GIF in memory while writing it; 200 frames is 20 s at the default speed.
# The same limit holds for a sequence of images.
MAX_FRAMES = 200
DEFAULT_FPS = 10
# GIF delays are counted in hundredths of a second, and browsers slow a delay under 0.02 s
# down to 0.1 s, so 50 frames per second is the fastest a GIF really plays.
MAX_FPS = 50

# a heavier.gif gets a warning in the final report. 5 MB as Windows shows sizes.
GIF_WARNING_BYTES = 5 * 1024 * 1024
REPORT_NAME = "report.md"

# Name of a sequence's animation when the first image's name is only a number ("001.png").
DEFAULT_NAME = "animation"
FFMPEG_TIMEOUT_SECONDS = 300
FFMPEG_PROBE_TIMEOUT_SECONDS = 60
FFMPEG_LOG_LINES = 20
# H.264 encoders in order of preference. libx264 is missing from LGPL builds of ffmpeg,
# which often have libopenh264 or, on Windows, the Media Foundation encoder instead.
H264_ENCODERS = ("libx264", "libopenh264", "h264_mf")

# Normalized frames in the work folder; for an .mp4 they are also joined into one raw file.
_FRAME_NAME = "frame_{:05d}.png"
_RAW_FRAMES_NAME = "frames.rgb"
_GLOB_CHARACTERS = frozenset("*?[")
# What animate writes next to the frames: the animation and its last frame.
_RESULT_SUFFIXES = (".gif", ".mp4", ".jpg")
WHITE = (255, 255, 255)


class AnimateError(Exception):
    """The animation could not be made. `lines` are printed to stderr; `exit_code` is returned."""

    def __init__(self, exit_code: ExitCode, *lines: str) -> None:
        super().__init__(lines[0] if lines else "")
        self.exit_code = exit_code
        self.lines = list(lines)


def register(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("inputs", nargs="+", metavar="INPUT", help=message("animate.help.inputs"))
    parser.add_argument(
        "--frames",
        type=_whole_number("--frames", MIN_FRAMES, MAX_FRAMES),
        default=None,
        help=message("animate.help.frames", default=DEFAULT_FRAMES, low=MIN_FRAMES, high=MAX_FRAMES),
    )
    parser.add_argument(
        "--fps",
        type=_whole_number("--fps", 1, MAX_FPS),
        default=DEFAULT_FPS,
        help=message("animate.help.fps", default=DEFAULT_FPS, high=MAX_FPS),
    )
    parser.add_argument("--format", choices=FORMATS, default=None, help=message("animate.help.format"))
    parser.add_argument("--out", default=None, help=message("animate.help.out"))


def run(args: argparse.Namespace) -> int:
    try:
        return _animate(args)
    except AnimateError as error:
        for line in error.lines:
            print(line, file=sys.stderr)
        return error.exit_code


# --- the command ------------------------------------------------------------------------------


def _animate(args: argparse.Namespace) -> int:
    source = _source_of(args.inputs)
    if source is not None:
        if args.out is not None:
            raise AnimateError(ExitCode.USAGE, message("animate.error.out_with_source"))
        if not source.is_file():
            raise AnimateError(ExitCode.ERROR, message("animate.error.missing", path=str(source)))
        inputs = [source]
        out_file, out_folder = None, None
    else:
        if args.frames is not None:
            raise AnimateError(ExitCode.USAGE, message("animate.error.frames_with_images"))
        inputs = expand_inputs(args.inputs)
        if len(inputs) < MIN_FRAMES:
            raise AnimateError(ExitCode.USAGE, message("animate.error.too_few", count=len(inputs)))
        if len(inputs) > MAX_FRAMES:
            raise AnimateError(ExitCode.USAGE, message("animate.error.too_many", count=len(inputs), high=MAX_FRAMES))
        out_file, out_folder = _parse_out(args.out)

    output_format = _choose_format(args.format, out_file)
    if out_file is not None:
        target = out_file
    else:
        folder = out_folder or inputs[0].parent
        stem = source.stem if source is not None else sequence_stem(inputs[0])
        target = folder / f"{stem}.{output_format}"
    # inside or outside an exam folder is decided by where the input is.
    exam_root = project.find_project(inputs[0])
    last_frame = target.with_name(target.stem + ".jpg") if exam_root is not None else None
    _refuse_overwriting_inputs([target, last_frame], inputs)
    _refuse_replacing_another_image(last_frame, target)

    ffmpeg, encoder = find_mp4_ffmpeg() if output_format == "mp4" else (None, H264_ENCODERS[0])

    # A process the .py script started may still hold files open (Windows), so an
    # undeletable leftover in the temporary folder must not turn a success into an error.
    with tempfile.TemporaryDirectory(prefix="testmation-animate-", ignore_cleanup_errors=True) as work_name:
        work = Path(work_name)
        if source is not None:
            frames = args.frames or DEFAULT_FRAMES
            raw_frames = render_source_frames(source, frames, work / "raw")
        else:
            raw_frames = inputs
        normalized = normalize_frames(raw_frames, work, even=output_format == "mp4")
        built = work / f"animation.{output_format}"
        if ffmpeg is None:
            write_gif(normalized, args.fps, built)
        else:
            write_mp4(normalized, args.fps, built, ffmpeg, encoder=encoder)
        built_last = write_last_frame(normalized[-1], work / "last") if last_frame is not None else None
        # Only now, after every frame worked: a failed run leaves no new (empty) folder behind.
        _make_folder(target.parent)
        place(built, target)
        if built_last is not None and last_frame is not None:
            place(built_last, last_frame)

    print(message("animate.done", path=str(target), frames=len(normalized), fps=args.fps))
    if last_frame is not None:
        print(message("animate.done_last_frame", path=str(last_frame)))
    else:
        print(message("animate.outside_exam"))
    if output_format == "gif":
        _warn_if_heavy(target, exam_root)
    return ExitCode.OK


def _source_of(raw_inputs: list[str]) -> Path | None:
    """The `.tex` or `.py` source when the input is one; None for a sequence of images.

    Raises AnimateError (usage) for a source mixed with other inputs, or several sources.
    """
    has_source = any(Path(raw).suffix.lower() in SOURCE_SUFFIXES for raw in raw_inputs)
    if not has_source:
        return None
    if len(raw_inputs) != 1:
        raise AnimateError(ExitCode.USAGE, message("animate.error.mixed"))
    return _abs_path(raw_inputs[0])


def expand_inputs(raw_inputs: list[str]) -> list[Path]:
    """The image files named: each path as given, in the order given; a glob pattern (`*`, `?`,
    `[`) gives its matches in natural order. Raises AnimateError for a missing file or a
    pattern that matches nothing."""
    found: list[Path] = []
    for raw in raw_inputs:
        path = _abs_path(raw)
        if not path.exists() and _GLOB_CHARACTERS & set(raw):
            matches = [match for match in _glob(path) if match.is_file()]
            if not matches:
                raise AnimateError(ExitCode.ERROR, message("animate.error.no_match", pattern=str(path)))
            found.extend(_without_earlier_results(sorted(matches, key=_natural_key)))
            continue
        if not path.exists():
            raise AnimateError(ExitCode.ERROR, message("animate.error.missing", path=str(path)))
        found.append(path)
    return found


def _without_earlier_results(matches: list[Path]) -> list[Path]:
    """A pattern such as `hinh01*` also matches what an earlier run made from those frames
    (`hinh01.gif`, `hinh01.mp4`, the last frame `hinh01.jpg`). Those are left out, with a note.
    Only a file that is surely such a result is left out (see `_is_earlier_result`): anything
    else stays a frame, so the check against overwriting an input refuses rather than
    replaces a frame of the user."""
    frame_suffixes: dict[str, set[str]] = {}
    for match in matches:
        name = sequence_stem(match)
        if name != match.stem:  # a numbered frame: `hinh01_1.png` -> `hinh01`
            frame_suffixes.setdefault(name.casefold(), set()).add(match.suffix.lower())
    kept = []
    for match in matches:
        if _is_earlier_result(match, frame_suffixes):
            print(message("animate.note.skipped_result", path=str(match)), file=sys.stderr)
            continue
        kept.append(match)
    return kept


def _is_earlier_result(match: Path, frame_suffixes: dict[str, set[str]]) -> bool:
    """Whether `match` is surely what an earlier run wrote from numbered frames, given
    `frame_suffixes` (animation name -> the suffixes of its numbered frames). It must have
    the animation name, and not the type of those frames (a GIF among GIF frames, or a JPEG
    among JPEG frames, may just as well be a frame). Then:
    - an `.mp4` is one (it can never be a frame);
    - a `.gif` is one when it has at least MIN_FRAMES frames (animate never writes fewer);
    - a `.jpg` is one only inside an exam (animate writes no.jpg outside one), next to a
      .gif or.mp4 of the same name that is itself an earlier result."""
    suffix = match.suffix.lower()
    suffixes_of_frames = frame_suffixes.get(match.stem.casefold())
    if suffix not in _RESULT_SUFFIXES or suffixes_of_frames is None or suffix in suffixes_of_frames:
        return False
    if suffix == ".mp4":
        return True
    if suffix == ".gif":
        return _frame_count(match) >= MIN_FRAMES
    if project.find_project(match) is None:
        return False
    animations = (match.with_suffix(f".{output_format}") for output_format in FORMATS)
    return any(animation.is_file() and _is_earlier_result(animation, frame_suffixes) for animation in animations)


def _frame_count(gif: Path) -> int:
    """How many frames the image file has; 0 when Pillow cannot read it (then it is no
    result of animate, and reading it as a frame reports the problem)."""
    from PIL import Image as pillow
    from PIL import UnidentifiedImageError

    try:
        with pillow.open(gif) as image:
            return getattr(image, "n_frames", 1)
    except (UnidentifiedImageError, pillow.DecompressionBombError, OSError):
        return 0


def _glob(pattern: Path) -> list[Path]:
    """The matches of an absolute `pattern`. The folders of it that exist as written are taken
    literally, so a folder named `Đề [2024]` is a folder and not a character class."""
    base = next((folder for folder in pattern.parents if folder.is_dir()), None)
    if base is None:
        return [Path(match) for match in glob.glob(str(pattern))]
    rest = pattern.relative_to(base)
    return [base / match for match in glob.glob(str(rest), root_dir=base)]


def sequence_stem(first_image: Path) -> str:
    """The animation's name for a sequence of images: the first image's name without its
    frame number (`khung 01.png` -> `khung`, `hinh01_1.png` -> `hinh01`)."""
    stem = re.sub(r"\d+$", "", first_image.stem).rstrip(" ._-")
    return stem or DEFAULT_NAME


def _parse_out(raw_out: str | None) -> tuple[Path | None, Path | None]:
    """`--out` as (output file, None) or (None, output folder); (None, None) when absent."""
    if raw_out is None:
        return None, None
    out = _abs_path(raw_out)
    if out.is_dir():
        return None, out
    suffix = out.suffix.lower()
    if suffix in (".gif", ".mp4"):
        return out, None
    if not suffix:
        return None, out
    raise AnimateError(ExitCode.USAGE, message("animate.error.out_suffix", path=str(out)))


def _choose_format(asked: str | None, out_file: Path | None) -> str:
    """`--format`, else the suffix of `--out`, else the `figures.animation_format` setting
    (default gif). A `--format` that contradicts `--out` is a usage error."""
    named = out_file.suffix.lower().lstrip(".") if out_file is not None else None
    if asked is not None and named is not None and asked != named:
        raise AnimateError(ExitCode.USAGE, message("animate.error.out_format", path=str(out_file), format=asked))
    if asked is not None:
        return asked
    if named is not None:
        return named
    try:
        configured = settings.get_value(FORMAT_SETTING)
    except settings.SettingsError as error:
        raise AnimateError(ExitCode.ERROR, error.message) from error
    return str(configured) if configured in FORMATS else "gif"


def _refuse_overwriting_inputs(outputs: list[Path | None], inputs: list[Path]) -> None:
    taken = {_same_file_key(path) for path in inputs}
    for output in outputs:
        if output is not None and _same_file_key(output) in taken:
            raise AnimateError(ExitCode.USAGE, message("animate.error.overwrites_input", path=str(output)))


def _refuse_replacing_another_image(last_frame: Path | None, target: Path) -> None:
    """The last-frame JPEG may replace only the last frame of an earlier run of an animation
    with the same name (its .gif or.mp4 is next to it). Any other image with that name
    belongs to the exam (for example one `intake crop` wrote) and is never replaced."""
    if last_frame is None or not last_frame.exists():
        return
    if any(last_frame.with_suffix(f".{output_format}").is_file() for output_format in FORMATS):
        return
    raise AnimateError(
        ExitCode.USAGE, message("animate.error.last_frame_taken", path=str(last_frame), name=target.name)
    )


def find_mp4_ffmpeg() -> tuple[Path, str]:
    """The ffmpeg to make an .mp4 with, and the H.264 encoder to use: ffmpeg on PATH, or the
    copy the `mp4` extra brings into the plugin's environment when the one on PATH has no
    H.264 encoder. Raises AnimateError when there is no ffmpeg, or none that can."""
    candidates = _ffmpeg_candidates()
    if not candidates:
        raise AnimateError(ExitCode.ERROR, message("animate.error.no_ffmpeg"))
    reasons: list[str] = []
    for ffmpeg in candidates:
        encoder, reason = _h264_encoder(ffmpeg)
        if encoder is not None:
            return ffmpeg, encoder
        reasons.append(reason)
    raise AnimateError(ExitCode.ERROR, *reasons, message("animate.error.no_usable_ffmpeg"))


def _ffmpeg_candidates() -> list[Path]:
    """ffmpeg on PATH first, then the plugin's own copy (imageio-ffmpeg) if it is another file."""
    env_dir = Path(sys.prefix)
    tool = machine.find_ffmpeg(env_dir)
    if not tool.found:
        return []
    candidates = [Path(tool.path)]
    if tool.details.get("source") != "imageio-ffmpeg":
        binaries = machine.env_site_packages(env_dir) / "imageio_ffmpeg" / "binaries"
        bundled = sorted(binaries.glob("ffmpeg*")) if binaries.is_dir() else []
        if bundled and _same_file_key(bundled[0]) != _same_file_key(candidates[0]):
            candidates.append(bundled[0])
    return candidates


def _h264_encoder(ffmpeg: Path) -> tuple[str | None, str]:
    """(the first of H264_ENCODERS this ffmpeg has, "") or (None, why it cannot be used)."""
    try:
        completed = subprocess.run(
            [str(ffmpeg), "-hide_banner", "-encoders"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=FFMPEG_PROBE_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return None, message("animate.error.ffmpeg_timeout", seconds=FFMPEG_PROBE_TIMEOUT_SECONDS)
    except OSError as error:
        return None, message("animate.error.ffmpeg_cannot_run", program=str(ffmpeg), reason=error.strerror or str(error))
    # Lines look like " V....D libx264 libx264 H.264 / AVC...": the flags, then the name.
    video_encoders = {
        words[1]
        for words in map(str.split, (completed.stdout or "").splitlines())
        if len(words) >= 2 and words[0].startswith("V")
    }
    for encoder in H264_ENCODERS:
        if encoder in video_encoders:
            return encoder, ""
    return None, message("animate.error.ffmpeg_no_h264", program=str(ffmpeg), encoders=", ".join(H264_ENCODERS))


def _make_folder(folder: Path) -> None:
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise AnimateError(
            ExitCode.ERROR, message("animate.error.write", path=str(folder), reason=error.strerror or str(error))
        ) from error


# --- frames from a source file ----------------------------------------------------------------


def render_source_frames(source: Path, frames: int, work: Path) -> list[Path]:
    """Run `source` (`.tex` or `.py`, absolute path) once per frame; return the PNG of each
    frame, written in `work`. Raises AnimateError naming the frame that failed."""
    work.mkdir(parents=True, exist_ok=True)
    if source.suffix.lower() == ".tex":
        return _tex_frames(source, frames, work)
    return _py_frames(source, frames, work)


def _tex_frames(source: Path, frames: int, work: Path) -> list[Path]:
    from testmation.media.tex_img import figure_tex

    try:
        _engine, program = figure_tex.tex_engine()
    except figure_tex.TexFigureError as error:
        raise AnimateError(ExitCode.ERROR, error.text, *error.log_lines) from error
    rendered = []
    most_pages = 1
    for index in range(1, frames + 1):
        # One line, no newline: the source's line numbers in TeX errors stay right.
        prefix = f"\\def\\tmframe{{{index}}}\\def\\tmframes{{{frames}}}"
        try:
            pdf = figure_tex.compile_pdf(source, program, work, prefix=prefix)
            image, pages = figure_tex.render_pdf_page(pdf, transparent=False)
        except figure_tex.TexFigureError as error:
            raise AnimateError(
                ExitCode.ERROR,
                error.text,
                *error.log_lines,
                message("animate.error.frame_failed", frame=index, frames=frames),
            ) from error
        target = work / f"raw_{index:05d}.png"
        image.save(target, format="PNG")
        rendered.append(target)
        most_pages = max(most_pages, pages)
    if most_pages > 1:
        # Once for the whole animation, not once per frame.
        print(message("figure.tex.warning.pages", path=str(source), pages=most_pages), file=sys.stderr)
    return rendered


def _py_frames(source: Path, frames: int, work: Path) -> list[Path]:
    from testmation.media.plot import figure_mpl

    rendered = []
    for index in range(1, frames + 1):
        target = work / f"raw_{index:05d}.png"
        # figure_mpl prints the script's error (file, line, message) itself.
        result = figure_mpl.draw(source, target, extra_env={"TM_FRAME": str(index), "TM_FRAMES": str(frames)})
        if result != ExitCode.OK:
            raise AnimateError(ExitCode.ERROR, message("animate.error.frame_failed", frame=index, frames=frames))
        rendered.append(target)
    return rendered


# --- frames to a common canvas ----------------------------------------------------------------


def normalize_frames(raw_frames: list[Path], work: Path, *, even: bool = False) -> list[Path]:
    """Bring every frame to the same canvas: RGB on white (a transparent part becomes white),
    turned the way the camera recorded, and centred on the largest width and height (made
    even when `even`, which H.264 needs). Written as `work/frame_00001.png`,... in order.

    Raises AnimateError for a file that is not a readable image. Prints a warning when
    the frames were not all the same size, since the picture then shifts between frames.
    """
    from PIL import Image as pillow

    normalized: list[Path] = []
    sizes: list[tuple[int, int]] = []
    for index, raw in enumerate(raw_frames, start=1):
        flat = _read_flat(raw)
        target = work / _FRAME_NAME.format(index)
        flat.save(target, format="PNG")
        normalized.append(target)
        sizes.append(flat.size)

    width = max(size[0] for size in sizes)
    height = max(size[1] for size in sizes)
    if len(set(sizes)) > 1:
        print(message("animate.warning.sizes", width=width, height=height), file=sys.stderr)
    if even:
        width, height = width + width % 2, height + height % 2
    for path, size in zip(normalized, sizes):
        if size == (width, height):
            continue
        with pillow.open(path) as frame:
            canvas = pillow.new("RGB", (width, height), WHITE)
            canvas.paste(frame, ((width - size[0]) // 2, (height - size[1]) // 2))
        canvas.save(path, format="PNG")
    return normalized


def _read_flat(path: Path) -> Image.Image:
    from PIL import Image as pillow
    from PIL import ImageOps, UnidentifiedImageError

    try:
        with pillow.open(path) as image:
            image.load()
            upright = ImageOps.exif_transpose(image)
    except (UnidentifiedImageError, pillow.DecompressionBombError, OSError) as error:
        raise AnimateError(
            ExitCode.ERROR, message("animate.error.not_image", path=str(path), reason=str(error))
        ) from error
    # images._to_eight_bits is the rule `save_for_document` uses for the same problem.
    rgba = images._to_eight_bits(upright).convert("RGBA")
    flat = pillow.new("RGB", rgba.size, WHITE)
    flat.paste(rgba, mask=rgba.getchannel("A"))
    return flat


# --- writing ----------------------------------------------------------------------------------


def write_gif(frames: list[Path], fps: int, target: Path) -> None:
    """Combine same-sized frame images into a GIF that plays for ever, with Pillow."""
    def loaded(paths: list[Path]) -> Iterator[Image.Image]:
        # One frame at a time: Pillow keeps only its own (palette) copy of each.
        for path in paths:
            yield _load_rgb(path)

    _load_rgb(frames[0]).save(
        target,
        format="GIF",
        save_all=True,
        append_images=loaded(frames[1:]),
        duration=round(1000 / fps),
        loop=0,
    )


def _load_rgb(path: Path) -> Image.Image:
    """A frame fully read into memory, with its file closed again."""
    from PIL import Image as pillow

    with pillow.open(path) as frame:
        return frame.convert("RGB")


def write_mp4(frames: list[Path], fps: int, target: Path, ffmpeg: Path, *, encoder: str = H264_ENCODERS[0]) -> None:
    """Encode same-sized frame images (even width and height) as an H.264 `.mp4` that browsers
    and Word play, with `encoder`. `target` must be in the frames' folder.

    The frames go to ffmpeg as one raw RGB file, so a build without a PNG decoder works too."""
    work = frames[0].parent
    raw = work / _RAW_FRAMES_NAME
    size = (0, 0)
    with open(raw, "wb") as stream:
        for path in frames:
            frame = _load_rgb(path)
            size = frame.size
            stream.write(frame.tobytes())
    command = [
        str(ffmpeg),
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-f", "rawvideo",
        "-pixel_format", "rgb24",
        "-video_size", f"{size[0]}x{size[1]}",
        "-framerate", str(fps),
        "-i", raw.name,
        "-c:v", encoder,
        "-pix_fmt", "yuv420p",  # the pixel format every player can show
        "-movflags", "+faststart",
        target.name,
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=str(work),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=FFMPEG_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise AnimateError(ExitCode.ERROR, message("animate.error.ffmpeg_timeout", seconds=FFMPEG_TIMEOUT_SECONDS)) from error
    except OSError as error:
        raise AnimateError(
            ExitCode.ERROR, message("animate.error.ffmpeg_cannot_run", program=str(ffmpeg), reason=error.strerror or str(error))
        ) from error
    if completed.returncode != 0 or not target.is_file():
        said = [line for line in (completed.stderr or "").splitlines() if line.strip()][-FFMPEG_LOG_LINES:]
        raise AnimateError(ExitCode.ERROR, message("animate.error.ffmpeg_failed", status=completed.returncode), *said)


def write_last_frame(frame: Path, target_stem: Path) -> Path:
    """The last frame by the F25 rule (JPEG, quality 90, white, at most 1600 px wide), for `build`."""
    from PIL import Image as pillow

    with pillow.open(frame) as image:
        image.load()
        return images.save_for_document(image, target_stem)


def place(built: Path, target: Path) -> None:
    """Put a finished file at `target`, replacing an older one only in one final step."""
    partial = target.with_name(f".{target.name}.{secrets.token_hex(4)}.part")
    try:
        shutil.copyfile(built, partial)
        os.replace(partial, target)
    except OSError as error:
        raise AnimateError(
            ExitCode.ERROR, message("animate.error.write", path=str(target), reason=error.strerror or str(error))
        ) from error
    finally:
        # Only left behind when copying or replacing failed; that error is raised above.
        partial.unlink(missing_ok=True)


def _warn_if_heavy(gif: Path, exam_root: Path | None) -> None:
    """D-08: a `.gif` over 5 MB gets a warning, and inside an exam a line in report.md."""
    size = gif.stat().st_size
    if size <= GIF_WARNING_BYTES:
        return
    megabytes = f"{size / (1024 * 1024):.1f}"
    print(message("animate.warning.large_gif", path=str(gif), size=megabytes), file=sys.stderr)
    if exam_root is None:
        return  # outside an exam folder no report.md is written
    line = "- " + message("animate.report.large_gif", name=gif.name, size=megabytes)
    _append_to_report(exam_root / REPORT_NAME, line)


def _append_to_report(report: Path, line: str) -> None:
    try:
        existing = report.read_bytes() if report.is_file() else b""
        separator = b"" if not existing or existing.endswith(b"\n") else b"\n"
        with open(report, "ab") as stream:
            stream.write(separator + line.encode("utf-8") + b"\n")
    except OSError as error:
        raise AnimateError(
            ExitCode.ERROR, message("animate.error.write", path=str(report), reason=error.strerror or str(error))
        ) from error


# --- small helpers ----------------------------------------------------------------------------


def _whole_number(option: str, low: int, high: int) -> Callable[[str], int]:
    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            value = None
        if value is None or not low <= value <= high:
            raise argparse.ArgumentTypeError(message("animate.error.count", option=option, low=low, high=high, value=text))
        return value

    return parse


def _abs_path(raw: str) -> Path:
    # abspath, not resolve(): the output goes next to the path the agent named, links included.
    return Path(os.path.abspath(Path(raw).expanduser()))


def _natural_key(path: Path) -> tuple:
    # The capturing split puts the digit runs at the odd positions: "k10.png" -> ("k", 10, ".png").
    parts = re.split(r"([0-9]+)", str(path))
    return tuple(int(part) if position % 2 else part.casefold() for position, part in enumerate(parts))


def _same_file_key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))
