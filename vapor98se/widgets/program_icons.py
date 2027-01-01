"""Windows 98 Programs menu icons. See program_icons/SOURCES.txt for the originals."""
from functools import lru_cache
from pathlib import Path

import cairo


HERE = Path(__file__).resolve().parent
SHARED = {
    "startup": "program_icons/folder.png",  # shell32_20 and shell32_37 are identical here.
    "volume": "panel_icons/spectrum16.png",
    "fat32": "panel_icons/disk.png",
    "resources": "panel_icons/resources16.png",
    "sysmon": "panel_icons/history.png",
}


@lru_cache(maxsize=80)
def _surface(key):
    if not key.isascii() or not key.isalnum():
        raise ValueError("Invalid Programs icon name")
    path = HERE / SHARED.get(key, f"program_icons/{key}.png")
    return cairo.ImageSurface.create_from_png(str(path))


def draw(cr, key, x, y, size=16):
    """Use the corresponding native Programs folder for each Start menu size."""
    if key == "programs" and size == 16:
        key = "startup"
    tile = _surface(key)
    cr.save()
    cr.translate(x, y)
    if tile.get_width() != size:
        zoom = size / tile.get_width()
        cr.scale(zoom, zoom)
    cr.set_source_surface(tile, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()
