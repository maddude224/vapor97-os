"""Offline Cairo checks for the Windows Memphis dual CRT glyphs."""
from pathlib import Path
import sys

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import monitor_icons as icons


def render(size, scale=1):
    # An asymmetric gutter catches clipping and one-pixel placement errors.
    side = size * scale
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, side + 7, side + 9)
    cr = cairo.Context(image)
    cr.translate(3, 4)
    cr.scale(scale, scale)
    cr.set_source_rgb(1, 0, 1)
    matrix = tuple(cr.get_matrix())
    icons.draw(cr, 1, 1, size)
    assert tuple(cr.get_matrix()) == matrix
    assert cr.get_source().get_rgba() == (1, 0, 1, 1)
    image.flush()
    pixels = {}
    data = image.get_data()
    for y in range(image.get_height()):
        for x in range(image.get_width()):
            start = image.get_stride() * y + 4 * x
            argb = int.from_bytes(data[start:start+4], sys.byteorder)
            if argb:
                i, j = x - 3 - scale, y - 4 - scale
                assert argb >> 24 == 255 and 0 <= i < side and 0 <= j < side
                pixels[i, j] = argb & 0xffffff
    return pixels


def check():
    palette = {0, 0x808080, 0xc0c0c0, 0xffffff, 0x0000ff, 0x008080, 0x00ffff, 0x00ff00}
    for size, blue, teal in ((16, (4, 4), (9, 10)), (32, (8, 8), (21, 18))):
        pixels = render(size)
        assert pixels[blue] == 0x0000ff and pixels[teal] == 0x008080
        assert set(pixels.values()) == (palette if size == 16 else palette | {0x000080})
        assert list(pixels.values()).count(0x00ff00) == 1
        assert all((x, y) not in pixels for x in (0, size-1) for y in (0, size-1))
        assert render(size, 2) == {(x*2+i, y*2+j): color for (x, y), color in pixels.items()
                                   for i in range(2) for j in range(2)}
    assert render(16, 2) != render(32)
    assert not render(0)
    print("Monitor icons OK")


if __name__ == "__main__":
    check()
