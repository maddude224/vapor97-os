"""Windows 98 SE Open and Save As dialogs over real Linux folders."""
import os
from pathlib import Path
from threading import Thread

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk

import display_controls as ui
import display_type as font
import notepad_controls as controls
import notepad_files as icons
from explorer_view import scrollbar


WIDTH, HEIGHT = 428, 266
STEP = 17
TYPES = ("Text Documents", "All Files (*.*)")
PLACES = (58, 28, 206, 22)
NAME = (85, 203, 233, 20)
TYPE = (85, 233, 233, 21)
BUTTONS = {
    "close": (406, 6, 16, 14), "help": (388, 6, 16, 14),
    "ok": (337, 202, 75, 23), "cancel": (337, 231, 75, 23),
    "places": PLACES, "type": TYPE, "name": NAME,
    "up": (270, 28, 23, 22), "desktop": (301, 28, 23, 22),
    "new": (332, 28, 23, 22), "list": (363, 28, 23, 22),
    "details": (386, 28, 23, 22), "grip": (412, 250, 14, 14),
}


def geometry(width, height):
    dx,dy = width-WIDTH,height-HEIGHT
    buttons = {}
    for key,(x,y,w,h) in BUTTONS.items():
        if key in ("type","name","places"):
            w += dx
        else:
            x += dx
        if key in ("name","type","ok","cancel","grip"):
            y += dy
        buttons[key] = x,y,w,h
    return buttons


def desktop():
    path = Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or Path.home()/"Desktop")
    return path if path.is_dir() else Path.home()


def choose(parent, save, initial, callback, *, file_filter=None):
    """Present a transient modal chooser. Only a confirmed file calls callback."""
    dialog = FileDialog(parent, save, Path(initial).expanduser().absolute(), callback, file_filter)
    dialog.present()
    dialog.entry.grab_focus()
    dialog.entry.select_region(0, -1)
    return dialog


