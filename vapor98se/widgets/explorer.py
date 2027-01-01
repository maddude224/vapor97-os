#!/usr/bin/env python3
"""My Computer and the Recycle Bin, a read-only shell for the SE theme."""
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
from time import monotonic

import cairo
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk

import bar_system as system
import display_controls as ui
import display_type as font
import explorer_face as face
import explorer_icons as icons
import explorer_menu as menus
import explorer_model as model
from explorer_view import View, VIEWS, clean, date_text, size_text

APP_ID = "org.vapor98se.Explorer"
CSS = b"""
window.explorer, window.explorer:backdrop {
  border: none; margin: 0; padding: 0; box-shadow: none; background: #c0c0c0;
}
window.explorer text.address {
  border: none; border-radius: 0; padding: 0; margin: 0; min-height: 0;
  background: white; color: black; caret-color: black; outline: none;
  box-shadow: none; font: 12px 'Liberation Sans', sans-serif;
}
window.explorer text.address selection {background: navy; color: white;}
"""
POPUPS = (*face.MENUS, "drop", "back_drop", "forward_drop", "views_drop", "icon", "overflow")
SHORTCUTS = {
    "ctrl": {"l":"entry", "h":"hidden", "a":"all", "c":"copy", "d":"favorite",
             "w":"close", "r":"refresh", "n":"new_window"},
    "alt": {"Left":"back", "Right":"forward", "Up":"up", "Home":("path",model.HOME),
            "d":"entry", "Return":"properties", "space":"icon", **dict(zip("fevgah",face.MENUS))},
    "plain": {"Return":"open", "KP_Enter":"open", "F4":"drop", "F5":"refresh", "F1":"topics",
              "BackSpace":"up","F6":"entry","F10":"file","Menu":"context"}
}


