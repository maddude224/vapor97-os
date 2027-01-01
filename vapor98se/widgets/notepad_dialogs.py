"""The small Win98 message and search windows used by Notepad."""
import textwrap
import cairo
from gi.repository import Gtk, Gdk
import keyboard_face as chrome
import display_controls as ui
import display_type as font
import notepad_controls as controls
import notepad_face as face


class Dialog(Gtk.Window):
    def __init__(self, parent, title, width, height, buttons, callback):
        # The Wayland app ID lets Hyprland leave the painted caption alone.
        super().__init__(application=parent.get_application(), transient_for=parent,
                         modal=True, decorated=False, resizable=False, title=title)
        self.set_destroy_with_parent(True)
        self.add_css_class("notepad")
        self.set_default_size(width, height)
        self.set_hide_on_close(False)
        self.callback, self.buttons = callback, buttons
        self.focus = next(iter(buttons))
        self.held = None
        self.targets = {**buttons, "dismiss": (width-21, 5, 16, 14)}
        self.layer = Gtk.Overlay()
        self.set_child(self.layer)
        self.canvas = Gtk.DrawingArea(content_width=width, content_height=height)
        self.canvas.set_draw_func(self.draw)
        self.layer.set_child(self.canvas)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        self.canvas.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)

    def draw(self, area, cr, w, h):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        chrome.frame(cr,(0,0,w,h),self.get_title(),self.held,help_button=False)
        for label, rect in self.buttons.items():
            ui.button(cr,rect,label,default=label==self.focus,down=self.held==label,
                      mnemonic=0 if label in ("Yes","No","Find Next") else None,
                      focus=label==self.focus and not hasattr(self,"entry"))
        self.content(cr,w,h)

    def hit(self,x,y):
        return next((label for label,b in self.targets.items() if ui.contains(b,x,y)),None)

    def press(self, gesture, n, x, y):
        self.held = self.hit(x,y)
        if self.held in self.buttons:
            self.focus = self.held
        elif not self.held and 3 <= y < 21:
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,gesture.get_current_event_time())
        self.canvas.queue_draw()

    def release(self, gesture, n, x, y):
        held, self.held = self.held, None
        self.canvas.queue_draw()
        if held and held == self.hit(x,y):
            self.choose(held)

    def key(self, controller, val, code, state):
        name = Gdk.keyval_name(val)
        if name == "Escape":
            self.destroy()
        elif name in ("Return","KP_Enter"):
            self.choose(self.focus)
        elif name in ("Left","Right","Tab","ISO_Left_Tab"):
            labels = list(self.buttons)
            step = -1 if name in ("Left","ISO_Left_Tab") else 1
            self.focus = labels[(labels.index(self.focus)+step) % len(labels)]
            self.canvas.queue_draw()
        elif name == "space":
            self.choose(self.focus)
        else:
            for label in self.buttons:
                if name and label.lower().startswith(name.lower()):
                    self.choose(label)
                    return True
            return False
        return True

    def choose(self, label):
        self.destroy()
        if label not in ("cancel","Cancel","dismiss") and self.callback:
            self.callback(label)


class Message(Dialog):
    def __init__(self, parent, message, callback=None, labels=("OK",), title="Notepad"):
        self.rows = [part for line in str(message).splitlines() for part in (textwrap.wrap(line,58) or [""])]
        w = min(480,max(284,90+max(map(font.width,self.rows),default=0), 81*len(labels)+24))
        h = max(112,85+14*len(self.rows))
        left = (w-81*len(labels)+6)//2
        buttons = {label:(left+i*81,h-35,75,23) for i,label in enumerate(labels)}
        super().__init__(parent,title,w,h,buttons,callback)
        self.present()

    def content(self, cr, w, h):
        cr.save()
        cr.translate(16,36)
        cr.scale(2,2)
        face.icon(cr,0,0)
        cr.restore()
        for i,line in enumerate(self.rows):
            font.draw(cr,ui.clipped(line,w-75),60,37+14*i)


