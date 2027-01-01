"""Offline checks for desktop selection, arrangement, cascades and cursor data."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import cairo

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "widgets"))
import cursor_sync
from desktop import SHORTCUTS
import desktop_items as items
import desktop_menu as menu
from display_settings import Preferences
import display_settings as prefs


def check_board():
    def board(**prefs):
        return items.Board(5120,1412,[(103,36,332,544)],Preferences(**prefs),
                           {key:"system" for key in SHORTCUTS})
    b = board()
    first = b.positions.copy()
    pair = {"home", "trash"}
    assert b.hits(items.box((83,143),(6,4))) == pair
    assert b.hits((6,4,1,1)) == set()
    assert b.hits((34,84,1,1)) == {"home"}
    assert not b.move(pair, (0,75))           # occupied
    assert not b.move(pair, (-1,0))           # outside
    assert not b.move(pair, (150,40))         # in the media player
    assert b.positions == first
    assert b.move(pair, (601,311))
    assert b.positions["home"] == (601,388)
    assert board().positions == b.positions
    assert menu.tree(b, False)[8][2] == "undo"
    b.restore()
    assert board().positions == first
    b.order = "name"
    b.layout("sort")
    assert b.positions["panels"] == (0,2)
    b.auto = True
    assert not b.move({"music"}, (650,180))
    b = board(large_icons=True,high_color=False)
    assert b.size == 48
    assert list(b.positions) == list(SHORTCUTS)
    assert b.positions["home"] == (0, b.dy+2)
    for p in (Preferences(), replace(Preferences(), fonts={"menu": ("Arial",10,True,False)})):
        b.prefs = p
        main = menu.tree(b, False)
        assert [r[1].replace("&","") for r in main if r] == [
            "Active Desktop","Arrange Icons","Line Up Icons","Refresh","Paste",
            "Paste Shortcut","New","Properties"]
        assert main[6][2] is None and menu.tree(b,True)[6][2] == "paste"
        for group in [main, *(row[2] for row in main if row and isinstance(row[2],list)),
                      menu.icon_tree("home")]:
            m = menu.Menu(group, p, 5119, 1411, 5120, 1412)
            assert m.up and m.left and m.x+m.width < 5120 and m.y+m.height < 1412
            assert m.hit(m.x+12,m.y+10) == 0
            m.start = 0
            m.draw(None, cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32,m.width,m.height)),
                   m.width,m.height)


def border():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 105, 21)
    items.outline(cairo.Context(s), (1, 3, 100, 13))
    data = s.get_data().cast("I")
    assert set(data[3*105+1:3*105+101]) == {0xff000000,0xffffffff}
    assert sum(bool(i) for i in data) == 2*(100+13)-4
    assert not any(data[7*105+2:7*105+100])


def arrow():
    raw = (root/"cursors/Memphis97/cursors/left_ptr").read_bytes()[64:]
    frame = cursor_sync.shape(32,32,0,0,raw)
    assert len(frame) == 4268 and frame[172:] == raw
    for i, alpha in enumerate(raw[3::4]):
        assert bool(frame[44+i//8] & 128 >> (i%8)) == (alpha < 240)


def captions():
    ink = cairo.ImageSurface(cairo.FORMAT_ARGB32,404,448)
    ctx = cairo.Context(ink)
    assert not prefs.custom_caption(ctx,(3,3,398,18),"Display Properties",True)
    prefs.update(caption=0x800000, caption_end=0x800000, fonts={"caption":("Arial",9,True,False)})
    assert prefs.custom_caption(ctx,(3,3,398,18),"Display Properties",True)
    assert ink.get_data().cast("I")[4*404+200] == 0xff800000


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder, patch.object(items, "STATE", Path(folder)/"desk.json"):
        check_board()
        border()
        arrow()
        with patch.object(prefs,"PATH",Path(folder)/"style.json"):
            captions()
    print("PASS group selection, moves, collision protection, persistence, Undo, desktop menus, focus frame and pointer")
