"""Wallpaper tiles and two-colour desktop patterns for Display Properties."""
from functools import lru_cache
from math import tau
from random import Random

import cairo


WALLPAPERS = ("1stboot", "Black Thatch", "Blue Rivets", "Bubbles",
              "Carved Stone", "Houndstooth", "Tiles", "Zigzag")

# Each byte is one row, leftmost pixel in the high bit. Ones select black.
_MASKS = {
    "None":          (0,) * 8,
    "Bricks":        (255, 128, 128, 128, 255, 8, 8, 8),
    "Buttons":       (0, 60, 66, 90, 90, 66, 60, 0),
    "Cargo Net":     (129, 66, 36, 24, 24, 36, 66, 129),
    "Cobblestones":  (120, 132, 131, 132, 120, 8, 7, 8),
    "Daisies":       (24, 90, 36, 195, 195, 36, 90, 24),
    "Diamonds":      (16, 56, 124, 254, 124, 56, 16, 0),
    "Dotted Grid":   (170, 0, 128, 0, 128, 0, 128, 0),
    "Dots":          (128, 0, 0, 0, 8, 0, 0, 0),
    "Drizzle":       (128, 64, 0, 0, 8, 4, 0, 0),
    "Herringbone":   (153, 102, 102, 153, 153, 102, 102, 153),
    "Scales":        (129, 66, 60, 0, 24, 36, 195, 0),
    "Thatch":        (238, 221, 187, 119, 119, 187, 221, 238),
    "Tweed":         (170, 85) * 4,
    "Waffle":        (255, 136, 170, 136) * 2,
    "Weave":         (17, 34, 68, 170, 17, 136, 68, 170),
    "Zigzag":        (128, 65, 34, 20, 8, 20, 34, 65),
}
PATTERNS = tuple(_MASKS)


