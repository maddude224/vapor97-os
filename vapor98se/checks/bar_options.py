"""Run with python3 -B checks/bar_options.py in a GTK 4 desktop session."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import cairo

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import taskbar_properties as app
import bar_properties_face as ui
import bar_options as store


def render(sheet):
    frame = cairo.ImageSurface(cairo.FORMAT_RGB24,344,400)
    ui.draw(cairo.Context(frame),sheet)
    frame.flush()
    return bytes(frame.get_data())


def check():
    brand = ui.start_face
    assert sum(map(len,brand._PREVIEW_WINDOWS + brand._PREVIEW_MEMPHIS)) <= 94
    rows = ui.context_items(False,False,False,True)
    width,height,boxes = ui.geometry(rows)
    assert (width,height)==(169,135)
    assert rows[-1][2]=="taskbar-properties" and rows[2][2] is None
    assert "".join(i[1][ui.mnemonic(i)].lower() for i in rows if i)=="tshemr"
    assert boxes[-1]==(3,115,163,17)
    window = app.Properties(None)
    assert window.target(36,231)=="on_top"
    assert window.target(311,10)=="help" and window.target(335,10)=="close"
    assert not window.enabled("apply")
    assert window.settings==store.Options()
    baseline = render(window)
    for key in ui.CHECKS:
        window.action(key)
        after = render(window)
        assert baseline[75*344*4:205*344*4]!=after[75*344*4:205*344*4],key
        assert window.enabled("apply") and not store.PATH.exists()
        window.action(key)
    assert not window.enabled("apply")
    window.action("auto_hide")
    store.update(quick_launch=False)
    window.action("apply")
    assert store.load()==store.Options(quick_launch=False,auto_hide=True)
    assert not window.enabled("apply")
    with patch.object(app.bar_programs,"has_recent",return_value=True), \
         patch.object(app.bar_programs,"invoke") as tool:
        window.set_tab(1)
        assert window.target(56,175)=="add" and window.target(250,289)=="clear"
        assert render(window)!=baseline
        for key in ui.TOOLS:
            window.action(key)
            tool.assert_called_with(window,key)
    window.set_tab(0)
    window.action("small")
    window.action("cancel")
    assert not store.load().small
    store.PATH.write_text('{"small":true,"show_clock":"false","other":1}')
    assert store.load()==store.Options(small=True)
    store.PATH.write_text("bad json")
    assert store.load()==store.Options()
    print("PASS Taskbar Properties dimensions, hit tests, live previews, Apply, Cancel and shortcuts")


if __name__=="__main__":
    app.Gtk.init()
    with TemporaryDirectory() as temp, patch.object(store,"PATH",Path(temp)/"test.json"):
        check()
