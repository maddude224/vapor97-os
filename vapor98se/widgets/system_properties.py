#!/usr/bin/env python3
"""Memphis System Properties, backed by the local Linux machine."""
import os
import sys
from collections import defaultdict

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ["GTK_THEME"] = "Adwaita"
import cairo
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
from gi.repository import Gdk, GLib, Gtk

import bar_system
import display_type as font
import display_controls as ui
import explorer_icons as icons
from explorer_view import scrollbar
import keyboard_face as frame
import system_model as model

TABS = ((11,64,"General"),(64,160,"Device Manager"),
        (160,263,"Hardware Profiles"),(263,342,"Performance"))
BUTTONS = (
    {},
    {"properties": ((24,369,85,23),"Properties",0),
     "refresh": ((115,369,85,23),"Refresh",0),
     "copy": ((206,369,85,23),"Copy",0),
     "report": ((297,369,83,23),"Report...",3)},
    {"profile-info": ((24,251,106,23),"Properties",0),
     "refresh": ((274,251,106,23),"Refresh",0)},
    {"storage": ((34,353,105,23),"File System...",0),
     "graphics": ((149,353,105,23),"Graphics...",0),
     "swap": ((264,353,105,23),"Virtual Memory...",0)})
TYPES = {"CDROM":"cd","Disk drives":"drive","Hard disk controllers":"drive",
         "Network adapters":"network","Display adapters":"adapter","Mouse":"mouse",
         "Keyboard":"keyboard","Monitors":"monitor","Sound, video and game controllers":"soundcard",
         "Universal Serial Bus controllers":"usb","Human Interface Devices":"usb",
         "System devices":"processor","Ports (COM & LPT)":"modems"}
HELP = ("Shows your operating system, computer name and installed memory.",
        "Click a plus sign to expand a group. Double-click a device to see its driver and resources. Copy puts its details on the clipboard.",
        "Choose a power profile available on this computer. Click Apply or OK to activate it. Refresh reads the current profiles again.",
        "These readings come from Linux. Open the advanced settings to inspect storage, graphics or swap.")
VISIBLE = 16
DETAIL_ROWS = 15


def wrap(text, limit):
    """Wrap long hardware names and unbroken sysfs paths in the pixel font."""
    text = " ".join(str(text).split())
    while text:
        n = 1
        while n < len(text) and font.width(text[:n+1]) <= limit:
            n += 1
        if n < len(text) and (space := text.rfind(" ",0,n+1)) > 0:
            n = space
        yield text[:n]
        text = text[n:].lstrip()


def tree(snapshot, connection, opened):
    rows = [("Computer","system",None,0)]
    if "Computer" in opened:
        groups = defaultdict(list)
        for dev in snapshot.devices:
            groups[dev.connection if connection else dev.category].append(dev)
        for name, devices in sorted(groups.items()):
            icon = "usb" if name.startswith("USB bus") else TYPES.get(name,"device")
            rows.append((name,icon,None,1))
            if name in opened:
                for dev in devices:
                    rows.append((dev.name,TYPES.get(dev.category,"device"),dev,2))
    return rows


def profile_name(key):
    return key.replace("-"," ").capitalize()


def hardware_pages(dev):
    return (("General", (("Device",dev.name),("Device type",dev.category),
                         ("Connection",dev.connection),("Status",dev.status)) + dev.details),
            ("Driver", dev.drivers if dev.driver else (("Driver","No driver listed"),) + dev.drivers),
            ("Resources", dev.resources + (("System path",dev.path),)))


