"""Microsoft Windows Update globes from Alex Meub's Windows 98 archive.

The matching 16-color resources are windows_update_large-4.png (16 px)
and windows_update_large-2.png (32 px), both preserved byte for byte.
"""
from functools import lru_cache
from pathlib import Path

import cairo


@lru_cache(maxsize=2)
def _surface(size):
    path = Path(__file__).with_name(f"win98-update-{size}.png")
    return cairo.ImageSurface.create_from_png(str(path))


def draw(cr, x, y, size=16):
    """Use the original small globe for compact menus and title bars."""
    if size <= 0:
        return
    native = 16 if size <= 16 else 32
    tile = _surface(native)
    cr.save()
    cr.translate(x, y)
    if size != native:
        cr.scale(size / native, size / native)
    cr.set_source_surface(tile, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()
