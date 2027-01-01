"""Input handling for the Display Properties Screen Saver tab."""
from dataclasses import replace
import subprocess
import time

from gi.repository import GLib
import display_controls as ui
import saver_config as config
import saver_face as face
from saver_power import Power


def digit(text, key, limit, previous):
    now = time.monotonic()
    prefix = text if now-previous < 1.1 and len(text) < limit else ""
    return prefix+key, now


class Setup:
    def __init__(self, options):
        self.speed, self.count = options.speed, str(options.stars)
        self.focused, self.pressed = "speed", None
        self.typed = 0
        self.help = False
        self.result = None

    def draw(self, cr):
        face.setup(cr, self)

    def hit(self, x,y):
        if self.help:
            return face.hit({"done":(164,259,75,23),"dismiss":(331,156,16,14)},x,y)
        if 235 <= x < 251 and 254 <= y < 272:
            return "up" if y < 263 else "down"
        return face.hit(face.OPTIONS,x,y)

    def press(self,x,y):
        self.pressed = self.hit(x,y)
        if self.help or not self.pressed:
            return
        self.typed = 0
        if self.pressed in ("up","down"):
            self.focused = "count"
            self.scroll(-1 if self.pressed=="up" else 1)
        elif self.pressed != "dismiss":
            self.focused = self.pressed
            self.motion(x)

    def motion(self,x):
        if self.pressed=="speed":
            self.speed = min(10,max(0,round((x-79)/16)))

    def release(self,x,y):
        key,self.pressed = self.pressed,None
        if key and key == self.hit(x,y):
            self.action(key)

    def action(self, key):
        if self.help:
            self.help = False
        elif key in ("dismiss","back"):
            self.result = False
        elif key=="info":
            self.help = True
        elif key=="done":
            if not 10 <= int(self.count or 0) <= 200:
                self.help = True
                self.focused = "count"
                self.typed = 0
            else:
                self.result = self.speed, int(self.count)

    def scroll(self, step):
        if self.help:
            return
        if self.focused=="count":
            self.count = str(min(200,max(10,int(self.count or 0)-step)))
        else:
            self.speed = min(10,max(0,self.speed-step))

    def key(self,key,shift=False,alt=False):
        order = ("speed","count","done","back","info")
        if self.help:
            if key in ("Escape","Return","KP_Enter","space"):
                self.help = False
        elif key in ("Tab","ISO_Left_Tab"):
            self.focused = order[(order.index(self.focused)+(-1 if shift else 1))%len(order)]
            self.typed = 0
        elif key=="Escape":
            self.action("back")
        elif key=="F1":
            self.action("info")
        elif key in ("Return","KP_Enter","space"):
            self.action(self.focused if self.focused in order[2:] else "done")
        elif alt and key.lower()=="n":
            self.focused = "count"
        elif self.focused=="count" and key.removeprefix("KP_").isdigit():
            self.count,self.typed = digit(self.count,key.removeprefix("KP_"),3,self.typed)
        elif self.focused=="count" and key in ("BackSpace","Delete"):
            self.count = self.count[:-1] if key=="BackSpace" else ""
        elif key in ("Left","Down","Up","Right","Home","End","Page_Down","Page_Up"):
            self.scroll({"Left":1,"Down":1,"Up":-1,"Right":-1,"Home":200,"End":-200,
                         "Page_Down":10,"Page_Up":-10}[key])


class Note:
    def __init__(self, change=False):
        self.change = change
        self.pressed = self.result = None

    def draw(self, cr):
        title = "Change Password" if self.change else "Screen Saver"
        text = (("Screen Saver uses your Linux sign-in password.",
                 "Changing it also changes your login password.",
                 "Choose Change to open the system password tool.")
                if self.change else
                ("Select Starfield Simulation, then choose Settings.",
                 "Wait is the idle time in minutes. Preview exits on",
                 "mouse movement or a key. The system lock timer",
                 "still applies, even without Password protected."))
        face.note(cr,title,text,self.pressed)
        if self.change:
            ui.rect(cr,110,255,186,30,ui.SILVER)
            ui.button(cr,(124,259,75,23),"Change...",down=self.pressed=="change",mnemonic=0)
            ui.button(cr,(205,259,75,23),"Cancel",down=self.pressed=="done",focus=True,default=True)

    def hit(self,x,y):
        buttons = {"dismiss": (331,156,16,14), "done": (205 if self.change else 164,259,75,23)}
        if self.change:
            buttons["change"] = (124,259,75,23)
        return face.hit(buttons,x,y)

    def press(self,x,y):
        self.pressed = self.hit(x,y)

    def release(self,x,y):
        if self.pressed and self.pressed == self.hit(x,y):
            self.finish(self.pressed=="change")
        self.pressed = None

    def finish(self, change):
        if change:
            from bar_system import spawn
            spawn(["xdg-terminal-exec", "-e", "/usr/bin/passwd"])
        self.result = False

    def key(self,key,shift=False,alt=False):
        if self.change and alt and key.lower()=="c":
            self.finish(True)
        elif key in ("Return","KP_Enter","Escape","space"):
            self.finish(False)


