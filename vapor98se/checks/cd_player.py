"""CD Player checks with local synthetic tags and no audio or network access."""
from pathlib import Path
from unittest.mock import patch
import os
import sys

LIB = "/usr/lib/libgtk4-layer-shell.so"
if LIB not in os.environ.get("LD_PRELOAD",""):
    os.execve(sys.executable,[sys.executable,"-B",__file__],dict(os.environ,LD_PRELOAD=LIB))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import cairo
import widgets as ui
import cd_face as face

ui.Gtk.init()
css = ui.Gtk.CssProvider()
css.load_from_path(str(Path(ui.HERE)/"style.css"))
ui.Gtk.StyleContext.add_provider_for_display(ui.Gdk.Display.get_default(),css,ui.Gtk.STYLE_PROVIDER_PRIORITY_USER)
with patch.object(ui.MediaCard,"update"),patch.object(ui.MediaCard,"load_art"):
    win = ui.MediaCard(None,w=332,h=544,x=0,y=0)
    try:
        title = "A very long title / " * 35
        win.render_media(dict(status="Playing",path="fake",artist="Test artist",album="Album",
                              title=title,position=53,duration=120),None)
        assert win.artist.text=="Test artist" and win.album.text=="Album"
        assert win.title.get_tooltip_text()==title.strip()
        assert face.cut(title,245).endswith("...") and face.font.width(face.cut(title,245))<=245
        assert (win.t_pos.text,win.t_len.text)==("0:53","2:00")
        library = win.body.get_last_child()
        assert library.get_child().text==face.BROWSE
        with patch.object(win,"cover_click") as open_library:
            library.emit("clicked")
            open_library.assert_called_once()
        win.render_media({},("Playing","Björk","東京 / กรุงเทพ","","1000000","0","Album"))
        assert win.artist.text=="Björk" and win.source=="external"
        image = cairo.ImageSurface(cairo.FORMAT_RGB24,304,20)
        cr = cairo.Context(image)
        for line in (win.artist,win.album,win.title,win.t_len,library.get_child()):
            line.paint(line,cr,304,20)
        win.render_media({},None)
        assert win.album.text=="" and win.artist.text=="Dell Music"
        assert win.title.get_tooltip_text()=="Click the cover to browse"
        assert win.body.measure(ui.Gtk.Orientation.VERTICAL,324)[0]<=517
    finally:
        win.destroy()
print("PASS CD Player bitmap fields, international and long titles, times, idle state and library action")
