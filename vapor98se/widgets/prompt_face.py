"""Win9x console chrome. Dimensions are in native, single-scale pixels."""
import cairo

from chrome import _background as caption_gradient
import display_type as font
from display_controls import BLACK, GRAY, NAVY, SILVER, WHITE, contains, rect


TITLE = "MS-DOS Prompt"
HEIGHT, BORDER, INSET = 50, 4, 2
CAPTION_WIDTH = 90

# The caption and the selected task button use the same bold bitmap. Each
# column starts at the cap line, with two extra rows for the descender of p.
_CAPTION = (
    (0,  (0x1ff, 0x1ff, 0x3c, 0xf0, 0xf0, 0x3c, 0x1ff, 0x1ff)),
    (10, (0x8e, 0x19f, 0x111, 0x111, 0x1f3, 0xe2)),
    (18, (0x20, 0x20, 0x20)),
    (22, (0x1ff, 0x1ff, 0x101, 0x101, 0x183, 0xfe, 0x7c)),
    (31, (0xfe, 0x1ff, 0x101, 0x101, 0x101, 0x1ff, 0xfe)),
    (40, (0x8e, 0x19f, 0x111, 0x111, 0x1f3, 0xe2)),
    (52, (0x1ff, 0x1ff, 0x11, 0x11, 0x11, 0x1f, 0xe)),
    (60, (0x1f8, 0x1f8, 8)),
    (64, (0xf0, 0x1f8, 0x108, 0x108, 0x1f8, 0xf0)),
    (71, (0x1f8, 0x1f8, 8, 0x1f8, 0x1f8, 8, 0x1f8, 0x1f0)),
    (80, (0x7f8, 0x7f8, 0x108, 0x108, 0x1f8, 0xf0)),
    (87, (0xfe, 0x1fe, 0x108)),
)

# Toolbar glyphs are aligned to the 23 x 22 button cells. Dots let the
# button's face or the alternating checked pattern show through.
_COLORS = {"K": BLACK, "S": GRAY, "W": WHITE, "B": NAVY, "Y": 0x808000,
           "A": 0xffff00, "R": 0x800000, "M": 0x800080}
_TOOLS = {
    "mark": (4, 4, (
        "KK..KK..KK..KK", "K............K", "..............",
        "K............K", "K............K", "K............K",
        "..............", "K............K", "K............K",
        "K............K", "..............", "K............K",
        "KK..KK..KK..KK",
    )),
    "copy": (4, 4, (
        "BBBBBB.........", "BWWWWBB........", "BWWWWBWB.......",
        "BWBBWWBBBBBB...", "BWWWWWBWWWWBB..", "BWBBBBBWWWWBWB.",
        "BWWWWWBWBBWBBBB", "BWBBBBBWWWWWWWB", "BWWWWWBWBBBBBWB",
        "BBBBBBBWWWWWWWB", "......BWBBBBBWB", "......BWWWWWWWB",
        "......BBBBBBBBB",
    )),
    "disabled": (4, 4, (
        "SSSSSS..........", "SWWWWSS.........", "SW...SWS........",
        "SWSS.SSSSSSS....", "SW.WW.SWWWWSS...", "SWSSSSSW...SWS..",
        "SW.WWWSWSS.SSSS.", "SWSSSSSW.WW.WWSW", "SW.WWWSWSSSSS.SW",
        "SSSSSSSW.WWWWWSW", ".WWWWWSWSSSSS.SW", "......SW.WWWWWSW",
        "......SSSSSSSSSW", ".......WWWWWWWWW",
    )),
    "paste": (3, 4, (
        ".....KKKK.......", ".KKKKKAAKKKKK...", "KYSYKAKKAKSYSK..",
        "KSSK......KSYK..", "KYSKKKKKKKKSSK..", "KSYSYSYSYSYSYK..",
        "KYSYSYBBBBBBBK..", "KSYSYSBWWWWWBB..", "KYSYSYBWWWWWBWB.",
        "KSYSYSBWKKKWBBBB", "KYSYSYBWWWWWWWWB", "KSYSYSBWKKKKKKWB",
        ".KKKKKBWWWWWWWWB", "......BBBBBBBBBB",
    )),
    "fullscreen": (3, 3, (
        "BBBBBBBBBBBBBBB", "BWWWWWWRWWWWWWB", "BWWWWWRRRWWWWWB",
        "BWWWWRRRRRWWWWB", "BWWWWWWRWWWWWWB", "BWWRWWWRWWWRWWB",
        "BWRRWWWWWWWRRWB", "BRRRRRWWWRRRRRB", "BWRRWWWWWWWRRWB",
        "BWWRWWWRWWWRWWB", "BWWWWWWRWWWWWWB", "BWWWWRRRRRWWWWB",
        "BWWWWWRRRWWWWWB", "BWWWWWWRWWWWWWB", "BBBBBBBBBBBBBBB",
    )),
    "properties": (3, 4, (
        ".......KKKKKK.BB", "......K......KBB", ".....K.K......BB",
        "KKKKK.K.K.....BB", "KWWK.K.K.K...KBB", "KWK.KWK.K.KKK.BB",
        "KWKKWWWK.KWK....", "KWWWWWWWKWWK....", "KWWWWWWWWWWK....",
        "KWKKWKKKKKWK....", "KWWWWWWWWWWK....", "KWKKWKKKKKWK....",
        "KWWWWWWWWWWK....", "KKKKKKKKKKKK....",
    )),
    "new": (3, 3, (
        "...BBBBBBBBBBBBB", "...BBBBBBBBBBBBB", "...B...........B",
        "...B.....M.....B", "...B...M.M.M...B", "...B....M.M....B",
        "BBBBBBBBBBBBB..B", "BBBBBBBBBBBBB..B", "B...........B..B",
        "B...........BBBB", "B...........B...", "B...........B...",
        "B...........B...", "B...........B...", "BBBBBBBBBBBBB...",
    )),
    "font": (3, 4, (
        "......K.......", ".....KKK......", ".....KKK......",
        ".....KKKK.....", "....K.KKK.....", "....K.KKKK....",
        "...K...KKK....", "...K...KKKK...", "...KKKKKKKK...",
        "..K.....KKKK..", "..K......KKK..", "KKKK...KKKKKKK",
    )),
}


