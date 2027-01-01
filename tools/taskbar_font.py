"""Build the console cut of our taskbar lettering. Requires fontTools.

Run with python3 -B tools/taskbar_font.py. The installer already contains
these two small TTFs. The taskbar and terminal share a single source of ink.
"""
from pathlib import Path
import sys

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

WIDGETS = Path(__file__).resolve().parents[1] / "vapor98se/widgets"
sys.path.insert(0, str(WIDGETS))
from display_type import _COLUMNS

FAMILY = "Memphis Taskbar Mono"
# The proportional face uses an eleven-pixel W. Condense only glyphs that
# would touch adjacent cells. Ink is on a 14 px em with a nine-pixel cap.
NARROW = {
    "W": (0x7f, 0x180, 0x60, 0x1c, 0x60, 0x180, 0x7f),
    "@": (0x7c, 0x82, 0x139, 0x145, 0x13d, 0x42, 0x3c),
    "—": (0x20,)*7,
}


def shape(char, bold):
    columns = NARROW.get(char, _COLUMNS[char])
    ink = {(x, y) for x, mask in enumerate(columns)
           for y in range(11) if mask & (1 << y)}
    if char == "y":
        ink.add((-1, 10))
    if bold and char != "-":
        ink.update({(x+1, y) for x, y in ink})
    pen = TTGlyphPen(None)
    left = min((x for x, y in ink), default=0)
    right = max((x for x, y in ink), default=-1)
    margin = (8-(right-left+1))//2
    # Walk exposed edges, merging the pixels into closed contours to avoid
    # hairline gaps when an app renders the type at a fractional scale.
    edges = set()
    for x, y in ink:
        for a, b in [((x,y),(x+1,y)), ((x+1,y),(x+1,y+1)),
                     ((x+1,y+1),(x,y+1)), ((x,y+1),(x,y))]:
            if (b,a) in edges:
                edges.remove((b,a))
            else:
                edges.add((a,b))

    def point(p):
        return (p[0]-left+margin)*100, (9-p[1])*100

    while edges:
        start, end = min(edges)
        pen.moveTo(point(start))
        prev = start
        while True:
            edges.remove((prev,end))
            if end == start:
                break
            dx, dy = end[0]-prev[0], end[1]-prev[1]
            for tx, ty in [(-dy,dx), (dx,dy), (dy,-dx)]:
                nxt = end[0]+tx, end[1]+ty
                if (end,nxt) in edges:
                    if (tx,ty) != (dx,dy):
                        pen.lineTo(point(end))
                    prev, end = end,nxt
                    break
            else:
                raise ValueError("Open contour in " + char)
        pen.closePath()
    return pen.glyph(), (800, margin*100 if ink else 0)


def make(bold):
    style = "Bold" if bold else "Regular"
    builder = FontBuilder(1400, isTTF=True)
    cmap = {ord(ch): f"uni{ord(ch):04X}" for ch in _COLUMNS}
    glyphs = {".notdef": shape("?", bold)}
    glyphs.update({name: shape(chr(code),bold) for code,name in cmap.items()})
    builder.setupGlyphOrder(list(glyphs))
    builder.setupCharacterMap(cmap)
    builder.setupGlyf({k:v[0] for k,v in glyphs.items()})
    builder.setupHorizontalMetrics({k:v[1] for k,v in glyphs.items()})
    builder.setupHorizontalHeader(ascent=1100, descent=-300)
    builder.setupNameTable(dict(familyName=FAMILY, styleName=style, version="Version 1.0",
                                uniqueFontIdentifier=f"V97-{style}-1.0",
                                fullName=FAMILY+" "+style,
                                psName="MemphisTaskbarMono-"+style))
    builder.setupOS2(sTypoAscender=1100, sTypoDescender=-300, sTypoLineGap=0,
                     usWinAscent=1100, usWinDescent=300, sxHeight=600, sCapHeight=900,
                     usWeightClass=700 if bold else 400, fsSelection=32 if bold else 64)
    builder.setupPost(isFixedPitch=1)
    builder.font["head"].macStyle = int(bold)
    builder.font.recalcTimestamp = False
    builder.font["head"].created = builder.font["head"].modified = 3000000000
    builder.save(WIDGETS / ("taskbar-" + style.lower() + ".ttf"))


if __name__ == "__main__":
    make(False)
    make(True)
