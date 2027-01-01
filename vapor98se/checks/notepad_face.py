"""Exercise native-pixel Notepad artwork and GTK adjustment geometry offline."""
from hashlib import sha256
from pathlib import Path
import sys

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import notepad_face as ui
import notepad_files as files
from notepad_controls import frame, radio
from display_controls import SILVER, rect


def render(**options):
    w, h = ui.SIZE
    image = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    ui.draw(cairo.Context(image), w, h, "General - Notepad", **options)
    image.flush()
    data = bytes(image.get_data())
    rgb = (2, 1, 0) if sys.byteorder == "little" else (1, 2, 3)
    return bytes(v for pixel in zip(*(data[c::4] for c in rgb)) for v in pixel)


def pixels(width,height,draw):
    image = cairo.ImageSurface(cairo.FORMAT_RGB24,width,height)
    cr = cairo.Context(image)
    rect(cr,0,0,width,height,SILVER)
    draw(cr)
    image.flush()
    data = bytes(image.get_data())
    channels = (2,1,0) if sys.byteorder=="little" else (1,2,3)
    return bytes(c for pixel in zip(*(data[k::4] for k in channels)) for c in pixel)


def check_dialogs():
    # Measure only the controls themselves so system fonts and filenames may vary.
    for title,width,digest in (
        ("Open",428,"1c4bf2d18996d14f9bf472c0af46f69d176178a6e99bbf10429a64c13ec135c4"),
        ("Font",405,"dab0a9e3ede3db5a94e4f458a1daabeb7244ec8e8325aff8f0b8cc497529ec5e"),
    ):
        bar = pixels(width,23,lambda cr: frame(cr,(0,0,width,266),title,None,resizable=title=="Open"))
        assert sha256(bar).hexdigest()==digest, title
    icons = b"".join(pixels(23,22,lambda cr: files.toolbar(cr,key,(0,0,23,22),selected=key=="list"))
                     for key in ("up","desktop","new","list","details"))
    assert sha256(icons).hexdigest()=="61f0e4ff9c117a0a45024553866c2a92c28478f5d3be854dc11dfb49e0e7a2f5"
    options = b"".join(pixels(12,12,lambda cr: radio(cr,0,0,checked)) for checked in (True,False))
    assert sha256(options).hexdigest()=="dfb91765a77a34709c820555b2aca45c410f770ddfff986c8e01a915d74e8edc"
    for name in ("folder","drive","desktop","docs","file",*(item[0] for item in files.TYPES)):
        icon = files.sprite("picker-"+name)
        assert (icon.get_width(),icon.get_height())==(16,16)
    print("PASS Open toolbar, file icon sizes and both radio states")


def check():
    check_dialogs()
    cells = ui.layout(480, 321, False, (0, 420, 302), (0, 223, 8))
    assert cells["body"] == (6, 44, 452, 255)
    assert cells["grip"] == (458, 299, 16, 16)
    assert cells["vthumb"] == (458, 60, 16, 8)
    assert cells["hthumb"] == (22, 299, 302, 16)
    full = render(hscroll=(0, 420, 302), vscroll=(0, 223, 8))
    # Compare all pixels of the GUIdebook screenshot except the editable text.
    frame = bytes(v for i, v in enumerate(full)
                  if not (6 <= (i//3) % 480 < 458 and 44 <= i//1440 < 299))
    assert sha256(frame).hexdigest() == "e86d70715f29ce22c5e414cf076af86b6e2c9fabeb7084fc2c67755ec528ed0c"
    base = render()
    assert all(base != render(**state) for state in (
        {"active": False}, {"maximized": True}, {"wrap": True}, {"hover": "search"},
        {"pressed": "close"}, {"pressed": "minimize"}, {"pressed": "maximize"}))
    wrapped = ui.layout(480, 321, wrap=True)
    assert wrapped["body"] == (6, 44, 452, 271)
    assert all(wrapped[k] == (0, 0, 0, 0) for k in ("grip", "hprev", "hnext", "hthumb", "htrack"))
    for w, h in ((220, 126), (480, 321), (1030, 450), (5120, 1412)):
        disabled = ui.layout(w, h, hscroll=(0, 50, 50))
        assert disabled["hthumb"] == disabled["vthumb"] == (0, 0, 0, 0)
        for axis, n in (("h", 0), ("v", 1)):
            start, stop = (ui.layout(w, h, False, (v, 960, 80), (v, 960, 80)) for v in (0, 880))
            track = start[axis+"track"]
            thumb = stop[axis+"thumb"]
            assert start[axis+"thumb"][n] == track[n]
            assert thumb[n] + thumb[n+2] == track[n] + track[n+2]
    print("PASS Notepad frame, caption, menu, scrollbars, resize grip and adjustment bounds")


if __name__ == "__main__":
    check()
