"""Windows Memphis Start menu and cascading menus, on a logical pixel grid."""
from functools import lru_cache

import bar_face
import display_type as font
from display_controls import BLACK, WHITE, SILVER, GRAY, NAVY, bevel, clipped, rect


def main_menu():
    """Return fresh rows so the shell can populate Programs with installed apps."""
    accessories = [
        ("notes", "Text Editor", "notes"),
        ("terminal", "Terminal", "terminal"),
        ("show", "Display Properties", "display"),
    ]
    programs = [
        ("folder", "Accessories", accessories),
        ("folder", "Internet", [
            ("web", "Web Browser", "web"),
            ("mail", "E-mail", "mail"),
        ]),
        ("programs", "All Programs", "apps"),
        None,
        ("music", "My Music", "music"),
        ("terminal", "Terminal", "terminal"),
        ("home", "File Manager", "home"),
    ]
    favorites = [
        ("web", "Web Browser", "web"),
        ("home", "My Files", "home"),
        ("music", "My Music", "music"),
        ("show", "Display Properties", "display"),
    ]
    documents = [
        ("documents", "My Documents", "documents"),
        ("folder", "Downloads", "downloads"),
        ("folder", "My Pictures", "pictures"),
    ]
    settings = [
        ("settings", "Control Panel", "panels"),
        ("show", "Display Properties", "display"),
        ("sound", "Volume Control", "sound"),
        ("network", "Network", "network"),
    ]
    return [
        ("update", "Internet Browser", "web"),
        ("new", "New Text Document", "notes"),
        ("open", "Open My Files", "home"),
        None,
        ("programs", "Programs", programs),
        ("favorites", "Favorites", favorites),
        ("documents", "Documents", documents),
        ("settings", "Settings", settings),
        ("find", "Find", "find"),
        ("help", "Help", "help"),
        ("run", "Run...", "run"),
        None,
        ("logoff", "Log Off...", "logout"),
        ("shutdown", "Shut Down...", "power"),
    ]


def mnemonic(item):
    """Index of the underlined access key in the main menu."""
    if item is None:
        return None
    return {"Programs": 0, "Favorites": 1, "Documents": 0, "Settings": 0, "Find": 0,
            "Help": 0, "Run...": 0, "Log Off...": 0, "Shut Down...": 2}.get(item[1])


def geometry(items, main=False):
    """Size and menu-local hit rectangles, including a gap for each separator."""
    if main:
        width, x, row_height = 190, 23, 35
    else:
        longest = max((font.width(item[1]) for item in items if item), default=0)
        width, x, row_height = min(320, max(140, longest + 52)), 3, 20
    y = 3
    rows = []
    for item in items:
        height = row_height if item else 8
        rows.append((x, y, width - x - 3, height))
        y += height
    return width, y + (4 if main else 3), rows


# Each tuple is a column mask for one upright character, low bit at cap height.
# The bold Windows lettering runs into a lighter Memphis on the same baseline.
_WINDOWS = (
    (0xf, 0x1ff, 0xfff, 0xffc, 0xfc0, 0xff0, 0x3ff, 0x7f, 0xff, 0x3ff, 0xff8, 0xfc0, 0xff0, 0x7ff, 0xff, 0x1f),
    (0, 0xffb, 0xffb, 0xffb, 0xffb),
    (0, 0xff8, 0xff8, 0xff8, 0x38, 0x38, 0xff8, 0xff8, 0xff8, 0xfe0),
    (0x1c0, 0x7f0, 0xff8, 0xff8, 0xe38, 0xc18, 0x638, 0xfff, 0xfff, 0xfff),
    (0, 0x1c0, 0x7f0, 0x7f0, 0xff8, 0xe38, 0xc18, 0xe38, 0xff8, 0x7f0, 0x7f0, 0x1c0),
    (0x38, 0x1f8, 0xff8, 0xfe0, 0xf80, 0xf8, 0x3f8, 0xff8, 0xfc0, 0xfe0, 0x1f8, 0x78),
    (0x208, 0x6f0, 0xff8, 0xff8, 0xdd8, 0xd98, 0xdb8, 0xfb8, 0x7b0, 0x300),
)
_MEMPHIS = (
    (0, 0, 0, 0xfff, 0xfff, 0xe, 0x38, 0xe0, 0x380, 0x380, 0xe0, 0x38, 0xe, 0xfff, 0xfff),
    (0, 0x3e0, 0x7f0, 0xc98, 0x888, 0x888, 0x898, 0xcf0, 0x4e0),
    (0, 0xff8, 0xff8, 0x10, 0x8, 0x8, 0xff0, 0xff0, 0x10, 0x8, 0x18, 0xff0, 0xfe0),
    (0, 0x7ff8, 0x7ff8, 0x410, 0x808, 0x808, 0xc18, 0x7f0, 0x3e0),
    (0, 0xfff, 0xfff, 0x10, 0x8, 0x8, 0x18, 0xff0, 0xfe0),
    (0, 0xffb, 0xffb),
    (0, 0x430, 0xc78, 0x848, 0x8c8, 0x888, 0xf98, 0x710),
)


@lru_cache(maxsize=1)
def _branding():
    """A dotted blue flare behind the lower part of the vertical wordmark."""
    matrix = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
    blue, white = [], []
    for y in range(120):
        level = max(0, 16 - abs(y-51) // 3)
        for x in range(20):
            if matrix[y % 4][x % 4] < level:
                blue.append((3+x, 4+y))
    y = 9
    for glyph in _WINDOWS + _MEMPHIS:
        for column in glyph:
            for bit in range(column.bit_length()):
                if column & (1 << bit):
                    white.append((7+bit, y))
            y += 1
    return blue, white


def draw(cr, items, main, selected):
    """Paint at the current origin, preserving the shell's animation clip."""
    width, height, rows = geometry(items, main)
    cr.save()
    bevel(cr, (0, 0, width, height), scroll=True)
    if main:
        rect(cr, 3, 3, 20, height-6, NAVY)
        for color, pixels in zip(((0, 0, 1), (1, 1, 1)), _branding()):
            cr.set_source_rgb(*color)
            for x, bottom in pixels:
                cr.rectangle(x, height-bottom, 1, 1)
            cr.fill()
    for index, (item, row) in enumerate(zip(items, rows)):
        x, y, w, h = row
        if item is None:
            rect(cr, x+2, y+3, w-4, 1, GRAY)
            rect(cr, x+2, y+4, w-4, 1, WHITE)
            continue
        key, label, action = item
        if index == selected:
            rect(cr, *row, NAVY)
        ink = WHITE if index == selected else BLACK
        size = 32 if main else 16
        bar_face.icon(cr, key, x+4, y+(h-size)//2, size)
        left = x + (39 if main else 25)
        text = clipped(label, x+w-left-17)
        font.draw(cr, text, left, y+(13 if main else 5), ink, mnemonic(item) if main else None)
        if isinstance(action, list):
            for offset in range(4):
                rect(cr, x+w-9+offset, y+h//2-4+offset, 1, 7-2*offset, ink)
    cr.restore()
