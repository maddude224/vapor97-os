"""Windows 98 Explorer frame, toolbar and hit boxes in native pixels."""
import cairo

import bar_face
import display_type as font
import explorer_icons as icons
from chrome import _background
from display_controls import BLACK, GRAY, LIGHT, SILVER, WHITE, bevel, clipped, contains, rect
from prompt_face import _edge, _title_button


MENUS = ("file", "edit", "view", "go", "favorites", "help")
_MENU_EDGES = (15, 47, 81, 121, 151, 210, 247)
# Text origin and extent of each mnemonic underline in the 9px menu font.
_LABELS = ((24, 23, 6), (56, 55, 7), (89, 89, 7),
           (129, 128, 8), (159, 164, 6), (218, 217, 8))
# Command, left edge of its 54px button, and optional split arrow.
_TOOLS = (
    ("back", 15, True), ("forward", 82, True), ("up", 149, False),
    ("cut", 209, False), ("copy", 263, False), ("paste", 317, False),
    ("undo", 377, False), ("delete", 437, False), ("properties", 491, False),
    ("views", 551, True),
)


def overflow(width):
    """Keep split buttons together and reserve a chevron when space runs out."""
    if width >= 624:
        return []
    return [key for key, x, split in _TOOLS if x + 54 + 13*split > width-19]


def layout(width, height, toolbar=True, address=True, statusbar=True):
    """Return the shared hit rectangles, popup anchors and GTK content slots."""
    cells = {
        "icon": (4, 4, 20, 18),
        "title": (24, 4, width-80, 18),
        "minimize": (width-56, 6, 16, 14),
        "maximize": (width-40, 6, 16, 14),
        "close": (width-22, 6, 16, 14),
    }
    for key, x, end in zip(MENUS, _MENU_EDGES, _MENU_EDGES[1:]):
        cells[key] = (x, 25, end-x, 22)
    y = 47
    if toolbar:
        hidden = overflow(width)
        for key, x, split in _TOOLS:
            if key in hidden:
                break
            cells[key] = (x, y+2, 54, 40)
            if split:
                cells[key+"_drop"] = (x+54, y+2, 13, 40)
        if hidden:
            cells["overflow"] = (width-19, y+2, 13, 40)
        y += 42
    if address:
        cells["entry"] = (78, y+4, width-106, 18)
        cells["drop"] = (width-28, y+4, 16, 18)
        y += 24
    if statusbar:
        cells["grip"] = (width-17, height-17, 13, 13)
    top = y+7
    cells["body"] = (6, top, width-12, max(0, height-top-(26 if statusbar else 6)))
    return cells


def hit(cells, x, y):
    return next((key for key, box in cells.items() if contains(box, x, y)), None)


def _caption(cr, cells, width, title, icon, active, maximized, pressed):
    cr.save()
    cr.translate(4, 4)
    if active:
        _background(cr, width-8, 18)
    else:
        rect(cr, 0, 0, width-8, 18, GRAY)
    icons.draw(cr, icon, 2, 1, 16)
    # Reuse the selected task button's lettering and truncation as an ink mask.
    cr.rectangle(21, 0, width-83, 18)
    cr.clip()
    cr.push_group()
    bar_face._task_text(cr, title, 21, 4, width-83, True)
    ink = cr.pop_group()
    shade = 1 if active else 192/255
    cr.set_source_rgb(shade, shade, shade)
    cr.mask(ink)
    cr.restore()
    for key in ("minimize", "maximize", "close"):
        box = cells[key]
        _title_button(cr, box, key, pressed == key, maximized)
        if pressed != key:
            x, y, w, h = box
            _edge(cr, x+1, y+1, w-2, h-2, LIGHT, GRAY)


def _handle(cr, y, h):
    _edge(cr, 8, y+2, 3, h-4, WHITE, GRAY)


def _divider(cr, width, y):
    rect(cr, 6, y, width-12, 1, GRAY)
    rect(cr, 6, y+1, width-12, 1, WHITE)


def _hot(cr, box, key, hover, pressed):
    if pressed == key:
        _edge(cr, *box, GRAY, WHITE)
        return 1
    if hover == key:
        _edge(cr, *box, WHITE, GRAY)
    return 0


def _label(cr, label, x, y, color=BLACK):
    # In this font strike F advances six columns, and G ends with a spur.
    if label.startswith("F"):
        font.draw(cr, "F", x, y, color)
        label, x = label[1:], x+6
    elif label.startswith("G"):
        for dx, bits in enumerate((0xfe, 0x101, 0x101, 0x111, 0x91, 0x1f2)):
            for dy in range(9):
                if bits & (1 << dy):
                    rect(cr, x+dx, y+dy, 1, 1, color)
        label, x = label[1:], x+8
    font.draw(cr, label, x, y, color)


