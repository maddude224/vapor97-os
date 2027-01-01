"""Native-pixel Memphis Update notification and its click-through silhouette."""
import cairo

import bar_face
import display_type as font
import update_icons
from display_controls import BLACK, bevel, clipped, rect


WIDTH, HEIGHT = 200, 88
CLOSE = (177, 8, 15, 14)
PAPER = 0xffffe1
_BODY = 66
_CORNERS = (6, 4, 2, 2, 1, 1)


def _rows(tip):
    """Half-open horizontal spans. Keep the tail clear of both curved corners."""
    tip = min(WIDTH - 1, max(0, round(tip)))
    rows = []
    for y in range(_BODY):
        d = min(y, _BODY - 1 - y)
        inset = _CORNERS[d] if d < len(_CORNERS) else 0
        rows.append((inset, WIDTH - inset))
    # The base leans toward the middle when the tray icon is near an edge.
    center = min(WIDTH - 18, max(17, round(tip * .8 + WIDTH * .1)))
    last = HEIGHT - _BODY - 1
    for step in range(last, -1, -1):
        left = tip + round((center - 10 - tip) * step / last)
        right = tip + round((center + 10 - tip) * step / last)
        rows.append((left, right + 1))
    return rows


def region(tip):
    """Return a fresh Cairo input region in window-local coordinates."""
    return cairo.Region([cairo.RectangleInt(left, y, right - left, 1)
                         for y, (left, right) in enumerate(_rows(tip))])


def _lines(count):
    if count == 1:
        message = "1 new update is available."
    elif count > 1:
        message = f"{count:,} new updates are available."
    else:
        return "No new updates are available.", "Click here to check for updates."
    return message, "Click here to review the updates."


def draw(cr, count, tip, pressed=False):
    """Place the last tail pixel at (tip, 87). The valid tip range is 0–199."""
    cr.save()
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    rows = _rows(tip)
    for y, (left, right) in enumerate(rows):
        rect(cr, left, y, right - left, 1, BLACK)
        if 0 < y < HEIGHT - 1:
            # One pixel of outline around the whole shape, with no seam where
            # the tail meets the message box.
            x = max(left + 1, rows[y-1][0], rows[y+1][0])
            end = min(right - 1, rows[y-1][1], rows[y+1][1])
            if end > x:
                rect(cr, x, y, end - x, 1, PAPER)

    update_icons.draw(cr, 10, 7)
    bar_face._task_text(cr, "Memphis Update", 33, 10, CLOSE[0] - 40, True)
    bevel(cr, CLOSE, inset=pressed, fill=PAPER)
    x, y = CLOSE[0] + 4 + int(pressed), CLOSE[1] + 3 + int(pressed)
    for i in range(7):
        rect(cr, x+i, y+i, 2, 1, BLACK)
        rect(cr, x+6-i, y+i, 2, 1, BLACK)
    for i, line in enumerate(_lines(count)):
        font.draw(cr, clipped(line, WIDTH - 24), 12, 30 + i * 15)
    cr.restore()