class SaverPage:
    def init_saver(self):
        self.dialog = None
        self.field = face.Field()
        self.saved_saver = self.saver = config.load()
        self.wait_entry, self.wait_at = str(self.saver.wait), 0
        self.star_timer = None

    def animate(self):
        if self.tab == 1 and self.saver.mode == 1 and self.get_mapped() and not self.dialog:
            self.repaint()
        return True

    def saver_tab(self):
        if self.star_timer:
            GLib.source_remove(self.star_timer)
            self.star_timer = None
        if self.tab == 1:
            self.star_timer = GLib.timeout_add(55,self.animate)

    def finish_dialog(self):
        if self.dialog.result is not None:
            if self.dialog.result is not False:
                if isinstance(self.dialog, Power):
                    self.saver = replace(self.saver,power=self.dialog.result)
                else:
                    speed,stars = self.dialog.result
                    self.saver = replace(self.saver,speed=speed,stars=stars)
            self.dialog = None
        self.repaint()

    def saver_order(self):
        return [key for key in face.PAGE if key not in ("up","down") and face.enabled(key,self.saver)]

    def wait_step(self, delta):
        self.saver = replace(self.saver,wait=max(1,min(99,self.saver.wait+delta)))
        self.wait_entry = str(self.saver.wait)
        self.wait_at = 0
        self.focused = "wait"

    def saver_action(self,key):
        if key == "help":
            self.dialog = Note()
        elif not face.enabled(key,self.saver):
            return
        elif key == "choice":
            self.menu = key,(33,274,173,16*len(config.SAVERS)+2),config.SAVERS,self.saver.mode
        elif key == "setup":
            self.dialog = Setup(self.saver)
        elif key == "preview":
            if self.saver.mode==2:
                subprocess.Popen(["omarchy-launch-screensaver","force"])
            else:
                config.preview(self.saver)
        elif key == "protect":
            self.saver = replace(self.saver,protect=not self.saver.protect)
        elif key == "change":
            self.dialog = Note(True)
        elif key in ("up","down"):
            self.wait_step(1 if key=="up" else -1)
        elif key=="power":
            self.dialog = Power(self.saver.power)
        elif key=="wait":
            self.wait_at = 0

    def saver_key(self,key,alt):
        if alt:
            action = {"s":"setup","v":"preview","p":"protect","c":"change","w":"wait","t":"power"}.get(key.lower())
            if action:
                if face.enabled(action,self.saver):
                    self.focused = action
                    self.saver_action(action)
                return True
        if self.focused=="choice" and (key=="F4" or (alt and key=="Down")):
            self.saver_action("choice")
        elif self.focused=="choice" and key in ("Up","Down","Home","End"):
            delta = {"Up":-1,"Down":1,"Home":-10,"End":10}[key]
            self.saver = replace(self.saver,mode=max(0,min(len(config.SAVERS)-1,self.saver.mode+delta)))
        elif self.focused=="wait" and key in ("Up","Down","Page_Up","Page_Down","Home","End"):
            self.wait_step({"Up":1,"Down":-1,"Page_Up":5,"Page_Down":-5,"Home":-99,"End":99}[key])
        elif self.focused=="wait" and (key.removeprefix("KP_").isdigit() or key in ("BackSpace","Delete")):
            if key in ("BackSpace","Delete"):
                self.wait_entry = self.wait_entry[:-1] if key=="BackSpace" else ""
            else:
                self.wait_entry,self.wait_at = digit(self.wait_entry,key.removeprefix("KP_"),2,self.wait_at)
            self.saver = replace(self.saver,wait=max(1,int(self.wait_entry or 1)))
        elif key in ("Return","KP_Enter") and self.focused in ("wait","choice"):
            self.commit(True)
        else:
            return False
        return True
