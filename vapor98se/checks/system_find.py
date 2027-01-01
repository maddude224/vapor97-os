"""Check Memphis Find in a GTK session with an isolated test tree."""
from datetime import date
from pathlib import Path
import os
import sys
import tempfile
import time
from threading import Event
from unittest.mock import patch

import cairo
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import system_find as find


def search_tests(root):
    child = root / "Source"
    child.mkdir()
    (child / "input.txt").write_bytes(b"x" * 65532 + b"ChunkBoundary")
    (root / "Report.TXT").write_text("Sample")
    (root / ".hidden").write_text("Sample")
    (root / "alias").symlink_to(child, target_is_directory=True)
    (root / "link").symlink_to(root / "Report.TXT")
    os.mkfifo(root / "pipe")
    stop = Event()

    def names(**kwargs):
        return {p.name for p, *_ in find.matches(find.Query(str(root),**kwargs),stop)}

    assert names() == {"Source","Report.TXT","input.txt"}
    assert names(named="*.txt") == names(kind=2) == {"Report.TXT","input.txt"}
    assert names(named="*.txt",sensitive=True) == {"input.txt"}
    assert names(named="input;report",recursive=False) == {"Report.TXT"}
    assert names(text="CHUNKBOUNDARY") == {"input.txt"}
    assert not names(text="CHUNKBOUNDARY",sensitive=True)
    assert names(text="sample",hidden=True) == {"Report.TXT",".hidden"}
    assert names(size=1,kb=64) == {"input.txt"}
    assert names(size=2,kb=1) == {"Report.TXT"}
    assert names(kind=1) == {"Source"}
    assert not names(end=date(1998,1,1))
    assert find.since_months(date(2024,3,31),1) == find.parse_date("02/29/2024")
    with patch.object(find,"mounts",return_value=({child},{child})):
        assert names() == {"Report.TXT"}
        for blocked in ("smb://host/share","//host/share",str(child),str(root/"alias")):
            try:
                list(find.matches(find.Query(blocked),stop))
            except ValueError:
                continue
            raise AssertionError(blocked)
    stop.set()
    assert not names()
    print("PASS local glob, text, size, type, date and exclusions")


def window_tests(root):
    app = find.Find(None)
    try:
        for i in range(3):
            app.action(("tab",i))
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32,find.WIDTH,find.HEIGHT)
            find.paint(app,cairo.Context(surface),find.WIDTH,find.HEIGHT)
            assert app.hit(360,83)=="find"
            assert app.hit(375,110)=="stop"
            assert app.hit(192,62)==("tab",2)
            assert app.fields["named"].get_visible()==(i==0)
            assert app.fields["kb"].get_visible()==(i==2)
            for menu in find.MENUS:
                assert app.choices(menu)
        app.action(("tab",0))
        app.fields["where"].set_text(str(root))
        app.fields["named"].set_text("report")
        assert app.choices("browse")[-1].label == "Source"
        app.action("find")
        until = time.monotonic()+3
        while app.worker and time.monotonic()<until:
            find.GLib.MainContext.default().iteration(False)
            time.sleep(.005)
        assert app.worker is None and len(app.results)==1,app.status
        app.pick(0)
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32,550,440)
        find.paint(app,cairo.Context(surface),550,440)
        with patch.object(find.system,"explorer") as explorer:
            app.action("open")
            explorer.assert_called_once_with(str(root))
        app.action("new")
        assert not app.results and not app.expanded
        print("PASS Find tabs, controls, asynchronous search and Explorer dispatch")
    finally:
        app.destroy()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as path:
        search_tests(Path(path))
        window_tests(Path(path))