class Find(Dialog):
    # The original 236 × 62 dialog-unit layout at 96 dpi. Notepad hides
    # the whole-word checkbox but retains its space above Match case.
    FIELD = (74,33,192,20)
    BUTTONS = {"Find Next":(276,30,75,23), "Cancel":(276,59,75,23)}
    SHORTCUTS = {"n":"entry", "w":"entry", "c":"case", "u":"up", "d":"down", "f":"Find Next"}

    def __init__(self, parent):
        super().__init__(parent,"Find",360,126,self.BUTTONS,None)
        self.targets.update(case=(9,90,96,20), up=(170,83,37,20), down=(210,83,52,20),
                            entry=self.FIELD, label=(9,33,62,20), help=(321,5,16,14))
        self.owner = parent
        self.match, self.up = parent.match, parent.up
        self.focus = "entry"
        self.canvas.set_focusable(True)
        self.entry = controls.entry(self.layer,self.FIELD,parent.needle)
        self.entry.connect("changed",lambda *_: self.canvas.queue_draw())
        self.entry.connect("notify::has-focus",self.entry_focus)
        self.connect("notify::is-active",lambda *_: self.canvas.queue_draw())
        self.present()
        self.focus_on("entry")

    def entry_focus(self, field, _):
        if field.has_focus():
            self.focus = "entry"
            self.canvas.queue_draw()

    def focus_on(self, key):
        self.focus = key
        if key=="entry":
            self.entry.grab_focus()
            self.entry.select_region(0,-1)
        else:
            self.canvas.grab_focus()
        self.canvas.queue_draw()

    def press(self, gesture, n, x, y):
        target = self.hit(x,y)
        if target=="Find Next" and not self.entry.get_text():
            return
        super().press(gesture,n,x,y)
        if target in self.buttons or target in ("case","up","down"):
            self.focus_on(target)

    def key(self, controller, val, code, state):
        name = Gdk.keyval_name(val) or ""
        if name=="Escape":
            self.choose("Cancel")
        elif name=="F1":
            self.choose("help")
        elif name=="F3":
            self.choose("Find Next")
        elif name in ("Return","KP_Enter"):
            self.choose("Cancel" if self.focus=="Cancel" else "Find Next")
        elif name in ("Tab","ISO_Left_Tab"):
            steps = ["entry","case","up" if self.up else "down"]
            if self.entry.get_text():
                steps.append("Find Next")
            steps.append("Cancel")
            backwards = name=="ISO_Left_Tab" or state & Gdk.ModifierType.SHIFT_MASK
            index = steps.index(self.focus) if self.focus in steps else 2
            self.focus_on(steps[(index+(-1 if backwards else 1)) % len(steps)])
        elif name in ("Left","Up","Right","Down") and self.focus in ("up","down"):
            self.choose("down" if self.up else "up")
        elif name=="space" and self.focus!="entry":
            self.choose(self.focus)
        elif state & Gdk.ModifierType.ALT_MASK and name.lower() in self.SHORTCUTS:
            self.choose(self.SHORTCUTS[name.lower()])
        else:
            return False
        return True

    def choose(self, label):
        if label in ("entry","label"):
            self.focus_on("entry")
        elif label=="case":
            self.match = not self.match
            self.focus_on("case")
        elif label in ("up","down"):
            self.up = label=="up"
            self.focus_on(label)
        elif label=="Find Next":
            if self.entry.get_text():
                self.owner.needle = self.entry.get_text()
                self.owner.match, self.owner.up = self.match, self.up
                self.owner.find_next(self)
        elif label=="help":
            Message(self,"Type the text to find. Choose Up to search toward the beginning or Down to search toward the end. "
                    "Match case distinguishes uppercase and lowercase letters. Press F3 to find the next match.",
                    title="Notepad Help")
        else:
            self.destroy()

    def draw(self, area, cr, w, h):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        pressed = "close" if self.held=="dismiss" else self.held
        controls.frame(cr,(0,0,w,h),"Find",pressed,active=self.is_active())
        font.draw(cr,"Find what:",9,37,mnemonic=2)
        ui.bevel(cr,self.FIELD,inset=True,fill=ui.WHITE)
        ui.group(cr,(164,70,102,40),"Direction")
        controls.checkbox(cr,9,94,self.match,self.held=="case")
        controls.radio(cr,170,87,self.up,self.held=="up")
        controls.radio(cr,210,87,not self.up,self.held=="down")
        for key, label, x, y, mnemonic in (("case","Match case",28,96,6),
                                           ("up","Up",189,89,0), ("down","Down",229,89,0)):
            font.draw(cr,label,x,y,mnemonic=mnemonic)
            if self.focus==key:
                ui.focus_rect(cr,(x-3,y-3,font.width(label)+6,15))
        default = "Cancel" if self.focus=="Cancel" else "Find Next"
        for key, bounds in self.buttons.items():
            disabled = key=="Find Next" and not self.entry.get_text()
            ui.button(cr,bounds,key,default=key==default and not disabled,
                      disabled=disabled,down=self.held==key,focus=self.focus==key,
                      mnemonic=0 if key=="Find Next" else None)
