"""Offline Cairo checks. Optional references (use - to skip any):
win98se (3).png, win98desk.png, b8a3b69adb032e33.png, IA-memphis1400-1.png.
"""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bar_face as bar
import bar_language as language
import bar_popups as popup
import bar_system as system
import keyboard_model as kb
import start_face as menu


def pixels(surface):
    surface.flush()
    stride = surface.get_stride()
    data = surface.get_data()

    def rgb(x, y):
        pos = y*stride + x*4
        return int.from_bytes(data[pos:pos+4], sys.byteorder) & 0xffffff
    return rgb


def paint(width, tasks=(), active=None, pressed=None, muted=False, desktop=False, badge="",
          bluetooth="absent", monitors=True, desktop_button=True, updates=False):
    image = cairo.ImageSurface(cairo.FORMAT_RGB24, width, bar.HEIGHT)
    bar.draw(cairo.Context(image), width, tasks, active, pressed, "12:57 PM", muted, 56,
             desktop, badge, bluetooth=bluetooth, monitors=monitors, desktop_button=desktop_button,
             updates=updates)
    return image


def check_reference(path):
    from PIL import Image
    # The released Win98 SE reference uses a shortcut instead of Memphis's
    # desktop button and has neither Bluetooth nor the monitor applet.
    with patch.object(bar, "QUICK", ("show", "web", "mail")):
        image = paint(640,bluetooth=None,monitors=False,desktop_button=False)
    actual = pixels(image)
    x0 = bar.layout(640, 0, desktop_button=False)["network"][0] + 1
    with Image.open(system.HERE / "rnaapp_110.png") as source:
        glyph = source.convert("RGBA")
    with Image.open(path) as ref:
        assert ref.size == (640, 480)
        for y in range(bar.HEIGHT):
            for x in range(640):
                r, g, b = ref.getpixel((x, 452+y))[:3]
                # The original screenshot had Scheduled Tasks in this slot.
                if x0 <= x < x0+16 and 7 <= y < 23:
                    r, g, b, a = glyph.getpixel((x-x0, y-7))
                    if not a:
                        r = g = b = 192
                assert actual(x, y) == (r << 16 | g << 8 | b), (x, y)
    print("PASS 17,920 reference pixels with three shortcuts and the DUN tray icon")


def check_task_reference(path):
    from PIL import Image
    windows = [{"address": "a", "title": "My Computer"}, {"address": "b", "title": "C:\\"}]
    # The desktop-anchored dither alternates with absolute x. Use the
    # reference's original four shortcuts to keep that pixel phase intact.
    with patch.object(bar, "QUICK", ("show", "web", "mail", "notes")):
        actual = pixels(paint(640, windows, "b", desktop_button=False))
    # Normalize the 5-bit grays of the reference to the kit's 24-bit palette.
    shades = {0x7b7b7b: bar.GRAY, 0xbdbdbd: bar.SILVER, 0xdedede: bar.LIGHT}
    with Image.open(path) as image:
        assert image.size == (640, 480)
        ref = image.convert("RGB")
        for x in range(176, 499):
            for y in range(4, 26):
                # The app's own icon is different on Linux.
                if (180 <= x < 196 and 7 <= y < 23) or (343 <= x < 359 and 8 <= y < 24):
                    continue
                expected = int.from_bytes(bytes(ref.getpixel((x, y+452))), "big")
                assert actual(x, y) == shades.get(expected, expected), (x, y)
    print("PASS reference raised and checked task buttons, labels and gap")


PROMPT = {"address": "0xabc", "class": "org.vapor98se.Terminal", "title": "MS-DOS Prompt"}


def check_prompt_reference(path):
    from PIL import Image
    actual = pixels(paint(640, [PROMPT], PROMPT["address"]))
    task_x = bar.layout(640, 1)["task:0"][0]
    with Image.open(path) as image:
        assert image.size == (1609, 1288)
        ref = image.convert("L")
        # The DOS screenshot is enlarged 2x. Sample the centers of the glyphs.
        for x in range(93):
            for y in range(11):
                ink = ref.getpixel((357 + 2*x, 1243 + 2*y)) < 128
                assert (actual(task_x+23+x, 11+y) == bar.BLACK) == ink, (x, y)
    print("PASS MS-DOS Prompt active task lettering against the 2x reference")


