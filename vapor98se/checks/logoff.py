"""Exercise the Log Off confirmation without ending a session."""
from hashlib import sha256
from pathlib import Path
import sys

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"widgets"))
import logoff_face as ui
import start_face


def render(dialog):
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, *ui.SIZE)
    dialog.draw(cairo.Context(image))
    image.flush()
    data = bytes(image.get_data())
    channels = (2, 1, 0) if sys.byteorder=="little" else (1, 2, 3)
    return bytes(component for pixel in zip(*(data[c::4] for c in channels)) for component in pixel)


def check():
    assert start_face.main_menu()[-2][2]=="logout"
    assert ui.SIZE==(288, 123)
    default = render(ui.Dialog())
    # Raw RGB digest of the Windows 98 reference archived by GUIdebook.
    assert sha256(default).hexdigest()=="e9227875861cd93b64bd4dd15a95f59bc068e822ec1a7bbb192913041767a12b"
    for point, result in (((110, 95), "logout"), ((181, 95), "cancel"), ((275, 10), "cancel")):
        d = ui.Dialog()
        assert d.release(*point) is None
        d.press(*point)
        assert render(d)!=default
        assert d.release(10, 50) is None
        d.press(*point)
        assert d.release(*point)==result
        if result=="logout":
            assert d.busy and d.key("Return") is None
    for key in ("Escape", "n", "N"):
        assert ui.Dialog().key(key)=="cancel"
    for key in ("Return", "KP_Enter", "space", "y", "Y"):
        assert ui.Dialog().key(key)=="logout"
    for key in ("Tab", "ISO_Left_Tab", "Right", "Left"):
        d = ui.Dialog()
        d.key(key)
        assert d.key("Return")=="cancel"
    d = ui.Dialog()
    d.press(32, 9)
    assert d.drag==(32, 9) and d.release(32, 9) is None and d.drag is None
    d.message = "Session unavailable"
    assert render(d)!=default and d.key("y") is None
    assert d.key("Return") is None and d.key("Return")=="cancel"
    print("PASS Log Off Windows RGB match, focus, buttons, drag, cancellation and failure handling")


if __name__=="__main__":
    check()