def _menus(cr, cells, width, hover, pressed):
    _handle(cr, 25, 22)
    for key, (left, underline, length) in zip(MENUS, _LABELS):
        offset = _hot(cr, cells[key], key, hover, pressed)
        _label(cr, key.title(), left+offset, 31+offset)
        rect(cr, underline+offset, 41+offset, length, 1, BLACK)
    if width >= _MENU_EDGES[-1]+46:
        rect(cr, width-46, 25, 1, 23, GRAY)
        rect(cr, width-45, 25, 1, 23, WHITE)
        rect(cr, width-44, 25, 38, 22, BLACK)
        icons.draw(cr, "flag", width-34, 25, 20)


def _triangle(cr, x, y, rows, disabled=False):
    for d, shade in (((1, WHITE), (0, GRAY)) if disabled else ((0, BLACK),)):
        for i in range(rows):
            rect(cr, x+i+d, y+i+d, 2*(rows-i)-1, 1, shade)


def _toolbar(cr, cells, hover, pressed, disabled):
    _handle(cr, 49, 40)
    for key, x, split in _TOOLS:
        if key not in cells:
            break
        if key in ("cut", "undo", "delete", "views"):
            rect(cr, x-4, 51, 1, 36, GRAY)
            rect(cr, x-3, 51, 1, 36, WHITE)
        # The original shell keeps its edit tools inked even in an empty
        # window. Only the history arrows use the embossed disabled face.
        off = key in disabled and key in ("back","forward")
        shift = 0 if key in disabled else _hot(cr, cells[key], key, hover, pressed)
        icons.draw(cr, key, x+17+shift, 52+shift, 20, disabled=off)
        label = key.title()
        tx = x+27-(font.width(label)-label.startswith("F"))//2+shift
        if off:
            _label(cr, label, tx+1, 76, WHITE)
        _label(cr, label, tx, 75+shift, GRAY if off else BLACK)
        if split:
            arrow = key+"_drop"
            off = off or arrow in disabled
            shift = 0 if off else _hot(cr, cells[arrow], arrow, hover, pressed)
            _triangle(cr, x+58+shift, 68+shift, 3, off)
    if "overflow" in cells:
        box = cells["overflow"]
        shift = _hot(cr, box, "overflow", hover, pressed)
        for dx in (3, 7):
            for row in range(5):
                rect(cr, box[0]+dx+2-abs(2-row)+shift, 54+row+shift, 2, 1, BLACK)


def _address(cr, cells, width, icon, pressed):
    x, y, w, h = cells["drop"]
    _divider(cr, width, y-4)
    _handle(cr, y-2, 22)
    font.draw(cr, "Address", 15, y+4)
    rect(cr, 22, y+14, 6, 1, BLACK)
    bevel(cr, (57, y-2, width-67, 22), inset=True, fill=WHITE)
    icons.draw(cr, icon, 60, y+1, 16)
    down = pressed == "drop"
    bevel(cr, (x, y, w, h), inset=down, scroll=True)
    _triangle(cr, x+4+down, y+7+down, 4)


def _status(cr, width, height, icon, status, maximized):
    count, size, location = status
    y = height-22
    second = min(82, font.width(size)+5) if icon == "trash" and size else 82
    first = min(240, max(80, width-second-136))
    x = 4
    for text, w in ((count, first), (size, second)):
        _edge(cr, x, y, w, 18, GRAY, WHITE)
        font.draw(cr, clipped(text, w-5), x+3, y+4)
        x += w+2
    _edge(cr, x, y, width-x-4, 18, GRAY, WHITE)
    icons.draw(cr, "computer", x+2, y+1, 16)
    font.draw(cr, clipped(location, width-x-43), x+23, y+4)
    if not maximized:
        rect(cr, width-17, height-17, 13, 13, SILVER)
        for start in (0, 4, 8):
            for i in range(12-start):
                x, y = width-6-i, height-17+start+i
                rect(cr, x, y, 1, 1, WHITE)
                rect(cr, x+1, y, min(2, i), 1, GRAY)


def draw(cr, width, height, title, icon, *, active=True, maximized=False,
         pressed=None, hover=None, disabled=(), status=("", "", "My Computer"),
         toolbar=True, address=True, statusbar=True):
    """Paint the frame. The host supplies the editable address and folder view."""
    cells = layout(width, height, toolbar, address, statusbar)
    cr.save()
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    rect(cr, 0, 0, width, height, SILVER)
    _edge(cr, 0, 0, width, height, LIGHT, BLACK)
    _edge(cr, 1, 1, width-2, height-2, WHITE, GRAY)
    _caption(cr, cells, width, title, icon, active, maximized, pressed)

    x, y, w, h = cells["body"]
    _edge(cr, 4, 23, width-8, y-28, GRAY, WHITE)
    _edge(cr, 5, 24, width-10, y-30, WHITE, GRAY)
    if toolbar:
        _divider(cr, width, 47)
        _toolbar(cr, cells, hover, pressed, disabled)
    if address:
        _address(cr, cells, width, icon, pressed)
    _menus(cr, cells, width, hover, pressed)
    bevel(cr, (x-2, y-2, w+4, h+4), inset=True, fill=WHITE)
    if statusbar:
        _status(cr, width, height, icon, status, maximized)
    cr.restore()