def check_task_states():
    assert bar.app_icon(PROMPT["class"]) == "terminal"
    buttons = bar.layout(5120, 2)
    assert buttons["task:0"] == (153, 4, 160, 22)
    assert buttons["task:1"] == (316, 4, 160, 22)
    windows = [PROMPT, dict(PROMPT, address="0xdef")]
    for index, task in enumerate(windows):
        actual = pixels(paint(5120, windows, task["address"]))
        a, b = buttons[f"task:{index}"][0], buttons[f"task:{1-index}"][0]
        assert (actual(a, 4), actual(a+1, 5), actual(a+159, 25)) == (bar.BLACK, bar.GRAY, bar.WHITE)
        assert {actual(a+140, 10), actual(a+141, 10)} == {bar.SILVER, bar.WHITE}
        assert (actual(b, 4), actual(b+1, 5), actual(b+159, 25)) == (bar.WHITE, bar.LIGHT, bar.BLACK)
        assert actual(b+140, 10) == actual(b+141, 10) == bar.SILVER
        assert actual(a+23, 11) == actual(a+24, 11) == bar.BLACK
        assert actual(b+23, 10) == bar.BLACK and actual(b+24, 10) == bar.SILVER
    print("PASS separate MS-DOS Prompt tasks, active and inactive focus swaps")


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
                assert {"start", "show", "web", "mail", "notes", "network", "bluetooth",
                        "monitors", "clock", "sound"} <= bounds.keys()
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


def check_memphis_reference(path):
    from PIL import Image
    with Image.open(path) as image:
        ref = image.convert("RGB")
        actual = pixels(paint(ref.width))
        # Include the final column of the tray and the two empty margins.
        for x in range(ref.width-27,ref.width):
            for y in range(bar.HEIGHT):
                expected = int.from_bytes(bytes(ref.getpixel((x,ref.height-bar.HEIGHT+y))),"big")
                assert actual(x,y) == expected,(x,y,hex(actual(x,y)),hex(expected))
    print("PASS 756 original Memphis desktop button and surrounding pixels")


def check_desktop_button():
    assert bar.QUICK == ("web", "mail", "notes")
    for width in (94, 155, 156, 320, 640, 1024, 5120):
        bounds = bar.layout(width, 1)
        x = width-24
        assert bounds["show"] == (x,4,22,22)
        if "clock" in bounds:
            assert bounds["clock"][0]+61 == x-2
        normal = pixels(paint(width))
        down = pixels(paint(width, pressed="show"))
        checked = pixels(paint(width, desktop=True))
        assert (normal(x,4),normal(x+21,5),normal(x,25)) == (bar.WHITE,bar.GRAY,bar.BLACK)
        assert normal(x+10,7) == down(x+11,8) == checked(x+11,8) == 0x008080
        assert down(x,4) == checked(x,4) == bar.BLACK
        assert down(x+2,6) == down(x+3,6) == bar.SILVER
        assert {checked(x+2,6),checked(x+3,6)} == {bar.SILVER,bar.WHITE}
    print("PASS Memphis desktop lamp, right margin, normal, pressed and restored states")