def layout(width):
    """Use the same rectangles for painting, pointer input and popup anchors."""
    cells = {
        "icon": (4, 4, 20, 18),
        "title": (24, 4, max(0, width-80), 18),
        "minimize": (width-56, 6, 16, 14),
        "maximize": (width-40, 6, 16, 14),
        "close": (width-22, 6, 16, 14),
    }
    # Compress the size selector and gaps on very narrow side tiles.
    gap = max(0, min(8, (width - 211) // 4))
    size = max(42, min(92, width - 169 - 4*gap))
    cells["size"] = (4, 28, size, 19)
    x = 4 + size
    for group in (("mark", "copy", "paste"), ("fullscreen",),
                  ("properties", "new"), ("font",)):
        x += gap
        for key in group:
            if x+23 > width-BORDER:
                return cells
            cells[key] = (x, 27, 23, 22)
            x += 23
    return cells


def hit(width, x, y):
    return next((key for key, box in layout(width).items() if contains(box, x, y)), None)


def caption(cr, x, y, color=BLACK):
    cr.set_source_rgb((color >> 16) / 255, (color >> 8 & 255) / 255, (color & 255) / 255)
    for offset, glyph in _CAPTION:
        for dx, bits in enumerate(glyph):
            for dy in range(bits.bit_length()):
                if bits & (1 << dy):
                    cr.rectangle(x+offset+dx, y+dy, 1, 1)
    cr.fill()


def _edge(cr, x, y, w, h, top, bottom):
    rect(cr, x, y, w-1, 1, top)
    rect(cr, x, y, 1, h-1, top)
    rect(cr, x+w-1, y, 1, h, bottom)
    rect(cr, x, y+h-1, w, 1, bottom)


def draw_frame(cr, width, height):
    """Use a black backing even while VTE is mapping or resizing."""
    rect(cr, 0, 0, width, height, BLACK)
    _edge(cr, 0, 0, width, height, SILVER, BLACK)
    _edge(cr, 1, 1, width-2, height-2, WHITE, GRAY)
    for n in range(2, BORDER):
        _edge(cr, n, n, width-2*n, height-2*n, SILVER, SILVER)
    _edge(cr, BORDER, HEIGHT, width-2*BORDER, height-HEIGHT-BORDER, GRAY, WHITE)
    _edge(cr, BORDER+1, HEIGHT+1, width-2*BORDER-2, height-HEIGHT-BORDER-2, BLACK, SILVER)


def _button(cr, box, down):
    x, y, w, h = box
    rect(cr, x, y, w, h, SILVER)
    _edge(cr, x, y, w, h, BLACK if down else WHITE, WHITE if down else BLACK)
    _edge(cr, x+1, y+1, w-2, h-2, GRAY if down else SILVER, SILVER if down else GRAY)


def _title_button(cr, box, key, down, maximized):
    _button(cr, box, down)
    x, y = box[0] + down, box[1] + down
    if key == "minimize":
        rect(cr, x+4, y+9, 6, 2, BLACK)
    elif key == "close":
        for i in range(7):
            rect(cr, x+4+i, y+3+i, 2, 1, BLACK)
            rect(cr, x+10-i, y+3+i, 2, 1, BLACK)
    elif maximized:
        for dx, dy in ((6, 2), (3, 5)):
            rect(cr, x+dx, y+dy, 7, 6, BLACK)
            rect(cr, x+dx+1, y+dy+2, 5, 3, SILVER)
    else:
        rect(cr, x+3, y+2, 9, 9, BLACK)
        rect(cr, x+4, y+4, 7, 6, SILVER)


def _size(cr, bounds, label, down):
    x, y, w, h = bounds
    _edge(cr, x, y, w, h, GRAY, WHITE)
    _edge(cr, x+1, y+1, w-2, h-2, BLACK, SILVER)
    rect(cr, x+2, y+2, w-4, h-4, WHITE)
    cr.save()
    cr.rectangle(x+2, y+2, w-20, h-4)
    cr.clip()
    font.draw(cr, label, x+max(2, (w-24-font.width(label))//2), y+5)
    cr.restore()
    left = x+w-18
    rect(cr, left, y+2, 16, h-4, SILVER)
    _edge(cr, left, y+2, 16, h-4, GRAY if down else SILVER, WHITE if down else BLACK)
    _edge(cr, left+1, y+3, 14, h-6, BLACK if down else WHITE, SILVER if down else GRAY)
    for row in range(3):
        rect(cr, left+5+row+down, y+9+row+down, 5-2*row, 1, BLACK)


def _tool(cr, bounds, key, down, checked):
    x, y, w, h = bounds
    _button(cr, bounds, down or checked)
    if checked:
        for row in range(2, h-2):
            for col in range(2 + row % 2, w-2, 2):
                cr.rectangle(x+col, y+row, 1, 1)
        cr.set_source_rgb(1, 1, 1)
        cr.fill()
    dx, dy, pixels = _TOOLS[key]
    for j, row in enumerate(pixels):
        for i, dot in enumerate(row):
            if dot != ".":
                rect(cr, x+dx+i+int(down or checked), y+dy+j+int(down or checked),
                     1, 1, _COLORS[dot])


def draw(cr, width, active=True, maximized=False, pressed=None, label="Auto",
         can_copy=False, marked=False):
    """Paint the top HEIGHT rows of the console window."""
    from bar_face import icon

    cells = layout(width)
    cr.save()
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    cr.rectangle(0, 0, width, HEIGHT)
    cr.clip()
    rect(cr, 0, 0, width, HEIGHT, SILVER)
    _edge(cr, 0, 0, width, HEIGHT+2, SILVER, BLACK)
    _edge(cr, 1, 1, width-2, HEIGHT+1, WHITE, GRAY)
    if active:
        cr.save()
        cr.translate(BORDER, 4)
        caption_gradient(cr, width-2*BORDER, 18)
        cr.restore()
    else:
        rect(cr, BORDER, 4, width-2*BORDER, 18, GRAY)
    icon(cr, "terminal", 5, 5)
    cr.save()
    cr.rectangle(*cells["title"])
    cr.clip()
    caption(cr, 25, 8, WHITE if active else SILVER)
    cr.restore()
    for key in ("minimize", "maximize", "close"):
        _title_button(cr, cells[key], key, pressed == key, maximized)
    rect(cr, BORDER, 23, width-2*BORDER, 1, GRAY)
    rect(cr, BORDER, 24, width-2*BORDER, 1, WHITE)
    _size(cr, cells["size"], label, pressed == "size")
    for key, box in cells.items():
        if key in _TOOLS:
            checked = key == "mark" and marked
            if key == "copy" and not can_copy:
                key = "disabled"
            _tool(cr, box, key, pressed == key, checked)
    cr.restore()
