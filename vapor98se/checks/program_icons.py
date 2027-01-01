"""Offline checks for Programs. Use --files to verify the PNGs without Cairo."""
from hashlib import sha256
from pathlib import Path
import struct
import sys


WIDGETS = Path(__file__).resolve().parents[1] / "widgets"
ICONS = WIDGETS / "program_icons"
sys.path.insert(0, str(WIDGETS))


def files():
    records, seen = {}, {}
    for line in (ICONS / "SOURCES.txt").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        key, size, original, filename, checksum = line.split()
        assert key not in records and key.isascii() and key.isalnum(), key
        asset = WIDGETS / filename
        data = asset.read_bytes()
        assert sha256(data).hexdigest() == checksum, original
        assert data.startswith(b"\x89PNG\r\n\x1a\n"), original
        assert size in ("16", "32")
        assert struct.unpack_from(">II", data, 16) == (int(size), int(size)), original
        assert seen.setdefault(checksum, asset) == asset, f"Repeated image in {filename}"
        records[key] = asset
    assert records["startup"] == records["folder"]
    import program_catalog

    def keys(rows):
        for key, _, action in rows:
            if key:
                assert key.startswith("program:")
                yield key.removeprefix("program:")
            if isinstance(action, list):
                yield from keys(action)

    assert set(records) == {"programs", *keys(program_catalog.build())}
    assert set(ICONS.glob("*.png")) == {p for p in records.values() if p.parent == ICONS}
    return records


def render(records):
    import cairo
    import program_icons

    for key, asset in records.items():
        original = cairo.ImageSurface.create_from_png(str(asset))
        tile = cairo.ImageSurface(cairo.FORMAT_ARGB32, 20, 22)
        cr = cairo.Context(tile)
        cr.set_source_rgb(1, 0, 1)
        before = tuple(cr.get_matrix())
        program_icons.draw(cr, key, 2, 3)
        assert tuple(cr.get_matrix()) == before and cr.get_source().get_rgba() == (1, 0, 1, 1)
        tile.flush()
        original.flush()
        source = original.get_data().cast("I")
        pixels = tile.get_data().cast("I")
        assert any(pixels), key
        for y in range(tile.get_height()):
            for x in range(tile.get_width()):
                pixel = pixels[y * (tile.get_stride() // 4) + x]
                if not (2 <= x < 18 and 3 <= y < 19):
                    assert pixel == 0, key
                elif original.get_width() == 16:
                    assert pixel == source[(y-3) * (original.get_stride() // 4) + x-2], key
                else:
                    assert pixel >> 24 in (0, 255), key


if __name__ == "__main__":
    records = files()
    if "--files" not in sys.argv:
        render(records)
    print(f"Programs icons OK ({len(records)} menu keys)")