class SystemProperties(Gtk.ApplicationWindow):
    def __init__(self, app, snapshot):
        super().__init__(application=app,title="System Properties",decorated=False,
                         resizable=False,default_width=404,default_height=448)
        self.info = snapshot
        self.profile = snapshot.profile
        self.perf = snapshot.performance
        self.tab = self.index = self.top = self.page = self.offset = 0
        self.connection = False
        self.opened = {"Computer"}
        self.focused = "tabs"
        self.dialog = self.pressed = self.drag = None
        self.targets = []
        self.area = Gtk.DrawingArea(content_width=404,content_height=448,focusable=True)
        self.area.set_draw_func(self.paint)
        self.set_child(self.area)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.motion)
        scroll = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL |
                                               Gtk.EventControllerScrollFlags.DISCRETE)
        scroll.connect("scroll", self.scroll)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed",self.key)
        for control in (click,motion,scroll,keys):
            self.area.add_controller(control)
        self.connect("notify::is-active",self.activation)

    def activation(self,*_):
        self.pressed = self.drag = None
        self.area.queue_draw()

    def disabled(self,key):
        if key=="apply":
            return self.profile==self.info.profile
        if key=="profile-info":
            return not self.profile
        return False

    def paint(self,area,cr,*_):
        self.targets = []
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        frame.frame(cr,(0,0,404,448),"System Properties",self.pressed,
                    active=self.is_active() and self.dialog is None,icon="panel:system")
        frame.tabs(cr,self.tab,self.focused=="tabs",TABS)
        for key in ("help","close","drag"):
            self.targets.append((frame.SHEET[key],key))
        for i,(x,end,_) in enumerate(TABS):
            self.targets.append(((x,29,end-x,21),("tab",i)))
        (self.general,self.devices,self.profiles,self.performance)[self.tab](cr)
        for buttons in (BUTTONS[self.tab],frame.FOOT):
            frame.buttons(cr,self,buttons)
            self.targets.extend((v[0],k) for k,v in buttons.items())
        if self.dialog:
            self.targets.clear()
            self.detail(cr)

    def general(self,cr):
        info = self.info
        cr.save()
        cr.translate(34,86)
        cr.scale(3,3)
        cr.set_source_surface(icons.panel_icon("general"),0,0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        cr.restore()
        for y,label,values in ((80,"System:",("Windows Memphis", "Vapor97 OS  0.2",
                                               info.os_name+" "+info.version, info.kernel)),
                               (184,"Registered to:",(info.user,info.hostname)),
                               (266,"Computer:",(info.machine,info.cpu,info.architecture,info.memory))):
            font.draw(cr,label,153,y)
            for value in values:
                for line in wrap(value,206):
                    y += 15
                    if y < 392:
                        font.draw(cr,line,170,y)

    def selected(self,cr,label,x,y,width,yes,focus):
        txt = ui.clipped(label,width-5)
        bar = (x,y,min(width,font.width(txt)+5),16)
        if yes:
            ui.rect(cr,*bar,ui.NAVY)
            if self.focused==focus:
                ui.focus_rect(cr,bar,ui.WHITE)
        font.draw(cr,txt,x+2,y+2,ui.WHITE if yes else ui.BLACK)

    def devices(self,cr):
        for n,(x,label) in enumerate(((24,"View devices by type"),(190,"View devices by connection"))):
            frame.radio(cr,x,65,self.connection==n,self.pressed==("mode",n))
            font.draw(cr,label,x+17,66,mnemonic=16)
            self.targets.append(((x,64,font.width(label)+20,17),("mode",n)))
            if self.focused=="mode" and self.connection==n:
                ui.focus_rect(cr,(x+15,64,font.width(label)+4,16))
        ui.bevel(cr,(24,93,356,266),inset=True,fill=ui.WHITE)
        rows = self.rows()
        limit = max(0,len(rows)-VISIBLE)
        if limit:
            self.ratio = scrollbar(cr,362,95,262,self.top*16,limit*16,"scroll",self.targets)/16
        for i in range(self.top,min(self.top+VISIBLE,len(rows))):
            name,icon,device,depth = rows[i]
            y = 97+(i-self.top)*16
            x = 31+19*depth
            if depth:
                for d in range(1,depth+1):
                    left = 35+19*(d-1)
                    end = 16 if i+1<len(rows) and rows[i+1][3]>=d else 9
                    for dy in range(0,end,2):
                        ui.rect(cr,left,y+dy,1,1,ui.GRAY)
                for dx in range(x-13,x+11,2):
                    ui.rect(cr,dx,y+8,1,1,ui.GRAY)
            if not device:
                ui.rect(cr,x,y+4,9,9,ui.GRAY)
                ui.rect(cr,x+1,y+5,7,7,ui.WHITE)
                ui.rect(cr,x+2,y+8,5,1,ui.BLACK)
                if name not in self.opened:
                    ui.rect(cr,x+4,y+6,1,5,ui.BLACK)
                self.targets.append(((x-2,y,13,16),("expand",i)))
            icons.draw(cr,"panel:"+icon,x+12,y,16)
            self.selected(cr,name,x+31,y,(361 if limit else 377)-x-31,i==self.index,"tree")
            self.targets.append(((27,y,335 if limit else 350,16),("row",i)))

    def profiles(self,cr):
        icons.draw(cr,"panel:hardware",28,71)
        for n,line in enumerate(wrap("Hardware profiles let you choose how this computer uses power. Select a profile, then click Apply.",279)):
            font.draw(cr,line,80,69+n*15)
        font.draw(cr,"Available hardware profiles:",24,125,mnemonic=10)
        ui.bevel(cr,(24,142,356,99),inset=True,fill=ui.WHITE)
        for i,key in enumerate(self.info.profiles):
            y = 146+i*18
            name = profile_name(key) + ("  (current)" if key==self.info.profile else "")
            icons.draw(cr,"panel:power",29,y,16)
            self.selected(cr,name,48,y,325,key==self.profile,"profiles")
            self.targets.append(((26,y,352,18),("profile",key)))
        if not self.info.profiles:
            font.draw(cr,"No hardware profiles available.",32,149)
        ui.group(cr,(24,298,356,91),"Power management")
        font.draw(cr,"Service:",38,322)
        font.draw(cr,self.info.profile_backend,138,322)
        font.draw(cr,"Active profile:",38,346)
        font.draw(cr,profile_name(self.info.profile) or "System default",138,346)

    def performance(self,cr):
        p = self.perf
        ui.group(cr,(24,69,356,192),"Performance status")
        rows = (("Memory",p.memory),("System resources",p.resources),("File system",p.filesystem),
                ("Virtual memory",p.virtual_memory),("Network",p.network),("Disk space",p.disk),
                ("Processor",p.cpu),("Uptime",p.uptime))
        for n,(key,value) in enumerate(rows):
            font.draw(cr,key+":",41,89+n*20)
            font.draw(cr,ui.clipped(value,212),151,89+n*20)
        ui.group(cr,(24,284,356,106),"Advanced settings")
        font.draw(cr,"Select a setting to view information about your system.",35,309)

    def detail(self,cr):
        title,pages = self.dialog
        cr.save()
        cr.translate(14,42)
        frame.frame(cr,(0,0,376,364),ui.clipped(title,288),self.pressed,
                    active=self.is_active(),help_button=False)
        self.targets.append(((369,47,16,14),"dismiss"))
        tabs = []
        x = 11
        for i,(label,_) in enumerate(pages):
            end = x+font.width(label)+16
            tabs.append((x,end,label))
            self.targets.append(((x+14,71,end-x,21),("page",i)))
            x = end
        frame.tabs(cr,self.page,False,tabs,376,364)
        ui.bevel(cr,(20,62,336,251),inset=True,fill=ui.WHITE)
        for i,(key,value) in enumerate(self.detail_lines()[self.offset:self.offset+DETAIL_ROWS]):
            y = 69+i*16
            font.draw(cr,ui.clipped(key,100),28,y)
            font.draw(cr,value,135,y)
        limit = self.detail_limit()
        if limit:
            self.ratio = scrollbar(cr,338,64,247,self.offset*16,limit*16,"scroll",self.targets)/16
        ui.button(cr,(211,331,75,23),"Copy",down=self.pressed=="copy-info")
        ui.button(cr,(291,331,75,23),"OK",down=self.pressed=="dismiss-ok",default=True,focus=True)
        self.targets.extend([((225,373,75,23),"copy-info"),((305,373,75,23),"dismiss-ok")])
        cr.restore()

    def detail_lines(self):
        result = []
        for field,value in self.dialog[1][self.page][1]:
            for j,line in enumerate(wrap(value,198)):
                result.append((field+":" if field and j==0 else "",line))
        return result or [("", "No information available.")]

    def detail_limit(self):
        return max(0,len(self.detail_lines())-DETAIL_ROWS)

    def show(self,title,pages):
        self.dialog = title,pages
        self.page = self.offset = 0

    def rows(self):
        return tree(self.info,self.connection,self.opened)

    def select(self,index):
        self.index = max(0,min(index,len(self.rows())-1))
        self.top = max(0,min(self.top,self.index,len(self.rows())-VISIBLE))
        self.top = max(self.top,self.index-VISIBLE+1)
        self.focused = "tree"

    def move(self,amount):
        if self.dialog:
            self.offset = max(0,min(self.offset+amount,self.detail_limit()))
        elif self.tab==1:
            self.top = max(0,min(self.top+amount,len(self.rows())-VISIBLE))
        self.area.queue_draw()

    def scroll(self,control,dx,dy):
        self.move(round(3*dy))
        return True

    def motion(self,control,x,y):
        if self.drag:
            start,old = self.drag
            self.move(old+round((y-start)*self.ratio)-(self.offset if self.dialog else self.top))

    def hit(self,x,y):
        return next((key for box,key in self.targets if ui.contains(box,x,y)),None)

    def press(self,gesture,count,x,y):
        key = self.hit(x,y)
        if not key or self.disabled(key):
            return
        if key=="drag":
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,
                                          gesture.get_current_event_time())
        elif isinstance(key,tuple):
            op,k = key
            if op=="scroll":
                if k=="drag":
                    self.drag = y,self.offset if self.dialog else self.top
                else:
                    self.move({"up":-1,"down":1,"next":14,"prev":-14}[k])
            elif op=="tab":
                self.switch(k)
            elif op=="page":
                self.page,self.offset = k,0
            elif op=="mode":
                self.set_mode(k)
            elif op=="profile":
                self.profile,self.focused = k,"profiles"
                if count==2:
                    self.action("profile-info")
            elif op in ("row","expand"):
                self.select(k)
                if op=="expand" or count==2:
                    self.action("properties")
        else:
            self.pressed = key
            if not self.dialog:
                self.focused = key
        self.area.queue_draw()

    def release(self,gesture,count,x,y):
        key = self.pressed
        self.pressed = self.drag = None
        if key and key==self.hit(x,y):
            self.action(key)
        self.area.queue_draw()

    def switch(self,n):
        self.tab,self.focused = n%4,"tabs"
        if self.tab==3:
            self.perf = model.performance()

    def set_mode(self,mode):
        self.connection = bool(mode)
        self.opened = {"Computer"}
        self.index = self.top = 0
        self.focused = "mode"

    def refresh(self):
        pending = self.profile!=self.info.profile
        self.info = model.load()
        self.perf = self.info.performance
        if not pending or self.profile not in self.info.profiles:
            self.profile = self.info.profile
        self.select(self.index)
        self.focused = {1:"tree",2:"profiles"}.get(self.tab,"tabs")

    def copy(self,pages):
        text = "\n\n".join(name+"\n"+"\n".join((k+": " if k else "")+v for k,v in pairs)
                           for name,pairs in pages)
        self.get_clipboard().set(text)

    def action(self,key):
        if self.disabled(key):
            return
        if key in ("ok","apply"):
            if self.profile!=self.info.profile:
                try:
                    model.set_profile(self.profile)
                except (ValueError,RuntimeError) as exc:
                    self.show("System Properties",(("Hardware Profiles",(("Error",str(exc)),)),))
                    return
                self.refresh()
            if key=="ok":
                self.close()
        elif key in ("cancel","close"):
            self.close()
        elif key in ("dismiss","dismiss-ok"):
            self.dialog = None
        elif key=="copy-info":
            self.copy(self.dialog[1])
        elif key=="help":
            self.show("System Properties",((TABS[self.tab][2],(("Help",HELP[self.tab]),)),))
        elif key=="refresh":
            self.refresh()
        elif key=="profile-info":
            self.show(profile_name(self.profile)+" Properties",
                      (("General",(("Profile",profile_name(self.profile)),
                                   ("Service",self.info.profile_backend))+self.info.profile_details[self.profile]),))
        elif key in ("storage","graphics","swap"):
            label = BUTTONS[3][key][1].rstrip(".")
            self.show(label+" Properties",((label,getattr(self.perf,key)),))
        elif key=="report":
            self.show("Computer Report",(("Devices",tuple((d.category,d.name) for d in self.info.devices)),
                                         ("Drivers",tuple((d.name,d.driver or "None") for d in self.info.devices))))
        elif key in ("properties","copy"):
            name,_,device,depth = self.rows()[self.index]
            if key=="copy":
                self.copy(hardware_pages(device) if device else
                          ((name,tuple((d.category,d.name) for d in self.info.devices
                            if not depth or name==(d.connection if self.connection else d.category))),))
            elif device:
                self.show(name+" Properties",hardware_pages(device))
            else:
                self.opened.symmetric_difference_update([name])
                self.select(self.index)

    def key(self,controller,keyval,code,state):
        key = Gdk.keyval_name(keyval)
        delta = -1 if key in ("Left","Up","Page_Up") else 1
        ctrl = state & Gdk.ModifierType.CONTROL_MASK
        if self.dialog:
            if key in ("Escape","Return","KP_Enter","space"):
                self.dialog = None
            elif key in ("Left","Right","Tab"):
                self.page,self.offset = (self.page+delta)%len(self.dialog[1]),0
            elif key in ("Up","Down","Page_Up","Page_Down"):
                self.move(delta*(14 if key.startswith("Page") else 1))
            elif ctrl and key=="c":
                self.action("copy-info")
        elif key=="Escape":
            self.close()
        elif key=="F1":
            self.action("help")
        elif key=="F5":
            self.refresh()
            self.focused = "tabs"
        elif key in ("Tab","ISO_Left_Tab"):
            step = -1 if key=="ISO_Left_Tab" or state & Gdk.ModifierType.SHIFT_MASK else 1
            if ctrl:
                self.switch(self.tab+step)
            else:
                order = ["tabs"] + ([],["mode","tree"],["profiles"],[])[self.tab]
                order.extend(k for k in (*BUTTONS[self.tab],*frame.FOOT) if not self.disabled(k))
                self.focused = order[((order.index(self.focused) if self.focused in order else 0)+step)%len(order)]
        elif key in ("Return","KP_Enter","space"):
            self.action({"profiles":"profile-info","tree":"properties","tabs":"ok"}.get(self.focused,self.focused))
        elif ctrl and key=="c" and self.tab==1:
            self.action("copy")
        elif key in ("Right","Left","Up","Down","Page_Up","Page_Down","Home","End"):
            if self.focused=="tabs":
                self.switch(self.tab+delta)
            elif self.focused=="mode":
                self.set_mode(not self.connection)
            elif self.focused=="profiles" and self.profile:
                profiles = self.info.profiles
                self.profile = profiles[(profiles.index(self.profile)+delta)%len(profiles)]
            elif self.focused=="tree":
                rows = self.rows()
                if key in ("Right","Left"):
                    name,_,dev,depth = rows[self.index]
                    if not dev and (name in self.opened)==(delta<0):
                        self.action("properties")
                    elif delta<0 and depth:
                        self.select(next(i for i in range(self.index-1,-1,-1) if rows[i][3]<depth))
                    elif delta>0 and not dev:
                        self.select(self.index+1)
                else:
                    self.select({"Home":0,"End":len(rows)}.get(key,self.index+delta*(15 if key.startswith("Page") else 1)))
        else:
            return False
        self.area.queue_draw()
        return True


def launch(app):
    window = app.get_active_window()
    if window:
        GLib.idle_add(bar_system.recall_applet,bar_system.SYSTEM_ID)
    else:
        window = SystemProperties(app,model.load())
    window.present()


if __name__=="__main__":
    app = Gtk.Application(application_id=bar_system.SYSTEM_ID)
    app.connect("activate",launch)
    raise SystemExit(app.run(sys.argv))