class FileDialog(Gtk.Window):
    def __init__(self, parent, save, initial, callback, file_filter=None):
        super().__init__(application=parent.get_application(), transient_for=parent,
                         title="Save As" if save else "Open",
                         destroy_with_parent=True, modal=True, decorated=False,
                         resizable=True, default_width=WIDTH, default_height=HEIGHT)
        self.save, self.callback = save, callback
        label, extensions = file_filter or (TYPES[0], (".txt",))
        self.types = (label, TYPES[1])
        self.extensions = tuple(sorted(extensions))
        self.pattern = ";".join("*" + ext for ext in self.extensions)
        self.add_css_class("notepad")
        self.connect("destroy", self.cleanup)
        self.connect("notify::is-active", lambda *_: self.canvas.queue_draw())
        root = Gtk.Overlay()
        self.canvas = Gtk.DrawingArea(content_width=WIDTH, content_height=HEIGHT, focusable=True)
        self.canvas.set_draw_func(self.paint)
        root.set_child(self.canvas)
        self.entry = controls.entry(root,NAME)
        self.new_field = controls.entry(root,(28,58,152,19))
        self.new_field.set_visible(False)
        self.set_child(root)
        self.canvas.set_has_tooltip(True)
        self.canvas.connect("query-tooltip",self.tooltip)
        self.canvas.connect("resize",self.resized)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        self.canvas.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.motion)
        self.canvas.add_controller(motion)
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL |
                                              Gtk.EventControllerScrollFlags.DISCRETE)
        wheel.connect("scroll", self.wheel)
        self.canvas.add_controller(wheel)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.ticket = self.offset = 0
        self.items, self.targets = [], []
        self.menu = self.pressed = self.drag = self.selected = None
        self.hidden = self.details = False
        self.buttons = geometry(WIDTH,HEIGHT)
        self.created = None
        self.metadata = {}
        self.inner, self.area_h, self.rows, self.cols = 404,134,7,3
        directory = initial.is_dir()
        self.folder = initial if directory else initial.parent
        self.kind = int(not directory and initial.suffix.lower() not in self.extensions)
        if not save:
            self.entry.set_text(self.pattern if not self.kind else "*.*")
        elif not directory:
            self.entry.set_text(initial.name)
        self.entry.connect("changed", self.edited)
        self.load(self.folder)

    def cleanup(self, *_):
        self.ticket += 1

    def edited(self, *_):
        self.selected = None
        self.message = ""
        self.canvas.queue_draw()

    def load(self, folder):
        self.ticket += 1
        ticket, hidden, kind = self.ticket, self.hidden, self.kind
        self.message = "Opening folder..."
        self.canvas.queue_draw()

        details = self.details

        def scan():
            from datetime import datetime
            rows, metadata = [], {}
            try:
                with os.scandir(folder) as entries:
                    for e in entries:
                        if not hidden and e.name.startswith("."):
                            continue
                        is_dir = e.is_dir()
                        if is_dir or kind or e.name.lower().endswith(self.extensions):
                            rows.append((e.name, is_dir))
                            if details:
                                try:
                                    st=e.stat()
                                    size="" if is_dir else f"{(st.st_size+1023)//1024:,} KB"
                                    metadata[e.name]=size,datetime.fromtimestamp(st.st_mtime).strftime("%m/%d/%y")
                                except (OSError, ValueError, OverflowError):
                                    pass
                rows.sort(key=lambda item: (not item[1], item[0].casefold()))
                GLib.idle_add(self.loaded, ticket, folder, rows, "", metadata)
            except OSError as error:
                GLib.idle_add(self.loaded, ticket, folder, [], error.strerror or str(error))

        Thread(target=scan, name="Notepad directory listing", daemon=True).start()

    def loaded(self, ticket, folder, rows, message, metadata=None):
        if ticket != self.ticket:
            return
        if not message:
            self.folder, self.items = folder, rows
            self.selected, self.offset = None, 0
            self.metadata = metadata or {}
            self.layout_files()
            if self.created:
                if (self.created,True) in rows:
                    self.select(rows.index((self.created,True)))
                self.created = None
        self.message = message
        self.canvas.queue_draw()

    def go(self, path):
        if not self.save:
            self.entry.set_text("*.*" if self.kind else self.pattern)
            self.entry.select_region(0,-1)
        self.load(Path(os.path.abspath(path)))

    def accept(self):
        if self.selected is not None and self.items[self.selected][1]:
            self.go(self.folder / self.items[self.selected][0])
            return
        text = self.entry.get_text()
        if not text:
            self.entry.grab_focus()
            return
        if text.lower() in (self.pattern, "*", "*.*"):
            self.kind = int(text.lower() != self.pattern)
            self.entry.set_text("")
            self.load(self.folder)
            return
        try:
            target = self.folder / Path(text).expanduser()
            if target.is_dir():
                self.go(target)
                if self.save:
                    self.entry.set_text("")
                return
            if text.endswith("/") or not target.parent.is_dir():
                raise ValueError("Folder not found.")
            if len(self.extensions) == 1 and not target.suffix and not self.kind and not target.name.startswith("."):
                if self.save or not target.exists():
                    target = target.with_suffix(self.extensions[0])
            if not self.save and not target.exists():
                raise ValueError("File not found. Check the name and try again.")
            if target.exists() and not target.is_file():
                raise ValueError("Choose a regular file.")
        except (OSError, ValueError, RuntimeError) as exc:
            self.message = str(exc)
            self.canvas.queue_draw()
            return
        self.destroy()
        self.callback(target)

    def resized(self, _, width, height):
        self.buttons = geometry(width,height)
        x,y,w,h = self.buttons["name"]
        self.entry.set_margin_top(y+2)
        self.entry.set_size_request(w-8,h-4)
        self.inner = width-24
        self.area_h = height-132
        self.layout_files()
        if self.menu:
            self.popup()
        self.new_field.set_margin_top(60+int(self.details)*18)

    def layout_files(self):
        self.rows = max(1,(self.area_h-18)//STEP if self.details else (self.area_h+1)//STEP)
        self.cols = 1 if self.details else max(1,self.inner//133)
        if not self.details and len(self.items)>self.cols*self.rows:
            self.rows = max(1,(self.area_h-15)//STEP)
        self.scroll(self.offset)

    @property
    def limit(self):
        if self.details:
            return max(0,len(self.items)-self.rows)
        return max(0, ((len(self.items)+self.rows-1)//self.rows - self.cols)*self.rows)

    def scroll(self, position):
        step = 1 if self.details else self.rows
        self.offset = min(self.limit, max(0, round(position / step)*step))
        self.canvas.queue_draw()

    def select(self, i):
        if not self.items:
            return
        i = min(len(self.items)-1, max(0, i))
        name, directory = self.items[i]
        if not directory:
            self.entry.set_text(name)
        self.selected = i
        self.message = ""
        self.canvas.grab_focus()
        if self.details:
            self.scroll(min(i,max(self.offset,i-self.rows+1)))
        else:
            start = (i//self.rows)*self.rows
            self.scroll(min(start,max(self.offset,start-(self.cols-1)*self.rows)))

    def start_folder(self):
        name = "New Folder"
        n = 2
        while (self.folder/name).exists():
            name = f"New Folder ({n})"
            n += 1
        self.message = ""
        self.new_field.set_text(name)
        self.new_field.set_visible(True)
        self.new_field.grab_focus()
        self.new_field.select_region(0,-1)
        self.canvas.queue_draw()

    def finish_folder(self, commit):
        if commit:
            name = self.new_field.get_text()
            try:
                if not name.strip() or name in (".","..") or "/" in name:
                    raise ValueError("Type a name for a single folder.")
                (self.folder/name).mkdir()
            except (ValueError,OSError) as exc:
                from notepad_dialogs import Message
                Message(self,str(exc))
                return
            self.created = name
            self.load(self.folder)
        self.new_field.set_visible(False)
        self.entry.grab_focus()
        self.canvas.queue_draw()

    def popup(self, name=None):
        self.menu = name
        self.entry.set_visible(not name)
        if name:
            self.canvas.grab_focus()
            if name == "type":
                self.options = list(self.types)
                self.index = self.kind
            else:
                home = Path.home()
                dirs = [desktop(), home, *(home/n for n in ("Documents","Downloads") if (home/n).is_dir())]
                self.options = list(dict.fromkeys([*dirs,Path("/"),*list(self.folder.parents)[:4][::-1],self.folder]))
                self.index = self.options.index(self.folder)
        else:
            self.entry.grab_focus()
        self.canvas.queue_draw()

    def pick(self, index):
        menu = self.menu
        self.popup()
        if menu == "type":
            self.kind = index
            if not self.save:
                self.entry.set_text("*.*" if index else self.pattern)
                self.entry.select_region(0,-1)
            self.load(self.folder)
        else:
            self.go(self.options[index])

    def draw_list(self, cr):
        x0,top = 12,58
        width = self.inner - (16 if self.limit and self.details else 0)
        height = self.area_h - (16 if self.limit and not self.details else 0)
        ui.bevel(cr,(10,56,self.inner+4,self.area_h+4),inset=True,fill=ui.WHITE)
        step = width//self.cols
        if self.details:
            # Leave space for Linux filenames ahead of the metadata columns.
            step = width-223
            for x,w,label in ((0,step,"Name"),(step,66,"Size"),(step+66,91,"Type"),(step+157,66,"Modified")):
                ui.bevel(cr,(x0+x,top,w,18),scroll=True)
                font.draw(cr,label,x0+x+5,top+4)
            top += 18
            height -= 18
        if self.message:
            font.draw(cr,ui.clipped(self.message,width-14),x0+7,top+9)
            return
        cr.save()
        cr.rectangle(x0,top,width,height)
        cr.clip()
        creating = int(self.new_field.get_visible())
        if creating:
            icons.draw(cr,"folder",x0+1,top)
            ui.rect(cr,x0+18,top,148,17,ui.BLACK)
            ui.rect(cr,x0+19,top+1,146,15,ui.WHITE)
        for local, (name,directory) in enumerate(self.items[self.offset:self.offset+self.rows*self.cols-creating]):
            i = self.offset+local
            x = x0+1+((local+creating)//self.rows)*step
            y = top+((local+creating)%self.rows)*STEP
            icon,kind = icons.file_type(name,directory)
            icons.draw(cr,icon,x,y)
            label = ui.clipped(name,step-23)
            box = x+16,y,font.width(label)+5,16
            if i==self.selected:
                ui.rect(cr,*box,ui.NAVY)
                if self.canvas.has_focus():
                    ui.focus_rect(cr,box,0xffff7f)
            font.draw(cr,label,x+18,y+3,ui.WHITE if i==self.selected else ui.BLACK)
            if self.details:
                size,date = self.metadata.get(name,("",""))
                font.draw(cr,ui.clipped(size,60),x+step+3,y+3)
                font.draw(cr,ui.clipped(kind,82),x+step+69,y+3)
                font.draw(cr,date,x+step+160,y+3)
            self.targets.append(((x,y,width if self.details else step,STEP),i))
        cr.restore()
        if self.limit:
            targets = []
            if self.details:
                self.ratio = scrollbar(cr,x0+width,top,height,self.offset*STEP,self.limit*STEP,"scroll",targets)/STEP
            else:
                cr.save()
                cr.translate(x0,top+self.area_h)
                cr.rotate(-1.5707963267948966)
                scale = step/self.rows
                self.ratio = scrollbar(cr,0,0,width,self.offset*scale,self.limit*scale,"scroll",targets)/scale
                cr.restore()
            for (x,y,w,h),(_,op) in targets:
                box = (x,y,w,h) if self.details else (x0+y,top+self.area_h-x-w,h,w)
                self.targets.append((box,"scroll_"+op))

    def paint(self, _, cr, width, height):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        controls.frame(cr,(0,0,width,height),self.get_title(),self.pressed,self.is_active(),resizable=True)
        self.targets = []
        buttons = self.buttons
        dy = height-HEIGHT
        font.draw(cr,"Save in:" if self.save else "Look in:",16,35,mnemonic=5)
        # In the original common dialog F advances by six pixels.
        font.draw(cr,"F",13,207+dy)
        font.draw(cr,"ile name:",19,207+dy,mnemonic=4)
        if self.save:
            font.draw(cr,"Save as type:",13,238+dy,mnemonic=8)
        else:
            font.draw(cr,"F",13,238+dy)
            font.draw(cr,"iles of type:",19,238+dy,mnemonic=8)
        ui.bevel(cr,buttons["name"],inset=True,fill=ui.WHITE)
        if self.menu:
            font.draw(cr,ui.clipped(self.entry.get_text(),buttons["name"][2]-10),89,208+dy)
        x,y,w,h = buttons["places"]
        ui.bevel(cr,buttons["places"],inset=True,fill=ui.WHITE)
        ui.arrow(cr,x+w-18,y+2,down=self.menu=="places",h=h-4)
        icons.draw(cr,icons.location(self.folder),x+6,y+3)
        font.draw(cr,ui.clipped(self.folder.name or "/",w-49),x+27,y+6)
        controls.combo(cr,buttons["type"],"",pressed=self.menu=="type")
        font.draw(cr,self.types[self.kind],89,239+dy)
        for key in icons.TOOLS:
            chosen = key == ("details" if self.details else "list")
            icons.toolbar(cr,key,buttons[key],self.pressed==key,chosen)
        for key,label in (("ok","Save" if self.save else "Open"),("cancel","Cancel")):
            ui.button(cr,buttons[key],label,down=self.pressed==key,default=key=="ok",
                      mnemonic=0 if key=="ok" else None)
        self.draw_list(cr)
        for j in (0,4,8):
            for i in range(12-j):
                ui.rect(cr,width-5-i,height-16+j+i,1,1,ui.WHITE)
                if i:
                    ui.rect(cr,width-4-i,height-16+j+i,min(2,i),1,ui.GRAY)
        if self.menu:
            x,y,w,h=buttons[self.menu]
            y=y+h if self.menu=="places" else y-18*len(self.options)-2
            ui.rect(cr,x,y,w,18*len(self.options)+2,ui.BLACK)
            self.targets.clear()
            for i,value in enumerate(self.options):
                top = y+1+i*18
                box = x+1,top,w-2,18
                ui.rect(cr,*box,ui.NAVY if i==self.index else ui.WHITE)
                dx=5
                if self.menu=="places":
                    dx=22
                    icons.draw(cr,icons.location(value),x+3,top+1)
                font.draw(cr,ui.clipped(str(value),w-dx-3),x+dx,top+3,ui.WHITE if i==self.index else ui.BLACK)
                self.targets.append((box,i))

    def tooltip(self, _, x, y, keyboard, tip):
        name=icons.HINTS.get(self.hit(x,y))
        if name and not self.menu:
            tip.set_text(name)
            return True
        return False

    def hit(self, x, y):
        for box, key in self.targets:
            if ui.contains(box, x, y):
                return key
        return next((key for key, box in self.buttons.items() if ui.contains(box, x, y)), None)

    def press(self, gesture, count, x, y):
        key = self.hit(x, y)
        if self.new_field.get_visible():
            self.finish_folder(False)
            return
        if key=="grip":
            self.get_surface().begin_resize(Gdk.SurfaceEdge.SOUTH_EAST,gesture.get_current_event_device(),1,
                                            x,y,gesture.get_current_event_time())
            return
        if self.menu:
            if isinstance(key, int):
                self.pick(key)
            else:
                self.popup()
        elif isinstance(key, int):
            self.select(key)
            if count == 2:
                self.accept()
        elif key == "scroll_drag":
            self.drag = (y if self.details else x), self.offset
        elif key and key.startswith("scroll_"):
            shift = {"up": -1, "down": 1, "prev": -self.cols, "next": self.cols}[key[7:]]
            self.scroll(self.offset + shift*(1 if self.details else self.rows))
        elif not key and 3 <= y < 21:
            self.get_surface().begin_move(gesture.get_current_event_device(), 1, x, y,
                                          gesture.get_current_event_time())
        else:
            self.pressed = key
            self.canvas.queue_draw()

    def release(self, gesture, count, x, y):
        key, self.pressed, self.drag = self.pressed, None, None
        self.canvas.queue_draw()
        if not key or self.hit(x, y) != key:
            return
        if key in ("close", "cancel"):
            self.destroy()
        elif key == "ok":
            self.accept()
        elif key in ("places", "type"):
            self.popup(key)
        elif key in ("desktop", "up"):
            self.go(desktop() if key=="desktop" else self.folder.parent)
        elif key=="new":
            self.start_folder()
        elif key in ("list", "details"):
            self.details = key=="details"
            self.new_field.set_margin_top(60+int(self.details)*18)
            self.layout_files()
            self.load(self.folder)
        elif key == "help":
            from notepad_dialogs import Message
            Message(self,"Double-click a folder or type a path. Ctrl+H shows hidden files. "
                    "Use the toolbar to go up one level, visit the desktop, create a folder or change the view.",
                    title="Notepad Help" if self.types==TYPES else "Display Properties Help")
        elif key == "name":
            self.entry.grab_focus()

    def motion(self, _, x, y):
        if self.drag:
            self.scroll(self.drag[1]+((y if self.details else x)-self.drag[0])*self.ratio)
        elif self.menu:
            i = self.hit(x, y)
            if isinstance(i, int) and i != self.index:
                self.index = i
                self.canvas.queue_draw()

    def wheel(self, _, dx, dy):
        if not self.menu:
            self.scroll(self.offset + (dy or dx)*(3 if self.details else self.rows))
        return True

    def key(self, _, keyval, code, mods):
        key = Gdk.keyval_name(keyval) or ""
        if self.new_field.get_visible():
            if key in ("Return","KP_Enter","Escape"):
                self.finish_folder(key!="Escape")
                return True
            return False
        if self.menu:
            if key in ("Return", "KP_Enter"):
                self.pick(self.index)
            elif key in ("Up", "Down"):
                self.index = (self.index + (1 if key == "Down" else -1)) % len(self.options)
                self.canvas.queue_draw()
            elif key in ("Escape", "F4", "Tab"):
                self.popup()
            return True
        if key == "Escape":
            self.destroy()
        elif mods & Gdk.ModifierType.CONTROL_MASK and key.lower() == "h":
            self.hidden = not self.hidden
            self.load(self.folder)
        elif key == "F4" or (mods & Gdk.ModifierType.ALT_MASK and key.lower() in ("i", "t")):
            self.popup("type" if key.lower() == "t" else "places")
        elif mods & Gdk.ModifierType.ALT_MASK and key.lower() == "n":
            self.entry.grab_focus()
            self.entry.select_region(0, -1)
        elif key == "F5":
            self.load(self.folder)
        elif key == "Up" and mods & Gdk.ModifierType.ALT_MASK:
            self.go(self.folder.parent)
        elif key in ("Return", "KP_Enter"):
            self.accept()
        elif key in ("Up", "Down") or self.canvas.has_focus():
            delta = {"Up": -1, "Down": 1, "Left": -self.rows, "Right": self.rows,
                     "Page_Up": -self.cols*self.rows, "Page_Down": self.cols*self.rows}
            if key in delta:
                self.select(0 if self.selected is None else self.selected+delta[key])
            elif key in ("Home", "End"):
                self.select(0 if key == "Home" else len(self.items)-1)
            elif key == "BackSpace":
                self.go(self.folder.parent)
            else:
                return False
        else:
            return False
        return True
