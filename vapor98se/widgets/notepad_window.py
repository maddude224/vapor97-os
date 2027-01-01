"""Notepad controls and menu routing on the Windows Memphis desktop."""
import os
import subprocess
from gi.repository import Gtk, Gdk, GLib

import bar_system as system
from display_controls import contains
from explorer_menu import Popup, Row
import notepad_face as face

APP_ID = system.NOTEPAD_ID
CTRL = {"n":"new", "o":"open", "s":"save", "p":"print", "f":"find",
        "w":"close", "a":"select", "z":"undo", "y":"redo", "x":"cut", "c":"copy", "v":"paste"}
ALT = dict(zip("fesh",face.MENUS), space="icon")
PLAIN = {"F1":"topics", "F3":"next", "F5":"time", "F10":"file", "Menu":"context"}


def menu_rows(key, wrap=False, large=False):
    edit = [Row("&Undo","undo","Ctrl+Z"), None, Row("Cu&t","cut","Ctrl+X"),
            Row("&Copy","copy","Ctrl+C"), Row("&Paste","paste","Ctrl+V"),
            Row("De&lete","delete","Del"), None, Row("Select &All","select")]
    return {
        "file":[Row("&New","new"),Row("&Open...","open"),Row("&Save","save"),
                Row("Save &As...","save_as"),None,Row("Page Se&tup...","setup"),
                Row("&Print","print"),None,Row("E&xit","close")],
        "edit":edit + [Row("Time/&Date","time","F5"), None, Row("&Word Wrap","wrap",mark=wrap),
                       Row("Set &Font...","font")],
        "context":edit,
        "search":[Row("&Find...","find"), Row("Find &Next","next","F3")],
        "help":[Row("&Help Topics","topics"),None,Row("&About Notepad","about")],
        "icon":[Row("&Restore","maximize" if large else None),Row("&Move"),Row("&Size"),
                Row("Mi&nimize","minimize"), Row("Ma&ximize",None if large else "maximize"),
                None, Row("&Close","close","Alt+F4")],
    }[key]