def check_monitors():
    assert bar.app_icon(system.MONITORS_ID) == "monitors"
    task = {"class":system.MONITORS_ID, "title":"Multiple Monitors", "address":"0x123"}
    for badge in ("", "EN"):
        buttons = bar.layout(640, 1, badge)
        old = bar.layout(640, 1, badge, monitors=False)
        for key in ("bluetooth", "network", "sound", "clock"):
            assert buttons[key] == old[key], key
        x, _, w, _ = buttons["monitors"]
        assert w == 17 and x+w == buttons["bluetooth"][0]
        rgb = pixels(paint(640, [task], badge=badge))
        tray_x, task_x = x+1, buttons["task:0"][0]+4
        tile = [rgb(tray_x+i,j) for j in range(7,23) for i in range(16)]
        assert tile == [rgb(task_x+i,j) for j in range(7,23) for i in range(16)]
        assert {0x008080, 0x0000ff} <= set(tile)
    for alias in ("monitors", " MONITORS.CPL "):
        with patch.object(system, "spawn") as start:
            system.run_line(alias)
            start.assert_called_once_with([sys.executable, "-B", str(system.HERE/"monitors.py")])
    for action, filename, flag in (("monitors-identify","monitors.py","--identify"),
                                   ("display-settings","display.py","--settings")):
        with patch.object(system, "spawn") as start:
            system.launch(action)
            start.assert_called_once_with([sys.executable, "-B", str(system.HERE/filename), flag])
    print("PASS Multiple Monitors tray placement, task button, Run aliases and launch arguments")


def check_language():
    us, intl, th = kb.Layout("us"), kb.Layout("us", "intl"), kb.Layout("th")
    settings = SimpleNamespace(layouts=(us, th), indicator=True)
    with patch.object(kb, "CONFIG") as config, patch.object(kb, "load", return_value=settings) as load, \
            patch.object(kb, "active", side_effect=[0, 1]), patch.object(kb, "switch") as switch, \
            patch.object(kb, "language", side_effect=lambda k: "Thai" if k == th else "English (United States)"), \
            patch.object(kb, "badge", side_effect=lambda k: "TH" if k == th else "EN"), \
            patch.object(kb, "label", side_effect=lambda k: k.variant or k.code):
        config.stat.side_effect = FileNotFoundError
        first = language.read(language.Status())
        assert (first.badge, first.tooltip) == ("EN", "English (United States)")
        second = language.read(first)
        assert (second.badge, second.tooltip) == ("TH", "Thai")
        load.assert_called_once_with()
        assert language.read(second, target=us) == first
        switch.assert_called_once_with(settings, 0)
        variants = language.choices((us, intl))
        assert variants[0][1] != variants[1][1]
        config.stat.side_effect = None
        load.return_value = SimpleNamespace(layouts=(th, us), indicator=False)
        hidden = language.read(second)
        assert not hidden.items and not hidden.badge
        with patch.object(language.subprocess, "Popen") as notify:
            try:
                language.read(second, target=th)
            except RuntimeError:
                pass
            else:
                raise AssertionError("A stale menu item changed the keyboard")
            notify.assert_called_once()
            switch.assert_called_once()
    with patch.object(system, "spawn") as spawn:
        system.launch("keyboard-language")
        spawn.assert_called_once_with([sys.executable, "-B", str(system.HERE / "keyboard.py"), "--language"])
    print("PASS language tooltip, external changes, switch, variants, hidden state and Properties")


def check_language_pixels():
    assert bar.app_icon("org.vapor98se.Keyboard") == "keyboard"
    for width in (115, 116, 117, 118, 132, 155, 156, 178, 179, 191, 192, 320, 640, 5120):
        bounds = bar.layout(width, 24, True)
        assert ("language" in bounds) == (width >= 118 + 61*("clock" in bounds))
        end = 0
        for x, _, w, _ in sorted(bounds.values()):
            assert end <= x and x+w <= width
            end = x+w
    assert "language" not in bar.layout(640, 0)
    assert bar.layout(640, 0, True)["language"] == (535, 4, 18, 22)
    rgb = pixels(paint(640, badge="EN"))
    assert rgb(536, 7) == rgb(551, 22) == bar.NAVY
    assert rgb(538, 10) == rgb(545, 13) == bar.WHITE and rgb(545, 10) == bar.NAVY
    items = [("EN", "English (United States)", "layout:0"), ("TH", "Thai", "layout:1")]
    w, h, rows = popup.language_geometry(items, 640)
    assert (w, h) == (181, 42)
    panel = SimpleNamespace(items=items, w=w, h=h, rows=rows, selected=1)
    sheet = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    popup.draw_language(cairo.Context(sheet), panel, 0)
    rgb = pixels(sheet)
    assert rgb(6, 8) == bar.BLACK and rgb(6, 26) == bar.NAVY
    assert rgb(16, 4) == bar.NAVY and rgb(18, 7) == bar.WHITE
    popup.draw_language(cairo.Context(sheet), panel, 1)
    assert rgb(6, 8) == bar.SILVER and rgb(6, 26) == bar.WHITE
    print("PASS 16px language badge, tray spacing and active menu triangle")


