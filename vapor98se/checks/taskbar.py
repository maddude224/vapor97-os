"""Offline Cairo checks. Optionally supply the 640 × 480 Windows desktop reference."""
from pathlib import Path
import sys
from unittest.mock import patch

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bar_face as bar
import bar_system as system
import start_face as menu


def pixels(surface):
    surface.flush()
    stride = surface.get_stride()
    data = surface.get_data()

    def rgb(x, y):
        pos = y*stride + x*4
        return int.from_bytes(data[pos:pos+4], sys.byteorder) & 0xffffff
    return rgb


def paint(width, tasks=(), active=None, pressed=None, muted=False, desktop=False):
    image = cairo.ImageSurface(cairo.FORMAT_RGB24, width, bar.HEIGHT)
    bar.draw(cairo.Context(image), width, tasks, active, pressed, "12:57 PM", muted, 56, desktop)
    return image


def check_reference(path):
    from PIL import Image
    # That desktop predates the fourth shortcut. The release keeps its first
    # three in exactly those positions and adds a shortcut for the text editor.
    with patch.object(bar, "QUICK", ("show", "web", "mail")):
        image = paint(640)
    actual = pixels(image)
    with Image.open(path) as ref:
        assert ref.size == (640, 480)
        for y in range(bar.HEIGHT):
            for x in range(640):
                r, g, b = ref.getpixel((x, 452+y))[:3]
                assert actual(x, y) == (r << 16 | g << 8 | b), (x, y)
    print("PASS 17,920 reference pixels with three original quick-launch buttons")


def check_bar():
    assert bar.HEIGHT == 28
    for width in (128, 132, 155, 175, 211, 320, 480, 640, 1024, 1920, 3440, 5120):
        for count in (0, 1, 3, 7, 16, 40, 80):
            bounds = bar.layout(width, count)
            right = 0
            for x, y, w, h in sorted(bounds.values()):
                assert right <= x and x+w <= width and w > 0, (width, count, x, w)
                assert 0 <= y and y+h <= bar.HEIGHT and h > 0
                right = x+w
            if width >= 480:
                assert set(("start", "show", "web", "mail", "notes", "network", "clock", "sound")) <= bounds.keys()
                assert all(f"task:{i}" in bounds for i in range(count))
    assert bar.layout(5120, 3)["start"] == (2, 4, 54, 22)
    apps = [{"class": key, "title": "A long title " * 10, "address": str(i)}
            for i, key in enumerate(("foot", "org.vapor98se.DellMusic", "folio", "chromium"))]
    for width in (132, 320, 640, 5120):
        for key in ("start", "show", "task:1", None):
            image = paint(width, apps, "2", key, muted=key=="start", desktop=key=="show")
            rgb = pixels(image)
            assert rgb(0, 0) == 0xdfdfdf and rgb(0, 1) == 0xffffff
            assert rgb(2, 4) == (0x808080 if key=="start" else 0xffffff)
    narrow = paint(640, apps*20, "1")
    assert narrow.get_height() == 28
    assert bytes(paint(640, muted=True).get_data()) != bytes(paint(640).get_data())
    print("PASS taskbar bounds, compact layouts, overflow, pressed, active and mute states")


def check_menu():
    items = menu.main_menu()
    assert menu.geometry(items, True)[:2] == (190, 443)
    assert menu.geometry(items, True)[2][4] == (23, 116, 164, 35)
    assert menu.main_menu()[4][2] is not items[4][2]

    def visit(rows, main=False):
        width, height, boxes = menu.geometry(rows, main)
        assert len(boxes) == len(rows) and 140 <= width <= 320
        sheet = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
        cr = cairo.Context(sheet)
        menu.draw(cr, rows, main, -1)
        end = 3
        for i, (item, (x, y, w, h)) in enumerate(zip(rows, boxes)):
            assert y == end and x+w == width-3
            assert h == (8 if not item else 35 if main else 20)
            end += h
            if item:
                menu.draw(cr, rows, main, i)
                assert pixels(sheet)(x+1, y+1) == 0x000080
                if isinstance(item[2], list):
                    visit(item[2])
        assert end == height - (4 if main else 3)

    visit(items, True)
    visit([("app", "Very long application name " * 8, "app")])
    print("PASS menu bounds, submenu cascade, selection highlight and long labels")


def check_windows():
    normal = {"address":"0xabc", "mapped":True, "workspace":{"name":"9", "id":9, "windows":1}}
    minimized = dict(normal, workspace={"name":"special:minimized"},
                     tags=["omarchy-minimized-from-9"])
    assert system.regular(minimized) and system.regular(normal)
    assert not system.regular(dict(normal,workspace={"name":"special:scratchpad"}))
    with patch.object(system,"hypr",return_value=[minimized]), patch.object(system,"query") as run:
        system.window_action("0xabc","focus")
        assert 'workspace = "9"' in run.call_args_list[0].args[-1]
        assert "hl.dsp.focus" in run.call_args_list[-1].args[-1]
    with patch.object(system,"hypr",side_effect=[normal["workspace"],[minimized["workspace"]],
            {"id":10,"windows":0}]), patch.object(system,"focus_workspace") as focus:
        pair = system.show_desktop(None)
        assert pair == (9,10)
        assert system.show_desktop(pair) is None
        focus.assert_called_with(9)
    print("PASS minimized workspace without numeric ID and Show Desktop round trip")


if __name__ == "__main__":
    check_bar()
    check_menu()
    check_windows()
    if len(sys.argv) > 1:
        check_reference(sys.argv[1])
