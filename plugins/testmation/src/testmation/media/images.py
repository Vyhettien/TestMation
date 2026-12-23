"""Images that go into an exam.

One rule for `build`, `intake`, `export-md`, `fetch-image` and Testywhere: JPEG
(quality 90, white background, at most 1600 px wide); PNG only when the image has
transparent pixels; an animated image gives its last frame.
"""

from __future__ import annotations

import numbers
import shutil
import warnings
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image

JPEG_QUALITY = 90
MAX_WIDTH = 1600
# Pandoc sizes an image that records no resolution at 72 dpi. Writing that value keeps a
# converted image the printed size Pandoc gives the original, whatever the format.
DEFAULT_DPI = 72
_EXIF_ORIENTATION = 0x0112
_ANIMATED_FORMATS = frozenset({"GIF", "PNG", "WEBP"})


class NotAnImage(ValueError):
    """The file cannot be opened as an image."""


def has_transparency(image: Image.Image) -> bool:
    """True when at least one pixel is not fully opaque."""
    if image.mode not in ("RGBA", "LA", "PA") and "transparency" not in image.info:
        return False
    lowest_alpha, _ = image.convert("RGBA").getchannel("A").getextrema()
    return lowest_alpha < 255


def dpi_of(image: Image.Image) -> tuple[float, float]:
    """The resolution an image records, or the 72 dpi Pandoc assumes when it records none."""
    dpi = image.info.get("dpi")
    # numbers.Real, not float: Pillow gives a TIFF resolution as an IFDRational.
    if isinstance(dpi, tuple) and len(dpi) == 2 and all(isinstance(v, numbers.Real) and v > 1 for v in dpi):
        return float(dpi[0]), float(dpi[1])
    return float(DEFAULT_DPI), float(DEFAULT_DPI)


def _to_eight_bits(image: Image.Image) -> Image.Image:
    """Pillow clips 16- and 32-bit greyscale when converting to RGB(A); scale it down instead."""
    if image.mode.startswith("I;16"):
        return image.convert("I").point(lambda value: value * (1 / 256)).convert("L")
    if image.mode == "I":
        _, highest = image.getextrema()
        if isinstance(highest, (int, float)) and highest > 255:
            return image.point(lambda value: value * (255 / highest)).convert("L")
        return image.convert("L")
    return image


def save_for_document(image: Image.Image, target_stem: Path) -> Path:
    """Save a Pillow image by the F25 rule as `<target_stem>.jpg` or, when it has
    transparent pixels, `<target_stem>.png`. Returns the path written. The resolution is
    kept (scaled when the image is reduced), so the printed size does not change."""
    from PIL import Image as pillow

    target_stem.parent.mkdir(parents=True, exist_ok=True)
    dpi_x, dpi_y = dpi_of(image)
    image = _to_eight_bits(image)
    if image.width > MAX_WIDTH:
        scale = MAX_WIDTH / image.width
        height = max(1, round(image.height * scale))
        image = image.resize((MAX_WIDTH, height), pillow.LANCZOS)
        dpi_x, dpi_y = dpi_x * scale, dpi_y * scale
    dpi = (max(1, round(dpi_x)), max(1, round(dpi_y)))
    if has_transparency(image):
        target = _with_suffix(target_stem, ".png")
        image.convert("RGBA").save(target, format="PNG", dpi=dpi)
        return target
    target = _with_suffix(target_stem, ".jpg")
    rgba = image.convert("RGBA")
    flat = pillow.new("RGB", rgba.size, "white")
    flat.paste(rgba, mask=rgba.getchannel("A"))
    flat.save(target, format="JPEG", quality=JPEG_QUALITY, dpi=dpi)
    return target


def _can_copy_unchanged(image: Image.Image) -> bool:
    """A plain JPEG that already fits and stands upright."""
    return (
        image.format == "JPEG"  # not MPO: its first picture is re-encoded alone
        and image.mode in ("RGB", "L")
        and image.width <= MAX_WIDTH
        and image.getexif().get(_EXIF_ORIENTATION, 1) == 1
    )


def convert_file(source: Path, target_stem: Path) -> Path:
    """Bring an image file (PNG, WebP, GIF, JPEG,...) into the F25 form; see
    save_for_document. A JPEG that already fits is copied unchanged, because encoding
    it again would only lose quality.

    NotAnImage means the source cannot be read as an image; a failure to write the
    result under `target_stem` comes out as the OSError it is."""
    from PIL import Image as pillow

    with warnings.catch_warnings():
        # Between one and two times its pixel limit Pillow only warns, in English and outside
        # the message catalog. Such images are real photos (a 108 MP phone camera reaches the
        # limit) and are converted like any other; above twice the limit Pillow raises
        # DecompressionBombError, which becomes NotAnImage.
        warnings.simplefilter("ignore", pillow.DecompressionBombWarning)
        return _convert_file(source, target_stem)


def _convert_file(source: Path, target_stem: Path) -> Path:
    from PIL import Image as pillow
    from PIL import ImageOps, UnidentifiedImageError

    try:
        image = pillow.open(source)
    except (UnidentifiedImageError, pillow.DecompressionBombError, OSError) as error:
        raise NotAnImage(f"{source}: {error}") from error
    with image:
        try:
            if _can_copy_unchanged(image):
                upright = None
            else:
                if image.format in _ANIMATED_FORMATS and getattr(image, "is_animated", False):
                    image.seek(image.n_frames - 1)  # a .docx gets the last frame
                image.load()
                # Turn the pixels the way the camera recorded (EXIF Orientation), because the
                # re-encoded file no longer carries that tag.
                upright = ImageOps.exif_transpose(image)
        except (pillow.DecompressionBombError, OSError) as error:
            raise NotAnImage(f"{source}: {error}") from error

        if upright is not None:
            return save_for_document(upright, target_stem)
    target = _with_suffix(target_stem, ".jpg")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.resolve() != source.resolve():
        shutil.copyfile(source, target)
    return target


def _with_suffix(stem: Path, suffix: str) -> Path:
    # Not Path.with_suffix: a stem such as "hình 1.2" would lose its ".2".
    return stem.with_name(stem.name + suffix)
