"""Let VTE use the machine's kbd default8x16 strike without installing a font.

The Linux console uses a PSF bitmap. Pango needs outlines, so build a small
TrueType face in memory. Each horizontal run is one pixel-aligned contour.
Only the fixed 8x16 PSF2 format supplied by Arch's kbd package is accepted.
"""
import gzip
import os
from pathlib import Path
import struct

FAMILY = "Linux Console 8x16"
SOURCE = Path("/usr/share/kbd/consolefonts/default8x16.psfu.gz")
# 64 design units per pixel, 1024 per em, baseline at pixel 12.
EM, ASCENT, DESCENT, ADVANCE = 1024, 768, -256, 512


def words(values):
    return struct.pack(f">{len(values)}H", *(v & 0xffff for v in values))


def pad(data):
    return data + bytes(-len(data) % 4)


def checksum(data):
    return sum(n for n, in struct.iter_unpack(">I", pad(data))) & 0xffffffff


def glyph(rows):
    points = []
    for y, row in enumerate(rows):
        start = None
        for x in range(9):
            if row & (256 >> (x+1)):
                if start is None:
                    start = x
            elif start is not None:
                a, b, t = start*64, x*64, ASCENT-y*64
                points.extend(((a, t), (b, t), (b, t-64), (a, t-64)))
                start = None
    if not points:
        return b"", 0
    xs, ys = zip(*points)
    # All points are on-curve, both coordinates use signed 16-bit deltas.
    data = words([len(points)//4, min(xs), min(ys), max(xs), max(ys)])
    data += words(range(3, len(points), 4)) + b"\0\0" + bytes([1])*len(points)
    for axis in (xs, ys):
        data += words([b-a for a, b in zip((0,)+axis, axis)])
    return pad(data), min(xs)


def character_map(table):
    # One range per code point in a Unicode BMP format-4 cmap.
    mapping = {}
    entries = table.split(b"\xff")
    if len(entries) != 257 or entries[-1]:
        raise ValueError("Invalid 8x16 Unicode table")
    for index, entry in enumerate(entries[:-1], 1):
        for ch in entry.partition(b"\xfe")[0].decode("utf-8"):
            if 32 <= ord(ch) < 0xffff:
                mapping[ord(ch)] = index
    mapping[0xffff] = 0
    codes = sorted(mapping)
    n = len(codes)
    power = n.bit_length()-1
    cmap = words([4, 16+8*n, 0, 2*n, 2 << power, power, 2*n-(2 << power)])
    cmap += words(codes + [0] + codes + [mapping[c]-c for c in codes] + [0]*n)
    return words([0, 1, 3, 1, 0, 12]) + cmap


def names():
    records = {1:FAMILY, 2:"Regular", 3:"LinuxConsole8x16-1.0",
               4:FAMILY, 5:"Version 1.0", 6:"LinuxConsole8x16"}
    head, pool = words([0, len(records), 6+12*len(records)]), b""
    for key, value in records.items():
        data = value.encode("utf-16-be")
        head += words([3, 1, 0x409, key, len(data), len(pool)])
        pool += data
    return head + pool


def build(source=SOURCE):
    with gzip.open(source, "rb") as stream:
        raw = stream.read(32768)
    if (len(raw) < 4129 or struct.unpack_from("<8I", raw) !=
            (0x864ab572, 0, 32, 1, 256, 16, 16, 8)):
        raise ValueError("Expected kbd default8x16 in PSF2 format")
    outlines, metrics, offsets = bytearray(), bytearray(), [0]
    for index in [63, *range(256)]:  # glyph 0 is .notdef
        strike, left = glyph(raw[32+16*index:48+16*index])
        outlines += strike
        metrics += words([ADVANCE, left])
        offsets.append(len(outlines))
    n = len(offsets)-1
    tables = {
        "head": struct.pack(">IIIIHHQQ", 65536, 65536, 0, 0x5f0f3cf5, 3, EM, 3700000000, 3700000000)
                + words([0, DESCENT, ADVANCE, ASCENT, 0, 16, 2, 1, 0]),
        "maxp": words([1, 0, n, 256, 64, 0, 0, 1] + [0]*8),
        "hhea": words([1, 0, ASCENT, DESCENT, 0, ADVANCE, 0, 0, ADVANCE, 1] + [0]*7 + [n]),
        "hmtx": metrics,
        "glyf": outlines,
        "loca": struct.pack(f">{len(offsets)}I", *offsets),
        "cmap": character_map(raw[4128:]),
        "name": names(),
        # Use native grid positions. Without a font program FreeType may
        # auto-hint unhinted outlines, moving the dots of i and j by a row.
        "fpgm": b"\x01",  # SVTCA[x] preserves the default projection vector
        "gasp": words([1, 1, 0xffff, 2]),  # grayscale, no grid-fitting
        "post": words([3, 0, 0, 0, -64, 64, 0, 1] + [0]*8),
        "OS/2": words([0, ADVANCE, 400, 5, 0, 332, 665, 0, 143, 332, 665, 0, 492, 64, 256, 0])
                + bytes([2, 11, 6, 9, 0, 0, 0, 0, 0, 0]) + struct.pack(">4I", 3, 0, 0, 0)
                + b"V97 " + words([64, 32, 0x266c, ASCENT, DESCENT, 0, ASCENT, -DESCENT]),
    }
    # Sorted sfnt directory, then data padded
    # to 32 bits. The head checksum adjustment covers the complete sfnt.
    count = len(tables)
    result = bytearray(words([1, 0, count, 128, 3, 16*count-128]) + bytes(16*count))
    for i, (key, table) in enumerate(sorted(tables.items())):
        if key == "head":
            adjustment = len(result)+8
        struct.pack_into(">4sIII", result, 12+16*i, key.encode(), checksum(table), len(result), len(table))
        result += pad(table)
    struct.pack_into(">I", result, adjustment, (0xb1b0afba - checksum(result)) & 0xffffffff)
    return result


def font_file():
    """Keep the anonymous file available to fontconfig for this process only."""
    data = build()
    fd = os.memfd_create("linux-console-8x16.ttf")
    try:
        if os.write(fd, data) != len(data):
            raise OSError("Incomplete console font")
    except BaseException:
        os.close(fd)
        raise
    return f"/proc/self/fd/{fd}"
