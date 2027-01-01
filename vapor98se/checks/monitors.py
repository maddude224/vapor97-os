"""Exercise the actual GTK sheet, service and helper behind a fake display server."""
from pathlib import Path
import json
import sys
import tempfile
import time
from unittest.mock import patch
import cairo
import monitor_helper as fixture

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import monitors as ui
import monitor_service as api
import monitor_model as model
from gi.repository import GLib


def exercise(win,outputs,pending):
    win.is_active = lambda: True

    def draw(name=None):
        image = cairo.ImageSurface(cairo.FORMAT_RGB24,404,448)
        ui.face.paint(win,cairo.Context(image))
        if name and "--screens" in sys.argv:
            image.write_to_png("Monitors"+name+".png")
        return {key:box for box,key in win.targets}

    def wait():
        deadline = time.monotonic()+20
        while win.busy:
            if not GLib.MainContext.default().iteration(False):
                time.sleep(.005)
            assert time.monotonic()<deadline,win.busy
        assert win.dialog!="error",win.notice

    def click(key,dx=0,dy=0):
        targets = draw()
        assert key in targets,(key,win.dialog,targets,win.notice)
        x,y,w,h = targets[key]
        x,y = x+w//2,y+h//2
        assert win.hit(x,y)==key
        win.press(None,1,x,y)
        if dx or dy:
            win.motion(None,x+dx,y+dy)
        win.release(None,1,x+dx,y+dy)
        wait()

    def set_value(key,value):
        index = next(i for i,(_,v) in enumerate(win.items(key)[0]) if v==value)
        click(key)
        click(("item",index))

    wait()
    assert len(win.rows)==2 and not win.dirty() and "apply" not in draw("Layout")
    click(("monitor","DP-1"),-290,0)
    assert win.dirty() and win.row["x"]<win.rows[0]["x"]
    click("refresh")
    assert not win.dirty()
    click("advanced")
    set_value("display",1)
    draw("Advanced")
    click("output")
    draw("Outputs")
    click(("item",1))
    assert win.row["mirror"]=="Virtual-1"
    click("apply")
    assert pending.exists() and win.dialog=="keep"
    draw("Keep")
    click("no")
    assert not pending.exists() and not win.dirty() and not win.row["mirror"]
    click(("tab",0))
    click("extend")
    assert win.row["disabled"]
    draw("Disconnected")
    click("extend")
    click(("tab",1))
    set_value("scale",1.)
    set_value("transform",1)
    click("apply")
    assert win.dialog=="keep"
    click("yes")
    assert not win.dirty() and win.row["transform"]==1
    assert api.PROFILES.exists() and not pending.exists()
    applied = api.live()
    outputs.write_text(json.dumps(fixture.OUTPUTS))
    api.restore()
    assert api.same(applied,api.live())
    outputs.write_text(json.dumps(fixture.OUTPUTS[:1]))
    api.restore()
    assert len(api.live())==1
    try:
        api.preview(applied,applied)
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted a stale monitor setup")
    click("refresh")
    click(("tab",0))
    assert "extend" not in draw()
    click("area",-30)
    assert win.dirty()
    click("apply")
    assert win.dialog=="keep"
    win.deadline = time.monotonic()-.01
    GLib.source_remove(win.timer)
    win.countdown()
    wait()
    assert not pending.exists() and not win.dirty()
    print("PASS real helper and GTK with simulated outputs, drag, mirror, scale, rotation, Keep, timeout and dock restore")


def main():
    with tempfile.TemporaryDirectory(prefix="memphis-monitors-") as tmp:
        _,_,outputs,pending,env = fixture.fixture(Path(tmp).resolve())
        # The compositor and timer commands can only be the fixture programs.
        original = api.subprocess.run
        def isolated(args,**kw):
            assert args[:2]==["/usr/bin/bash",str(fixture.HELPER)]
            kw.update(env=env,cwd=tmp)
            return original(args,**kw)
        with patch.object(api,"PENDING",pending), patch.object(api,"PROFILES",pending.parent/"profiles.json"), \
                patch.object(api.subprocess,"run",isolated):
            win = ui.Monitors(None)
            try:
                exercise(win,outputs,pending)
            finally:
                win.shutdown()
                win.destroy()


if __name__=="__main__":
    main()
