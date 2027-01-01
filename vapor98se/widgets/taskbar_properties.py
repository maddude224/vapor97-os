#!/usr/bin/env python3
"""Windows Memphis Taskbar Properties."""
from dataclasses import replace
import os
import sys

os.environ.setdefault("GSK_RENDERER","cairo")
os.environ["GTK_THEME"] = "Adwaita"
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
from gi.repository import Gdk, GLib, Gtk

import bar_options
import bar_programs
import bar_properties_face as ui
import bar_system
from keyboard_face import hit


class Properties(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Taskbar Properties", decorated=False,
                         resizable=False, default_width=ui.WIDTH, default_height=ui.HEIGHT)
        self.saved = self.settings = bar_options.load()
        self.tab, self.focused, self.pressed = 0, "on_top", None
        self.recent = False
        self.paper = Gtk.DrawingArea(content_width=ui.WIDTH, content_height=ui.HEIGHT,
                                     focusable=True)
        self.paper.set_draw_func(lambda _,cr,*args: ui.draw(cr,self))
        self.set_child(self.paper)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed",self.press)
        click.connect("released",self.release)
        self.paper.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed",self.key)
        self.add_controller(keys)
        self.connect("notify::is-active",self.activation)

    def activation(self,*args):
        if self.tab and self.is_active():
            self.recent = bar_programs.has_recent()
            if self.focused=="clear" and not self.recent:
                self.focused="add"
        self.paper.queue_draw()

    def enabled(self,key):
        if key=="apply":
            return self.settings!=self.saved
        if key=="clear":
            return self.recent
        return bool(key)

    def set_tab(self,i):
        self.tab = i
        self.focused = "add" if i else "on_top"
        if i:
            self.recent = bar_programs.has_recent()
        self.paper.queue_draw()

    def target(self,x,y):
        return hit(ui.HITS,x,y) or hit(ui.PAGES[self.tab],x,y)

    def press(self,gesture,n,x,y):
        key = self.target(x,y)
        if not self.enabled(key):
            return
        if key=="drag":
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,
                                          gesture.get_current_event_time())
            return
        if key in ("options","programs"):
            self.set_tab(int(key=="programs"))
            return
        self.pressed = key
        if key not in ("help","close"):
            self.focused = key
        self.paper.queue_draw()

    def release(self,gesture,n,x,y):
        key, self.pressed = self.pressed, None
        self.paper.queue_draw()
        if key and key==self.target(x,y):
            self.action(key)

    def action(self,key):
        if not self.enabled(key):
            return
        if key in ("cancel","close"):
            self.close()
            return
        if key=="help":
            text = ("Add shortcuts to Programs or use Advanced to rename and reorder them. "
                    "Clear hides recent documents in this menu and keeps your files."
                    if self.tab else
                    "Preview your changes here. Apply saves them. With Auto hide enabled, "
                    "move the pointer to the bottom edge to see the taskbar. "
                    "Ctrl+Esc opens Start even if another window covers the bar.")
            Gtk.AlertDialog(message="Windows Memphis",detail=text).show(self)
        elif key in ("ok","apply"):
            if self.settings!=self.saved:
                try:
                    self.saved = self.settings = bar_options.update(**{
                        k:getattr(self.settings,k) for k in ui.CHECKS
                        if getattr(self.settings,k)!=getattr(self.saved,k)})
                except (OSError,ValueError) as error:
                    Gtk.AlertDialog(message="Could not save taskbar options",
                                    detail=str(error)).show(self)
                    return
            if key=="ok":
                self.close()
                return
            self.focused="ok"
        elif key in ui.CHECKS:
            self.settings = replace(self.settings,**{key:not getattr(self.settings,key)})
            self.focused = key
        elif key in ui.TOOLS:
            self.focused = key
            bar_programs.invoke(self,key)
        self.paper.queue_draw()

    def key(self,controller,keyval,code,mods):
        key = Gdk.keyval_name(keyval) or ""
        if key=="Escape":
            self.close()
        elif key=="F1":
            self.action("help")
        elif (key in ("Tab","ISO_Left_Tab") and mods & Gdk.ModifierType.CONTROL_MASK
              or self.focused=="tabs" and key in ("Left","Right")):
            self.set_tab(1-self.tab)
            self.focused = "tabs"
        elif key in ("Tab","ISO_Left_Tab"):
            order = ["tabs"]+[k for k in (*ui.PAGES[self.tab],*ui.FOOT) if self.enabled(k)]
            step = -1 if mods & Gdk.ModifierType.SHIFT_MASK else 1
            self.focused = order[(order.index(self.focused)+step)%len(order)]
        elif key=="space":
            self.action(self.focused)
        elif key in ("Return","KP_Enter"):
            self.action(self.focused if self.focused in ui.FOOT or self.focused in ui.TOOLS else "ok")
        elif mods & Gdk.ModifierType.ALT_MASK and len(key)==1:
            for name,(_,label,m) in (ui.TOOLS if self.tab else ui.CHECKS).items():
                if label[m].lower()==key.lower():
                    self.action(name)
                    return True
            if key.lower()=="a":
                self.action("apply")
        else:
            return False
        self.paper.queue_draw()
        return True


def launch(app):
    window = next((w for w in app.get_windows() if isinstance(w,Properties)),None)
    if window:
        window.present()
        GLib.idle_add(bar_system.recall_applet,bar_system.TASKBAR_ID)
    else:
        Properties(app).present()


if __name__=="__main__":
    GLib.set_prgname(bar_system.TASKBAR_ID)
    app = Gtk.Application(application_id=bar_system.TASKBAR_ID)
    app.connect("activate", launch)
    sys.exit(app.run(sys.argv))
