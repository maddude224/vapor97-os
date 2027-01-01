"""Original Windows Memphis Bluetooth glyphs for the tray and Control Panel.

The two sizes have independent grids to keep the strokes legible at 16 px.
A plain blue oval means the radio is on without an active connection.
"""
from functools import lru_cache

import cairo
from display_controls import rect

# Windows 16-color palette. Dots let the underlying pixels show through.
_COLORS = {
    "K": 0x000000, "W": 0xffffff, "B": 0x000080, "b": 0x0000ff, "c": 0x00ffff,
    "g": 0x00ff00, "G": 0x008000, "r": 0xff0000, "R": 0x800000,
    "y": 0xffff00, "Y": 0x808000,
}
_DISABLED = dict(_COLORS, B=0x808080, b=0xc0c0c0, c=0xffffff)

_GLYPHS = {
    16: (
        ".....KKKKKK.....", "....KccbbBBK....",
        "...KcbbWbbbBK...", "..KcbbbWWbbbBK..",
        "..KbbbbWbWbbBK..", "..KbWbbWbbWbBK..",
        "..KbBWbWbWbBBK..", "..KbBBWWWbBBBK..",
        "..KbBBBWBBBBBK..", "..KbbBWWWBBBBK..",
        "..KBbWBWBWBBBK..", "..KBWBBWBBWBBK..",
        "..KBBBBWBWBBBK..", "...KBBBWWBBBK...",
        "....KBBWBBBK....", ".....KKKKKK.....",
    ),
    32: (
        "............KKKKKKKK............", "..........KKcccbbbBBKK..........",
        "........KKccbbbBBBBBBBKK........", ".......KcbbbBBBBBBBBBBBBK.......",
        "......KcbbbBBBBWWBBBBBBBBK......", ".....KcbbbBBBBBWWWBBBBBBBBK.....",
        ".....KcbbBBBBBBWWWWBBBBBBBK.....", ".....KbbBBBBBBBWWWWWBBBBBBK.....",
        ".....KbbBWWBBBBWWBWWWBBBBBK.....", "....KcbbBWWWBBBWWBBWWWBBBBBK....",
        "....KbbBBBWWWBBWWBBBWWWBBBBK....", "....KbbBBBBWWWBWWBBWWWBBBBBK....",
        "....KbBBBBBBWWWWWBWWWBBBBBBK....", "....KbBBBBBBBWWWWWWWBBBBBBBK....",
        "....KbBBBBBBBBWWWWWBBBBBBBBK....", "....KbBBBBBBBBBWWWBBBBBBBBBK....",
        "....KBBBBBBBBBBWWWBBBBBBBBKK....", "....KBBBBBBBBBWWWWWBBBBBBBKK....",
        "....KBBBBBBBBWWWWWWWBBBBBBKK....", "....KBBBBBBBWWWWWBWWWBBBBBKK....",
        "....KBBBBBBWWWBWWBBWWWBBBBKK....", "....KBBBBBWWWBBWWBBBWWWBBBKK....",
        "....KBBBBWWWBBBWWBBWWWBBBBKK....", ".....KBBBWWBBBBWWBWWWBBBBKK.....",
        ".....KBBBBBBBBBWWWWWBBBBBKK.....", ".....KBBBBBBBBBWWWWBBBBBBKK.....",
        ".....KBBBBBBBBBWWWBBBBBBBKK.....", "......KBBBBBBBBWWBBBBBBBKK......",
        ".......KBBBBBBBBBBBBBBBKK.......", "........KKBBBBBBBBBBBBKK........",
        "..........KKBBBBBBBBKK..........", "............KKKKKKKK............",
    ),
}

# (left, top, rows). Each badge has a distinct silhouette as well as a color.
_BADGES = {
    (16, "connected"): (9, 10, (
        ".....KK",
        "....KgK",
        "KK.KgK.",
        "KgKgK..",
        ".KgK...",
        "..K....",
    )),
    (16, "absent"): (11, 11, (
        "rK.Kr",
        "KrKrK",
        ".KrK.",
        "KrKrK",
        "rK.Kr",
    )),
    (16, "scanning"): (11, 0, (
        "..K..",
        ".KyK.",
        "KyWyK",
        ".KyK.",
        "..K..",
    )),
    (32, "connected"): (18, 20, (
        "...........KK.",
        "..........KgK.",
        ".........KggK.",
        "........KggGK.",
        ".......KggGK..",
        ".KK...KggGK...",
        ".KgK.KggGK....",
        ".KggKggGK.....",
        "..KgggGK......",
        "...KgGK.......",
        "....KK........",
    )),
    (32, "absent"): (20, 20, (
        ".KK......KK.",
        "KrRK....KrRK",
        "KRrRK..KrRRK",
        ".KRrRKKrRRK.",
        "..KRrRrRRK..",
        "...KRrrRK...",
        "...KRrrRK...",
        "..KRrrRrRK..",
        ".KRrrKKRrRK.",
        "KRrrK..KRrRK",
        "KrrK....KRrK",
        ".KK......KK.",
    )),
    (32, "scanning"): (19, 0, (
        "......K......",
        ".....KyK.....",
        ".....KyK.....",
        "....KyyYK....",
        "...KKyyYKK...",
        ".KKyyyyYYYKK.",
        "KyyyyWWWyyyyK",
        ".KKYYYyyyyKK.",
        "...KKYyyKK...",
        "....KYyyK....",
        ".....KyK.....",
        ".....KyK.....",
        "......K......",
    )),
}


def _paint(cr, colors, left, top, rows):
    for y, row in enumerate(rows, top):
        for x, dot in enumerate(row, left):
            if dot != ".":
                rect(cr, x, y, 1, 1, colors[dot])


@lru_cache(maxsize=10)
def _surface(size, state):
    tile = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(tile)
    colors = _DISABLED if state in ("off", "absent") else _COLORS
    _paint(cr, colors, 0, 0, _GLYPHS[size])
    badge = _BADGES.get((size, state))
    if badge:
        _paint(cr, colors, *badge)
    return tile


def draw(cr, x, y, size=16, state="on"):
    """Draw the on, off, absent, connected or scanning glyph at (x, y)."""
    if size <= 0:
        return
    native = 16 if size <= 16 else 32
    tile = _surface(native, state)
    cr.save()
    cr.translate(x, y)
    if size != native:
        cr.scale(size / native, size / native)
    cr.set_source_surface(tile, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()
