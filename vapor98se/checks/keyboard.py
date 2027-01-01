"""Verify the property sheet, dialogs, and key handling without changing a live keyboard."""
import sys
import os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))

import cairo
import keyboard as app
import keyboard_face as ui
import keyboard_model as kb
from gi.repository import Gdk


def check():
    system = app.bar_system
    minimized = {"class":app.APP_ID,"pid":os.getpid(),"mapped":True,"floating":True,
                 "address":"0x93","workspace":{"id":-1,"name":"special:minimized"}}
    with patch.object(system,"hypr",side_effect=[[minimized],[minimized],{"id":7}]), \
         patch.object(system,"query") as dispatch:
        system.recall_applet(app.APP_ID)
        actions = [c.args[-1] for c in dispatch.call_args_list]
        assert any('workspace = "7"' in cmd for cmd in actions)
        assert any("hl.dsp.focus(" in cmd for cmd in actions)
    initial = kb.Settings((kb.Layout("us"),),"none",True,250,40,1200)
    win = app.Keyboard(None,initial,kb.catalog())
    assert win.tab==0 and win.disabled("apply")
    def press(name,mods=0):
        return win.key(None,Gdk.keyval_from_name(name),1,mods)
    def click(x,y,count=1):
        win.press(None,count,x,y)
        win.release(None,count,x,y)
    def snapshot(name):
        surface = cairo.ImageSurface(cairo.FORMAT_RGB24,ui.WIDTH,ui.HEIGHT)
        with patch.object(app.Keyboard,"is_active",return_value=True):
            ui.draw(cairo.Context(surface),win)
        if len(sys.argv)>1:
            surface.write_to_png(str(Path(sys.argv[1])/(name+".png")))
        data = surface.get_data()
        def rgb(x,y):
            i=surface.get_stride()*y+4*x
            return int.from_bytes(data[i:i+3],"little")
        assert rgb(17,24)==0xc0c0c0
        if not win.dialog:
            assert rgb(3,3)==0x000080 and rgb(393,3)==0x1084d0
            if win.tab:
                assert rgb(35,154)==0xffffff
                assert rgb(41,102+20*win.selected)==0xffffff

    snapshot("Speed")
    click(139,118)
    assert win.settings.delay==1000
    press("End")
    click(51,261)
    press("a")
    win.key_up(None,0,1,0)
    assert win.sample=="a" and not win.repeat_timer
    click(81,42)
    assert win.tab==1 and win.disabled("remove")
    click(91,212)
    assert win.dialog=="add"
    click(350,182)
    assert win.menu=="lang"
    for c in "germ":
        press(c)
    snapshot("Add")
    press("Return")
    assert win.choice.code=="de"
    press("Return")
    assert win.settings.layouts==(kb.Layout("us"),kb.Layout("de"))
    click(52,110)
    click(42,308)
    assert win.settings.shortcut=="alt_shift"
    snapshot("Language")
    click(82,129,2)
    assert win.dialog=="properties"
    press("Down")
    press("Return")
    assert win.choice.variant
    snapshot("Properties")
    press("Return")
    click(315,246)
    assert win.settings.layouts[0].variant and win.selected==0
    click(34,347)
    assert not win.settings.indicator
    with patch.object(kb,"apply") as apply:
        click(356,426)
        apply.assert_called_once_with(win.settings)
        assert win.disabled("apply")
        click(304,213)
        assert win.settings.layouts==initial.layouts
        click(280,425)
        apply.assert_called_once()
    win.cleanup()
    win.destroy()
    print("PASS Speed preview, language search, layout variants, default, indicator, Apply and Cancel")


if __name__=="__main__":
    check()
