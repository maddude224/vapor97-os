"""Mouse Properties previews from the same native cursor frames as Hyprland."""

from functools import lru_cache
from pathlib import Path
from sys import byteorder

ROLES = (
    "left_ptr", "help", "progress", "wait", "crosshair", "text", "pencil",
    "not-allowed", "ns-resize", "ew-resize", "nwse-resize", "nesw-resize",
    "move", "up_arrow", "pointer",
)
_THEME = Path(__file__).resolve().parent / "Memphis97" / "cursors"


@lru_cache(maxsize=len(ROLES))
def _frame(role):
    # Each bundled file contains one 32x32 Xcursor image after a 64-byte header.
    data = (_THEME / role).read_bytes()
    if data[:4] != b"Xcur" or len(data) != 4160:
        raise ValueError(f"Invalid Memphis97 cursor frame for {role}")
    return data[64:]


@lru_cache(maxsize=len(ROLES))
def bounds(role):
    """Visible rectangle relative to the full 32×32 image origin."""
    pixels = [divmod(i, 32) for i, alpha in enumerate(_frame(role)[3::4]) if alpha]
    ys, xs = zip(*pixels)
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


@lru_cache(maxsize=len(ROLES))
def _surface(role):
    import cairo
    pixels = bytearray(_frame(role))
    if byteorder == "big":
        for i in range(0, len(pixels), 4):
            pixels[i:i+4] = pixels[i:i+4][::-1]
    return cairo.ImageSurface.create_for_data(pixels, cairo.FORMAT_ARGB32, 32, 32)


def draw(cr, role, x, y):
    """Draw an unscaled cursor with the top-left of its canvas at x, y."""
    cr.save()
    cr.set_source_surface(_surface(role), round(x), round(y))
    cr.paint()
    cr.restore()
