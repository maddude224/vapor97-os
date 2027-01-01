#!/usr/bin/env python3
"""Windows Memphis multi-monitor settings for Omarchy and Hyprland."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

import monitor_model as model
import monitor_service as service


def identify(rows,standalone=False):
    args = [sys.executable,"-B",str(Path(__file__).with_name("monitor_identify.py")),
            json.dumps([r["name"] for r in rows])]
    if standalone:
        os.execv(sys.executable,args)
    else:
        subprocess.Popen(args)


if __name__=="__main__" and sys.argv[1:]==["--identify"]:
    identify(service.live(),True)

os.environ.setdefault("GSK_RENDERER","cairo")
os.environ["GTK_THEME"] = "Adwaita"
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
from gi.repository import Gtk,Gdk,Gio,GLib

import bar_system
import monitor_face as face
from display_controls import contains

APP_ID = bar_system.MONITORS_ID
ORIENTATIONS = ("Landscape","Portrait (left)","Landscape (flipped)","Portrait (right)",
                "Reflected","Reflected (left)","Reflected (inverted)","Reflected (right)")
HELP = ("Select a numbered screen and drag it to match your desk. Click Identify to see the "
        "numbers. Use Advanced to duplicate, rotate, scale or disconnect a monitor. "
        "Click Apply to test the layout for 15 seconds.")


class Monitors(Gtk.ApplicationWindow):
    def __init__(self,app,backend=service):
        super().__init__(application=app,title="Multiple Monitors",decorated=False,
                         resizable=False,default_width=404,default_height=448)
        self.backend = backend
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.rows,self.saved,self.targets,self.fields = [],[],[],{}
        self.busy = self.notice = ""
        self.popup = self.dialog = self.pressed = self.drag = self.thumb = None
        self.index = self.first = self.hover = self.tab = self.timer = self.seconds = 0
        self.focused = "tabs"
        self.close_after = self.closed = False
        self.zoom = 1.
        self.area = Gtk.DrawingArea(content_width=404,content_height=448,focusable=True)
        self.set_child(self.area)
        self.area.set_draw_func(lambda _,cr,*a: face.paint(self,cr))
        clicks = Gtk.GestureClick(button=1)
        clicks.connect("pressed",self.press)
        clicks.connect("released",self.release)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion",self.motion)
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL |
                                              Gtk.EventControllerScrollFlags.DISCRETE)
        wheel.connect("scroll",self.scroll)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed",self.key)
        for controller in (clicks,motion,wheel,keys):
            self.area.add_controller(controller)
        self.connect("notify::is-active",self.activation)
        self.connect("close-request",self.shutdown)
        self.outputs = Gdk.Display.get_default().get_monitors()
        self.changed = self.outputs.connect("items-changed",self.hotplug)
        self.reload_id = 0
        self.refresh()

    @property
    def row(self):
        return self.rows[self.index] if self.rows else None

    def activation(self,*_):
        self.pressed = self.drag = self.thumb = self.popup = None
        self.redraw()

    def redraw(self):
        self.area.queue_draw()

    def hotplug(self,*_):
        if self.reload_id:
            GLib.source_remove(self.reload_id)
        self.reload_id = GLib.timeout_add(850,self.reload)

    def reload(self):
        self.reload_id = 0
        if not (self.busy or self.dialog or self.closed):
            self.refresh()
        return False

    def shutdown(self,*_):
        if self.busy:
            return True
        if self.dialog=="keep":
            self.close_after = True
            self.respond(False)
            return True
        self.closed = True
        for timer in (self.timer,self.reload_id):
            if timer:
                GLib.source_remove(timer)
        self.outputs.disconnect(self.changed)
        self.pool.shutdown(wait=False,cancel_futures=True)
        return False

    def dirty(self):
        if not self.rows or self.rows==self.saved:
            return False
        try:
            return model.config(self.rows)!=model.config(self.saved)
        except ValueError:
            return True

    def can_detach(self):
        return (not any(r["mirror"]==self.row["name"] for r in self.rows) and
                any(r!=self.row and not r["disabled"] and not r["mirror"] for r in self.rows))

    def items(self,key):
        r = self.row
        if not r:
            return [],0
        if key=="display":
            values = []
            for i,x in enumerate(self.rows):
                label = x.get("description") or x.get("model") or "Plug and Play Monitor"
                values.append((f'{i+1}. {label} on {x["name"]}',i))
            return values,self.index
        if key=="area":
            areas = sorted(model.resolutions(r),key=lambda value:tuple(map(int,value.split("x"))))
            values = [(v.replace("x"," by ")+" pixels",v) for v in areas]
            current = model.resolution(r)
        elif key=="rate":
            values = [(f"{v:g} Hz",v) for v in sorted(model.rates(r))]
            current = r["refresh"]
        elif key=="scale":
            values = [(f"{v*100:.2f}".rstrip("0").rstrip(".")+"%",v) for v in model.scales(r)]
            current = r["scale"]
        elif key=="transform":
            values = [(label,i) for i,label in enumerate(ORIENTATIONS)]
            current = r["transform"]
        elif key=="output":
            values = [("Extend the desktop to this monitor","extend")]
            if self.can_detach():
                values.extend((f'Duplicate monitor {i} ({source["name"]})',source["name"])
                              for i,source in enumerate(self.rows,1)
                              if source!=r and not source["disabled"] and not source["mirror"])
                values.append(("Disconnect this monitor","off"))
            current = "off" if r["disabled"] else r["mirror"] or "extend"
        else:
            return [],0
        return values,next((i for i,(_,v) in enumerate(values) if v==current),0)

    def summary(self):
        r = self.row
        if not r or r["disabled"]:
            return "This monitor is disconnected."
        if r["mirror"]:
            return "Duplicates "+r["mirror"]+"."
        return f'{r["name"]}    {r["refresh"]:g} Hz    {r["scale"]*100:g}%    ({r["x"]}, {r["y"]})'

    def notify_user(self,kind,text):
        self.activation()
        self.dialog,self.notice = kind,text
        self.focused = "no" if kind in ("keep","recovery") else "dismiss-ok"

    def edit(self,fn,*args,**kwargs):
        try:
            fn(self.rows,self.row["name"],*args,**kwargs)
        except ValueError as exc:
            self.notify_user("error",str(exc))
        self.redraw()

    def choose(self,key,n):
        items,_ = self.items(key)
        self.popup = None
        if 0<=n<len(items):
            value = items[n][1]
            if key=="display":
                self.index = value
            elif key=="output":
                self.edit(model.set_output,value)
            else:
                self.edit(model.set_mode,**{"resolution" if key=="area" else key:value})
        self.redraw()

    def job(self,label,method,done,*args):
        self.busy = label
        self.activation()
        def finish(future):
            self.busy = ""
            try:
                value = future.result()
            except Exception as exc:
                self.close_after = False
                self.notify_user("error",str(exc))
            else:
                done(value)
            self.redraw()
            return False
        self.pool.submit(method,*args).add_done_callback(lambda f: GLib.idle_add(finish,f))

    def refresh(self):
        self.close_after = False
        if self.backend.PENDING.exists():
            self.notify_user("recovery","An earlier monitor test did not finish. Restore the previous layout now?")
        else:
            self.job("Detecting monitors...",self.backend.live,self.loaded)

    def loaded(self,rows):
        name = self.row["name"] if self.row else ""
        self.rows,self.saved = rows,deepcopy(rows)
        self.index = next((i for i,r in enumerate(rows) if r["name"]==name),
                          next((i for i,r in enumerate(rows) if r["focused"]),0))
        self.focused = "tabs"
        if self.close_after:
            self.close()

    def previewed(self,result):
        self.seconds = result["timeout"]
        self.deadline = time.monotonic()+self.seconds
        self.notify_user("keep","Your desktop has been reconfigured. Do you want to keep these display settings?")
        self.timer = GLib.timeout_add(200,self.countdown)

    def countdown(self):
        self.seconds = max(0,math.ceil(self.deadline-time.monotonic()))
        if not self.seconds:
            self.timer = 0
            self.respond(False)
            return False
        self.redraw()
        return True

    def respond(self,accept):
        kind,self.dialog = self.dialog,None
        self.focused = "tabs"
        if kind=="keep":
            if self.timer:
                GLib.source_remove(self.timer)
                self.timer = 0
            if accept and time.monotonic()<self.deadline:
                self.job("Saving display settings...",self.backend.keep,self.loaded,self.rows)
            else:
                self.job("Restoring display settings...",self.backend.revert,self.loaded)
        elif kind=="recovery":
            if accept:
                self.job("Restoring display settings...",self.backend.revert,self.loaded)
            else:
                self.close()
        self.redraw()

    def action(self,key):
        if self.busy:
            return
        if self.dialog:
            self.respond(key=="yes")
        elif key in ("cancel","close"):
            self.close()
        elif key=="help":
            self.notify_user("help",HELP)
        elif key=="refresh":
            self.refresh()
        elif key=="identify":
            identify(self.rows)
        elif key=="advanced":
            self.tab,self.focused = 1,"tabs"
        elif key=="extend":
            self.edit(model.set_output,"extend" if self.row["disabled"] or self.row["mirror"] else "off")
        elif key in ("apply","ok"):
            if self.dirty():
                self.close_after = key=="ok"
                self.job("Testing display settings...",self.backend.preview,self.previewed,self.saved,self.rows)
            elif key=="ok":
                self.close()
        elif key in self.fields:
            self.popup = key
            self.hover = self.items(key)[1]
            self.shift(0)
        self.redraw()

    def shift(self,step):
        count = len(self.items(self.popup)[0])
        self.hover = max(0,min(count-1,self.hover+step))
        self.first = max(0,min(count-face.VISIBLE,max(self.hover-face.VISIBLE+1,min(self.first,self.hover))))
        self.redraw()

    def hit(self,x,y):
        return next((key for box,key in self.targets if contains(box,x,y)),None)

    def slide(self,x):
        self.choose("area",round(max(0,min(1,(x-255)/75))*(len(self.items("area")[0])-1)))

    def press(self,gesture,count,x,y):
        if self.busy:
            return
        key = self.hit(x,y)
        if self.popup:
            if key and key[0]=="item":
                self.choose(self.popup,key[1])
            elif key and key[0]=="scroll":
                if key[1]=="drag":
                    self.thumb = y,self.first
                else:
                    self.shift({"up":-1,"down":1,"prev":-face.VISIBLE,"next":face.VISIBLE}[key[1]])
            else:
                self.popup = None
            self.redraw()
            return
        if key=="drag":
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,gesture.get_current_event_time())
        elif key and isinstance(key,tuple):
            if key[0]=="tab":
                self.tab,self.focused = key[1],"tabs"
            elif key[0]=="monitor":
                self.index = next(i for i,r in enumerate(self.rows) if r["name"]==key[1])
                self.focused = "display"
                if count==2:
                    self.action("advanced")
                elif not self.row["disabled"] and sum(not r["disabled"] and not r["mirror"] for r in self.rows)>1:
                    self.drag = key[1],x,y,0,0
        elif key:
            self.pressed = self.focused = key
            if key=="area" and not self.tab:
                self.slide(x)
        self.redraw()

    def release(self,gesture,count,x,y):
        pressed,self.pressed = self.pressed,None
        self.thumb = None
        if self.drag:
            _,a,b,_,_ = self.drag
            self.drag = None
            if abs(x-a)+abs(y-b)>3:
                self.edit(model.move,self.row["x"]+round((x-a)/self.zoom),
                          self.row["y"]+round((y-b)/self.zoom),round(12/self.zoom))
        elif pressed and pressed==self.hit(x,y) and (pressed!="area" or self.tab):
            self.action(pressed)
        self.redraw()

    def motion(self,controller,x,y):
        if self.drag:
            name,a,b,_,_ = self.drag
            self.drag = name,a,b,round(x-a),round(y-b)
        elif self.thumb:
            y0,first = self.thumb
            count = len(self.items(self.popup)[0])
            self.first = max(0,min(count-face.VISIBLE,first+round((y-y0)*self.ratio)))
            self.hover = self.first
        elif self.popup:
            key = self.hit(x,y)
            if key and key[0]=="item":
                self.hover = key[1]
        elif self.pressed=="area" and not self.tab:
            self.slide(x)
        self.redraw()

    def scroll(self,controller,dx,dy):
        if self.popup:
            self.shift(round(dy))
        return True

    def key(self,controller,code,hardware,state):
        if self.busy:
            return True
        key = Gdk.keyval_name(code)
        step = -1 if key in ("Left","Up","ISO_Left_Tab","Page_Up") else 1
        enter = key in ("Return","KP_Enter","space")
        if self.popup:
            if key in ("Escape","Tab","F4"):
                self.popup = None
            elif enter:
                self.choose(self.popup,self.hover)
            elif key in ("Down","Up","Page_Down","Page_Up"):
                self.shift(step*(face.VISIBLE if key.startswith("Page") else 1))
            elif key in ("Home","End"):
                self.shift(-10000 if key=="Home" else 10000)
        elif self.dialog:
            if key=="Escape" or enter:
                self.respond(enter and self.focused=="yes")
            elif key in ("Tab","Left","Right","ISO_Left_Tab") and self.dialog in ("keep","recovery"):
                self.focused = "yes" if self.focused=="no" else "no"
        elif key=="Escape":
            self.close()
        elif key in ("Tab","ISO_Left_Tab"):
            if state & Gdk.ModifierType.CONTROL_MASK:
                self.tab,self.focused = 1-self.tab,"tabs"
            else:
                order = ["tabs"]+[k for _,k in self.targets if isinstance(k,str) and k not in ("help","drag","close")]
                i = order.index(self.focused) if self.focused in order else 0
                self.focused = order[(i+step)%len(order)]
        elif key in ("F1","F5"):
            self.action("help" if key=="F1" else "refresh")
        elif key in ("Left","Right","Up","Down"):
            if self.focused=="tabs":
                self.tab = 1-self.tab
            elif self.focused in self.fields or self.focused=="area":
                self.choose(self.focused,self.items(self.focused)[1]+step)
        elif key=="F4" and self.focused in self.fields:
            self.action(self.focused)
        elif enter:
            self.action("ok" if self.focused=="tabs" or (self.focused=="area" and not self.tab) else self.focused)
        self.redraw()
        return True


def launch(app):
    win = app.get_active_window()
    if win is None:
        win = Monitors(app)
    else:
        bar_system.recall_applet(APP_ID)
    win.present()


if __name__=="__main__":
    app = Gtk.Application(application_id=APP_ID,flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
    app.connect("activate",launch)
    raise SystemExit(app.run(sys.argv))