def metrics(adjustment):
    return adjustment.get_value(), adjustment.get_upper(), adjustment.get_page_size()


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Untitled - Notepad", decorated=False)
        self.set_default_size(480,321)
        self.add_css_class("notepad")
        self.wrap = self.large = False
        self.pressed = self.hover = self.popup = self.drag = None
        self.check_id = self.repeat = 0
        root = Gtk.Overlay()
        self.set_child(root)
        self.area = Gtk.DrawingArea(content_width=260,content_height=252)
        root.set_child(self.area)
        self.area.set_draw_func(self.paint)
        self.area.connect("resize", self.resized)
        self.editor = Gtk.TextView(left_margin=1,top_margin=1, right_margin=1)
        self.editor.add_css_class("paper")
        self.buffer = self.editor.get_buffer()
        self.buffer.set_enable_undo(True)
        self.scroll = Gtk.ScrolledWindow(overlay_scrolling=False)
        self.scroll.set_margin_start(6)
        self.scroll.set_margin_end(22)
        self.scroll.set_margin_top(44)
        self.scroll.set_child(self.editor)
        root.add_overlay(self.scroll)
        self.adjust = {"v":self.scroll.get_vadjustment(), "h":self.scroll.get_hadjustment()}
        for adj in self.adjust.values():
            for event in ("changed","value-changed"):
                adj.connect(event,lambda *_: self.area.queue_draw())
        self.set_wrap(False)

        # A second layer lets the menus cover the actual text without moving it.
        self.sheet = Gtk.DrawingArea(visible=False)
        self.sheet.set_draw_func(self.paint_menu)
        root.add_overlay(self.sheet)
        for canvas in (self.sheet,self.area):
            click = Gtk.GestureClick(button=0)
            click.connect("pressed",self.press)
            click.connect("released",self.release)
            canvas.add_controller(click)
            motion = Gtk.EventControllerMotion()
            motion.connect("motion",self.motion)
            motion.connect("leave",self.leave)
            canvas.add_controller(motion)
        context = Gtk.GestureClick(button=3,propagation_phase=Gtk.PropagationPhase.CAPTURE)
        context.connect("pressed",self.context)
        self.editor.add_controller(context)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed",self.key)
        self.add_controller(keys)
        self.connect("notify::is-active",self.active)
        self.connect("notify::title",lambda *_: self.area.queue_draw())
        self.editor.grab_focus()

    def set_wrap(self,enabled):
        self.wrap = enabled
        self.scroll.set_margin_bottom(6 if enabled else 22)
        self.scroll.set_policy(Gtk.PolicyType.NEVER if enabled else Gtk.PolicyType.EXTERNAL,
                               Gtk.PolicyType.EXTERNAL)
        self.editor.set_wrap_mode(Gtk.WrapMode.WORD_CHAR if enabled else Gtk.WrapMode.NONE)
        self.area.queue_draw()

    def active(self,*_):
        if not self.is_active():
            self.drop_menu()
            self.stop_press()
        self.area.queue_draw()

    def client(self):
        try:
            return next((c for c in system.hypr("clients") if c["pid"]==os.getpid()
                         and c["class"]==APP_ID and c["title"]==self.get_title()),None)
        except (OSError,ValueError,subprocess.SubprocessError):
            return None

    def resized(self,*_):
        self.drop_menu()
        if not self.check_id:
            self.check_id = GLib.timeout_add(110,self.update_state)

    def update_state(self):
        self.check_id = 0
        client = self.client()
        self.large = bool(client.get("fullscreen")) if client else self.is_maximized()
        self.area.queue_draw()

    def window_action(self,key):
        c = self.client()
        if c:
            op = "restore" if key=="maximize" and c.get("fullscreen") else key
            system.window_action(c["address"],op)
        elif key=="minimize":
            self.minimize()
        elif self.is_maximized():
            self.unmaximize()
        else:
            self.maximize()
        self.resized()

    def layout(self):
        return face.layout(self.area.get_width(),self.area.get_height(),self.wrap,
                           metrics(self.adjust["h"]),metrics(self.adjust["v"]))

    def paint(self,area,cr,w,h):
        face.draw(cr,w,h,self.get_title(),self.is_active(),self.large,
                  self.popup.key if self.popup else self.pressed,self.hover,self.wrap,
                  metrics(self.adjust["h"]),metrics(self.adjust["v"]))

    def paint_menu(self,area,cr,w,h):
        if self.popup:
            self.popup.draw(cr)

    def disabled(self):
        off = set()
        if not self.buffer.get_can_undo():
            off.add("undo")
        if not self.buffer.get_has_selection():
            off.update(("cut","copy","delete"))
        if not self.buffer.get_char_count():
            off.add("select")
        if not self.get_clipboard().get_formats().contain_gtype(str):
            off.add("paste")
        return off

    def show_menu(self,key,at=None,keyboard=False):
        x,y,w,h = self.layout().get(key,(10,22,0,20))
        left,top = at or (x,y+h)
        self.popup = Popup(self,key,menu_rows(key,self.wrap,self.large),left,top)
        if keyboard:
            self.popup.move(1)
        self.sheet.set_visible(True)
        self.sheet.queue_draw()
        self.area.queue_draw()

    def drop_menu(self):
        self.popup = None
        self.sheet.set_visible(False)
        self.area.queue_draw()

    def context(self,gesture,n,x,y):
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        self.show_menu("context",(int(x+6),int(y+44)))

    def hit(self,x,y):
        return next((name for name,box in self.layout().items() if contains(box,x,y)),None)

    def key(self,controller,val,code,state):
        name = Gdk.keyval_name(val) or ""
        ctrl = state & Gdk.ModifierType.CONTROL_MASK
        shift = state & Gdk.ModifierType.SHIFT_MASK
        alt = state & Gdk.ModifierType.ALT_MASK
        if self.popup:
            key = self.popup.key
            if name in ("Right","Left") and key in face.MENUS:
                i = face.MENUS.index(key) + (1 if name=="Right" else -1)
                self.show_menu(face.MENUS[i%4],keyboard=True)
            elif alt and name.lower() in ALT:
                self.show_menu(ALT[name.lower()],keyboard=True)
            elif name in ("F10","Alt_L","Alt_R"):
                self.drop_menu()
            else:
                self.popup.keypress(self,name)
                if not self.popup:
                    self.drop_menu()
                self.sheet.queue_draw()
            return True
        if ctrl and shift:
            key = {"s":"save_as","z":"redo"}.get(name.lower())
        elif ctrl:
            key = CTRL.get(name.lower())
        elif alt:
            key = ALT.get(name.lower())
        else:
            key = PLAIN.get(name)
        if key is None:
            return False
        if key in (*face.MENUS,"icon","context"):
            self.show_menu(key,keyboard=True)
        else:
            self.action(key)
        return True

    def press(self,gesture,count,x,y):
        x,y = int(x),int(y)
        key = self.hit(x,y)
        self.stop_press()
        if self.popup:
            picked = self.popup.track(self,x,y)
            if picked:
                picked.pick(self)
                if not self.popup:
                    self.drop_menu()
                return
            old = self.popup.key
            self.drop_menu()
            if key==old or key not in face.MENUS:
                return
        if gesture.get_current_button()==3 and key in ("title","icon"):
            return self.show_menu("icon",(x,y))
        if gesture.get_current_button()!=1:
            return
        if key in (*face.MENUS,"icon"):
            self.show_menu(key)
        elif key=="title":
            if count==2:
                self.window_action("maximize")
            elif not self.large:
                self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,gesture.get_current_event_time())
        elif (key=="grip" or (x>self.get_width()-6 and y>self.get_height()-6)) and not self.large:
            self.get_surface().begin_resize(Gdk.SurfaceEdge.SOUTH_EAST,gesture.get_current_event_device(),
                                            1,x,y,gesture.get_current_event_time())
        elif key in ("minimize","maximize","close"):
            self.pressed = key
        elif key and key[:1] in self.adjust and key[1:] in ("next","prev","track","thumb"):
            axis, op = key[:1], key[1:]
            pos = y if axis=="v" else x
            index = 1 if axis=="v" else 0
            cells = self.layout()
            thumb = cells[axis+"thumb"]
            if thumb[2] == 0:
                return
            adj = self.adjust[axis]
            self.pressed = key
            if op=="thumb":
                travel = cells[axis+"track"][index+2]-thumb[index+2]
                self.drag = axis,pos,adj.get_value(),(adj.get_upper()-adj.get_page_size())/max(1,travel)
            else:
                step = 15 if axis=="v" else 8
                if op=="track":
                    step = (1 if pos>thumb[index] else -1)*adj.get_page_size()
                elif op=="prev":
                    step = -step
                adj.set_value(adj.get_value()+step)
                def repeat():
                    adj.set_value(adj.get_value()+step)
                    return True
                if op!="track":
                    self.repeat = GLib.timeout_add(115,repeat)
        self.area.queue_draw()

    def stop_press(self):
        if self.repeat:
            GLib.source_remove(self.repeat)
            self.repeat = 0
        self.drag = self.pressed = None

    def release(self, gesture, count, x, y):
        pressed = self.pressed
        self.stop_press()
        self.area.queue_draw()
        if pressed in ("minimize","maximize","close") and self.hit(x,y)==pressed:
            self.action(pressed)

    def leave(self,*_):
        self.hover = None
        self.area.queue_draw()

    def motion(self,controller,x,y):
        key = self.hit(x,y)
        if self.drag:
            axis,start,value,factor = self.drag
            self.adjust[axis].set_value(value+((y if axis=="v" else x)-start)*factor)
        elif self.popup:
            if key in face.MENUS and self.popup.key in face.MENUS and key!=self.popup.key:
                self.show_menu(key)
            else:
                self.popup.track(self,x,y)
                self.sheet.queue_draw()
        elif key!=self.hover:
            self.hover = key
            self.area.set_cursor_from_name("se-resize" if key=="grip" else "default")
            self.area.queue_draw()
