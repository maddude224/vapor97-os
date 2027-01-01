"""Native-pixel frame, menu strip and scrollbars for Memphis Notepad."""
from functools import lru_cache

import cairo

import bar_face
import display_type as font
from chrome import _background
from display_controls import BLACK, GRAY, LIGHT, NAVY, SILVER, WHITE, bevel, rect
from prompt_face import _edge, _title_button

SIZE = (480, 321)
MENUS = ("file", "edit", "search", "help")
_EDGES = (4, 36, 68, 116, 152)
_EMPTY = (0, 0, 0, 0)

# The 16px pad in GUIdebook's Windows 98 Notepad. Dots show the caption.
_PALETTE = {
    "A": 0x008080, "B": 0x66cccc, "C": 0xb2b2b2, "D": 0xe3e3e3,
    "E": 0xc0c0c0, "F": 0xccffff, "G": 0xf8f8f8, "H": 0xa6caf0,
    "I": 0x000000, "J": 0x99ffff, "K": 0xccecff, "L": 0x99ccff,
    "M": 0x66ffff, "N": 0xf1f1f1, "O": 0x99cccc, "P": 0x66ccff,
    "Q": 0x33cccc, "R": 0x00ffff, "S": 0xd7d7d7, "T": 0x080808,
    "U": 0x868686,
}
_ICON = (
    ".....AAAAAAAAA..",
    "....ABCDEDEDCEA.",
    "....AFGGGGGFHBAI",
    "...ABGGGGFJKLBII",
    "...AGBIIIIKHBAEI",
    "..ABFBBBBBHBBIEI",
    "..AMNKKKKOHPAEEI",
    ".AQJKKJKJHOBIDEI",
    ".ARKKJJHJBPAEBEI",
    "ABJJJBJOBBQISGEI",
    "AROOOJPOBPAEBBEI",
    "AQBQQBBQQBIEGGEI",
    ".IIITIIITIEBBBEI",
    ".....UDDDDDGGGEI",
    ".....UEEEEEEEEEI",
    "......IIIIIIIII.",
)


def icon(cr, x, y):
    for row, line in enumerate(_ICON, y):
        for col, pixel in enumerate(line, x):
            if pixel != ".":
                rect(cr, col, row, 1, 1, _PALETTE[pixel])


def _thumb(track, metrics, vertical):
    """Map GTK adjustment units to an integer travel range, including both ends."""
    if not metrics:
        return _EMPTY
    value, upper, page = metrics
    length = track[3 if vertical else 2]
    if length < 9 or upper <= page or page <= 0:
        return _EMPTY
    size = max(8, min(length-1, round(length*page/upper)))
    pos = round((length-size)*max(0, min(1, value/(upper-page))))
    x, y, w, h = track
    return (x, y+pos, w, size) if vertical else (x+pos, y, size, h)


def layout(w, h, wrap=False, hscroll=None, vscroll=None):
    """Return hit boxes in window coordinates. Test thumbs before tracks."""
    cells = {
        "icon": (4, 4, 20, 18),
        "title": (24, 4, w-80, 18),
        "minimize": (w-56, 6, 16, 14),
        "maximize": (w-40, 6, 16, 14),
        "close": (w-22, 6, 16, 14),
    }
    for key, x, end in zip(MENUS, _EDGES, _EDGES[1:]):
        cells[key] = (x, 22, end-x, 20)
    right, bottom = w-22, h-(6 if wrap else 22)
    cells["body"] = (6, 44, max(0, right-6), max(0, bottom-44))
    for axis, metrics in (("v", vscroll), ("h", hscroll)):
        if axis == "v":
            prev = (right, 44, 16, 16)
            nxt = (right, bottom-16, 16, 16)
            track = (right, 60, 16, max(0, bottom-76))
        elif not wrap:
            prev = (6, bottom, 16, 16)
            nxt = (right-16, bottom, 16, 16)
            track = (22, bottom, max(0, right-38), 16)
        else:
            prev = nxt = track = _EMPTY
        cells[axis+"prev"] = prev
        cells[axis+"next"] = nxt
        cells[axis+"thumb"] = _thumb(track, metrics, axis == "v")
        cells[axis+"track"] = track
    cells["grip"] = _EMPTY if wrap else (right, bottom, 16, 16)
    return cells


