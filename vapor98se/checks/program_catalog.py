"""Verify the stock Programs tree and its keyboard and pointer behavior."""
from pathlib import Path
import sys
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import taskbar as tb
import program_catalog as programs


def labels(rows):
    return [row[1] for row in rows]


def check():
    for action in programs.resolve().values():
        assert action.startswith("app:") or action in ("web", "mail")
    with patch.object(programs.shutil, "which", return_value=None):
        assert programs.resolve() == {}
    tree = programs.build({"calculator": "app:omacalc.desktop"})
    accessories, online, startup = (row[2] for row in tree[:3])
    assert labels(accessories) == [
        "Accessibility", "Communications", "Entertainment", "Games", "Internet Tools",
        "System Tools", "Address Book", "Calculator", "Imaging", "Notepad", "Paint",
        "Synchronize", "WordPad"]
    assert len(online) == 4 and startup == [("", "(Empty)", None)]
    assert [len(row[2]) for row in accessories[:6]] == [2, 4, 5, 4, 6, 16]
    assert labels(accessories[3][2]) == ["FreeCell", "Hearts", "Minesweeper", "Solitaire"]
    assert accessories[7][2] == "app:omacalc.desktop" and accessories[9][2] == "notes"
    assert programs.build()[0][2][7][2] is None
    assert tree[4][2] == "terminal" and tree[-1][2] == "home"

    bar = tb.Taskbar.__new__(tb.Taskbar)
    bar.power = bar.popup = None
    bar.canvas = Mock()
    bar.action = Mock()
    bar.fit_menus = Mock()
    bar.width, bar.height = 5120, 1440
    for rows in [online, startup, accessories[3][2]]:
        panel = tb.Menu(rows, 11, 22)
        bar.menus = [panel]
        for i, (x, y, w, h) in enumerate(panel.rows):
            bar.choose(0, panel.hit(panel.x+x+5, panel.y+y+4))
            assert panel.selected == -1 and bar.menus == [panel]
        for key in ("Up", "Down", "Return", "space", "f", "a", "Right"):
            bar.keyboard(None, tb.Gdk.keyval_from_name(key), 0, 0)
            assert panel.selected == -1
        bar.action.assert_not_called()

    bar.menus = [panel := tb.Menu(accessories, 0, 0)]
    panel.selected = 5
    panel.move(1)
    assert panel.selected == 7
    panel.move(1)
    assert panel.selected == 9
    bar.keyboard(None, tb.Gdk.KEY_Return, 0, 0)
    bar.action.assert_called_once_with("notes")
    bar.choose(0, 3, True)
    assert len(bar.menus) == 2 and bar.menus[1].selected == -1
    print("PASS Programs, optional apps, disabled clicks and keys, keyboard navigation")


if __name__ == "__main__":
    check()
