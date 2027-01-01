"""Live Appearance samples and the Settings mini-desktop on the native pixel grid."""
from functools import lru_cache
from pathlib import Path
import cairo
import bar_face
import display_type as font
import explorer_icons as icons
from display_controls import BLACK, WHITE, GRAY, LIGHT, NAVY, SILVER, rect, arrow, bevel, contains
from display_face import _bevel, monitor

# Topmost controls first so selecting an overlapping object picks the visible item.
OBJECTS = (
    ((117, 217, 72, 24), "3D Objects"),
    ((50, 181, 207, 18), "Active Title Bar"),
    ((47, 178, 213, 69), "Message Box"),
    ((352, 136, 16, 84), "Scrollbar"),
    ((45, 136, 323, 84), "Window"),
    ((141, 116, 54, 17), "Selected Items"),
    ((43, 115, 328, 19), "Menu"),
    ((43, 97, 328, 18), "Active Title Bar"),
    ((39, 93, 335, 133), "3D Objects"),
    ((39, 74, 310, 18), "Inactive Title Bar"),
    ((35, 70, 317, 150), "3D Objects"),
    ((27, 62, 351, 189), "Desktop"),
)


def item_at(x, y):
    return next((name for area, name in OBJECTS if contains(area, x, y)), None)


def _sample(cr, prefs, key, label, x, y, width, color):
    family, size, bold, italic = prefs.font(key)
    if family == "MS Sans Serif" and size == 8 and not italic:
        bar_face._task_text(cr, label, x, y, width, bold, color)
    else:
        cr.save()
        cr.rectangle(x, y - 2, width, 15)
        cr.clip()
        cr.select_font_face(family, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                            cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(size * 4 / 3)
        cr.set_source_rgb(*((color >> bit & 255) / 255 for bit in (16, 8, 0)))
        cr.move_to(x, y+10)
        cr.show_text(label)
        cr.restore()


def _caption(cr, prefs, x, y, width, label, start, end, color, dialog=False):
    left = x + width - (18 if dialog else 52)
    # The sample uses two-pixel gradient bands, clipped at each window edge.
    origin, stop, span = {74:(39,294,256),97:(36,316,288),181:(48,237,192)}[y]
    height = prefs.caption_size
    rect(cr,x,y,width,height,end)
    channels = (16,8,0)
    base = [(start>>n)&255 for n in channels]
    steps = [int((((end>>n)&255)-a)*256/span) for n,a in zip(channels,base)]
    for col in range(origin,stop,2):
        if col+2<=x:
            continue
        band = (col-origin)//2
        rgb = sum((a+band*b//128)<<n for a,b,n in zip(base,steps,channels))
        rect(cr,max(x,col),y,min(stop,col+2)-max(x,col),height,rgb)
    _sample(cr, prefs, "caption", label, x+2, y+(height-10)//2, left-x-4, color)
    cy = y+max(0,(height-14)//2)
    if not dialog:
        bevel(cr, (left, cy, 16, 14))
        rect(cr, left+3, cy+9, 6, 2, BLACK)
        bevel(cr, (left+16, cy, 16, 14))
        rect(cr, left+19, cy+3, 9, 8, BLACK)
        rect(cr, left+20, cy+5, 7, 5, SILVER)
    right = x+width-18
    bevel(cr, (right, cy, 16, 14))
    for n in range(7):
        rect(cr, right+4+n, cy+3+n, 2, 1, BLACK)
        rect(cr, right+10-n, cy+3+n, 2, 1, BLACK)


def appearance(cr, prefs, desktop):
    bevel(cr, (25, 60, 355, 193), inset=True, fill=desktop)
    bevel(cr, (35, 70, 317, 151), fill=prefs.menu, scroll=True)
    _caption(cr, prefs, 39, 74, 309, "Inactive Window", prefs.inactive, prefs.inactive_end,
             prefs.inactive_text)
    bevel(cr, (39, 93, 335, 133), fill=prefs.menu, scroll=True)
    _caption(cr, prefs, 43, 97, 327, "Active Window", prefs.caption, prefs.caption_end, prefs.caption_text)
    _sample(cr, prefs, "menu", "Normal", 50, 119, 42, prefs.menu_text)
    font.draw(cr, "Disabled", 96, 120, WHITE)
    _sample(cr, prefs, "menu", "Disabled", 95, 119, 45, GRAY)
    _bevel(cr, 141, 116, 54, 17, GRAY, WHITE)
    _sample(cr, prefs, "menu", "Selected", 149, 120, 45, prefs.menu_text)
    bevel(cr, (43, 134, 327, 88), inset=True, fill=prefs.window)
    bar_face._task_text(cr, "Window Text", 47, 141, 200, True, prefs.window_text)
    right = 368 - prefs.scroll_size
    rect(cr, right, 136, prefs.scroll_size, 84, prefs.scroll)
    arrow(cr, 352, 136, up=True)
    arrow(cr, 352, 204)
    bevel(cr, (47, 178, 213, 69), fill=prefs.menu, scroll=True)
    _caption(cr, prefs, 50, 181, 207, "Message Box", prefs.caption, prefs.caption_end,
             prefs.caption_text, True)
    _sample(cr, prefs, "message", "Message Text", 54, 204, 198, prefs.message_text)
    bevel(cr, (117, 217, 72, 24), fill=prefs.menu)
    bar_face._task_text(cr, "OK", 144, 224, 60, True, prefs.menu_text)


@lru_cache(maxsize=32)
def _image(path, stamp):
    return cairo.ImageSurface.create_from_png(str(path))


def icon(cr, prefs, key, x, y):
    path = Path(prefs.icon_overrides.get(key, Path(__file__).with_name(f"desktop-{key}.png")))
    try:
        tile = _image(path, path.stat().st_mtime_ns)
    except (OSError, cairo.Error):
        icons.draw(cr, key, x, y)
        return
    cr.save()
    cr.translate(x, y)
    cr.scale(32 / tile.get_width(), 32 / tile.get_height())
    cr.set_source_surface(tile, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()


def mini_desktop(cr, prefs, desktop, image):
    cr.save()
    cr.translate(0, 16)
    monitor(cr)
    rect(cr, 126, 77, 152, 112, desktop)
    if image:
        cr.set_source_surface(image, 126, 77)
        cr.paint()
    if not (prefs.web and prefs.hide_icons):
        for row, key in enumerate(("computer", "documents", "trash")):
            y = 81 + row*20
            icons.draw(cr, key, 133, y, 8)
            for dx in range(16):
                rect(cr, 130+dx, y+9, 1, 1+(row*3+dx)%2, prefs.icon_color)
    bevel(cr, (166, 89, 77, 67), fill=WHITE)
    rect(cr, 168, 91, 72, 4, prefs.caption)
    rect(cr, 168, 95, 72, 5, prefs.menu)
    for n, key in enumerate(("computer", "drive", "cd", "folder", "printers", "settings",
                             "network", "archive", "documents", "folder", "terminal", "pictures")):
        x, y = 171 + (n%4)*18, 102 + (n//4)*16
        icons.draw(cr, key, x, y, 8)
        rect(cr, x-2, y+9, 12, 1, BLACK)
    rect(cr, 126, 181, 152, 8, SILVER)
    for x in (127, 142, 166, 190, 214, 247):
        _bevel(cr, x, 182, 14 if x == 127 else 23, 6, WHITE, GRAY)
    cr.restore()