def _caption(cr, cells, w, title, active, maximized, pressed):
    cr.save()
    cr.translate(4, 4)
    if active:
        _background(cr, w-8, 18)
    else:
        rect(cr, 0, 0, w-8, 18, GRAY)
    icon(cr, 2, 1)
    cr.rectangle(21, 0, w-83, 18)
    cr.clip()
    cr.push_group()
    bar_face._task_text(cr, title, 21, 4, w-83, True)
    # The classic bold G has a two-pixel spur missing from a simple overstrike.
    pen = 21
    for index, letter in enumerate(title):
        if pen + font.width(letter) + 1 > w-62-(10 if index+1 < len(title) else 0):
            break
        if letter == "G":
            rect(cr, pen+4, 11, 1, 1, BLACK)
            rect(cr, pen+6, 12, 1, 1, BLACK)
        pen += font._advance(letter) + (letter != "-")
    mask = cr.pop_group()
    shade = 1 if active else 192/255
    cr.set_source_rgb(shade, shade, shade)
    cr.mask(mask)
    cr.restore()
    for key in ("minimize", "maximize", "close"):
        box = cells[key]
        _title_button(cr, box, key, pressed == key, maximized)
        if key != pressed:
            x, y, width, height = box
            _edge(cr, x+1, y+1, width-2, height-2, LIGHT, GRAY)


def _menu(cr, cells, hover, pressed):
    for name, underline in zip(MENUS, (6, 7, 7, 8)):
        selected = pressed == name or hover == name
        x, y, w, h = cells[name]
        if selected:
            rect(cr, x, y, w, h, NAVY)
        color = WHITE if selected else BLACK
        label = name.title()
        if name == "file":
            # F has a six-column advance in the original menu font.
            font.draw(cr, "F", x+7, 27, color)
            font.draw(cr, "ile", x+13, 27, color)
        else:
            font.draw(cr, label, x+7, 27, color)
        rect(cr, x+6, 37, underline, 1, color)


@lru_cache(maxsize=1)
def _checker():
    tile = cairo.ImageSurface(cairo.FORMAT_RGB24, 2, 2)
    cr = cairo.Context(tile)
    rect(cr, 0, 0, 2, 2, SILVER)
    rect(cr, 0, 1, 1, 1, WHITE)
    rect(cr, 1, 0, 1, 1, WHITE)
    pattern = cairo.SurfacePattern(tile)
    pattern.set_extend(cairo.EXTEND_REPEAT)
    pattern.set_filter(cairo.FILTER_NEAREST)
    return pattern


def _arrow(cr, box, vertical, forward, down, disabled):
    bevel(cr, box, inset=down, scroll=True)
    for delta, color in ([(1, WHITE), (0, GRAY)] if disabled else [(0, BLACK)]):
        x, y = box[0]+down+delta, box[1]+down+delta
        for i in range(4):
            if vertical:
                rect(cr, x+7-i, y+(9-i if forward else 6+i), 1+2*i, 1, color)
            else:
                rect(cr, x+(9-i if forward else 5+i), y+7-i, 1, 1+2*i, color)


def _scroll(cr, cells, axis, pressed):
    thumb = cells[axis+"thumb"]
    cr.set_source(_checker())
    cr.rectangle(*cells[axis+"track"])
    cr.fill()
    if thumb != _EMPTY:
        bevel(cr, thumb, scroll=True)
    for action in ("prev", "next"):
        key = axis+action
        _arrow(cr, cells[key], axis == "v", action == "next",
               key == pressed and thumb != _EMPTY, thumb == _EMPTY)


def draw(cr, w, h, title, active=True, maximized=False, pressed=None, hover=None,
         wrap=False, hscroll=None, vscroll=None):
    """Paint the chassis only. GTK supplies the text inside cells['body']."""
    cells = layout(w, h, wrap, hscroll, vscroll)
    cr.save()
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    bevel(cr, (0, 0, w, h), scroll=True)
    _caption(cr, cells, w, title, active, maximized, pressed)
    _menu(cr, cells, hover, pressed)
    bevel(cr, (4, 42, w-8, h-46), inset=True, fill=WHITE)
    _scroll(cr, cells, "v", pressed)
    if not wrap:
        _scroll(cr, cells, "h", pressed)
        x, y, width, height = cells["grip"]
        rect(cr, x, y, width, height, SILVER)
        if not maximized:
            for start in (4, 8, 12):
                for i in range(16-start):
                    rect(cr, x+15-i, y+start+i, 1, 1, WHITE)
                    if i:
                        rect(cr, x+16-i, y+start+i, min(2, i), 1, GRAY)
    cr.restore()
    return cells
