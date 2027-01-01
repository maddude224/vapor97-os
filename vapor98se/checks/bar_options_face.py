"""Offline Cairo checks for the taskbar and Start menu display options."""
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bar_face as bar
import start_face as menu
import update_icons


def pixels(surface, x, y, w, h):
    surface.flush()
    data, stride = surface.get_data(), surface.get_stride()
    return b"".join(data[row*stride+4*x:row*stride+4*(x+w)] for row in range(y, y+h))


def check_start():
    items = menu.main_menu()
    assert items[0] == ("update", "Windows Update", "update")
    assert [row[1] for row in items[4][2]] == [
        "Accessories", "Online Services", "StartUp", "Internet Explorer",
        "MS-DOS Prompt", "Outlook Express", "Windows Explorer"]
    settings = next(item[2] for item in items if item and item[1] == "Settings")
    assert ("settings", "Taskbar & Start Menu...", "taskbar-properties") in settings
    assert bar.app_icon("org.vapor98se.TaskbarProperties") == "settings"
    assert menu.geometry(settings, small=True) == menu.geometry(settings)

    strips = []
    for small in (False, True):
        width, height, rows = menu.geometry(items, main=True, small=small)
        assert (width, height) == ((176, 263) if small else (190, 443))
        assert rows[4] == ((23, 71, 150, 20) if small else (23, 116, 164, 35))
        image = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
        with patch.object(bar, "icon", wraps=bar.icon) as draw_icon, \
                patch.object(update_icons, "draw", wraps=update_icons.draw) as draw_update:
            menu.draw(cairo.Context(image), items, True, 4, small=small)
            assert [call.args[-1] for call in draw_icon.call_args_list] == [16 if small else 32] * 12
            assert draw_update.call_count == 1
            assert draw_update.call_args.args[1:] == (27, 5 if small else 4, 16 if small else 32)
        strips.append(pixels(image, 3, height-160, 20, 157))
        x, y, w, h = rows[4]
        assert pixels(image, x, y, w, 1) == pixels(image, x, y+h-1, w, 1)
        assert pixels(image, x, y, 1, 1) != pixels(image, x, y+h, 1, 1)
    assert strips[0] == strips[1]
    print("PASS compact Start geometry, selection, Memphis strip and Settings entry")


def check_bar():
    for clock, quick, language in product((False, True), repeat=3):
        options = dict(show_clock=clock, quick_launch=quick)
        for width in (94, 114, 128, 131, 132, 147, 148, 155, 156, 171, 172, 188, 189,
                      192, 208, 209, 225, 226, 232, 233, 249, 250, 320, 640, 5120):
            buttons = bar.layout(width, 32, language, **options)
            end = 0
            for x, _, w, _ in sorted(buttons.values()):
                assert end <= x and x+w <= width and w > 0
                end = x+w
            assert buttons["show"] == (width-24,4,22,22)
            assert ("clock" in buttons) == (clock and width >= 156)
            if width >= (216 if clock else 155):
                assert {"sound", "network"} <= buttons.keys()
                assert ("language" in buttons) == language
            assert ("monitors" in buttons) == (width >= 172 + 61*clock + 17*language)
            if "monitors" in buttons:
                assert buttons["monitors"][0]+17 == buttons["bluetooth"][0]
            if not quick:
                assert set(bar.QUICK).isdisjoint(buttons)
            if width >= 640:
                assert buttons["task:0"][0] == (153 if quick else 69)

    def paint(show_clock, quick_launch, time="12:57 PM"):
        image = cairo.ImageSurface(cairo.FORMAT_RGB24, 640, bar.HEIGHT)
        bar.draw(cairo.Context(image), 640, [], None, None, time, False, 56, False, "EN",
                 show_clock=show_clock, quick_launch=quick_launch)
        return image

    normal, hidden = paint(True, True), paint(False, False)
    for key in ("sound", "network", "language", "bluetooth", "monitors"):
        x, y, w, h = bar.layout(640, 0, True)[key]
        assert bar.layout(640, 0, True, show_clock=False)[key] == (x+61, y, w, h)
        assert pixels(normal, x+1, y+3, 16, 16) == pixels(hidden, x+62, y+3, 16, 16)
    shortcuts = pixels(normal, 69, 4, 69, 22)
    assert shortcuts != pixels(hidden, 69, 4, 69, 22)
    assert shortcuts == pixels(paint(False, True), 69, 4, 69, 22)
    assert pixels(normal, 553, 4, 61, 22) == pixels(paint(True, False), 553, 4, 61, 22)
    assert pixels(normal, 616, 4, 22, 22) == pixels(hidden, 616, 4, 22, 22)
    assert pixels(hidden, 0, 0, 640, 28) == pixels(paint(False, False, "9:30 AM"), 0, 0, 640, 28)
    print("PASS optional clock and Quick Launch, tray painting and task hit boxes")


if __name__ == "__main__":
    check_start()
    check_bar()