def _rgb(n):
    return (n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255


def _box(cr, color, x, y, width, height):
    cr.set_source_rgb(*_rgb(color))
    cr.rectangle(x, y, width, height)
    cr.fill()


def _repeat(cr, tile, w, h):
    cr.save()
    brush = cairo.SurfacePattern(tile)
    brush.set_extend(cairo.EXTEND_REPEAT)
    brush.set_filter(cairo.FILTER_NEAREST)
    cr.set_source(brush)
    cr.rectangle(0, 0, w, h)
    cr.fill()
    cr.restore()


@lru_cache(maxsize=48)
def _mask(name, color):
    tile = cairo.ImageSurface(cairo.FORMAT_RGB24, 8, 8)
    cr = cairo.Context(tile)
    _box(cr, color, 0, 0, 8, 8)
    for y, row in enumerate(_MASKS[name]):
        for x in range(8):
            if row & (128 >> x):
                _box(cr, 0, x, y, 1, 1)
    return tile


def draw_pattern(cr, name, w, h, color=0x008080):
    _repeat(cr, _mask(name, color), w, h)


def _clouds(cr):
    sky = cairo.LinearGradient(0, 0, 0, 360)
    for stop, color in ((0, 0x0950B1), (.64, 0x54A1E7), (1, 0xCDE6FC)):
        sky.add_color_stop_rgb(stop, *_rgb(color))
    cr.set_source(sky)
    cr.paint()
    rng = Random(98)
    for x, y, size in ((76, 84, 88), (450, 51, 62), (272, 204, 95),
                       (620, 182, 108), (24, 298, 87), (442, 327, 95)):
        for i in range(85):
            dx = rng.uniform(-1.4, 1.4)
            dy = rng.uniform(-.78 + .55 * abs(dx), .27)
            r = rng.uniform(.12, .57) * size
            cx, cy = x + dx * size, y + dy * size
            cloud = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
            tint = 0xDBEAFF if dy > .02 else 0xFFFFFF
            cloud.add_color_stop_rgba(0, *_rgb(tint), .65)
            cloud.add_color_stop_rgba(1, *_rgb(tint), 0)
            cr.set_source(cloud)
            cr.rectangle(cx - r, cy - r, 2 * r, 2 * r)
            cr.fill()


def _disc(cr, x, y, radius, stops):
    gradient = cairo.RadialGradient(x, y, 0, x, y, radius)
    for pos, color in stops:
        gradient.add_color_stop_rgb(pos, *_rgb(color))
    cr.set_source(gradient)
    cr.arc(x, y, radius, 0, tau)
    cr.fill()


@lru_cache(maxsize=len(WALLPAPERS))
def tile(name):
    w, h = {"1stboot": (640, 360), "Blue Rivets": (48, 48),
            "Bubbles": (96, 96), "Tiles": (32, 32)}.get(name, (16, 16))
    tile = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    cr = cairo.Context(tile)
    if name == "1stboot":
        _clouds(cr)
    elif name == "Blue Rivets":
        _box(cr, 0x163467, 0, 0, w, h)
        _box(cr, 0x85A5D1, 0, 0, w - 1, h - 1)
        _box(cr, 0x466AA1, 1, 1, w - 2, h - 2)
        for x, y in ((6, 6), (42, 42), (42, 6), (6, 42)):
            _disc(cr, x, y, 3.6, ((0, 0xB4D5FA), (.63, 0x43679D), (1, 0x0C204C)))
            _box(cr, 0xD3EEFF, x - 2, y - 2, 2, 1)
    elif name == "Bubbles":
        _box(cr, 0x0F387B, 0, 0, w, h)
        for x, y, r in ((28, 27, 23), (72, 14, 10), (73, 60, 19), (25, 78, 13),
                        (49, 55, 6), (7, 56, 5), (57, 87, 4), (85, 31, 3)):
            _disc(cr, x, y, r, ((0, 0x0F387B), (.58, 0x175596), (.88, 0x66C5DF),
                                (.94, 0xBCEBFF), (1, 0x091D52)))
            _disc(cr, x - r * .4, y - r * .45, r * .26, ((0, 0xFFFFFF), (1, 0x3289BC)))
    elif name == "Carved Stone":
        rng = Random(98)
        for y in range(h):
            for x in range(w):
                level = rng.randrange(130,186) + (54 if 0 in (x,y) else -62 if 15 in (x,y) else 0)
                _box(cr, level*0x10101+7, x,y,1,1)
    elif name == "Tiles":
        for offset, color in enumerate((0x304747, 0xEEFAF8, 0xA4BBC1, 0x79959C)):
            _box(cr, color, offset, offset, w - offset * 2, h - offset * 2)
    elif name in ("Black Thatch", "Houndstooth", "Zigzag"):
        for y in range(h):
            for x in range(w):
                if name == "Black Thatch":
                    phase = (x + (y if (x // 4 + y // 4) % 2 else -y)) % 4
                    color = (0x343434, 0x151515, 0x050505, 0x090909)[phase]
                elif name == "Houndstooth":
                    dark = (x < 8) if (x < 8) == (y < 8) else (x + y) % 8 < 4
                    color = 0x1E2832 if dark else 0xE8E6CD
                else:
                    color = 0x28657C if (y + abs(x - 8)) % 8 < 4 else 0x9BCECC
                _box(cr, color, x, y, 1, 1)
    else:
        raise ValueError(f"Unknown wallpaper: {name}")
    return tile


def draw_wallpaper(cr, name, w, h):
    if w <= 0 or h <= 0:
        return
    surface = tile(name)
    if name != "1stboot":
        _repeat(cr, surface, w, h)
        return
    cr.save()
    cr.rectangle(0, 0, w, h)
    cr.clip()
    cr.scale(w / surface.get_width(), h / surface.get_height())
    cr.set_source_surface(surface, 0, 0)
    cr.get_source().set_extend(cairo.EXTEND_PAD)
    cr.paint()
    cr.restore()
