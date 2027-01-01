"""GTK render and input smoke tests. No settings are applied to this machine."""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import cairo
import mouse as app
import mouse_face as ui
import mouse_model as model
from gi.repository import Gdk


def check():
    window = app.Mouse(None,model.Settings())

    def click(x,y,count=1):
        window.press(None,count,x,y)
        window.release(None,count,x,y)

    def key(name):
        window.key(None,Gdk.keyval_from_name(name),1,0)

    def render(name):
        surface = cairo.ImageSurface(cairo.FORMAT_RGB24,ui.WIDTH,ui.HEIGHT)
        with patch.object(app.Mouse,"is_active",return_value=True):
            ui.draw(cairo.Context(surface),window)
        if len(sys.argv)>1:
            surface.write_to_png(str(Path(sys.argv[1])/(name+".png")))
        data = surface.get_data()

        def pixel(x,y):
            i=surface.get_stride()*y+4*x
            return int.from_bytes(data[i:i+3],"little")

        assert pixel(19,24)==0xc0c0c0
        if not window.dialog:
            assert pixel(3,3)==0x000080 and pixel(393,3)==0x1084d0
        return pixel

    assert window.disabled("apply")
    render("MouseButtons")
    click(142,93)
    assert window.settings.left
    click(203,296)
    assert window.settings.click==150
    window.test(500,310,335)
    window.test(660,310,335)
    assert not window.jack
    window.test(795,310,335)
    assert window.jack
    render("MouseJack")
    click(77,41)
    assert window.tab==1
    pixel = render("MousePointers")
    assert pixel(28,161)==0x000080
    click(87,208)
    assert window.selected==1
    key("End")
    assert window.selected==14 and window.top==9
    click(335,380)
    assert window.dialog=="browse"
    render("MouseBrowse")
    key("Home")
    key("Return")
    assert window.roles[-1]=="left_ptr" and window.modified()
    click(250,381)
    assert not window.modified()
    click(271,93)
    assert window.menu
    key("Down")
    key("Return")
    assert window.settings.scheme=="default"
    key("Up")
    assert window.settings.scheme=="Memphis97"
    click(130,40)
    assert window.tab==2 and window.disabled("length")
    render("MouseMotion")
    window.press(None,1,140,102)
    window.motion(None,313,102)
    window.release(None,1,313,102)
    assert window.settings.speed==1
    click(103,187)
    assert window.settings.trail and not window.disabled("length")
    click(140,216)
    assert window.settings.length==2
    render("MouseTrail")
    with patch.object(model,"apply") as save:
        click(355,425)
        save.assert_called_once_with(window.settings)
        assert window.disabled("apply")
    window.destroy()
    print("Mouse Properties rendering, selection, double-click and Apply tests passed.")


if __name__=="__main__":
    check()
