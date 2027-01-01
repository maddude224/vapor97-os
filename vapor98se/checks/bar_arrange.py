"""Exercise the window arrangement commands without contacting Hyprland."""
from itertools import combinations
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bar_arrange as arrange


OUTPUT = {"x": -1280, "y": 20, "width": 1080, "height": 1920,
          "scale": 1.5, "transform": 1, "reserved": [6, 14, 4, 28],
          "activeWorkspace": {"id": 2}}
FIRST = {"workspace": {"id": 2, "name": "2"}, "mapped": True, "floating": True,
         "address": "0xac", "focusHistoryID": 0}
SECOND = dict(FIRST, address="0xbd", focusHistoryID=1)
TILE = dict(FIRST, address="0xff", floating=False)


def check_geometry():
    area = arrange._work_area(OUTPUT)
    assert area == (-1274, 34, 1270, 678)
    assert arrange._work_area(dict(OUTPUT, transform=0)) == (-1274, 34, 710, 1238)
    assert list(arrange._boxes("horizontal", area, 2)) == [
        (-1274, 34, 1270, 339), (-1274, 373, 1270, 339)]
    assert list(arrange._boxes("vertical", area, 2)) == [
        (-1274, 34, 635, 678), (-639, 34, 635, 678)]
    for count in range(1, 50):
        for mode in ("cascade", "horizontal", "vertical"):
            boxes = list(arrange._boxes(mode, area, count))
            assert len(boxes) == count
            for x, y, w, h in boxes:
                assert -1274 <= x < x+w <= -4 and 34 <= y < y+h <= 712
            if mode != "cascade":
                assert sum(w*h for x, y, w, h in boxes) == 1270 * 678
                for (x, y, w, h), (a, b, c, d) in combinations(boxes, 2):
                    assert x+w <= a or a+c <= x or y+h <= b or b+d <= y
    print("PASS scaled, rotated and offset work areas, cascade and tiled bounds")


def check_arrange():
    excluded = [TILE, dict(FIRST, hidden=True), dict(FIRST, mapped=False),
                dict(FIRST, pinned=True), dict(FIRST, fullscreen=1), dict(FIRST, fullscreen=2),
                dict(FIRST, fullscreenClient=2), dict(FIRST, address="invalid"),
                dict(FIRST, workspace={"id": 3, "name": "3"}),
                dict(FIRST, workspace={"name": "special:minimized"})]
    clients = [FIRST, *excluded, SECOND]
    assert arrange.eligible(clients, 2) == [FIRST, SECOND]
    assert not arrange.eligible(clients, 0)
    system = arrange.system
    other = dict(OUTPUT, activeWorkspace={"id": 3})
    with patch.object(system, "snapshot", return_value=(clients, "0xac", 2)) as snapshot, \
         patch.object(system, "hypr", return_value=[other, OUTPUT]) as read, \
         patch.object(system, "query") as dispatch:
        for mode in ("cascade", "horizontal", "vertical"):
            arrange.arrange(mode)
            command, action, lua = dispatch.call_args.args
            assert (command, action) == ("hyprctl", "eval")
            assert lua.count("address:") == 2 and "address:0xff" not in lua
            assert "win.floating" in lua and "win.workspace.id == ws.id" in lua
            assert "hl.dsp.window.resize" in lua and "hl.dsp.window.move" in lua
            assert "hl.dsp.focus" not in lua and "hl.dsp.window.float" not in lua
            if mode == "cascade":
                assert lua.index("address:0xbd") < lua.index("address:0xac")
                assert "alter_zorder" in lua
            elif mode == "horizontal":
                assert '{"address:0xbd", -1273, 374, 1268, 337}' in lua
            else:
                assert '{"address:0xbd", -638, 35, 633, 676}' in lua
        assert dispatch.call_count == 3
        dispatch.reset_mock()
        read.return_value = [other]
        arrange.arrange("cascade")
        read.return_value = [OUTPUT]
        snapshot.return_value = (excluded, None, 2)
        arrange.arrange("horizontal")
        dispatch.assert_not_called()
    print("PASS address targeting, workspace and fullscreen exclusions, master layout untouched")


if __name__ == "__main__":
    check_geometry()
    check_arrange()
