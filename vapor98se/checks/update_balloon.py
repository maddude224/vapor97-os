"""Offline rendering and hit tests for the Memphis Update tray balloon."""
from pathlib import Path
import sys

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import update_balloon as balloon
from display_controls import contains


W, H = balloon.WIDTH, balloon.HEIGHT


def render(count, tip, pressed=False):
    tile = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(tile)
    cr.set_source_rgb(1, 0, 1)
    before = cr.get_antialias()
    balloon.draw(cr, count, tip, pressed)
    assert cr.get_source().get_rgba() == (1, 0, 1, 1)
    assert cr.get_antialias() == before
    tile.flush()
    data = tile.get_data().cast("I")
    stride = tile.get_stride() // 4
    return [list(data[y*stride:y*stride+W]) for y in range(H)]


def check():
    for tip in (0, 13, W//2, W-32, W-1):
        pixels = render(13, tip)
        region = balloon.region(tip)
        assert pixels[0][0] == pixels[0][-1] == 0
        assert pixels[0][W//2] == pixels[H-1][tip] == 0xff000000
        assert pixels[25][W//2] == 0xffffffE1
        assert sum(bool(pixel) for pixel in pixels[-1]) == 1
        for y, row in enumerate(pixels):
            for x, pixel in enumerate(row):
                assert (pixel >> 24) == 255 * region.contains_point(x, y), (tip, x, y)
        # The tail opens directly into the balloon, without a black separator.
        assert any(all(pixels[y][x] == 0xffffffE1 for y in (64, 65, 66)) for x in range(W))

    tip = W - 32
    normal = render(13, tip)
    down = render(13, tip, True)
    assert down != normal
    for y, row in enumerate(normal):
        for x, pixel in enumerate(row):
            if pixel != down[y][x]:
                assert contains(balloon.CLOSE, x, y)
    assert render(13, -1) == render(13, 0)
    assert render(13, W) == render(13, W-1)
    assert balloon._lines(1)[0] == "1 new update is available."
    assert balloon._lines(13)[0] == "13 new updates are available."
    assert render(1, tip)[30:42] != normal[30:42]
    # Compare all opaque pixels of the original 16-pixel globe at its native size.
    icon = cairo.ImageSurface.create_from_png(str(Path(balloon.__file__).with_name("win98-update-16.png")))
    icon.flush()
    src = icon.get_data().cast("I")
    for y in range(16):
        for x in range(16):
            pixel = src[y * (icon.get_stride()//4) + x]
            if pixel >> 24 == 255:
                assert normal[7+y][10+x] == pixel
    print("Update balloon OK")


if __name__ == "__main__":
    check()