def check_update_tray():
    from itertools import product
    from update_icons import draw
    for language, clock, bluetooth, monitors in product((False, True), repeat=4):
        opts = dict(language=language, show_clock=clock, bluetooth=bluetooth, monitors=monitors)
        minimum = 155 + 61*clock + 17*(language+bluetooth+monitors)
        for width in (132, minimum-1, minimum, 320, 640, 5120):
            off = bar.layout(width, 32, **opts)
            on = bar.layout(width, 32, **opts, updates=True)
            assert "updates" not in off
            assert ("updates" in on) == (width >= minimum)
            for key in (*bar.TRAY[:-1], "show", "clock"):
                assert off.get(key) == on.get(key), key
            end = 0
            for x, y, w, h in sorted(on.values()):
                assert end <= x and x+w <= width and w > 0 and (y,h) == (4,22)
                end = x+w
            if "updates" in on:
                neighbor = "monitors" if monitors else "bluetooth" if bluetooth else "network"
                assert on["updates"] == (on[neighbor][0]-17, 4, 17, 22)

    x = bar.layout(640, 0, updates=True)["updates"][0]+1
    with patch("update_icons.draw", wraps=draw) as globe:
        paint(640)
        paint(249, updates=True)
        globe.assert_not_called()
        actual = pixels(paint(640, updates=True))
        assert globe.call_count == 1 and globe.call_args.args[1:] == (x, 7, 16)
    original = cairo.ImageSurface.create_from_png(str(system.HERE / "win98-update-16.png"))
    assert (original.get_width(), original.get_height()) == (16, 16)
    tile = cairo.ImageSurface(cairo.FORMAT_RGB24, 16, 16)
    cr = cairo.Context(tile)
    bar.rect(cr, 0, 0, 16, 16, bar.SILVER)
    cr.set_source_surface(original, 0, 0)
    cr.paint()
    reference = pixels(tile)
    for i, j in product(range(16), repeat=2):
        assert actual(x+i, 7+j) == reference(i, j), (i, j)
    print("PASS optional Windows Update tray position, compact bounds and all 256 globe pixels")


