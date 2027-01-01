"""Offline desktop checks. Run with python3 -B checks/desktop.py."""
from pathlib import Path
import sys

from PIL import Image

WIDGETS = Path(__file__).resolve().parents[1] / "widgets"
sys.path.insert(0, str(WIDGETS))
import desktop
import display_type as font
from desktop import arrangement

SHORTCUTS = {"home", "trash", "music", "pictures", "terminal", "panels"}


def check_layout(width, height, audio, expected):
    screen = (width, height, audio)
    plan = arrangement(*screen)
    boxes = {}
    for name, margin, y, w, h, right in plan:
        x = width - margin - w if right else margin
        assert name not in boxes, (screen, name)
        assert 0 <= x < x + w <= width and 0 <= y < y + h <= height - 78, (screen, name)
        for other, (left, top, edge, bottom) in boxes.items():
            assert x + w <= left or edge <= x or y + h <= top or bottom <= y, (screen, name, other)
        boxes[name] = x, y, x + w, y + h
    shortcuts = {name for name in boxes if not name.endswith("Card")}
    assert shortcuts == expected, (screen, shortcuts)
    if width < 950 or height < 668:
        assert not boxes, screen
    else:
        assert {"MediaCard", "NetCard"} <= boxes.keys(), screen
        for name in shortcuts:
            assert boxes[name][2] <= boxes["MediaCard"][0], (screen, name)


def check_art():
    import cairo
    seen = {}
    assert desktop.ICON_SIZE == 32 and desktop.GRID == 75
    for name in sorted(SHORTCUTS):
        with Image.open(WIDGETS / f"desktop-{name}.png") as image:
            assert image.format == "PNG" and image.size == (32, 32), name
            rgba = image.convert("RGBA")
            assert rgba.getchannel("A").getextrema() == (0, 255), name
            # Ignore differences hidden under fully transparent pixels.
            pixels = rgba.convert("RGBa").tobytes()
            assert pixels not in seen, (name, seen[pixels])
            seen[pixels] = name
        tile = cairo.ImageSurface.create_from_png(str(WIDGETS / f"desktop-{name}.png"))
        labels = desktop.SHORTCUTS[name]
        assert all(font.width(line) + 4 <= desktop.GRID for line in labels)
        for hover in (False, True):
            canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32, desktop.GRID, 64)
            desktop.paint_shortcut(cairo.Context(canvas), desktop.GRID, tile, labels, hover)
            canvas.flush()
            # The entire icon, including its alpha channel, must survive the draw unchanged.
            for y in range(32):
                offset = y*canvas.get_stride() + 4*21
                assert canvas.get_data()[offset:offset+128] == tile.get_data()[128*y:128*(y+1)], name


if __name__ == "__main__":
    for audio in (False, True):
        for size in ((949, 900), (1920, 667), (950, 668), (1366, 768), (1549, 900)):
            check_layout(*size, audio, set())
        for size in ((1550, 900), (1920, 1080), (5120, 1440)):
            check_layout(*size, audio, SHORTCUTS)
    check_art()
    print("PASS desktop layouts and shortcut artwork")
