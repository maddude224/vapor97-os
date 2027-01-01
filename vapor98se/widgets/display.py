#!/usr/bin/env python3
"""Display Properties for Vapor98 SE. Paint the property sheet on a native pixel grid."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
from pathlib import Path
import sys
import time

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ["GTK_THEME"] = "Adwaita"
import cairo
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk

import display_background as bg
import bar_system
import display_controls as ui
import display_dialogs as dialogs
import display_modes as modes
import display_settings as ds
from display_pages import DisplayPages, FIRST
import display_face as face
import display_patterns as patterns
import display_type as font
import saver_config
import saver_face
from saver_page import SaverPage

APP_ID = "org.vapor98se.Display"
TABS = ("Background","Screen Saver","Appearance","Effects","Web","Settings")
PAGE_FLAGS = {"--background":0,"--saver":1,"--appearance":2,"--effects":3,
              "--web":4,"--web-new":4,"--settings":5,"--power":1}


def background_controls(cr, items, top, selected, focused, pressed, mode, disabled):
    ui.file_list(cr,items,top,selected,focused=="list",pressed)
    ui.combo(cr,mode,disabled,focused=="mode",pressed)


class Display(Gtk.ApplicationWindow, DisplayPages, SaverPage):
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
        self.init_saver()
        self.init_pages()
        self.selected = next(i for i,item in enumerate(self.items) if item.key==self.options.key)
        self.reveal()
        self.request_preview()
        self.connect("close-request",self.closing)
        self.connect("notify::is-active",lambda *_: self.repaint())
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
        return self.options != self.saved or self.saver != self.saved_saver or self.page_dirty

    @property
    def fixed(self):
        return self.options.key == "none" or self.items[self.selected].movie

    @property
    def last(self):
        return max(0, len(self.items)-ui.ROWS)

    def closing(self, *_):
        if self.busy:
            return True
        if isinstance(self.dialog,dialogs.Dialog):
            self.dialog.result = False
            self.finish_dialog()
            return True
        if self.dialog:
            self.dialog = None
            self.repaint()
            return True
        if self.star_timer:
            GLib.source_remove(self.star_timer)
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
        self.saver_tab()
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
        if self.busy or self.dialog or not file.get_path():
            return False
        self.choose(file.get_path())
        return True

    def browse(self,callback=None,file_filter=None):
        from notepad_chooser import choose
        folder = bg.HOME / "Pictures"
        choose(self,False,folder if folder.is_dir() else bg.HOME,callback or self.choose,
               file_filter=file_filter or ("Pictures and HTML",bg.IMAGES|bg.VIDEOS|bg.HTML))

    def finish_dialog(self):
        if not isinstance(self.dialog,dialogs.Dialog):
            return SaverPage.finish_dialog(self)
        if self.dialog.result is not None:
            dialog,self.dialog = self.dialog,None
            dialog.complete()
        self.repaint()

    def begin_trial(self,close):
        self.busy = True
        def start():
            bg.assert_theme()
            return modes.begin(self.info,self.output_mode)
        def ready(job):
            self.busy = False
            try:
                self.trial = job.result()
            except Exception as exc:
                self.message("Unable to test the display",str(exc))
                self.setup_modes()
                self.repaint()
                return False
            def answered(keep,_):
                self.busy = True
                self.pool.submit(modes.finish,self.trial,keep).add_done_callback(
                    lambda f:GLib.idle_add(finished,f))
            shown = self.dialog = dialogs.Dialog("Display Properties",answered,confirm=True,
                lines=("Your desktop has been reconfigured.",
                       "Do you want to keep these settings?"))
            shown.deadline = time.monotonic()+modes.DURATION
            def tick():
                if self.dialog is not shown:
                    return False
                if time.monotonic()>=shown.deadline or self.trial.poll() is not None:
                    shown.result = False
                    self.finish_dialog()
                    return False
                self.repaint()
                return True
            GLib.timeout_add(250,tick)
            self.repaint()
            return False
        def finished(job):
            self.busy = False
            self.trial = None
            try:
                kept = job.result()
                self.size,self.info = bg.monitor()
                self.setup_modes()
                self.request_preview()
                if kept:
                    self.commit(close)
            except Exception as exc:
                self.message("Display Properties",str(exc))
                self.setup_modes()
            self.repaint()
            return False
        self.pool.submit(start).add_done_callback(lambda f: GLib.idle_add(ready,f))

    def commit(self,close):
        if self.busy:
            return
        if not self.dirty:
            if close:
                self.close()
            return
        if self.output_mode!=modes.current(self.info):
            self.begin_trial(close)
            return
        self.busy = True
        self.paper.set_cursor_from_name("wait")
        self.repaint()
        desired, previous = self.options, self.saved
        saver, old_saver = self.saver, self.saved_saver
        changes = {k:v for k,v in vars(self.prefs).items() if v!=getattr(self.saved_prefs,k)}
        def save():
            bg.assert_theme()
            if desired != previous:
                bg.apply(desired,self.size)
            if saver != old_saver:
                saver_config.sync("apply",saver)
            return ds.update(**changes) if changes else ds.load()
        def finished(job):
            self.busy = False
            self.paper.set_cursor(None)
            try:
                self.saved_prefs = self.prefs = job.result()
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
        if self.tab>=2 or key=="effect":
            self.page_pick(key,value)
            return
        if key=="choice":
            self.saver = replace(self.saver,mode=index)
            self.focused = "choice"
            return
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
        if self.tab==1:
            key = saver_face.hit(saver_face.PAGE,x,y)
            return key if key and saver_face.enabled(key,self.saver) else None
        if self.tab:
            return self.page_hit(x,y)
        if ui.contains((126,77,152,112),x,y) and not self.items[self.selected].movie:
            return "effect"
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
        if self.dialog:
            self.dialog.press(x,y)
            self.repaint()
            return
        what = self.hit(x,y)
        if self.tab==1 and self.focused=="wait" and what!="wait":
            self.wait_entry = str(self.saver.wait)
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
        self.page_motion(x)
        self.repaint()

    def release(self,gesture,count,x,y):
        if self.dialog:
            self.dialog.release(x,y)
            self.finish_dialog()
            return
        what,self.pressed = self.pressed,None
        if self.busy:
            return
        if what and self.hit(x,y)==what:
            self.activate_control(what)
        self.repaint()

    def motion(self,_,x,y):
        if self.dialog:
            if hasattr(self.dialog,"motion"):
                self.dialog.motion(x)
                self.repaint()
            return
        if self.pressed=="area":
            self.page_motion(x)
        elif self.pressed=="thumb":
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
        if self.dialog:
            if hasattr(self.dialog,"scroll"):
                self.dialog.scroll(1 if dy>0 else -1)
                self.repaint()
            return True
        if self.menu:
            self.menu_step(1 if dy>0 else -1)
        elif self.tab>=2:
            self.page_key("Down" if dy>0 else "Up",False)
            self.repaint()
        elif self.tab==1 and self.saver.mode==1:
            self.wait_step(-1 if dy>0 else 1)
            self.repaint()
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
            elif self.tab>=2:
                self.page_action(what)
        elif what in ("ok","apply"):
            self.commit(what=="ok")
        elif what in ("cancel","close"):
            self.close()
        elif what=="browse":
            self.browse()
        elif what in ("pattern","mode"):
            self.popup(what)
        elif self.tab==1:
            self.saver_action(what)
        elif self.tab>=2 or what=="effect":
            self.page_action(what)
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
        key = Gdk.keyval_name(sym) or ""
        if self.dialog:
            self.dialog.key(key,bool(state & Gdk.ModifierType.SHIFT_MASK),
                            bool(state & Gdk.ModifierType.ALT_MASK))
            self.finish_dialog()
            return True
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
        if self.tab>=2 and self.page_key(key,bool(state & Gdk.ModifierType.ALT_MASK)):
            self.repaint()
            return True
        if self.tab==1 and self.saver_key(key,bool(state & Gdk.ModifierType.ALT_MASK)):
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
                order = ["tabs"]+(self.saver_order() if self.tab==1 else self.page_order() if self.tab else ["list","browse","pattern"]+
                         ([] if self.fixed else ["mode"]))+["ok","cancel"]+(["apply"] if self.dirty else [])
                i = order.index(self.focused) if self.focused in order else 0
                self.focused = order[(i+direction)%len(order)]
        elif state & Gdk.ModifierType.ALT_MASK:
            actions = {"a":"apply"} if self.tab else {"a":"apply","b":"browse","p":"pattern","d":"mode","s":"list"}
            action = actions.get(key.lower())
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

    def draw(self,area,cr,w,h):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        face.draw(cr,self.tab,self.pressed,not self.dialog and self.is_active())
        if self.tab==1:
            face.monitor(cr)
            saver_face.draw(cr,self)
        elif self.tab:
            self.draw_page(cr)
        else:
            background_controls(cr,self.items,self.top,self.selected,self.focused,
                                self.pressed,self.options.mode,self.fixed)
        if not self.tab and self.preview_image is not None:
            cr.set_source_surface(self.preview_image,126,77)
            cr.rectangle(126,77,152,112)
            cr.fill()
        elif not self.tab and self.error:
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
        if self.dialog:
            self.dialog.draw(cr)


def command_line(app,command):
    args = command.get_arguments()[1:]
    flag = args[0] if args else "--background"
    if flag not in PAGE_FLAGS or len(args)>1:
        return 2
    current = next((w for w in app.get_windows() if isinstance(w,Display)),None)
    window = current or Display(app)
    window.present()
    if current:
        GLib.idle_add(bar_system.recall_applet,APP_ID)
    if not window.dialog and not window.busy:
        page = PAGE_FLAGS[flag]
        if window.prefs==window.saved_prefs:
            window.prefs = window.saved_prefs = ds.load()
        window.set_tab(page)
        window.focused = FIRST.get(page,"choice" if page else "list")
        if flag=="--power":
            window.saver_action("power")
            window.repaint()
        if flag=="--web-new":
            window.prefs = replace(window.prefs,web=True)
            if window.enabled("new"):
                window.page_action("new")
    return 0


def startup(app):
    from notepad import CSS
    style = Gtk.CssProvider()
    style.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),style,
                                              Gtk.STYLE_PROVIDER_PRIORITY_USER)


if __name__ == "__main__":
    app = Gtk.Application(application_id=APP_ID,flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    app.connect("startup",startup)
    app.connect("command-line",command_line)
    raise SystemExit(app.run(sys.argv))
