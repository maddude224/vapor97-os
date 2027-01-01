"""Offline Cairo and navigation checks. Run python3 -B checks/explorer.py."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import explorer_face as face
import explorer_icons as icons
import explorer_menu as menu
import explorer_model as model
from explorer_view import View, lines


def canvas(w, h):
    return cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h))


def pixel(cr, x, y):
    image = cr.get_target()
    image.flush()
    i = image.get_stride()*y + 4*x
    return int.from_bytes(image.get_data()[i:i+4], sys.byteorder) & 0xffffff


def check_frame():
    for size in (16, 32):
        tiles = set()
        for name in ("computer", "folder", "drive", "trash", "file", "text", "settings"):
            cr = canvas(size, size)
            icons.draw(cr, name, 0, 0, size)
            tile = bytes(cr.get_target().get_data())
            assert any(tile) and tile not in tiles, (name, size)
            tiles.add(tile)
    assert face.overflow(551) == ["properties", "views"] and not face.overflow(629)
    assert face.layout(551, 391)["body"] == (6, 120, 539, 245)
    hidden = face.layout(551, 391, False, False, False)
    assert hidden["body"] == (6, 54, 539, 331) and "entry" not in hidden
    for w, h, title, icon in ((551, 391, "My Computer", "computer"),
                              (629, 441, "Recycle Bin", "trash")):
        cells = face.layout(w, h)
        for key, (x, y, width, height) in cells.items():
            assert face.hit(cells, x+width//2, y+height//2) == key, key
        cr = canvas(w, h)
        face.draw(cr, w, h, title, icon, disabled={"back", "forward", "paste"})
        assert pixel(cr, 22, 4) == 0x000080 and pixel(cr, w-58, 4) == 0x1084d0
        face.draw(cr, w, h, title, icon, active=False)
        assert pixel(cr, 22, 4) == pixel(cr, w-58, 4) == 0x808080


def check_menus():
    cr, calls = canvas(551, 391), []
    app = SimpleNamespace(area=SimpleNamespace(get_width=lambda: 551, get_height=lambda: 391),
                          folder=model.Listing("/tmp/demo", "demo", "folder", []),
                          view=View(), sort="name", hidden=False, favorites={}, action=calls.append,
                          bars=dict(toolbar=True, address=True, statusbar=True), disabled=lambda: {"open"},
                          history=[model.COMPUTER, "/", "/tmp/demo", model.TRASH], position=2)
    assert face.MENUS == ("file", "edit", "view", "go", "favorites", "help")
    for key in face.MENUS:
        popup = menu.Popup(app, key, menu.choices(app, key), 480, 47)
        assert popup.x + popup.w <= 551 and popup.y + popup.h <= 391
        assert popup.point(popup.x+5, popup.y+5) == (popup, 0)
        popup.draw(cr)
    popup = menu.Popup(app, "view", menu.choices(app, "view"), 81, 47)
    for key in ("Down", "Right", "Return"):
        popup.keypress(app, key)
    assert calls == ["toolbar"]
    for key, indexes in (("back_drop", [1, 0]), ("forward_drop", [3])):
        assert [r.action for r in menu.choices(app, key)] == [("history", i) for i in indexes]
    places = [model.Entry("File System (/)", "/", "drive", True)]
    with patch.object(model, "places", return_value=places), patch.object(model, "user_folders", return_value=[]):
        combo = menu.Popup(app, "drop", menu.choices(app, "drop"), 0, 111)
    assert [r.action[1] for r in combo.rows] == ["/", "/tmp", "/tmp/demo"]
    assert combo.index == 2 and combo.x == 58
    combo.draw(cr)


def check_view():
    assert lines("ARTWORK.md",69) == ["ARTWORK",".md"]
    cr, view = canvas(629, 441), View()
    bounds = (6, 120, 617, 170)
    trash = model.Listing(model.TRASH, "Recycle Bin", "trash", [])
    view.draw(cr, bounds, trash, [], set(), None)
    assert view.limits["side"] > 0 and view.limits["files"] == 0
    view.scroll_by("side", 10000)
    view.draw(cr, bounds, trash, [], set(), None)
    assert any(action == "readonly" for _, action in view.targets)
    items = [model.Entry(f"Note {i}.txt", f"/tmp/{i}", "text", False, 1024, 123) for i in range(80)]
    folder = model.Listing("/tmp", "tmp", "folder", items)
    view.mode, view.web = "details", False
    view.draw(cr, bounds, folder, items, {0}, 0)
    assert view.sidebar[2] == 0 and view.hit(15, 130) == ("sort", "name")
    assert view.hit(15, 150) == ("item", 0) and view.hit(615, 145) == ("files", "up")
    view.reveal(79)
    view.draw(cr, bounds, folder, items, {79}, 79)
    assert view.scroll["files"] == view.limits["files"] > 0
    assert view.hit(15, 283) == ("item", 79)
    view.reveal(0)
    assert view.scroll["files"] == 0


if __name__ == "__main__":
    check_frame()
    check_menus()
    check_view()
    print("PASS Explorer icons, frame, menus, navigation history, Web view and Details")
