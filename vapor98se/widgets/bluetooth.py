#!/usr/bin/env python3
"""Memphis Bluetooth Devices. All changes start with an explicit user action."""
import os
from pathlib import Path
import sys
import threading

os.environ.setdefault("GSK_RENDERER","cairo")
os.environ["GTK_THEME"] = "Adwaita"
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
from gi.repository import Gtk, Gdk, GLib, Gio

import bar_system
import bluetooth_model as bt
import bluetooth_face as face
import bluetooth_status as status
from display_controls import contains

APP_ID = bar_system.BLUETOOTH_ID
LABELS = {"connect":"Connecting...", "disconnect":"Disconnecting...", "pair":"Pairing...",
          "forget":"Removing device...", "scan":"Starting search...", "stop":"Stopping search...",
          "power-on":"Turning Bluetooth on...", "power-off":"Turning Bluetooth off..."}
ACTIONS = ("--devices","--adapter","--add","--on","--off")


class Bluetooth(Gtk.ApplicationWindow):
    def __init__(self,app,client_factory=bt.Client):
        super().__init__(application=app,title="Bluetooth Devices",decorated=False,resizable=False,
                         default_width=404,default_height=448)
        self.factory = client_factory
        self.tab = self.top = self.timer = 0
        self.entry = self.message = self.error = ""
        self.closed = self.search = self.trust_choice = False
        self.connect_choice = True
        self.pressed = self.drag = self.busy = self.dialog = self.request = None
        self.subject = self.selected = self.adapter_path = self.pending_flag = None
        self.route_stop = threading.Event()
        self.focused = "tabs"
        self.targets = []
        self.queue = []
        try:
            self.virtual = "VirtualBox" in Path("/sys/class/dmi/id/product_name").read_text()
        except OSError:
            self.virtual = False
        self.area = Gtk.DrawingArea(content_width=404,content_height=448,focusable=True)
        self.set_child(self.area)
        self.area.set_draw_func(lambda _,cr,*a: face.paint(self,cr))
        clicks = Gtk.GestureClick(button=1)
        clicks.connect("pressed", self.press)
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
        self.refresh()

    def refresh(self):
        if hasattr(self,"client"):
            self.client.close()
        self.message = ""
        self.client = self.factory(self.changed,self.finished,self.prompt)
        self.client.start()
        self.redraw()

    def activation(self,*_):
        self.pressed = self.drag = None
        self.redraw()

    def shutdown(self,*_):
        if not self.closed:
            self.closed = True
            self.stop_timer()
            self.client.close()
            self.route_stop.set()
            self.entry = ""
        return False

    def redraw(self):
        self.area.queue_draw()

    @property
    def adapter(self):
        return self.client.adapters.get(self.adapter_path)

    @property
    def device(self):
        return self.client.devices.get(self.selected)

    @property
    def scanning(self):
        return self.adapter_path in self.client.scanning

    def rows(self):
        if self.tab:
            return sorted(self.client.adapters.values(),key=lambda a:a.path)
        def include(d):
            saved = d.paired or d.trusted or d.connected or d.blocked
            return d.adapter==self.adapter_path and saved!=self.search
        return sorted(filter(include,self.client.devices.values()),key=lambda d:(d.name.casefold(),d.address))

    def changed(self):
        if self.closed:
            return
        if self.dialog in ("power-off","show") and (
                not self.adapter or self.adapter.address!=self.subject):
            self.set_dialog(None)
        if not self.adapter:
            self.search = False
            self.stop_timer()
            options = sorted(self.client.adapters.values(),key=lambda a:(not a.powered,a.path))
            self.adapter_path = options[0].path if options else None
        if not self.adapter or not self.adapter.powered:
            self.search = False
            self.stop_timer()
        if (self.subject and self.dialog not in ("power-off","show","request")
                and self.subject not in self.client.devices):
            self.set_dialog(None)
        if not self.tab and not self.dialog and not self.busy:
            rows = self.rows()
            if self.selected not in {d.path for d in rows}:
                self.selected = rows[0].path if rows and not self.search else None
        self.move(0)
        if self.pending_flag and self.client.status!="Checking Bluetooth...":
            flag,self.pending_flag = self.pending_flag,None
            self.open_page(flag)
        self.redraw()

    def open_page(self,flag):
        if self.busy or self.dialog:
            return
        if self.client.status=="Checking Bluetooth...":
            self.pending_flag = flag
            return
        if flag=="--devices" and self.search:
            return
        self.set_tab(int(flag in ("--adapter","--on","--off")))
        if flag=="--add":
            if self.adapter and self.adapter.powered:
                self.action("add")
            else:
                self.set_tab(1)
        elif flag in ("--on","--off") and self.adapter:
            self.action("power-"+flag[2:])

    def set_tab(self,tab):
        if self.busy or self.dialog:
            return
        if self.scanning:
            self.execute([("stop",self.adapter_path)])
        self.tab,self.top,self.search = tab,0,False
        self.selected,self.focused = None,"tabs"
        self.message = ""
        self.changed()

    def select(self,path):
        if self.tab:
            self.adapter_path,self.selected = path,None
        else:
            self.selected = path
        self.message = ""
        self.focused = "list"
        idx = next((i for i,row in enumerate(self.rows()) if row.path==path),0)
        self.top = max(0,min(idx,max(self.top,idx-face.ROWS+1)))
        self.redraw()

    def move(self,step):
        self.top = max(0,min(self.top+step,len(self.rows())-face.ROWS))
        self.redraw()

    def stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def timeout(self):
        if self.busy or self.dialog:
            return True
        self.timer = 0
        if self.scanning:
            self.action("stop")
        return False

    def execute(self,jobs):
        if not self.busy and jobs:
            self.queue = list(jobs)
            self.advance()

    def advance(self):
        action,path = self.busy = self.queue.pop(0)
        self.message = LABELS.get(action,"Updating Bluetooth settings...")
        if action in ("stop","power-off"):
            self.stop_timer()
        if action in ("disconnect","power-off","forget"):
            self.route_stop.set()
        self.redraw()
        self.client.run(action,path)

    @staticmethod
    def audio_device(d):
        return d.icon.startswith("audio") or d.icon=="multimedia-player"

    def sound(self,device):
        self.route_stop.set()
        self.route_stop = threading.Event()
        threading.Thread(target=status.route,args=(device.address,self.route_stop),
                         daemon=True,name="memphis-sound").start()

    def finished(self,action,path,error):
        if self.closed:
            return
        if action=="cancel":
            if error and self.busy:
                self.message = error
                self.redraw()
            return
        if (action,path)!=self.busy:
            return
        self.busy = None
        self.message = ""
        if error:
            self.queue.clear()
            self.error = error
            self.set_dialog("error")
        elif action=="scan":
            self.stop_timer()
            self.timer = GLib.timeout_add_seconds(45,self.timeout)
        elif action=="pair":
            self.tab,self.search,self.selected = 0,False,path
            self.focused = "list"
        elif action=="connect":
            device = self.client.devices.get(path)
            if device and self.audio_device(device):
                self.sound(device)
        if self.queue:
            self.advance()
        else:
            self.changed()
            if not self.dialog and not self.tab and self.selected and action in ("pair","connect","trust"):
                self.select(self.selected)
        self.redraw()

    def set_dialog(self,what,path=None):
        self.dialog,self.subject = what,path
        self.pressed = self.drag = None
        self.focused = {"info":"dismiss-ok","help":"accept","error":"accept","pair":"accept"}.get(
            what,"dismiss-cancel" if what else "list")
        self.redraw()

    def prompt(self,request):
        self.entry = ""
        self.request = request
        if request:
            self.set_dialog("request",request.path)
            if request.kind in ("pin","passkey"):
                self.focused = "accept"
        elif self.dialog=="request":
            self.set_dialog(None)

    def valid_entry(self):
        if self.request and self.request.kind in ("pin","passkey"):
            return bool(self.entry)
        return True

    def question(self):
        if self.request:
            ask = self.request
            prompt = {"confirm":f"Does the code {ask.code} match the code shown on the other device?",
                      "pin":"Type the PIN for this device.",
                      "passkey":"Type the passkey shown on the device.",
                      "authorize":"Allow this device to pair with your computer?",
                      "service":f"Allow this Bluetooth service? {ask.service}",
                      "display":f"Enter {ask.code} on the device and press Enter. Digits entered: {ask.entered}"}
            ok = None if ask.kind=="display" else "OK" if ask.kind in ("pin","passkey") else "Yes"
            return "Bluetooth Pairing",prompt[ask.kind],ok
        if self.dialog=="help":
            return ("Bluetooth Help","Choose Hardware to select an adapter and turn it on. Click Add, then put your device in pairing mode. Select its name and click Pair. Compare codes before accepting. Disconnect keeps the pairing. Remove deletes it.","OK")
        if self.dialog=="error":
            return "Bluetooth Devices",self.error,"OK"
        if self.dialog=="show":
            return ("Bluetooth Discovery","Allow nearby devices to find this computer for three minutes? You can stop discovery sooner from the Hardware tab.","Yes")
        if self.dialog=="power-off":
            which = "all Bluetooth adapters" if self.client.global_power else "this Bluetooth adapter"
            return ("Turn Off Bluetooth",f"Turn off {which}? This will disconnect Bluetooth devices, including any connected mouse or keyboard.","Yes")
        if self.dialog=="pair":
            return ("Add a Bluetooth Device","Check the name and address before pairing. A code may appear on both devices.","Pair")
        if self.dialog=="forget":
            return "Remove Bluetooth Device","Remove this device? To use it again, you will need to pair it again.","Remove"
        if self.dialog=="block":
            return "Block Bluetooth Device","Disconnect this device and prevent it from connecting again until you unblock it?","Block"
        return "Trust Bluetooth Device","Allow this device to reconnect without asking for permission each time?","Trust"

    def respond(self,yes):
        kind,path = self.dialog,self.subject
        if self.request:
            value = self.entry if self.request.kind in ("pin","passkey") else True
            if not yes or self.valid_entry():
                self.client.answer(self.request,value if yes else None)
            return
        self.set_dialog(None)
        if not yes or kind in ("help","error","info"):
            self.changed()
            return
        if kind=="pair":
            jobs = [("stop",self.adapter_path)] if self.scanning else []
            jobs.append(("pair",path))
            if self.trust_choice:
                jobs.append(("trust",path))
            if self.connect_choice:
                jobs.append(("connect",path))
            self.execute(jobs)
        elif kind in ("power-off","show"):
            self.execute([("power-off" if kind=="power-off" else "discoverable-on",self.adapter_path)])
        elif path:
            self.execute([(kind,path)])

    def action(self,key):
        if key in ("dismiss","dismiss-ok","dismiss-cancel","accept"):
            self.respond(key=="accept")
        elif key=="trust-choice":
            self.trust_choice = not self.trust_choice
        elif key=="connect-choice":
            self.connect_choice = not self.connect_choice
        elif key in ("close","close-button"):
            self.close()
        elif key=="cancel" and self.busy and self.busy[0]=="pair":
            self.queue.clear()
            self.client.run("cancel",self.busy[1])
        elif self.busy:
            return
        elif key in ("help","help-button"):
            self.set_dialog("help")
        elif key=="refresh":
            self.refresh()
        elif key=="back":
            self.set_tab(0)
        elif key in ("add","scan","stop") and self.adapter and self.adapter.powered:
            if not self.search:
                self.search,self.top,self.selected = True,0,None
            self.focused = "list"
            self.execute([("stop" if key=="stop" else "scan",self.adapter_path)])
        elif key in ("power-off","show") and self.adapter:
            self.set_dialog(key,self.adapter.address)
        elif key in ("power-on","hide") and self.adapter:
            self.execute([("power-on" if key=="power-on" else "discoverable-off",self.adapter_path)])
        elif self.device:
            if key=="pair":
                self.trust_choice,self.connect_choice = False,True
            if key in ("pair","trust","block","info","forget"):
                self.set_dialog(key,self.device.path)
            elif key in ("connect","disconnect","unblock","untrust"):
                self.set_dialog(None)
                self.execute([(key,self.device.path)])
            elif key=="audio":
                self.sound(self.device)
                self.set_dialog(None)
        self.redraw()

    def hit(self,x,y):
        return next((key for box,key in self.targets if contains(box,x,y)),None)

    def press(self,gesture,count,x,y):
        key = self.hit(x,y)
        self.pressed = None
        if not key:
            return
        if key=="drag":
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,gesture.get_current_event_time())
        elif isinstance(key,tuple):
            kind,value = key
            if kind=="tab":
                self.set_tab(value)
            elif kind=="row" and not self.busy:
                self.select(value)
                if count==2:
                    self.primary()
            elif kind=="scroll":
                if value=="drag":
                    self.drag = y,self.top
                else:
                    self.move({"up":-1,"down":1,"prev":-face.ROWS,"next":face.ROWS}[value])
        else:
            self.pressed = self.focused = key
        self.redraw()

    def release(self,gesture,count,x,y):
        key,self.pressed,self.drag = self.pressed,None,None
        if key and self.hit(x,y)==key:
            self.action(key)
        self.redraw()

    def motion(self,controller,x,y):
        if self.drag:
            start,pos = self.drag
            self.move(pos+round((y-start)*self.ratio)-self.top)

    def scroll(self,controller,dx,dy):
        if not self.dialog:
            self.move(round(3*dy))
        return True

    def primary(self):
        if self.tab:
            self.set_tab(0)
        elif self.device:
            self.action("pair" if self.search else "info")

    def key(self,controller,code,hardware,state):
        key = Gdk.keyval_name(code) or ""
        if key.startswith("KP_"):
            key = key[3:]
        step = -1 if key in ("Up","Left","ISO_Left_Tab","Page_Up") or state & Gdk.ModifierType.SHIFT_MASK else 1
        choices = []
        for _,name in self.targets:
            if isinstance(name,tuple):
                name = {"row":"list","tab":"tabs"}.get(name[0])
            if name and name not in ("drag","help","close","dismiss") and name not in choices:
                choices.append(name)
        if key=="Escape":
            if self.dialog:
                self.respond(False)
            elif self.busy and self.busy[0]=="pair":
                self.action("cancel")
            else:
                self.action("back" if self.search else "close")
        elif key in ("Tab","ISO_Left_Tab") and choices:
            if state & Gdk.ModifierType.CONTROL_MASK and not self.dialog:
                self.set_tab(1-self.tab)
            else:
                index = choices.index(self.focused) if self.focused in choices else -1
                self.focused = choices[(index+step)%len(choices)]
        elif key in ("Return","Enter","space"):
            if self.focused=="list" and not self.dialog:
                self.primary()
            elif self.focused in choices:
                self.action(self.focused)
        elif self.request and self.request.kind in ("pin","passkey"):
            char = chr(Gdk.keyval_to_unicode(code))
            digits = self.request.kind=="passkey"
            if key=="BackSpace":
                self.entry = self.entry[:-1]
            elif char.isascii() and (char.isdigit() if digits else char.isalnum()) and len(self.entry)<(6 if digits else 16):
                self.entry += char
        elif not self.dialog and not self.busy:
            if key=="F1":
                self.action("help")
            elif key=="F5":
                self.action("refresh" if self.tab else "scan" if not self.scanning else "stop")
            elif key in ("Left","Right"):
                self.set_tab(1-self.tab)
            elif key in ("Up","Down","Page_Up","Page_Down","Home","End") and self.rows():
                rows = self.rows()
                value = self.adapter_path if self.tab else self.selected
                i = next((n for n,r in enumerate(rows) if r.path==value),-1)
                target = {"Home":0,"End":len(rows)}.get(key,i+step*(face.ROWS if key.startswith("Page") else 1))
                self.select(rows[max(0,min(len(rows)-1,target))].path)
            elif key=="Delete" and self.device and not self.search and not self.tab:
                self.action("forget")
            elif state & Gdk.ModifierType.ALT_MASK:
                for _,control in self.targets:
                    if control=={"a":"add","p":"info","r":"forget","s":"stop"}.get(key.lower()):
                        self.action(control)
                        break
        self.redraw()
        return True


def launch(app,command):
    args = command.get_arguments()[1:]
    flag = args[0] if args else "--devices"
    if flag not in ACTIONS or len(args)>1:
        return 2
    win = app.get_active_window()
    if win is None:
        win = Bluetooth(app)
    else:
        bar_system.recall_applet(APP_ID)
    win.present()
    win.open_page(flag)
    return 0


if __name__=="__main__":
    app = Gtk.Application(application_id=APP_ID,flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    app.connect("command-line",launch)
    raise SystemExit(app.run(sys.argv))
