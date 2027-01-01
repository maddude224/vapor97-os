#!/usr/bin/python3 -B
"""Plain text editor for Windows Memphis. One GTK process per document."""
import ctypes
from datetime import datetime
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

# Avoid GPU buffer imports on virtual Wayland displays. Keep an explicit
# renderer override and scope the default to this editor process.
os.environ.setdefault("GSK_RENDERER","cairo")
import cairo
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gtk, Gdk, Gio, GLib, Pango
from notepad_model import Document, ConflictError
from notepad_window import Window, APP_ID
from notepad_dialogs import Find, Message
import notepad_print
import bar_system as system

HERE = Path(__file__).resolve().parent
SETTINGS = Path.home() / ".config/vapor98se/notepad.json"
DEFAULT_FONT = "Fixedsys Excelsior 16px"
CSS = b"""
window.notepad, window.notepad:backdrop, window.notepad scrolledwindow {
  border: 0; border-radius: 0; background: #c0c0c0; box-shadow: none; margin: 0; padding: 0;
}
window.notepad textview.paper, window.notepad textview.paper text, window.notepad text.find {
  border: none; border-radius: 0; padding: 0; margin: 0; background: white; color: black;
  caret-color: black; outline: none; box-shadow: none; min-height: 0;
  font: 12px "Liberation Sans", sans-serif;
}
window.notepad textview.paper, window.notepad textview.paper text {
  font: 16px "Fixedsys Excelsior", monospace;
  line-height: normal;
  font-feature-settings: "liga" 0, "calt" 0, "dlig" 0;
}
window.notepad selection { background: #000080; color: white; }
window.notepad undershoot, window.notepad overshoot { background: none; }
"""


def register_font():
    fc = ctypes.CDLL("libfontconfig.so.1")
    fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p,ctypes.c_char_p]
    if not fc.FcConfigAppFontAddFile(None,os.fsencode(HERE / "FSEX302.ttf")):
        raise RuntimeError("Cannot register the Notepad font.")


def timestamp():
    return datetime.now().strftime("%-I:%M %p %-m/%-d/%Y")


