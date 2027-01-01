#!/usr/bin/env python3
"""Native Windows Memphis Mouse Properties for the Vapor98 SE theme."""
from dataclasses import replace
import os
import sys
import time

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ["GTK_THEME"] = "Adwaita"

import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
from gi.repository import Gdk, GLib, Gtk

import bar_system
from display_controls import contains
import mouse_face as ui
import mouse_model as model
import mouse_pointers as pointers

APP_ID = bar_system.MOUSE_ID


def clamp(index, count):
    return min(max(0,index),count-1)


class Mouse(Gtk.ApplicationWindow):
    def __init__(self, app, settings):
        super().__init__(application=app, title="Mouse Properties",
                         decorated=False, resizable=False,
                         default_width=ui.WIDTH, default_height=ui.HEIGHT)
        self.settings = self.saved = settings
        self.schemes = pointers.catalog()
        if settings.scheme not in self.schemes:
            self.schemes[settings.scheme] = pointers.Scheme(settings.scheme)
        self.roles = self.schemes[settings.scheme].roles
        self.pressed = self.drag = self.dialog = self.last = self.resume = None
        self.jack = self.menu = False
        self.selected = self.top = self.tab = self.first = self.index = 0
        self.focused = "left" if settings.left else "right"
        self.paper = Gtk.DrawingArea(content_width=ui.WIDTH, content_height=ui.HEIGHT,
                                     focusable=True)
        self.paper.set_draw_func(lambda _,cr,*args: ui.draw(cr,self))
        self.set_child(self.paper)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed",self.press)
        click.connect("released",self.release)
        self.paper.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion",self.motion)
        self.paper.add_controller(motion)
        axes = Gtk.EventControllerScrollFlags.VERTICAL | Gtk.EventControllerScrollFlags.DISCRETE
        wheel = Gtk.EventControllerScroll.new(axes)
        wheel.connect("scroll",self.scroll)
        self.paper.add_controller(wheel)
        self.trails = ui.MouseTrails(self.paper,lambda: self.settings)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed",self.key)
        self.add_controller(keys)
        self.connect("notify::is-active",self.activation)

    def activation(self,*args):
        self.menu = False
        self.pressed = self.drag = None
        self.redraw()

    def redraw(self):
        self.paper.queue_draw()

    def modified(self):
        return self.roles != self.schemes[self.settings.scheme].roles

    def disabled(self,key):
        if key=="apply":
            return self.settings==self.saved and not self.modified()
        if key=="length":
            return not self.settings.trail
        if key=="default":
            return self.roles[self.selected] == pointers.ROLES[self.selected]
        if key=="delete":
            return self.settings.scheme in (pointers.CLASSIC,pointers.SYSTEM,self.saved.scheme)
        if key in ("save","browse"):
            return self.settings.scheme==pointers.SYSTEM
        return False

    def update(self,**changes):
        self.settings = replace(self.settings,**changes)
        if "click" in changes:
            self.last = None
        if "trail" in changes and not self.settings.trail:
            self.trails.clear()
        self.redraw()

    def set_tab(self,index):
        self.tab = index%3
        self.focused = ("left" if self.settings.left else "right","scheme","speed")[self.tab]
        self.menu = False
        self.drag = self.pressed = self.last = None
        self.redraw()

    def test(self,stamp,x,y):
        # Use the pending delay so the sample responds before Apply.
        if self.last:
            start,a,b = self.last
            if ((stamp-start)&0xffffffff) <= self.settings.click and max(abs(x-a),abs(y-b))<=5:
                self.jack = not self.jack
                self.last = None
                self.redraw()
                return
        self.last = stamp,x,y

    def select(self,i):
        self.selected = clamp(i,len(self.roles))
        self.top = min(max(self.top,self.selected-ui.VISIBLE+1),self.selected)
        self.redraw()

    def show_scheme(self,i):
        self.index = clamp(i,len(self.schemes))
        self.first = min(max(self.first,self.index-ui.SCHEME_ROWS+1),self.index)
        self.redraw()

    def choose(self,name):
        self.menu = False
        self.roles = self.schemes[name].roles
        self.update(scheme=name)

    def set_role(self,role):
        i = self.selected
        self.roles = self.roles[:i]+(role,)+self.roles[i+1:]
        self.redraw()

    def confirm(self):
        if self.dialog=="browse":
            self.set_role(pointers.ROLES[self.choice])
        elif self.dialog=="save":
            key = pointers.save(self.label,self.roles)
            self.schemes = pointers.catalog()
            self.choose(key)
        elif self.dialog=="delete":
            pointers.remove(self.settings.scheme)
            self.schemes = pointers.catalog()
            self.choose(pointers.CLASSIC)
        self.dialog = None
        if self.resume:
            key,self.resume = self.resume,None
            self.action(key)

    def action(self,key):
        if not key or self.disabled(key):
            return
        try:
            if key=="cancel" or key=="close":
                self.close()
                return
            if key in ("apply","ok"):
                if self.modified():
                    self.resume = key
                    self.action("save")
                    return
                if self.settings != self.saved:
                    model.apply(self.settings)
                    self.saved = self.settings
                if key=="ok":
                    self.close()
                    return
            elif key in ("right","left"):
                self.focused = key
                self.update(left=key=="left")
            elif key=="trail":
                self.update(trail=not self.settings.trail)
            elif key=="scheme":
                self.menu = not self.menu
                self.show_scheme(list(self.schemes).index(self.settings.scheme))
            elif key=="default":
                self.set_role(pointers.ROLES[self.selected])
            elif key in ("help","browse","save","delete"):
                self.dialog = key
                self.label = ""
                self.choice = pointers.ROLES.index(self.roles[self.selected])
            elif key in ("dismiss","back"):
                self.dialog = self.resume = None
            elif key=="confirm":
                self.confirm()
        except model.ERROR as exc:
            Gtk.AlertDialog(message="Mouse Properties",detail=str(exc)).show(self)
        self.redraw()

    def menu_row(self,x,y):
        row = int((y-107)//16)
        if 34<=x<280 and 0<=row<min(ui.SCHEME_ROWS,len(self.schemes)-self.first):
            return self.first+row
        return None

    def target(self,x,y):
        if self.dialog:
            return ui.sheet.hit(ui.DIALOG_KEYS,x,y)
        return ui.sheet.hit(ui.SHEET,x,y) or ui.sheet.hit(ui.PAGES[self.tab],x,y)

    def press(self,gesture,count,x,y):
        if self.menu:
            row = self.menu_row(x,y)
            self.menu = False
            if row is not None:
                self.choose(list(self.schemes)[row])
            self.redraw()
            return
        if self.dialog=="browse" and contains(ui.BROWSE,x,y):
            self.choice = clamp(int((x-53)//59),5) + 5*clamp(int((y-157)//37),3)
            if count==2:
                self.action("confirm")
            self.redraw()
            return
        key = self.target(x,y)
        if key!="test":
            self.last = None
        if not key or self.disabled(key):
            return
        if key=="drag":
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,
                                          gesture.get_current_event_time())
            return
        if key=="test":
            self.test(gesture.get_current_event_time() if gesture else int(time.monotonic()*1000),x,y)
            return
        if key in ("Buttons","Pointers","Motion"):
            self.set_tab(("Buttons","Pointers","Motion").index(key))
            return
        if key in ("list","up","down","scroll"):
            self.focused = "list"
            if key=="list":
                self.select(self.top+int((y-157)//34))
                if count==2:
                    self.action("browse")
            elif key=="scroll" and ui.thumb(self.top)<=y<ui.thumb(self.top)+69:
                self.drag = y-ui.thumb(self.top)
                self.pressed = "scroll"
            else:
                delta = {"up":-1,"down":1,"scroll": -ui.VISIBLE if y<ui.thumb(self.top) else ui.VISIBLE}
                self.scroll_list(delta[key])
            return
        if not self.dialog and key not in ("close","help"):
            self.focused = key
        if key=="scheme":
            self.action("scheme")
            return
        self.pressed = key
        if key in ui.SLIDERS:
            self.move_slider(key,x)
        self.redraw()

    def release(self,gesture,count,x,y):
        key,self.pressed,self.drag = self.pressed,None,None
        if key and key==self.target(x,y):
            self.action(key)
        self.redraw()

    def move_slider(self,key,x):
        left,right,_ = ui.SLIDERS[key]
        values = model.STEPS[key]
        i = round((x-left)*(len(values)-1)/(right-left))
        self.update(**{key:values[clamp(i,len(values))]})

    def motion(self,controller,x,y):
        if self.pressed in ui.SLIDERS:
            self.move_slider(self.pressed,x)
        elif self.pressed=="scroll":
            n = len(self.roles)-ui.VISIBLE
            self.top = clamp(round((y-173-self.drag)*n/103),n+1)
            self.redraw()
        elif self.menu and (row := self.menu_row(x,y)) is not None:
            self.show_scheme(row)

    def scroll_list(self,delta):
        self.top = clamp(self.top+delta,len(self.roles)-ui.VISIBLE+1)
        self.redraw()

    def scroll(self,controller,dx,dy):
        delta = 1 if dy>0 else -1
        if self.dialog:
            return True
        if self.menu:
            self.show_scheme(self.index+delta)
        elif self.tab==1:
            self.scroll_list(delta)
        elif self.focused in ui.SLIDERS:
            self.step(self.focused,-delta)
        return True

    def step(self,key,delta):
        values = model.STEPS[key]
        i = clamp(model.position(self.settings,key)+delta,len(values))
        self.update(**{key:values[i]})

    def focus_next(self,delta):
        pages = (("left" if self.settings.left else "right","click"),
                 ("scheme","save","delete","list","default","browse"),
                 ("speed","trail","length"))
        order = [key for key in ("tabs",*pages[self.tab],*ui.sheet.FOOT) if not self.disabled(key)]
        i = order.index(self.focused) if self.focused in order else 0
        self.focused = order[(i+delta)%len(order)]

    def key(self,controller,val,code,state):
        key = Gdk.keyval_name(val)
        char = chr(Gdk.keyval_to_unicode(val))
        shift = bool(state&Gdk.ModifierType.SHIFT_MASK)
        ctrl = bool(state&Gdk.ModifierType.CONTROL_MASK)
        alt = bool(state&Gdk.ModifierType.ALT_MASK)
        delta = {"Left":-1,"Right":1,"Up":-1,"Down":1,"Home":-10000,"End":10000,
                 "Page_Up":-ui.VISIBLE,"Page_Down":ui.VISIBLE}.get(key,0)
        enter = key in ("Return","KP_Enter")
        focus = self.focused
        if self.dialog:
            if key=="Escape":
                self.action("back")
            elif enter:
                self.action("confirm")
            elif self.dialog=="save":
                if key=="BackSpace":
                    self.label = self.label[:-1]
                elif char.isprintable() and len(self.label)<32 and ui.font.width(self.label+char)<290:
                    self.label += char
            elif self.dialog=="browse" and delta:
                self.choice = clamp(self.choice+delta*(5 if key in ("Up","Down") else 1),
                                    len(self.roles))
        elif self.menu:
            if key=="Escape":
                self.menu = False
            elif delta:
                self.show_scheme(self.index+delta)
            elif enter or key in ("space","F4"):
                self.choose(list(self.schemes)[self.index])
        elif key=="Escape":
            self.close()
        elif key=="F1":
            self.action("help")
        elif key in ("Tab","ISO_Left_Tab"):
            if ctrl:
                self.set_tab(self.tab+(-1 if shift else 1))
            else:
                self.focus_next(-1 if shift else 1)
        elif alt:
            options = ({"r":"right","l":"left"},{"b":"browse","u":"default","d":"delete"},
                       {"s":"trail"})
            self.action(options[self.tab].get(char.lower(),"apply" if char.lower()=="a" else None))
        elif enter:
            self.action("browse" if focus=="list" else focus if focus in
                        (*ui.sheet.FOOT,*ui.POINTER_BUTTONS) else "ok")
        elif key=="space" or key=="F4" and focus=="scheme":
            self.action(focus)
        elif delta:
            if focus=="tabs":
                self.set_tab(self.tab+delta)
                self.focused = "tabs"
            elif focus in ("left","right"):
                self.action("left" if delta>0 else "right")
            elif focus=="scheme":
                items = list(self.schemes)
                self.choose(items[clamp(items.index(self.settings.scheme)+delta,len(items))])
            elif focus=="list":
                self.select(self.selected+delta)
            elif focus in ui.SLIDERS and not self.disabled(focus):
                self.step(focus,delta)
        self.redraw()
        return True


def launch(app):
    window = next((w for w in app.get_windows() if isinstance(w,Mouse)),None)
    existing = window is not None
    if window is None:
        try:
            settings = model.load()
        except model.ERROR as exc:
            print(f"Mouse Properties: {exc}",file=sys.stderr)
            app.hold()
            alert = Gtk.AlertDialog(message="Mouse Properties",detail=str(exc))
            alert.choose(None,None,lambda *_: app.release())
            return
        window = Mouse(app,settings)
    window.present()
    if existing:
        GLib.idle_add(bar_system.recall_applet,APP_ID)


if __name__=="__main__":
    app = Gtk.Application(application_id=APP_ID)
    app.connect("activate",launch)
    raise SystemExit(app.run(sys.argv))
