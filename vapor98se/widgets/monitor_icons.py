"""Windows Memphis dual-monitor glyphs for the taskbar and Control Panel.

Original pixel maps. Each size has its own bevels, screen glints and stands.
"""
from functools import lru_cache

import cairo
from display_controls import rect

# Classic Windows palette. The rear screen is blue and the front one teal.
_COLORS = {
    "K": 0x000000, "S": 0x808080, "s": 0xc0c0c0, "W": 0xffffff,
    "B": 0x000080, "b": 0x0000ff, "t": 0x008080, "c": 0x00ffff, "g": 0x00ff00,
}

_GLYPHS = {
    16: (
        ".SSSSSSSSS......", "SWWWWWWWWsK.....",
        "SWKKKKKKsSK.....", "SWbcbbbbSSK.....",
        "SWbbbbbbSSK.....", "SWbbbbSSSSSSSSS.",
        "SWbbbSWWWWWWWWsK", "SWsssSWKKKKKKsSK",
        ".KKKKSWtcttttSSK", "..SWsSWttttttSSK",
        "..KKKSWttttttSSK", ".....SWttttttSSK",
        ".....SWsssssgsSK", "......KKKKKKKKK.",
        ".......SWssSK...", ".......KKKKKK...",
    ),
    32: (
        "...SSSSSSSSSSSSSSSSS............", "..SsssssssssssssssWSK...........",
        ".SWWWWWWWWWWWWWWWWsSK...........", "SWWsssssssssssssssSSK...........",
        "SWsKKKKKKKKKKKKKWsSSK...........", "SWsKbbbbbbbbbbbBWsSSK...........",
        "SWsKbcWcbbbbbbbBWsSSK...........", "SWsKWcbbbbbbbbbBWsSSK...........",
        "SWsKcbbbbbbbbbbBWsSSK...........", "SWsKbbbbbbbbbbbBWsSSK...........",
        "SWsKbbbbbbbbbbSSSSSSSSSSSSSSSSS.", "SWsKbbbbbbbbbSsssssssssssssssWSK",
        "SWsKBBBBBBBBSWWWWWWWWWWWWWWWWsSK", "SWsWWWWWWWWSWWsssssssssssssssSSK",
        "SWsssssssssSWsKKKKKKKKKKKKKWsSSK", "SSSSSSSSSSSSWsKtttttttttttKWsSSK",
        ".KKKKKKKKKKSWsKtcWctttttttKWsSSK", "......SWsssSWsKWctttttttttKWsSSK",
        "....SSWssssSWsKcttttttttttKWsSSK", "...SWWsssssSWsKtttttttttttKWsSSK",
        "....SSWWWWWSWsKtttttttttttKWsSSK", ".....KKKKKKSWsKtttttttttttKWsSSK",
        "...........SWsKKKKKKKKKKKKKWsSSK", "...........SWsWWWWWWWWWWWWWWsSSK",
        "...........SWsssssssssssSgKssSK.", "...........SSSSSSSSSSSSSSSSSSK..",
        "............KKKKKKKKKKKKKKKKK...", ".................SWssssSK.......",
        "...............SSWsssssSSSK.....", "..............SWWsssssssssSK....",
        "...............SSWWWWWWWssSK....", "................KKKKKKKKKKK.....",
    ),
}


@lru_cache(maxsize=2)
def _surface(size):
    tile = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(tile)
    for y, row in enumerate(_GLYPHS[size]):
        for x, dot in enumerate(row):
            if dot != ".":
                rect(cr, x, y, 1, 1, _COLORS[dot])
    return tile


def draw(cr, x, y, size=16):
    """Paint two overlapping CRTs with a transparent background."""
    if size <= 0:
        return
    native = 16 if size <= 16 else 32
    cr.save()
    cr.translate(x, y)
    if size != native:
        cr.scale(size / native, size / native)
    cr.set_source_surface(_surface(native), 0, 0)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()
