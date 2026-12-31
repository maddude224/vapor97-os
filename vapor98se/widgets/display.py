#!/usr/bin/env python3
"""Display Properties for Vapor98 SE. Paint the property sheet on a native pixel grid."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import time

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ["GTK_THEME"] = "Adwaita"
import cairo
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk

import display_background as bg
import display_controls as ui
import display_face as face
import display_patterns as patterns
import display_type as font

APP_ID = "org.vapor98se.Display"
TABS = ("Background","Screen Saver","Appearance","Effects","Web","Settings")
COLORS = (0x000000,0x800000,0x008000,0x808000,0x000080,0x800080,0x008080,0x808080,
          0xc0c0c0,0xff0000,0x00ff00,0xffff00,0x0000ff,0xff00ff,0x00ffff,0xffffff)
PAGES = {
    1: {"saver": ((39,278,182,23), "Enable screen saver"),
        "test": ((277,278,86,23), "Preview")},
    2: {"teal": ((283,349,80,23), "Default")},
    3: {},
    4: {"html": ((39,344,112,23), "Browse...")},
    5: {"refresh": ((277,350,86,23), "Refresh")},
}


def saver_enabled():
    return subprocess.run(["omarchy-toggle-enabled","screensaver-off"],
                          capture_output=True,timeout=3).returncode != 0


def background_controls(cr, items, top, selected, focused, pressed, mode, disabled):
    ui.file_list(cr,items,top,selected,focused=="list",pressed)
    ui.combo(cr,mode,disabled,focused=="mode",pressed)


class Display(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Display Properties",
                         decorated=False, resizable=False,
                         default_width=face.WIDTH, default_height=face.HEIGHT)
        self.paper = Gtk.DrawingArea(content_width=face.WIDTH,content_height=face.HEIGHT,
                                     focusable=True)
        self.paper.set_draw_func(self.draw)
        self.set_child(self.paper)
        self.pool = ThreadPoolExecutor(max_workers=1,thread_name_prefix="wallpaper")
        self.preview_job = self.preview_image = None
        self.busy = False
        self.tab, self.top = 0, 0
        self.focused = "list"
        self.pressed = self.menu = None
        self.prefix = ""
        self.typed_at = 0
        self.size, self.info = bg.monitor()
        self.items = bg.catalog()
        self.saved = self.options = bg.load_options(self.items)
        self.saved_saver = self.saver = saver_enabled()
        self.selected = next(i for i,item in enumerate(self.items) if item.key==self.options.key)
        self.reveal()
        self.request_preview()
        self.connect("close-request",self.closing)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed",self.press)
        click.connect("released",self.release)
        self.paper.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion",self.motion)
        self.paper.add_controller(motion)
        scroll = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL |
                                               Gtk.EventControllerScrollFlags.DISCRETE)
        scroll.connect("scroll",self.scroll)
        self.paper.add_controller(scroll)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed",self.key)
        self.add_controller(keys)
        drop = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY)
        drop.connect("drop",self.dropped)
        self.paper.add_controller(drop)

    @property
    def dirty(self):
        return self.options != self.saved or self.saver != self.saved_saver

    @property
    def fixed(self):
        return self.options.key == "none" or self.items[self.selected].movie

    @property
    def last(self):
        return max(0, len(self.items)-ui.ROWS)

    def closing(self, *_):
        if self.busy:
            return True
        self.pool.shutdown(wait=False,cancel_futures=True)
        return False

    def repaint(self):
        self.paper.queue_draw()

    def message(self, title, text):
        dialog = Gtk.AlertDialog(message=title, detail=text)
        dialog.show(self)

    def reveal(self):
        if not self.top <= self.selected < self.top+ui.ROWS:
            self.top = max(0,min(self.last,self.selected-1))

    def request_preview(self):
        if self.preview_job:
            self.preview_job.cancel()
        self.error = None
        self.preview_image = None
        self.preview_job = self.pool.submit(bg.preview,self.options,self.size)
        self.preview_job.add_done_callback(lambda job: GLib.idle_add(self.preview_ready,job))
        self.paper.update_property([Gtk.AccessibleProperty.LABEL],
            [f"{TABS[self.tab]} — {self.items[self.selected].label}, {self.options.mode}"])
        self.repaint()

    def preview_ready(self,job):
        if job is self.preview_job and not job.cancelled():
            try:
                self.preview_image = job.result()
            except Exception as exc:
                self.error = str(exc)
            self.repaint()
        return False

    def select(self,index):
        self.selected = max(0,min(index,len(self.items)-1))
        self.reveal()
        item = self.items[self.selected]
        if item.key != self.options.key:
            if item.key == self.saved.key:
                mode = self.saved.mode
            elif item.default == "Fill" and not self.fixed and self.options.key.startswith("/") and not item.movie:
                mode = self.options.mode
            else:
                mode = item.default
            self.options = replace(self.options,key=item.key,mode=mode,
                                   effect="None" if item.movie else self.options.effect)
            self.request_preview()
        self.repaint()

    def set_tab(self,n):
        self.menu = None
        self.tab = n % len(TABS)
        self.focused = "tabs"
        self.repaint()

    def choose(self,path):
        try:
            source = bg.browse_file(Path(path))
            index = next((i for i,v in enumerate(self.items) if v.key==str(source)),None)
            if index is None:
                self.items.append(bg.user_file(source))
                index = len(self.items)-1
            self.set_tab(0)
            self.focused = "list"
            self.select(index)
        except (OSError, ValueError) as exc:
            self.message("Cannot open this picture",str(exc))

    def dropped(self, _, file, x,y):
        if self.busy or not file.get_path():
            return False
        self.choose(file.get_path())
        return True

    def browse(self,html=False):
        dialog = Gtk.FileDialog(title="Browse", modal=True)
        kinds = Gio.ListStore.new(Gtk.FileFilter)
        for label,exts in (("Pictures and HTML", bg.HTML if html else bg.IMAGES|bg.VIDEOS|bg.HTML),
                           ("All files",{"*"})):
            item = Gtk.FileFilter()
            item.set_name(label)
            for ext in exts:
                if ext=="*":
                    item.add_pattern("*")
                else:
                    item.add_suffix(ext[1:])
            kinds.append(item)
        dialog.set_filters(kinds)
        dialog.set_default_filter(kinds.get_item(0))
        folder = bg.HOME / "Pictures"
        if folder.is_dir():
            dialog.set_initial_folder(Gio.File.new_for_path(str(folder)))
        def chosen(d,result):
            try:
                file = d.open_finish(result)
            except GLib.Error as exc:
                if not exc.matches(Gtk.DialogError.quark(),Gtk.DialogError.DISMISSED):
                    self.message("Browse",exc.message)
                return
            if file and file.get_path():
                self.choose(file.get_path())
        dialog.open(self,None,chosen)

    def commit(self,close):
        if self.busy:
            return
        if not self.dirty:
            if close:
                self.close()
            return
        self.busy = True
        self.paper.set_cursor_from_name("wait")
        self.repaint()
        desired, previous = self.options, self.saved
        saver, old_saver = self.saver, self.saved_saver
        def save():
            bg.assert_theme()
            if desired != previous:
                bg.apply(desired,self.size)
            if saver != old_saver and saver != saver_enabled():
                bg.command("omarchy-toggle-screensaver")
        def finished(job):
            self.busy = False
            self.paper.set_cursor(None)
            try:
                job.result()
            except Exception as exc:
                self.message("Unable to apply display settings",str(exc))
            else:
                self.saved, self.saved_saver = desired, saver
                if close:
                    self.close()
                    return False
            self.repaint()
            return False
        self.pool.submit(save).add_done_callback(lambda f: GLib.idle_add(finished,f))

    def popup(self, key):
        if key=="mode":
            labels,value = bg.MODES,self.options.mode
            # The list opens above the combo on this short property sheet.
            bounds = (294,361-16*len(labels)-2,75,16*len(labels)+2)
        else:
            labels,value = patterns.PATTERNS,self.options.pattern
            bounds = (175,314-16*(len(labels)-1),116,16*len(labels)+2)
        self.menu = key,bounds,labels,labels.index(value)
        self.repaint()

    def pick(self,index):
        key,_,labels,_ = self.menu
        self.menu = None
        value = labels[index]
        if key=="mode":
            self.options = replace(self.options,mode=value)
        else:
            if value != "None" and self.options.mode not in ("Center","Fit"):
                self.select(0)
            self.options = replace(self.options,pattern=value)
        self.request_preview()

    def hit(self,x,y):
        if self.menu:
            _,bounds,labels,_ = self.menu
            if ui.contains(bounds,x,y):
                return ("pick", min(len(labels)-1,max(0,int(y-bounds[1]-1)//16)))
            return "outside"
        if ui.contains((365,5,16,14),x,y):
            return "help"
        if ui.contains((383,5,16,14),x,y):
            return "close"
        if 3<=y<21:
            return "drag"
        if 29<=y<50:
            for n,(a,b) in enumerate(face.TABS):
                if a<=x<b:
                    return ("tab",n)
        for key,(bounds,_,_) in ui.BUTTONS.items():
            if self.tab and key in ("browse","pattern"):
                continue
            if ui.contains(bounds,x,y):
                return key if key!="apply" or self.dirty else None
        if self.tab:
            for key,(bounds,_) in PAGES[self.tab].items():
                if ui.contains(bounds,x,y):
                    return key
            if self.tab==2 and 45<=x<357 and 273<=y<335:
                return ("color",int((x-45)//39 + 8*((y-273)//31)))
            if self.tab==3 and 40<=x<354 and 266<=y<366 and not self.items[self.selected].movie:
                return ("effect",int((y-266)//25))
            return None
        if ui.contains(ui.COMBO,x,y) and not self.fixed:
            return "mode"
        if 287<=y<379:
            if 36<=x<265:
                i = self.top + int(y-287)//17
                if i < len(self.items):
                    return ("row",i)
            elif 265<=x<281:
                if y<303:
                    return "up"
                if y>=363:
                    return "down"
                pos = ui.thumb(self.top,len(self.items))
                if pos<=y<pos+14:
                    return "thumb"
                return "pageup" if y<pos else "pagedown"
        return None

    def press(self,gesture,count,x,y):
        if self.busy:
            return
        what = self.hit(x,y)
        if what == "drag":
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,
                                          gesture.get_current_event_time())
            return
        if what == "outside":
            self.menu = None
        elif what == "thumb":
            self.grab = y-ui.thumb(self.top,len(self.items))
            self.focused = "list"
        elif isinstance(what,tuple) and what[0]=="row":
            self.focused = "list"
            self.select(what[1])
            if count==2:
                self.commit(True)
        elif what in ("up","down","pageup","pagedown"):
            self.focused = "list"
            self.top = max(0,min(self.last,self.top+{"up":-1,"down":1,"pageup":-5,"pagedown":5}[what]))
        elif isinstance(what,str) and what!="outside":
            self.focused = what
        self.pressed = what
        self.repaint()

    def release(self,gesture,count,x,y):
        what,self.pressed = self.pressed,None
        if self.busy:
            return
        if what and self.hit(x,y)==what:
            self.activate_control(what)
        self.repaint()

    def motion(self,_,x,y):
        if self.pressed=="thumb":
            self.top = max(0,min(self.last,round((y-self.grab-303)*self.last/46)))
            self.repaint()
        elif self.menu:
            item = self.hit(x,y)
            if isinstance(item,tuple):
                self.menu = (*self.menu[:3],item[1])
                self.repaint()

    def scroll(self,_,dx,dy):
        if self.busy:
            return True
        if self.menu:
            self.menu_step(1 if dy>0 else -1)
        elif not self.tab:
            self.top = max(0,min(self.last,self.top+(2 if dy>0 else -2)))
            self.repaint()
        return True

    def activate_control(self,what):
        if isinstance(what,tuple):
            action,n = what
            if action=="tab":
                self.set_tab(n)
            elif action=="pick":
                self.pick(n)
            elif action=="color":
                self.options = replace(self.options,color=COLORS[n])
                self.request_preview()
            elif action=="effect":
                self.options = replace(self.options,effect=bg.EFFECTS[n])
                self.request_preview()
        elif what in ("ok","apply"):
            self.commit(what=="ok")
        elif what in ("cancel","close"):
            self.close()
        elif what in ("browse","html"):
            self.browse(what=="html")
        elif what in ("pattern","mode"):
            self.popup(what)
        elif what=="teal":
            self.options = replace(self.options,color=bg.TEAL)
            self.request_preview()
        elif what=="test":
            subprocess.Popen(["omarchy-launch-screensaver","force"])
        elif what=="saver":
            self.saver = not self.saver
        elif what=="refresh":
            self.size,self.info = bg.monitor()
            self.request_preview()
        elif what=="help":
            self.message("Display Properties",
                "Choose a picture to preview it on the monitor. Use Home to select (None), "
                "or Browse to add a local picture. Pattern fills empty areas. "
                "Fill keeps your ultrawide display covered.\n\n"
                "Apply saves your choice. OK saves and closes. Cancel discards pending changes. "
                "Use Ctrl+Tab to change pages and the arrow keys to select a picture.")

    def menu_step(self,amount):
        key,bounds,labels,i = self.menu
        self.menu = (key,bounds,labels,max(0,min(len(labels)-1,i+amount)))
        self.repaint()

    def key(self,_,sym,code,state):
        if self.busy:
            return True
        key = Gdk.keyval_name(sym)
        step = {"Up":-1,"Left":-1,"Down":1,"Right":1,"Page_Up":-5,"Page_Down":5,
                "Home":-len(self.items)-20,"End":len(self.items)+20}
        if self.menu:
            if key in step:
                self.menu_step(step[key])
            elif key in ("Return","KP_Enter","space"):
                self.pick(self.menu[3])
            else:
                self.menu = None
            self.repaint()
            return True
        if key=="Escape":
            self.close()
        elif key=="F1":
            self.activate_control("help")
        elif key in ("Tab","ISO_Left_Tab"):
            direction = -1 if state & Gdk.ModifierType.SHIFT_MASK else 1
            if state & Gdk.ModifierType.CONTROL_MASK:
                self.set_tab(self.tab+direction)
            else:
                order = ["tabs"]+(list(PAGES[self.tab]) if self.tab else ["list","browse","pattern"]+
                         ([] if self.fixed else ["mode"]))+["ok","cancel"]+(["apply"] if self.dirty else [])
                i = order.index(self.focused) if self.focused in order else 0
                self.focused = order[(i+direction)%len(order)]
        elif state & Gdk.ModifierType.ALT_MASK:
            action = {"a":"apply","b":"browse","p":"pattern","d":"mode","s":"list"}.get(key.lower())
            if action=="list":
                self.set_tab(0)
                self.focused="list"
            elif action and (action!="mode" or not self.fixed):
                if action!="apply":
                    self.set_tab(0)
                self.focused = action
                self.activate_control(action)
        elif key in ("Return","KP_Enter","space"):
            target = self.focused if self.focused not in ("tabs","list") else "ok"
            self.activate_control(target)
        elif key in step:
            if self.focused=="tabs":
                self.set_tab(self.tab+step[key])
            elif self.focused=="mode" and not self.fixed:
                i=bg.MODES.index(self.options.mode)
                self.options=replace(self.options,mode=bg.MODES[max(0,min(len(bg.MODES)-1,i+step[key]))])
                self.request_preview()
            elif not self.tab:
                self.focused="list"
                self.select(self.selected+step[key])
        elif not self.tab and self.focused=="list" and Gdk.keyval_to_unicode(sym):
            char = chr(Gdk.keyval_to_unicode(sym)).casefold()
            self.prefix = (self.prefix if time.monotonic()-self.typed_at<.9 else "")+char
            self.typed_at = time.monotonic()
            for i,item in enumerate(self.items):
                if item.label.casefold().startswith(self.prefix):
                    self.select(i)
                    break
        else:
            return False
        self.repaint()
        return True

    def other_page(self,cr):
        if self.tab==1:
            ui.group(cr,(24,249,357,145),"Screen saver")
            ui.bevel(cr,(42,283,13,13),inset=True,fill=ui.WHITE)
            if self.saver:
                font.draw(cr,"X",45,285)
            font.draw(cr,"Enable Omarchy screen saver",62,285)
            font.draw(cr,"Preview starts the screen saver on all displays.",40,323)
            font.draw(cr,"Move the mouse to return to the desktop.",40,344)
        elif self.tab==2:
            ui.group(cr,(24,249,357,145),"Desktop color")
            for i,color in enumerate(COLORS):
                x,y = 45+39*(i%8),273+31*(i//8)
                ui.bevel(cr,(x,y,35,27),inset=True,fill=color)
                if color==self.options.color:
                    ui.focus_rect(cr,(x-2,y-2,39,31))
            font.draw(cr,"Visible with (None), Center or Fit.",44,356)
        elif self.tab==3:
            ui.group(cr,(24,249,357,145),"Wallpaper effects")
            for n,choice in enumerate(bg.EFFECTS):
                y=273+25*n
                ui.bevel(cr,(42,y-2,13,13),inset=True,fill=ui.WHITE)
                if choice==self.options.effect:
                    ui.rect(cr,46,y+2,5,5,ui.BLACK)
                font.draw(cr,choice,62,y,ui.GRAY if self.items[self.selected].movie else ui.BLACK)
            font.draw(cr,"Effects apply to still pictures.",40,371)
        elif self.tab==4:
            ui.group(cr,(24,249,357,145),"Web")
            font.draw(cr,"Use the background or first local picture in an HTML",40,276)
            font.draw(cr,"document. The picture must be in the same folder",40,292)
            font.draw(cr,"or one of its subfolders.",40,308)
            font.draw(cr,"Scripts and online content are ignored.",161,351)
        else:
            ui.group(cr,(24,249,357,145),"Display")
            lines=[self.info.get("description") or self.info["name"],
                   f"Desktop area    {self.size[0]} by {self.size[1]} pixels",
                   f"Refresh rate    {self.info['refreshRate']:.2f} Hz",
                   f"Scale    {self.info['scale']:g}x",
                   self.info.get("currentFormat","")]
            for i,line in enumerate(lines):
                font.draw(cr,ui.clipped(line,315),41,269+21*i)
        for key,(bounds,label) in PAGES[self.tab].items():
            if key!="saver":
                ui.button(cr,bounds,label,down=self.pressed==key,focus=self.focused==key)
            elif self.focused==key:
                ui.focus_rect(cr,bounds)

    def draw(self,area,cr,w,h):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        face.draw(cr,self.tab,self.pressed)
        if self.tab:
            face.monitor(cr)
            self.other_page(cr)
        else:
            background_controls(cr,self.items,self.top,self.selected,self.focused,
                                self.pressed,self.options.mode,self.fixed)
        if self.preview_image is not None:
            cr.set_source_surface(self.preview_image,126,77)
            cr.rectangle(126,77,152,112)
            cr.fill()
        elif self.error:
            font.draw(cr,"Preview unavailable",154,128,ui.WHITE)
        for key,(bounds,label,left) in ui.BUTTONS.items():
            if self.tab and key in ("browse","pattern"):
                continue
            ui.button(cr,bounds,label,down=key==self.pressed,default=key=="ok",left=left,
                      focus=key==self.focused,disabled=key=="apply" and not self.dirty,
                      mnemonic=0 if key in ("apply","browse","pattern") else None)
        if self.focused=="tabs":
            a,b=face.TABS[self.tab]
            ui.focus_rect(cr,(a+4,32,b-a-8,15))
        if self.menu:
            ui.popup(cr,*self.menu[1:])


def activate(app):
    current = next((w for w in app.get_windows() if isinstance(w, Display)),None)
    (current or Display(app)).present()


if __name__ == "__main__":
    app = Gtk.Application(application_id=APP_ID)
    app.connect("activate",activate)
    app.run(None)