class Notepad(Window):
    def __init__(self,app,path=None):
        super().__init__(app)
        self.needle = ""
        self.match = self.up = False
        self.doc = Document()
        self.connect("close-request",self.closing)
        try:
            prefs = json.loads(SETTINGS.read_text())
            if not isinstance(prefs,dict):
                prefs = {}
        except (ValueError,OSError):
            prefs = {}
        self.set_wrap(prefs.get("wrap") is True)
        self.font_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(self.get_display(),self.font_css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_USER+1)
        self.set_font(Pango.FontDescription.from_string(str(prefs.get("font") or DEFAULT_FONT)))
        self.present()
        self.editor.grab_focus()
        if path:
            self.load(path,allow_new=True)

    def set_font(self,desc):
        self.font = desc
        family = json.dumps(desc.get_family() or "monospace",ensure_ascii=False)
        size = max(5,min(160,desc.get_size()/Pango.SCALE))
        unit = "px" if desc.get_size_is_absolute() else "pt"
        style = "italic" if desc.get_style()!=Pango.Style.NORMAL else "normal"
        weight = round(int(desc.get_weight())/100)*100
        self.font_css.load_from_data(
            ("window.notepad textview.paper, window.notepad textview.paper text "
             f"{{ font: {style} {weight} {size}{unit} {family}, monospace; }}").encode())
        # GTK renders glyphs from the TextView's Pango context. Keep the bitmap
        # strikes on integer boundaries and allow normal hinting for other fonts.
        opts = cairo.FontOptions()
        if desc.get_family()=="Fixedsys Excelsior":
            opts.set_antialias(cairo.ANTIALIAS_NONE)
            opts.set_hint_metrics(cairo.HINT_METRICS_ON)
        self.editor.set_font_options(opts)
        self.editor.queue_resize()

    def store(self):
        try:
            SETTINGS.parent.mkdir(exist_ok=True,parents=True)
            with NamedTemporaryFile(mode="w",dir=SETTINGS.parent,delete=False) as f:
                json.dump({"wrap":self.wrap,"font":self.font.to_string()},f)
            os.replace(f.name,SETTINGS)
        except OSError as error:
            Message(self,str(error))

    def choose_font(self):
        from notepad_font import choose
        return choose(self)

    def filename(self):
        return self.doc.path.name if self.doc.path else "Untitled"

    def update_title(self):
        self.set_title(self.filename()+" - Notepad")

    def text(self):
        return self.buffer.get_text(*self.buffer.get_bounds(),True)

    def replace(self,doc):
        self.doc = doc
        self.update_title()
        b = self.buffer
        b.begin_irreversible_action()
        b.set_text(doc.text)
        b.end_irreversible_action()
        b.set_modified(False)
        b.place_cursor(b.get_start_iter())
        self.needle = ""
        if doc.text.split("\n",1)[0]==".LOG":
            b.place_cursor(b.get_end_iter())
            self.insert(("" if doc.text.endswith("\n") else "\n")+timestamp()+"\n")
        self.editor.grab_focus()

    def load(self,path,allow_new=False):
        try:
            doc = Document.load(path)
        except FileNotFoundError as error:
            if not allow_new or not path.parent.is_dir():
                return Message(self,str(error))
            doc = Document(path=path.absolute())
        except (OSError,ValueError,RuntimeError) as error:
            return Message(self,str(error))
        self.replace(doc)

    def choose(self,save,callback):
        from notepad_chooser import choose
        initial = self.doc.path or Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
                                        or Path.home())
        if not initial.exists() and not self.doc.path:
            initial = Path.home()
        choose(self,save,initial,callback)

    def save(self,path=None,after=None,overwrite=False):
        path = path or self.doc.path
        if not path:
            return self.choose(True,lambda p:self.save(p,after))
        try:
            self.doc.save(path,self.text(),overwrite)
        except ConflictError as error:
            return Message(self,str(error),lambda reply: self.save(path,after,True) if reply=="Yes" else None,
                           ("Yes","No","Cancel"))
        except UnicodeEncodeError:
            def convert(answer):
                if answer=="Yes":
                    self.doc.encoding = "utf-8"
                    self.save(path,after,overwrite)
            return Message(self,"Some characters cannot be saved in the original encoding. Save as UTF-8?",
                           convert,("Yes","No"))
        except (OSError,ValueError,RuntimeError) as error:
            return Message(self,str(error))
        self.buffer.set_modified(False)
        self.update_title()
        if after:
            after()

    def dirty(self):
        return self.buffer.get_modified() and self.text()!=self.doc.text

    def before(self,after):
        if not self.dirty():
            return after()
        def answer(label):
            if label=="Yes":
                self.save(after=after)
            elif label=="No":
                after()
        Message(self,"The text in the "+self.filename()+" file has changed.\n\nDo you want to save the changes?",
                answer,("Yes","No","Cancel"))

    def closing(self,*_):
        if self.dirty():
            self.before(self.destroy)
            return True
        self.stop_press()
        return False

    def insert(self,s):
        b = self.buffer
        b.begin_user_action()
        b.delete_selection(True,True)
        b.insert_at_cursor(s)
        b.end_user_action()
        self.editor.scroll_mark_onscreen(b.get_insert())

    def find_next(self,parent):
        b = self.buffer
        bounds = b.get_selection_bounds()
        start = bounds[0 if self.up else 1] if bounds else b.get_iter_at_mark(b.get_insert())
        search = start.backward_search if self.up else start.forward_search
        flags = Gtk.TextSearchFlags.TEXT_ONLY
        if not self.match:
            flags |= Gtk.TextSearchFlags.CASE_INSENSITIVE
        result = search(self.needle,flags,None)
        if result:
            first,last = result
            b.select_range(first,last)
            self.editor.scroll_to_iter(first,0.1,False,0,0)
        else:
            Message(parent,'Cannot find "' + self.needle[:120] + '"')

    def action(self,key):
        self.drop_menu()
        b = self.buffer
        if key=="new":
            self.before(lambda:self.replace(Document()))
        elif key=="open":
            self.before(lambda:self.choose(False,self.load))
        elif key=="save":
            self.save()
        elif key=="save_as":
            self.choose(True,self.save)
        elif key in ("setup","print"):
            try:
                if key=="setup":
                    notepad_print.setup(self)
                else:
                    notepad_print.print_text(self,self.filename(),self.text(),self.font)
            except (GLib.Error,ValueError,OSError,RuntimeError) as error:
                Message(self,str(error))
        elif key=="close":
            self.close()
        elif key in ("maximize","minimize"):
            self.window_action(key)
        elif key=="undo" and b.get_can_undo():
            b.undo()
        elif key=="redo" and b.get_can_redo():
            b.redo()
        elif key=="cut":
            b.cut_clipboard(self.get_clipboard(),True)
        elif key=="copy":
            b.copy_clipboard(self.get_clipboard())
        elif key=="paste":
            b.paste_clipboard(self.get_clipboard(),None,True)
        elif key=="delete":
            b.delete_selection(True,True)
        elif key=="select":
            b.select_range(b.get_start_iter(),b.get_end_iter())
        elif key=="time":
            self.insert(timestamp())
        elif key=="wrap":
            self.set_wrap(not self.wrap)
            self.store()
        elif key=="font":
            self.choose_font()
        elif key=="next" and self.needle:
            self.find_next(self)
        elif key in ("find","next"):
            if b.get_has_selection():
                self.needle = b.get_text(*b.get_selection_bounds(),True).split("\n",1)[0][:255]
            Find(self)
        elif key=="about":
            Message(self,"Notepad\nWindows Memphis   |   Vapor97 OS\n\nPlain text editor for Omarchy Linux.\nFixedsys Excelsior by Darien Valentine.",
                    title="About Notepad")
        elif key=="topics":
            Message(self,"Ctrl+N   New      Ctrl+O   Open      Ctrl+S   Save\nCtrl+Shift+S   Save As      Ctrl+P   Print\nCtrl+F   Find      F3   Find Next      F5   Time/Date\n\nUse Edit to switch Word Wrap or Set Font.\nStart a document with .LOG on its own line to add the date each time it opens.",
                    title="Notepad Help")


def activate(app,path):
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),provider,Gtk.STYLE_PROVIDER_PRIORITY_USER)
    Notepad(app,path)


def main(args):
    if args and args[0]=="--":
        args = args[1:]
    # One taskbar button and independent save prompt for every file.
    paths = [Path(Gio.File.new_for_commandline_arg(arg).get_path() or arg).absolute() for arg in args]
    for path in paths[1:]:
        system.spawn([sys.executable,"-B",str(HERE / "notepad.py"),"--",str(path)])
    register_font()
    app = Gtk.Application(application_id=APP_ID,flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.connect("activate",activate,paths[0] if paths else None)
    return app.run([sys.argv[0]])


if __name__=="__main__":
    sys.exit(main(sys.argv[1:]))
