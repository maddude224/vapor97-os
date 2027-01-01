"""Native-pixel faces and hit boxes for the Memphis tray and Run dialog."""
import calendar

import bar_face
import display_type as font
from display_controls import BLACK, GRAY, NAVY, SILVER, WHITE, bevel, button, clipped, rect


CLOCK = (204, 210)
CLOCK_PREV = (10, 9, 19, 19)
CLOCK_NEXT = (175, 9, 19, 19)
CLOCK_TODAY = (10, 178, 184, 23)

SOUND = (86, 160)
SOUND_TRACK = (19, 28, 48, 94)
SOUND_MUTE = (9, 130, 68, 21)
_TOP, _BOTTOM = 33, 116

RUN = (347, 163)
RUN_CLOSE = (326, 5, 16, 14)
RUN_INPUT = (57, 82, 275, 21)
RUN_OK = (177, 124, 75, 23)
RUN_CANCEL = (258, 124, 75, 23)


def _center(cr, text, cx, y, ink=BLACK):
    font.draw(cr, text, cx - font.width(text)//2, y, ink)


def language_geometry(items, available):
    # The language list has a marker, a 16px badge, then a text column.
    # The right-click menu only needs the standard menu text inset.
    margin = 75 if items[0][0] else 42
    width = min(available, max(font.width(name) for _, name, _ in items) + margin)
    rows = [(3, 3+i*18, width-6, 18) for i in range(len(items))]
    return width, len(items)*18+6, rows


def draw_language(cr, panel, active):
    bevel(cr, (0, 0, panel.w, panel.h), scroll=True)
    for i, (row, item) in enumerate(zip(panel.rows, panel.items)):
        x, y, w, h = row
        code, name, action = item
        ink = BLACK
        if i == panel.selected:
            rect(cr, x, y, w, h, NAVY)
            ink = WHITE
        if code:
            if i == active:
                for dx in range(4):
                    rect(cr, x+3+dx, y+5+dx, 1, 7-2*dx, ink)
            bar_face.language_badge(cr, code, x+13, y+1)
        left = 43 if code else 18
        font.draw(cr, clipped(name, w-left-5), x+left, y+5, ink, None if code else 0)


def draw_clock(cr, year, month, now):
    cr.save()
    bevel(cr, (0, 0, *CLOCK), scroll=True)
    _center(cr, f"{calendar.month_name[month]} {year}", 102, 13)
    for bounds, direction in ((CLOCK_PREV, -1), (CLOCK_NEXT, 1)):
        bevel(cr, bounds)
        for offset in range(4):
            rect(cr, bounds[0]+9+direction*(offset-2), 15+offset, 1, 7-2*offset, BLACK)
    bevel(cr, (10, 34, 184, 119), inset=True, fill=WHITE)
    for column, name in enumerate(("Su", "Mo", "Tu", "We", "Th", "Fr", "Sa")):
        _center(cr, name, 24+26*column, 40, GRAY)
    rect(cr, 14, 53, 176, 1, GRAY)
    for week, days in enumerate(calendar.Calendar(calendar.SUNDAY).monthdayscalendar(year, month)):
        for column, day in enumerate(days):
            if not day:
                continue
            x, y = 24+26*column, 59+16*week
            today = (year, month, day) == (now.year, now.month, now.day)
            if today:
                rect(cr, x-10, y-3, 21, 15, NAVY)
            _center(cr, str(day), x, y, WHITE if today else BLACK)
    _center(cr, now.strftime("%I:%M:%S %p").lstrip("0"), 102, 161)
    button(cr, CLOCK_TODAY, "Today")
    cr.restore()


def slider_value(y):
    """Convert popup-local pointer position to volume, including drags outside."""
    return min(100, max(0, round(100 * (_BOTTOM-y) / (_BOTTOM-_TOP))))


def draw_sound(cr, volume, muted):
    cr.save()
    bevel(cr, (0, 0, *SOUND), scroll=True)
    bar_face.icon(cr, "mute" if muted or volume is None else "sound", 11, 7, 16)
    font.draw(cr, "Volume", 33, 10)
    if volume is None:
        _center(cr, "No output", 43, 71, GRAY)
    else:
        bevel(cr, (41, 31, 4, 88), inset=True)
        for step in range(11):
            y = _TOP + round(step * (_BOTTOM-_TOP)/10)
            length = 7 if step % 5 == 0 else 4
            rect(cr, 28-length, y, length, 1, BLACK)
            rect(cr, 58, y, length, 1, BLACK)
        center = _BOTTOM - round(min(100, max(0, volume)) * (_BOTTOM-_TOP)/100)
        bevel(cr, (32, center-5, 22, 11), scroll=True)
        rect(cr, 36, center, 14, 1, GRAY)
        rect(cr, 36, center+1, 14, 1, WHITE)
    rect(cr, 8, 124, 70, 1, GRAY)
    rect(cr, 8, 125, 70, 1, WHITE)
    bevel(cr, (16, 134, 13, 13), inset=True, fill=SILVER if volume is None else WHITE)
    if muted and volume is not None:
        for i, offset in enumerate((0, 1, 2, 1, 0, -1, -2)):
            rect(cr, 19+i, 139+offset, 1, 3, BLACK)
    font.draw(cr, "Mute", 34, 136, GRAY if volume is None else BLACK)
    cr.restore()


def _run_caption(cr):
    # The two-pixel gradient and bitmap weight follow the supplied Run sample.
    for i in range(1, 154):
        r, g, b = ((i+2) * step // 128 for step in (12, 105, 64))
        rect(cr, max(3, i*2), 3, 1 if i == 1 else 2, 18, (r<<16) | (g<<8) | (128+b))
    rect(cr, 308, 3, RUN[0]-311, 18, 0x1084d0)
    for x, char in zip((6, 15, 22), "Run"):
        font.draw(cr, char, x, 7, WHITE)
        font.draw(cr, char, x+1, 7, WHITE)
    bevel(cr, RUN_CLOSE)
    for offset in range(7):
        rect(cr, 330+offset, 8+offset, 2, 1, BLACK)
        rect(cr, 336-offset, 8+offset, 2, 1, BLACK)


def draw_run(cr, text, error):
    cr.save()
    bevel(cr, (0, 0, *RUN), scroll=True)
    _run_caption(cr)
    bar_face.icon(cr, "run", 14, 40, 32)
    font.draw(cr, "Type the name of a program, folder, document, or Internet", 58, 42)
    font.draw(cr, "resource, and Windows Memphis will open it for you.", 58, 55)
    font.draw(cr, "Open:", 15, 87, mnemonic=0)
    bevel(cr, RUN_INPUT, inset=True, fill=WHITE)
    # Native Run scrolls a long command horizontally to keep the caret visible.
    cr.save()
    cr.rectangle(61, 85, 266, 15)
    cr.clip()
    tail = text[-266:]
    extent = font.width(tail) + int(bool(tail))
    end = min(326, 61+extent)
    font.draw(cr, tail, end-extent, 87)
    rect(cr, end, 86, 1, 13, BLACK)
    cr.restore()
    if error:
        font.draw(cr, clipped(" ".join(error.split()), 315), 15, 108, 0x800000)
    button(cr, RUN_OK, "OK", default=True, disabled=not text.strip())
    button(cr, RUN_CANCEL, "Cancel")
    cr.restore()