def check_update():
    import os
    import update_icons
    item = menu.main_menu()[0]
    assert item == ("update", "Windows Update", "update")
    assert system.UPDATE_ID == "org.vapor98se.Update"
    assert bar.app_icon(system.UPDATE_ID) == item[0]
    target = [sys.executable, "-B", str(system.HERE / "updater.py")]
    with patch.object(system,"spawn") as start, patch.object(system,"query") as query:
        system.launch(item[2])
        start.assert_called_once_with(target)
        for alias in ("wupdmgr"," WUPDMGR.EXE ","Windows Update","Memphis Update","omarchy update","omarchy-update"):
            start.reset_mock()
            system.run_line(alias)
            start.assert_called_once_with(target)
        query.assert_not_called()
    task = {"class":system.UPDATE_ID, "title":item[1], "address":"0x579", "mapped":True,
            "floating":True, "pid":os.getpid(), "workspace":{"name":"4","id":4}}
    with patch.object(update_icons,"draw",wraps=update_icons.draw) as draw:
        paint(640,[task])
        assert draw.call_count == 1 and draw.call_args.args[-1] == 16
    with patch.object(system,"hypr",side_effect=[[task],[task],{"id":7}]), \
            patch.object(system,"query") as query:
        system.recall_applet(system.UPDATE_ID)
        calls = [call.args[-1] for call in query.call_args_list]
        assert any('workspace = "7"' in cmd and 'address:0x579' in cmd for cmd in calls)
        assert any("hl.dsp.focus(" in cmd for cmd in calls)
    print("PASS Windows Update opens the applet only, Run aliases, task icon and window recall")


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
                assert pixels(sheet)(x+1, y+1) == (bar.SILVER if item[2] is None else 0x000080)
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
    for mode, action, expected in ((0, "maximize", "maximized"), (1, "restore", "maximized"),
                                   (2, "restore", "fullscreen")):
        with patch.object(system, "hypr", return_value=[dict(normal, fullscreen=mode)]), \
                patch.object(system, "query") as run:
            system.window_action("0xabc", action)
            command = run.call_args_list[-1].args[-1]
            assert 'window = "address:0xabc"' in command and f'mode = "{expected}"' in command
    with patch.object(system, "launch") as launch:
        system.run_line("cmd")
        launch.assert_called_once_with("terminal")
    master = dict(normal, at=[1126,6], size=[2868,1400], address="0x10")
    left = dict(normal, at=[6,6], size=[1114,1400], address="0x11")
    right = dict(left, at=[4000,6], address="0x12")
    with patch.object(system,"hypr",return_value=[{"id":9,"tiledLayout":"master"}]):
        assert system.tile_order([right, left, master],9) == ["0x10","0x11","0x12"]
    hidden = dict(minimized, tags=["memphis-slot-9-0"])
    with patch.object(system, "hypr", side_effect=[[hidden], [master,dict(left,address="0xabc")],
            [{"id":9,"tiledLayout":"master"}]]), patch.object(system, "query") as run:
        system.window_action("0xabc","focus")
        calls = [args.args[-1] for args in run.call_args_list]
        assert any("window.swap" in cmd and 'target = "address:0x10"' in cmd for cmd in calls)
    print("PASS center and helper slot retention on restore")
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


def check_music():
    import desktop
    import os
    with patch.object(system, "spawn") as start:
        for launch in (desktop.launch, system.launch):
            start.reset_mock()
            launch("music")
            start.assert_called_once_with([sys.executable, "-B", str(system.HERE / "picker.py")])
    music = {"pid": os.getpid(), "class": system.MUSIC_ID, "mapped": True,
             "address":"0x456", "floating":True}
    away = dict(music, workspace={"id":1,"name":"1"})
    with patch.object(system, "hypr", side_effect=[[away], {"id":7}]), \
            patch.object(system, "query") as run:
        system.recall_music(new_window=True)
        run.assert_not_called()
    for source in ({"id": 1, "name":"1"}, {"id": -42, "name":"special:minimized"},
                   {"id": 7, "name":"7"}):
        picker = dict(music, workspace=source)
        folio = dict(picker, address="0xabc", **{"class":"folio"})
        windows = [folio, dict(picker,pid=-1,address="0x789"), picker]
        with patch.object(system,"hypr",side_effect=[windows,windows,{"id":7}]), \
             patch.object(system,"query") as run:
            system.recall_music()
            actions = [call.args[-1] for call in run.call_args_list]
            assert all("address:0x456" in cmd for cmd in actions)
            assert any('workspace = "7"' in cmd for cmd in actions) == (source["id"] != 7)
            assert any("hl.dsp.focus(" in cmd for cmd in actions)
    print("PASS My Music launches only the SE picker and recalls only its window")


if __name__ == "__main__":
    check_bar()
    check_task_states()
    check_desktop_button()
    check_monitors()
    check_update()
    check_update_tray()
    check_language()
    check_language_pixels()
    check_menu()
    check_windows()
    check_music()
    for check, path in zip((check_reference, check_task_reference, check_prompt_reference,
                            check_memphis_reference), sys.argv[1:]):
        if path != "-":
            check(path)
