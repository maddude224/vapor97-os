"""Check the original archive files and native Windows Update menu pixels."""
from hashlib import sha256
from pathlib import Path
import sys

import cairo

WIDGETS = Path(__file__).resolve().parents[1] / "widgets"
sys.path.insert(0, str(WIDGETS))
import update_icons


# Alex Meub's win98-icons.zip, windows_update_large-4 and windows_update_large-2.
ORIGINALS = {
    16: "e22330199ad43590ae60d31a913b9e390ccafc6376c925edb7269490a54f9cac",
    32: "65f940f974e0a15432a2e2fa6c628aadc060f5973b416495efc4578547cb6b31",
}


def check():
    for size, digest in ORIGINALS.items():
        asset = WIDGETS / f"win98-update-{size}.png"
        assert sha256(asset.read_bytes()).hexdigest() == digest
        original = cairo.ImageSurface.create_from_png(str(asset))
        assert (original.get_width(), original.get_height()) == (size, size)
        # Exercise the default compact size, a nonzero offset and a clear gutter.
        tile = cairo.ImageSurface(cairo.FORMAT_ARGB32, size + 5, size + 7)
        cr = cairo.Context(tile)
        cr.set_source_rgb(1, 0, 1)
        if size == 16:
            update_icons.draw(cr, 2, 3)
        else:
            update_icons.draw(cr, 2, 3, size)
        assert cr.get_source().get_rgba() == (1, 0, 1, 1)
        tile.flush()
        original.flush()
        pixels = bytes(tile.get_data())
        image = bytes(original.get_data())
        for y in range(tile.get_height()):
            row = y * tile.get_stride()
            expected = bytearray(tile.get_stride())
            if 3 <= y < 3 + size:
                start = (y - 3) * original.get_stride()
                expected[8:8+4*size] = image[start:start+4*size]
            assert pixels[row:row+tile.get_stride()] == expected, (size, y)
    print("Windows Update icons OK")


if __name__ == "__main__":
    check()
