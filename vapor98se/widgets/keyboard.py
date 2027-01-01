#!/usr/bin/env python3
"""Keyboard Properties, a native GTK window drawn on the Memphis pixel grid."""
from dataclasses import replace
import os
import sys
import time

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ["GTK_THEME"] = "Adwaita"

import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo

import keyboard_face as ui
import keyboard_model as kb
import bar_system

APP_ID = bar_system.KEYBOARD_ID
ERROR = (ValueError, RuntimeError, OSError)


def grouped(catalog):
    result = {}
    for layout in catalog:
        result.setdefault(kb.language(layout), []).append(layout)
    return result


def search(items, key, text, start):
    query = text.casefold()
    for n in range(len(items)):
        i = (start+n) % len(items)
        if key(items[i]).casefold().startswith(query):
            return i
    return None


class Keyboard(Gtk.ApplicationWindow):
    def __init__(self, app, settings, catalog):
        super().__init__(application=app, title="Keyboard Properties",
                         decorated=False, resizable=False,
                         default_width=ui.WIDTH, default_height=ui.HEIGHT)
        self.settings = self.saved = settings
        self.groups = grouped(catalog)
        self.languages = [group[0] for group in self.groups.values()]
        self.selected = self.tab = 0
        self.pressed = self.drag = self.dialog = self.menu = None
        self.focused = "delay"
        self.key_down = self.blink_timer = self.repeat_timer = None
        self.sample = self.prefix = ""
        self.typed = 0
        self.cursor_on = True
        self.paper = Gtk.DrawingArea(content_width=ui.WIDTH, content_height=ui.HEIGHT,
                                     focusable=True)
        self.paper.set_draw_func(lambda _,cr,*args: ui.draw(cr,self))
        self.paper.set_has_tooltip(True)
        self.paper.connect("query-tooltip",self.tooltip)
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
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed",self.key)
        keys.connect("key-released",self.key_up)
        self.add_controller(keys)
        self.connect("notify::is-active",self.activation)
        self.connect("close-request",self.cleanup)
        self.blink()

    def redraw(self):
        self.paper.queue_draw()

    def tooltip(self,area,x,y,by_key,tip):
        if not self.tab or by_key:
            return False
        if self.menu:
            n = self.popup_item(x,y)
            if not isinstance(n,int):
                return False
            item = self.choices(self.menu)[n]
            text = kb.language(item) if self.menu=="lang" else kb.label(item)
            if ui.font.width(text)<210:
                return False
        elif self.dialog:
            if not ui.contains(ui.FIELDS["layout"],x,y):
                return False
            text = kb.label(self.choice)
        elif ui.contains(ui.LANGUAGE["list"],x,y):
            n = (y-100)//20
            if not 0<=n<len(self.settings.layouts):
                return False
            item = self.settings.layouts[n]
            text = kb.language(item)+" — "+kb.label(item)
        elif ui.contains(ui.BUTTONS["add"][0],x,y) and self.disabled("add"):
            text = "Remove a layout before adding another. XKB supports four at a time."
        else:
            return False
        tip.set_text(text)
        return True

    def activation(self,*_):
        if not self.is_active():
            self.stop_repeat()
            self.drag = self.pressed = None
        self.redraw()

    def cleanup(self,*_):
        self.stop_repeat()
        if self.blink_timer:
            GLib.source_remove(self.blink_timer)
            self.blink_timer = None
        return False

    def blink(self):
        if self.blink_timer:
            GLib.source_remove(self.blink_timer)
            self.blink_timer = None
        self.cursor_on = True
        if self.settings.blink and self.tab==0:
            self.blink_timer = GLib.timeout_add(self.settings.blink//2,self.tick)

    def tick(self):
        self.cursor_on = not self.cursor_on
        self.redraw()
        return True

    def stop_repeat(self):
        self.key_down = None
        if self.repeat_timer:
            GLib.source_remove(self.repeat_timer)
            self.repeat_timer = None

    def key_up(self,_,val,code,state):
        if self.key_down==code:
            self.stop_repeat()

    def type_sample(self,code,char):
        if self.key_down==code:
            return
        self.stop_repeat()
        self.key_down = code
        def insert():
            self.sample = self.sample[:-1] if char=="\b" else (self.sample+char)[-120:]
            self.cursor_on = True
            self.redraw()
            return True
        def start():
            insert()
            self.repeat_timer = GLib.timeout_add(max(5,round(1000/self.settings.rate)),insert)
            return False
        insert()
        if self.settings.rate:
            self.repeat_timer = GLib.timeout_add(max(1,self.settings.delay),start)

    def draw_sample(self,cr):
        # Pango shapes actual international text, including combining characters.
        layout = self.paper.create_pango_layout(self.sample)
        layout.set_font_description(Pango.FontDescription("Sans 12px"))
        width,height = layout.get_pixel_size()
        x = min(50,352-width)
        cr.save()
        cr.rectangle(49,255,305,18)
        cr.clip()
        cr.set_source_rgb(0,0,0)
        cr.move_to(x,264-height//2)
        PangoCairo.show_layout(cr,layout)
        if self.focused=="test" and self.cursor_on:
            ui.rect(cr,x+width,257,1,14,ui.BLACK)
        cr.restore()

    def disabled(self,key):
        if key=="apply":
            return self.settings==self.saved
        if key=="remove":
            return len(self.settings.layouts)==1
        if key=="add":
            return len(self.settings.layouts)>=4
        if key=="default":
            return self.selected==0
        return False

    def message(self,text):
        Gtk.AlertDialog(message="Keyboard Properties",detail=text).show(self)

    def set_tab(self,index):
        self.stop_repeat()
        self.tab = index
        self.focused = "list" if index else "delay"
        self.dialog = self.menu = self.drag = self.pressed = None
        self.blink()
        self.redraw()

    def update(self,**fields):
        self.settings = replace(self.settings,**fields)
        if "blink" in fields:
            self.blink()
        self.redraw()

    def action(self,key):
        if self.disabled(key):
            return
        layouts = list(self.settings.layouts)
        if key in ("cancel","close"):
            self.close()
        elif key in ("speed","language"):
            self.set_tab(int(key=="language"))
        elif key in ("ok","apply"):
            if self.settings!=self.saved:
                try:
                    kb.apply(self.settings)
                except ERROR as exc:
                    self.message(str(exc))
                    return
                self.saved = self.settings
            if key=="ok":
                self.close()
        elif key=="help":
            self.message("Choose Language to add a keyboard or change its layout. "
                         "Use Set as Default for the layout you want at sign-in. "
                         "Click the two-letter indicator on the taskbar to switch.\n\n"
                         "On Speed, hold a key in the test box to try the new repeat settings. "
                         "Apply saves changes. Cancel discards uncommitted changes.")
        elif key=="indicator":
            self.update(indicator=not self.settings.indicator)
        elif key in ui.SHORTCUTS:
            self.update(shortcut=key)
        elif key in ("remove","default"):
            item = layouts.pop(self.selected)
            if key=="default":
                layouts.insert(0,item)
                self.selected = 0
            else:
                if not any(map(kb.is_latin,layouts)):
                    self.message("Keep one Latin keyboard for Omarchy shortcuts. "
                                 "You can set any installed language as the default.")
                    return
                self.selected = min(self.selected,len(layouts)-1)
            self.focused = "list"
            self.update(layouts=tuple(layouts))
        elif key in ("add","properties"):
            self.dialog = key
            self.dialog_focus = "lang" if key=="add" else "layout"
            self.choice = layouts[self.selected]
            if key=="add":
                # Start with a real base layout, not XKB's empty custom template.
                self.choice = next((i for i in self.languages if not i.variant and
                                    i.code!="custom" and i not in layouts), self.choice)
            self.prefix = ""
        elif key in ("back","dismiss","confirm"):
            if key=="confirm":
                if self.dialog=="add":
                    layouts.append(self.choice)
                else:
                    layouts[self.selected]=self.choice
                if len(layouts)!=len(set(layouts)):
                    self.message("This keyboard layout is already installed. Choose another layout.")
                    return
                self.selected = layouts.index(self.choice)
                self.update(layouts=tuple(layouts))
            self.dialog = self.menu = None
            self.drag = self.pressed = None
            self.focused = "list"
        self.redraw()

    def choices(self,key):
        if key=="lang":
            return self.languages
        return self.groups.get(kb.language(self.choice),[self.choice])

    def popup_bounds(self):
        x,y,width,h = ui.FIELDS[self.menu]
        height = 2 + ui.STEP*min(ui.ROWS,len(self.choices(self.menu)))
        return x,y+h,width,height

    def thumb(self):
        count = len(self.choices(self.menu))
        height = ui.ROWS*ui.STEP-32
        size = max(12,round(height*ui.ROWS/count))
        return size,round((height-size)*self.top/max(1,count-ui.ROWS))

    def scroll_to(self,top):
        self.top = max(0,min(top,len(self.choices(self.menu))-ui.ROWS))
        self.redraw()

    def select_row(self,i):
        self.index = max(0,min(i,len(self.choices(self.menu))-1))
        self.scroll_to(min(self.index,max(self.top,self.index-ui.ROWS+1)))

    def open_field(self,key):
        self.drag = None
        self.menu = self.dialog_focus = key
        items = self.choices(key)
        self.prefix = ""
        self.top = 0
        self.select_row(next((i for i,item in enumerate(items)
                              if item==self.choice or key=="lang" and
                              kb.language(item)==kb.language(self.choice)),0))

    def choose(self):
        item = self.choices(self.menu)[self.index]
        if self.menu=="lang":
            candidates = self.groups[kb.language(item)]
            item = next((v for v in candidates if v not in self.settings.layouts),item)
        self.choice = item
        self.drag = None
        self.menu = None
        self.redraw()

    def popup_item(self,x,y):
        a,b,w,h = self.popup_bounds()
        if not ui.contains((a+1,b+1,w-2,h-2),x,y):
            return None
        if len(self.choices(self.menu))>ui.ROWS and x>=a+w-17:
            return "scroll"
        return self.top+int((y-b-1)//ui.STEP)

    def popup_click(self,x,y):
        item = self.popup_item(x,y)
        if item=="scroll":
            _,b,_,h = self.popup_bounds()
            size,offset = self.thumb()
            t = y-b-17
            if t<0 or t>=h-34:
                self.scroll_to(self.top+(-1 if t<0 else 1))
            elif offset<=t<offset+size:
                self.drag = "thumb"
                self.drag_y,self.drag_top = y,self.top
            else:
                self.scroll_to(self.top+(-ui.ROWS if t<offset else ui.ROWS))
        elif item is not None:
            self.index = item
            self.choose()
        else:
            self.menu = None
        self.redraw()

    def slide(self,key,x):
        values=ui.SLIDERS[key][1]
        index=round((len(values)-1)*max(0,min(1,(x-139)/178)))
        self.update(**{key:values[index]})

    def step(self,key,delta):
        values = ui.SLIDERS[key][1]
        i = ui.nearest(key,getattr(self.settings,key))
        self.update(**{key:values[max(0,min(i+delta,len(values)-1))]})

    def target(self,x,y):
        if self.dialog:
            key = ui.hit(ui.DIALOG_KEYS,x,y)
            return None if key=="lang" and self.dialog!="add" else key
        return ui.hit(ui.SHEET,x,y) or ui.hit(ui.LANGUAGE if self.tab else ui.SPEED,x,y)

    def press(self,gesture,count,x,y):
        self.stop_repeat()
        if self.menu:
            self.popup_click(x,y)
            return
        key = self.target(x,y)
        if not key or self.disabled(key):
            return
        if key=="drag":
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,
                                          gesture.get_current_event_time())
            return
        if self.dialog:
            if key in ui.FIELDS:
                self.open_field(key)
            else:
                self.pressed = self.dialog_focus = key
        elif key in ("speed","language"):
            self.action(key)
        elif key=="list":
            self.focused = key
            i = int((y-100)//20)
            if 0<=i<len(self.settings.layouts):
                self.selected=i
                if count==2:
                    self.action("properties")
        elif key in ui.SLIDERS:
            self.drag = self.focused = key
            self.slide(key,x)
        else:
            self.focused = self.pressed = key
        self.redraw()

    def release(self,gesture,count,x,y):
        key = self.pressed
        self.drag = self.pressed = None
        if key and key==self.target(x,y):
            self.action(key)
        self.redraw()

    def motion(self,controller,x,y):
        if self.drag=="thumb" and self.menu:
            count = len(self.choices(self.menu))
            pixels = ui.ROWS*ui.STEP-32-self.thumb()[0]
            self.scroll_to(self.drag_top+round((y-self.drag_y)*(count-ui.ROWS)/pixels))
        elif self.drag in ui.SLIDERS:
            self.slide(self.drag,x)
        elif self.menu:
            n = self.popup_item(x,y)
            if isinstance(n,int):
                self.index = n
                self.redraw()

    def scroll(self,controller,dx,dy):
        delta = 1 if dy>0 else -1
        if self.menu:
            self.scroll_to(self.top+delta*3)
        elif self.dialog and self.dialog_focus in ui.FIELDS:
            self.open_field(self.dialog_focus)
            self.select_row(self.index+delta)
            self.choose()
        elif self.dialog:
            return True
        elif self.focused in ui.SLIDERS:
            self.step(self.focused,-delta)
        elif self.tab:
            self.selected = min(max(0,self.selected+delta),len(self.settings.layouts)-1)
            self.redraw()
        return True

    def field_key(self,key,char,shift):
        steps = {"Down":1,"Up":-1,"Page_Down":ui.ROWS,"Page_Up":-ui.ROWS,
                 "Home":-10000,"End":10000}
        if self.menu:
            if key=="Escape":
                self.menu=None
            elif key in ("Return","KP_Enter","F4","Tab"):
                self.choose()
            elif key in steps:
                self.select_row(self.index+steps[key])
            elif char.isprintable():
                now = time.monotonic()
                self.prefix = (self.prefix if now-self.typed<1 else "")+char
                self.typed = now
                items = self.choices(self.menu)
                name = kb.language if self.menu=="lang" else kb.label
                found = search(items,name,self.prefix,0)
                if found is None:
                    self.prefix=char
                    found=search(items,name,char,self.index+1)
                if found is not None:
                    self.select_row(found)
        elif key=="Escape":
            self.action("back")
        elif key in ("Return","KP_Enter"):
            self.action("back" if self.dialog_focus=="back" else "confirm")
        elif key=="Tab":
            order = ["layout","confirm","back"]
            if self.dialog=="add":
                order.insert(0,"lang")
            self.dialog_focus = order[(order.index(self.dialog_focus)+(-1 if shift else 1))%len(order)]
        elif key=="space" and self.dialog_focus in ("confirm","back"):
            self.action(self.dialog_focus)
        elif self.dialog_focus in ui.FIELDS and (key in steps or key=="F4" or char.isprintable()):
            self.open_field(self.dialog_focus)
            if key not in ("F4","space"):
                self.field_key(key,char,shift)
        self.redraw()

    def key(self,controller,val,code,state):
        key = Gdk.keyval_name(val)
        char = chr(Gdk.keyval_to_unicode(val))
        shift = bool(state&Gdk.ModifierType.SHIFT_MASK)
        ctrl = bool(state&Gdk.ModifierType.CONTROL_MASK)
        alt = bool(state&Gdk.ModifierType.ALT_MASK)
        if key=="ISO_Left_Tab":
            key="Tab"
        if self.dialog:
            self.field_key(key,char,shift)
        elif key=="Escape":
            self.close()
        elif key=="F1":
            self.action("help")
        elif key=="Tab" and ctrl:
            self.set_tab(1-self.tab)
        elif key=="Tab":
            self.stop_repeat()
            page = (["list","add","properties","remove","default",self.settings.shortcut,"indicator"]
                    if self.tab else ["delay","rate","test","blink"])
            order = [k for k in ["tabs",*page,*ui.FOOT] if not self.disabled(k)]
            current = order.index(self.focused) if self.focused in order else 0
            self.focused = order[(current+(-1 if shift else 1))%len(order)]
        elif alt:
            access = ({"l":"list","d":"add","r":"properties","m":"remove","s":"default",
                       "a":"alt_shift","c":"ctrl_shift","n":"none","e":"indicator"}
                      if self.tab else {"d":"delay","r":"rate","c":"test"})
            target=access.get(char.lower())
            if target:
                self.focused=target
                self.action(target)
        elif self.focused=="test" and (char.isprintable() or key=="BackSpace"):
            self.type_sample(code,"\b" if key=="BackSpace" else char)
        elif key in ("Return","KP_Enter","space"):
            if self.focused=="list" and key=="space":
                self.action("properties")
            elif self.focused in (*ui.FOOT,*ui.BUTTONS,*ui.SHORTCUTS,"indicator"):
                self.action(self.focused)
            elif key!="space":
                self.action("ok")
        elif self.focused=="list" and key in ("Up","Down","Home","End"):
            d = {"Up":-1,"Down":1,"Home":-10,"End":10}[key]
            self.selected = min(max(0,self.selected+d),len(self.settings.layouts)-1)
        elif self.focused=="list" and key in ("Delete","Insert"):
            self.action("remove" if key=="Delete" else "add")
        elif key in ("Left","Right","Down","Up","Home","End"):
            delta = {"Left":-1,"Up":-1,"Right":1,"Down":1,"Home":-1000,"End":1000}[key]
            if self.focused in ui.SLIDERS:
                self.step(self.focused,delta)
            elif self.focused=="tabs":
                self.set_tab(1-self.tab)
                self.focused="tabs"
            elif self.focused in ui.SHORTCUTS:
                choices = list(ui.SHORTCUTS)
                self.focused = choices[(choices.index(self.focused)+delta)%len(choices)]
                self.action(self.focused)
        else:
            return False
        self.redraw()
        return True


def launch(app,command):
    window = next((w for w in app.get_windows() if isinstance(w,Keyboard)),None)
    existing = window is not None
    if window is None:
        try:
            window = Keyboard(app,kb.load(),kb.catalog())
        except ERROR as exc:
            command.printerr_literal(str(exc)+"\n")
            return 1
    if "--language" in command.get_arguments() and not window.dialog:
        window.set_tab(1)
    window.present()
    if existing:
        GLib.idle_add(bar_system.recall_applet,APP_ID)
    return 0


if __name__=="__main__":
    app = Gtk.Application(application_id=APP_ID,flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    app.connect("command-line",launch)
    sys.exit(app.run(sys.argv))