class Explorer(Gtk.ApplicationWindow):
    def __init__(self, app, target):
        super().__init__(application=app, title="My Computer", decorated=False)
        self.add_css_class("explorer")
        self.set_default_size(*((552,391) if target==model.COMPUTER else (630,442)))
        self.folder = model.scan(model.COMPUTER)
        self.view = View()
        self.bars = dict(toolbar=True, address=True, statusbar=True)
        self.popup = self.drag = self.hover = self.pressed = self.dialog = None
        self.sort, self.descending, self.hidden = None, False, False
        self.history, self.position, self.ticket = [], -1, 0
        self.large = self.check_id = False
        self.pointer = (0,0)
        self.message, self.search, self.searched = "", "", 0
        self.favorites = {e.location:(e.name,e.icon) for e in model.user_folders()}
        self.favorites.setdefault(model.HOME, ("Home","home"))
        self.reset_items()
        root = Gtk.Overlay()
        self.set_child(root)
        self.area = Gtk.DrawingArea(content_width=350,content_height=260,focusable=True)
        self.area.set_draw_func(self.paint)
        self.area.connect("resize", self.resize)
        root.set_child(self.area)
        self.address = Gtk.Text(halign=Gtk.Align.START,valign=Gtk.Align.START,visible=False)
        self.address.add_css_class("address")
        self.address.set_width_chars(1)
        self.address.connect("activate", self.enter)
        root.add_overlay(self.address)
        click = Gtk.GestureClick(button=0)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        self.area.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.motion)
        motion.connect("leave", self.leave)
        self.area.add_controller(motion)
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        wheel.connect("scroll", self.wheel)
        self.area.add_controller(wheel)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.connect("notify::is-active", self.active_changed)
        self.connect("close-request", self.closing)
        self.area.grab_focus()
        self.load(target)

    def reset_items(self):
        self.selected, self.cursor, self.anchor = set(),0,0
        self.view.scroll.update(side=0, files=0)
        self.items = [e for e in self.folder.items if self.hidden or not e.hidden]
        if self.sort or self.folder.location != model.COMPUTER:
            def order(item):
                value = getattr(item,self.sort or "name")
                return (value.casefold() if isinstance(value,str) else value, item.name.casefold())
            self.items.sort(key=order,reverse=self.descending)
            self.items.sort(key=lambda e:not e.is_dir)
        self.total = sum(e.size for e in self.items if not e.is_dir)

    def redraw(self):
        self.area.queue_draw()

    def load(self, path, position=None):
        if path is None:
            return
        if path == model.PANEL:
            system.launch("panels")
            return
        self.ticket += 1
        token = self.ticket
        self.message = "Opening folder..."
        self.redraw()
        if path == model.COMPUTER:
            self.loaded(token,position,model.scan(path))
            return
        def read_folder():
            try:
                listing = model.scan(path)
            except (OSError, ValueError) as exc:
                GLib.idle_add(self.failed,token,path,exc)
            else:
                GLib.idle_add(self.loaded,token,position,listing)
        Thread(target=read_folder,name="Read folder",daemon=True).start()

    def failed(self, token, path, exc):
        if self.ticket != token:
            return
        self.message = ""
        if isinstance(exc,NotADirectoryError):
            self.show_info("File", [clean(path),"Open a folder to browse its contents."])
        else:
            reason = getattr(exc,"strerror",None) or str(exc)
            self.show_info("Address", ["Cannot open this folder.",clean(path), clean(reason)])

    def loaded(self, token, position, folder):
        if self.ticket != token:
            return
        if position is not None:
            self.position = position
        elif not self.history or folder.location != self.folder.location:
            self.history = (self.history[:self.position+1]+[folder.location])[-100:]
            self.position = len(self.history)-1
        self.folder, self.message = folder,""
        self.set_title(clean(folder.title))
        self.reset_items()
        self.redraw()

    def disabled(self):
        off = {"cut","paste","undo","delete"}
        if self.position <= 0:
            off.update(("back","back_drop"))
        if self.position+1 >= len(self.history):
            off.update(("forward","forward_drop"))
        if model.parent(self.folder.location) is None:
            off.add("up")
        if not self.selected:
            off.add("copy")
        if not self.items:
            off.update(("open","all","invert","explore"))
        elif len(self.selected)!=1:
            off.update(("open","explore"))
        elif not self.items[next(iter(self.selected))].is_dir:
            off.add("explore")
        return off

    def status(self):
        if self.message:
            return (self.message,"","My Computer")
        if self.hover in ("cut","paste","delete","undo"):
            return ("File changes are disabled in this preview.","","My Computer")
        if self.hover=="copy":
            return ("Copy the selected paths as text.","","My Computer")
        if self.selected:
            total = sum(self.items[i].size for i in self.selected)
            return (f"{len(self.selected)} object(s) selected",size_text(total) if total else "","My Computer")
        if self.folder.location == model.COMPUTER:
            return ("","","My Computer")
        if self.folder.location == model.TRASH and not self.items:
            return ("","0","My Computer")
        hidden = len(self.folder.items)-len(self.items)
        count = f"{len(self.items)} object(s)"
        if hidden:
            count += f" (plus {hidden} hidden)"
        return (count,size_text(self.total) if self.total else "","My Computer")

    def address_text(self):
        path = self.folder.location
        return clean(self.folder.title if path in (model.COMPUTER,model.TRASH) else path)

    def geometry(self):
        return face.layout(self.area.get_width(), self.area.get_height(), **self.bars)

    def paint(self, area, cr, w, h):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        cells = self.geometry()
        face.draw(cr,w,h,clean(self.folder.title),self.folder.icon,active=self.is_active(),
                  maximized=self.large,pressed=self.popup.key if self.popup else self.pressed,
                  hover=self.hover,disabled=self.disabled(),status=self.status(),**self.bars)
        editing = self.address.get_visible()
        if self.bars["address"] and not editing:
            x,y,width,_ = cells["entry"]
            font.draw(cr, ui.clipped(self.address_text(),width-4), x+2,y+4)
        self.view.draw(cr,cells["body"],self.folder,self.items,self.selected,self.cursor,
                       self.is_active() and not editing)
        if self.popup:
            self.popup.draw(cr)
        if self.dialog:
            self.paint_info(cr,w,h)

    def show_info(self,title,rows,icon="computer"):
        self.dialog = title,rows,icon
        self.redraw()

    def paint_info(self,cr,w,h):
        title,rows,icon = self.dialog
        width,height = min(376,w-14), min(h-14,83+len(rows)*16)
        x,y = (w-width)//2, (h-height)//2
        ui.bevel(cr,(x,y,width,height))
        gradient = cairo.LinearGradient(x,0,x+width,0)
        gradient.add_color_stop_rgb(0,0,0,.5)
        gradient.add_color_stop_rgb(1,.063,.518,.816)
        cr.set_source(gradient)
        cr.rectangle(x+3,y+3,width-6,18)
        cr.fill()
        font.draw(cr,ui.clipped(title,width-20),x+7,y+7,ui.WHITE)
        icons.draw(cr,icon,x+14,y+31)
        for i,line in enumerate(rows):
            font.draw(cr,ui.clipped(line,width-68),x+57,y+31+i*16)
        self.ok = (x+(width-75)//2,y+height-33,75,23)
        ui.button(cr,self.ok,"OK",default=True,focus=True)

    def properties(self):
        if not self.selected and self.folder.location == model.COMPUTER:
            return system.launch("system-properties")
        if len(self.selected)==1:
            item = self.items[next(iter(self.selected))]
            rows = [clean(item.name),item.kind,clean(item.location)]
            if item.original:
                rows.append("From  " + clean(item.original))
            if not item.is_dir:
                rows.append(size_text(item.size))
            if item.mtime:
                rows.append("Modified  "+date_text(item.mtime))
            self.show_info("Properties",rows,item.icon)
        else:
            self.show_info("Properties",[clean(self.folder.title),self.address_text(),*self.status()[:2]],
                           self.folder.icon)

    def resize(self,*_):
        self.popup = None
        if self.address.get_visible():
            self.position_address()
        if not self.check_id:
            self.check_id = GLib.timeout_add(85,self.check_state)

    def position_address(self):
        x,y,w,h = self.geometry()["entry"]
        self.address.set_margin_start(x+2)
        self.address.set_margin_top(y)
        self.address.set_size_request(w-2,h)

    def edit(self):
        self.bars["address"] = True
        self.position_address()
        self.address.set_text(self.address_text())
        self.address.set_visible(True)
        self.address.grab_focus()
        self.address.select_region(0,-1)

    def finish_edit(self):
        self.address.set_visible(False)
        self.area.grab_focus()
        self.redraw()

    def enter(self, field):
        value = field.get_text()
        self.finish_edit()
        try:
            self.load(model.resolve(value,self.folder.location))
        except (OSError,ValueError) as exc:
            self.show_info("Address",[str(exc)])

    def active_changed(self,*_):
        if not self.is_active():
            self.popup = self.pressed = self.drag = self.hover = None
        self.redraw()

    def client(self):
        return next((w for w in system.hypr("clients") if w["pid"]==os.getpid() and w["class"]==APP_ID),None)

    def check_state(self):
        self.check_id = False
        try:
            self.large = bool((self.client() or {}).get("fullscreen"))
        except (OSError, ValueError, subprocess.SubprocessError):
            self.large = self.is_maximized()
        self.redraw()

    def window_action(self,key):
        win = self.client()
        if win:
            if key == "maximize" and win.get("fullscreen"):
                key = "restore"
            system.window_action(win["address"],key)
        elif key == "minimize":
            self.minimize()
        elif self.is_maximized():
            self.unmaximize()
        else:
            self.maximize()
        self.resize()

    def closing(self,*_):
        self.ticket += 1
        if self.check_id:
            GLib.source_remove(self.check_id)
        return False

    def show_menu(self,key,at=None,keyboard=False):
        rows = menus.choices(self,key)
        if not rows:
            self.popup = None
            return
        if at is None:
            x,y,_,h = self.geometry()[key]
            at = (x,y+h)
        self.popup = menus.Popup(self,key,rows,*at)
        if keyboard and key!="drop":
            self.popup.move(1)
        self.redraw()

    def select(self,index,ctrl=False,shift=False):
        if not self.items:
            return
        self.cursor = index = max(0,min(len(self.items)-1,index))
        if shift:
            span = set(range(min(self.anchor,index),max(self.anchor,index)+1))
            self.selected = self.selected | span if ctrl else span
        else:
            self.anchor = index
            self.selected = self.selected ^ {index} if ctrl else {index}
        self.message = ""
        self.view.scroll["side"] = 0
        self.view.reveal(index)
        self.redraw()

    def action(self,key):
        if not key:
            return
        self.redraw()
        self.message = ""
        if isinstance(key,tuple):
            op,value = key
            if op == "history":
                self.load(self.history[value],value)
            elif op == "path":
                self.load(value)
            elif op == "sort":
                self.descending = self.sort==value and not self.descending
                self.sort = value
                self.reset_items()
            elif op == "view":
                self.view.mode = value
                self.view.scroll["files"] = 0
            return
        if key in ("close","minimize","maximize"):
            return self.close() if key=="close" else self.window_action(key)
        if key in ("back","forward"):
            target = self.position+(1 if key=="forward" else -1)
            if 0<=target<len(self.history):
                self.load(self.history[target],target)
        elif key == "up":
            self.load(model.parent(self.folder.location))
        elif key == "refresh":
            self.load(self.folder.location)
        elif key == "entry":
            self.edit()
        elif key == "context":
            self.show_menu("context",self.view.field[:2],True)
        elif key in POPUPS:
            self.show_menu(key,keyboard=True)
        elif key == "open" and self.items:
            if not self.selected:
                self.select(self.cursor)
            if len(self.selected)==1:
                item = self.items[next(iter(self.selected))]
                if item.is_dir or item.location==model.PANEL:
                    self.load(item.location)
                elif (item.icon=="text" and item.location.startswith("/")
                      and not self.folder.location.startswith(model.TRASH)):
                    system.notepad(item.location)
                else:
                    # Keep other files and Trash items in Properties.
                    self.properties()
        elif key in ("explore","new_window"):
            path = self.folder.location
            if key=="explore" and len(self.selected)==1:
                path = self.items[next(iter(self.selected))].location
            system.spawn([sys.executable,"-B",str(Path(__file__).resolve()),path])
        elif key == "properties":
            self.properties()
        elif key in self.bars:
            self.bars[key] = not self.bars[key]
        elif key == "web":
            self.view.web = not self.view.web
        elif key == "views":
            choices = list(VIEWS)
            self.action(("view",choices[(choices.index(self.view.mode)+1)%len(choices)]))
        elif key == "hidden":
            self.hidden = not self.hidden
            self.reset_items()
        elif key in ("all","invert"):
            full = set(range(len(self.items)))
            self.selected = full if key=="all" else full-self.selected
        elif key == "copy" and self.selected:
            self.get_clipboard().set("\n".join(clean(self.items[i].location) for i in sorted(self.selected)))
            self.message = "Copied the selected path." if len(self.selected)==1 else "Copied the selected paths."
        elif key == "favorite":
            self.favorites[self.folder.location] = (self.folder.title,self.folder.icon)
            self.message = "Added to Favorites for this window."
        elif key == "topics":
            self.show_info("Help Topics",["Double-click a text document to open it in Notepad.",
                "Alt+D   Type a path      F4   Choose a location", "Alt+Left / Right   Back / Forward      Backspace   Up",
                "Ctrl+H   Hidden files      F5   Refresh","Ctrl+C   Copy paths      Ctrl+D   Add to Favorites",
                "File changes are disabled in this preview."])
        elif key == "about":
            self.show_info("About Vapor97 OS",["Vapor97 OS   Memphis Edition","Explorer    0.2 preview",
                            "Read-only folder navigation for Omarchy."],"flag")
        elif key == "readonly":
            self.show_info("Recycle Bin",["The Recycle Bin is read-only in this preview.",
                                        "Restore and Empty are unavailable."],"trash")

    def hit(self,x,y):
        key = face.hit(self.geometry(),x,y)
        if key == "body":
            picked = self.view.hit(x,y)
            if isinstance(picked,tuple) and picked[0]=="item" and not ui.contains(self.view.field,x,y):
                return key
            return picked or key
        return key

    def press(self,gesture,count,x,y):
        btn = gesture.get_current_button()
        x,y = self.pointer = int(x),int(y)
        self.pressed = self.drag = None
        if self.dialog:
            if ui.contains(self.ok,x,y):
                self.dialog = None
                self.redraw()
            return
        if self.address.get_visible():
            self.finish_edit()
        if self.popup:
            menu = self.popup.track(self,x,y)
            if menu:
                menu.pick(self)
                self.redraw()
                return
            prev,self.popup = self.popup.key,None
            self.redraw()
            key = self.hit(x,y)
            if key == prev or key not in POPUPS:
                return
        key = self.hit(x,y)
        state = gesture.get_current_event_state()
        ctrl,shift = bool(state&Gdk.ModifierType.CONTROL_MASK),bool(state&Gdk.ModifierType.SHIFT_MASK)
        if btn in (8,9):
            return self.action("back" if btn==8 else "forward")
        if isinstance(key,tuple) and key[0]=="item":
            if btn!=3 or key[1] not in self.selected:
                self.select(key[1],ctrl,shift)
            if btn==1 and count==2:
                return self.action("open")
        if key == "body":
            self.selected.clear()
            self.message = ""
            self.view.scroll["side"] = 0
            self.redraw()
        if btn==3:
            if key in ("title","icon"):
                return self.show_menu("icon",(x,y))
            return self.show_menu("context" if ui.contains(self.geometry()["body"],x,y) else "bars",(x,y))
        if btn!=1 or key in self.disabled():
            return
        if key=="title":
            if count==2:
                self.action("maximize")
            elif not self.large:
                self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,gesture.get_current_event_time())
        elif key=="grip" and not self.large:
            self.get_surface().begin_resize(Gdk.SurfaceEdge.SOUTH_EAST,gesture.get_current_event_device(),1,
                                            x,y,gesture.get_current_event_time())
        elif key in POPUPS:
            self.show_menu(key)
        elif key=="entry":
            self.edit()
        elif isinstance(key,tuple) and key[0] in ("files","side"):
            pane,op = key
            if op == "drag":
                self.drag = (pane,y,self.view.scroll[pane])
            else:
                page = self.view.field[3]-18
                self.view.scroll_by(pane,{"prev":-page,"next":page,"up":-19,"down":19}[op])
        elif key!="body":
            self.pressed = key
        self.redraw()

    def release(self,gesture,count,x,y):
        pressed = self.pressed
        self.pressed = self.drag = None
        if pressed and pressed == self.hit(x,y):
            self.action(pressed)
        self.redraw()

    def motion(self,controller,x,y):
        x,y = self.pointer = int(x),int(y)
        key = self.hit(x,y)
        if self.drag:
            pane,initial,offset = self.drag
            self.view.scroll[pane] = offset
            self.view.scroll_by(pane,(y-initial)*self.view.ratios[pane])
            self.redraw()
        elif self.popup:
            if key in face.MENUS and self.popup.key in face.MENUS and key!=self.popup.key:
                self.show_menu(key)
            else:
                self.popup.track(self,x,y)
                self.redraw()
        elif key!=self.hover:
            self.hover = key
            cursor = {"grip":"se-resize","entry":"text","readonly":"pointer"}.get(key,"default")
            self.area.set_cursor_from_name(cursor)
            self.redraw()

    def leave(self,*_):
        self.hover = None
        self.redraw()

    def wheel(self,controller,dx,dy):
        if self.popup:
            self.popup.scroll(1 if dy>0 else -1)
        elif not self.dialog:
            pane = "side" if ui.contains(self.view.sidebar,*self.pointer) else "files"
            self.view.scroll_by(pane,dy*(39 if pane=="side" else 57))
        self.redraw()
        return True

    def key(self,controller,value,code,state):
        key = Gdk.keyval_name(value) or ""
        ctrl,alt,shift = (bool(state & m) for m in (Gdk.ModifierType.CONTROL_MASK,
                         Gdk.ModifierType.ALT_MASK,Gdk.ModifierType.SHIFT_MASK))
        if self.dialog:
            if key in ("Escape","Return","KP_Enter","space"):
                self.dialog = None
                self.redraw()
            return True
        if self.address.get_visible():
            if key in ("Escape","Tab","F6"):
                self.finish_edit()
            elif key in ("F4","Down"):
                self.finish_edit()
                self.show_menu("drop")
            else:
                return False
            return True
        if self.popup:
            self.popup.keypress(self,key)
            self.redraw()
            return True
        command = SHORTCUTS["ctrl" if ctrl else "alt" if alt else "plain"].get(key)
        if command:
            self.action(command)
            return True
        if key=="Escape":
            self.ticket += 1
            self.selected.clear()
            self.message = self.search = ""
            self.redraw()
            return True
        if ctrl or alt:
            return False
        cols = self.view.cols
        page = self.view.rows*cols
        steps = {"Left":-1,"Right":1,"Up":-cols,"Down":cols,
                 "Page_Up":-page,"Page_Down":page,"Home":-len(self.items),"End":len(self.items),"space":0}
        if key in steps:
            self.select(self.cursor+steps[key],shift=shift)
            return True
        char = chr(Gdk.keyval_to_unicode(value))
        if char == "/":
            self.edit()
            self.address.set_text("/")
            self.address.set_position(-1)
            return True
        if char.isprintable():
            now = monotonic()
            self.search = (self.search if now-self.searched<.9 else "") + char.casefold()
            self.searched = now
            for i,item in enumerate(self.items):
                if item.name.casefold().startswith(self.search):
                    self.select(i)
                    break
            return True
        return False


def activate(app,target):
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),provider,
                                             Gtk.STYLE_PROVIDER_PRIORITY_USER)
    Explorer(app,target).present()


if __name__=="__main__":
    app = Gtk.Application(application_id=APP_ID,flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.connect("activate",activate,sys.argv[1] if len(sys.argv)>1 else model.COMPUTER)
    sys.exit(app.run([sys.argv[0]]))
