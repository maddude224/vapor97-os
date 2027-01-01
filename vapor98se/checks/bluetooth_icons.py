"""Offline tray and Control Panel icon checks. No Bluetooth hardware required."""
from pathlib import Path
import sys

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bluetooth_icons as icons


def render(size, state, scale=1):
    # Leave a transparent gutter on every side to catch overdraw or filtering.
    side = size * scale
    tile = cairo.ImageSurface(cairo.FORMAT_ARGB32, side + 6, side + 8)
    cr = cairo.Context(tile)
    cr.translate(1, 2)
    cr.scale(scale, scale)
    transform = tuple(cr.get_matrix())
    cr.set_source_rgb(1, 0, 1)
    icons.draw(cr, 2 / scale, 2 / scale, size, state)
    assert tuple(cr.get_matrix()) == transform
    assert cr.get_source().get_rgba() == (1, 0, 1, 1)
    tile.flush()
    pixels = {}
    data = tile.get_data()
    for y in range(tile.get_height()):
        for x in range(tile.get_width()):
            pos = y * tile.get_stride() + 4 * x
            pixel = int.from_bytes(data[pos:pos+4], sys.byteorder)
            if pixel:
                assert pixel >> 24 == 255
                assert 3 <= x < 3 + side and 4 <= y < 4 + side
                pixels[x-3, y-4] = pixel & 0xffffff
    return pixels


def check():
    for size in (16, 32):
        on = render(size, "on")
        off = render(size, "off")
        assert on.keys() == off.keys()
        assert set(on.values()) == {0, 0xffffff, 0x000080, 0x0000ff, 0x00ffff}
        assert set(off.values()) == {0, 0xffffff, 0x808080, 0xc0c0c0}
        assert (0, 0) not in on and (size-1, size-1) not in on
        assert all(on[size//2-1, y] == 0xffffff for y in range(size//8, size*7//8))
        for state, color in (("absent", 0xff0000), ("connected", 0x00ff00), ("scanning", 0xffff00)):
            badge = render(size, state)
            assert color in badge.values()
            assert (0x000080 in badge.values()) == (state != "absent")
            base = off if state == "absent" else on
            assert all(badge.get(p) == v for p, v in base.items() if p[0] < size//2)
        large = render(size, "on", 2)
        assert large == {(2*x+i, 2*y+j): color for (x, y), color in on.items()
                         for i in range(2) for j in range(2)}
    assert not render(0, "on")
    print("Bluetooth icons OK")


if __name__ == "__main__":
    check()
