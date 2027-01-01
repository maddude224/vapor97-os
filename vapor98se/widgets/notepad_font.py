"""The Windows 98 Font common dialog, with Notepad's plain-text options."""
import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gtk, Pango, PangoCairo

import display_controls as ui
import display_type as font
from explorer_view import scrollbar
from notepad_controls import combo, entry, frame
from notepad_dialogs import Message


# Measurements from GUIdebook's Windows 98 Font dialog, in native pixels.
WIDTH, HEIGHT = 405, 344
FIELDS = {"family": (14,48,147,21), "style": (168,48,93,21), "size": (269,48,48,21)}
BUTTONS = {"ok": (324,48,68,23), "cancel": (324,74,68,23), "script": (168,277,141,20),
           "help": (366,5,16,14), "close": (384,5,16,14)}
ROWS, STEP = 7, 13
TAB_ORDER = (*FIELDS, "script", "ok", "cancel")
FIXED = "Fixedsys Excelsior"
STYLES = ("Regular", "Italic", "Bold", "Bold Italic")
SIZES = ("8", "9", "10", "11", "12", "14", "16", "18", "20", "22", "24", "26", "28", "36", "48", "72")
SAMPLES = {"Western":"AaBbYyZz", "Central European":"AaČčŐőŽž", "Cyrillic":"АаБбЯя",
           "Greek":"ΑαΒβΓγ", "Turkish":"AaİıŞş", "Baltic":"AaĒēŽž",
           "Hebrew":"אבגד", "Arabic":"أبجدية", "Thai":"ภาษาไทย",
           "Japanese":"あいうえお", "Chinese":"中文示例", "Korean":"가나다라"}
SCRIPTS = tuple(SAMPLES)
MENU = (168, BUTTONS["script"][1] - 2 - STEP*len(SCRIPTS), 141, 2 + STEP*len(SCRIPTS))
TT = (
    "...nnnnnnnn......", "...nn.nn.nn......", "...n..nn..n......",
    "...n..ngggggggg..", "......ngg.gg.gg..", "......ng..gg..g..",
    "......ng..gg..g..", "......nn..gg.....", "....nnnnnngg.....",
    "..........gg.....", "..........gg.....", "........gggggg...", ".................",
)


def _truetype(cr, x, y):
    for dy, line in enumerate(TT):
        for dx, pixel in enumerate(line):
            if pixel != ".":
                ui.rect(cr,x+dx,y+dy,1,1,ui.NAVY if pixel=="n" else ui.GRAY)


def choose(parent):
    dialog = FontDialog(parent)
    dialog.present()
    dialog.focus_field("family")
    return dialog


class FontDialog(Gtk.Window):
    def __init__(self, parent):
        super().__init__(application=parent.get_application(), transient_for=parent,
                         title="Font", modal=True, decorated=False, destroy_with_parent=True,
                         resizable=False, default_width=WIDTH, default_height=HEIGHT)
        self.add_css_class("notepad")
        self.owner = parent
        self.layer = Gtk.Overlay()
        self.canvas = Gtk.DrawingArea(content_width=WIDTH,content_height=HEIGHT,focusable=True)
        self.canvas.set_draw_func(self.paint)
        self.layer.set_child(self.canvas)
        self.set_child(self.layer)
        self.connect("notify::is-active",lambda *_: self.canvas.queue_draw())
        families = {f.get_name() for f in parent.get_pango_context().list_families()}
        families.add(parent.font.get_family() or "monospace")
        families.discard(FIXED)
        self.families = {n:n for n in families}
        self.families["Fixedsys"] = FIXED
        self.items = {"family":sorted(self.families,key=str.casefold), "style":STYLES, "size":SIZES}
        self.entries = {}
        self.selected, self.offset, self.ratios = {}, {}, {}
        self.focus = self.column = "family"
        self.pressed = self.drag = self.menu = None
        self.targets = []
        self.script = 0
        current = parent.font
        points = current.get_size()/Pango.SCALE
        if current.get_family()==FIXED and current.get_size_is_absolute() and points==16:
            points = 9
        elif current.get_size_is_absolute():
            points *= 72/96
        style = int(current.get_style()!=Pango.Style.NORMAL) + 2*int(current.get_weight()>=Pango.Weight.SEMIBOLD)
        family = current.get_family() or "monospace"
        values = {"family":"Fixedsys" if family==FIXED else family, "style":STYLES[style],
                  "size":f"{points:g}"}
        for key, bounds in FIELDS.items():
            field = entry(self.layer,bounds,values[key])
            self.entries[key] = field
            self.offset[key] = 0
            field.connect("changed",self.changed,key)
            field.connect("notify::has-focus",self.focused,key)
            self.changed(field,key)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed",self.press)
        click.connect("released",self.release)
        self.canvas.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion",self.motion)
        self.canvas.add_controller(motion)
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL |
                                               Gtk.EventControllerScrollFlags.DISCRETE)
        wheel.connect("scroll",self.wheel)
        self.canvas.add_controller(wheel)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed",self.key)
        self.add_controller(keys)

    def focused(self, field, _, key):
        if field.has_focus():
            self.focus = self.column = key
            self.menu = None
            self.canvas.queue_draw()

    def focus_field(self,key):
        self.focus = key
        if key in FIELDS:
            self.column = key
            field = self.entries[key]
            field.grab_focus()
            field.select_region(0,-1)
        else:
            self.canvas.grab_focus()
        self.canvas.queue_draw()

    def changed(self,field,key):
        value = field.get_text().strip().casefold()
        rows = self.items[key]
        i = next((idx for idx,row in enumerate(rows) if row.casefold().startswith(value)),None)
        self.selected[key] = i if i is not None and rows[i].casefold()==value else None
        if i is not None and not self.offset[key] <= i < self.offset[key]+ROWS:
            self.scroll(key,i)
        self.canvas.queue_draw()

    def scroll(self,key,offset):
        self.offset[key] = max(0,min(len(self.items[key])-ROWS,round(offset)))
        self.canvas.queue_draw()

    def select(self,key,index):
        rows = self.items[key]
        index = max(0,min(index,len(rows)-1))
        self.entries[key].set_text(rows[index])
        self.focus_field(key)

    def description(self):
        for key in ("family","style"):
            if self.selected[key] is None:
                raise ValueError(key)
        try:
            size = float(self.entries["size"].get_text())
        except ValueError:
            raise ValueError("size") from None
        if not 5 <= size <= 160:
            raise ValueError("size")
        family = self.families[self.items["family"][self.selected["family"]]]
        style = self.selected["style"]
        desc = Pango.FontDescription()
        desc.set_family(family)
        desc.set_weight(Pango.Weight.BOLD if style & 2 else Pango.Weight.NORMAL)
        desc.set_style(Pango.Style.ITALIC if style & 1 else Pango.Style.NORMAL)
        if family==FIXED and size==9:
            # Original Fixedsys was listed as 9 pt. Preserve its native strike.
            desc.set_absolute_size(16*Pango.SCALE)
        else:
            desc.set_size(round(size*Pango.SCALE))
        return desc

    def accept(self):
        try:
            desc = self.description()
        except ValueError as exc:
            key = exc.args[0]
            self.focus_field(key)
            Message(self,{"size":"Size must be a number between 5 and 160.",
                          "family":"Select a font from the Font list.",
                          "style":"Select a style from the Font style list."}[key],title="Font")
            return
        self.destroy()
        self.owner.set_font(desc)
        self.owner.store()

    def draw_list(self,cr,key):
        x,_,w,_ = FIELDS[key]
        ui.bevel(cr,FIELDS[key],inset=True,fill=ui.WHITE)
        ui.bevel(cr,(x,69,w,95),inset=True,fill=ui.WHITE)
        x,w = x+2,w-20
        labels = self.items[key]
        maximum = len(labels)-ROWS
        if maximum>0:
            self.ratios[key] = scrollbar(cr,x+w,71,91,self.offset[key]*STEP,
                                         maximum*STEP,key,self.targets)/STEP
        else:
            ui.rect(cr,x+w,71,16,91,ui.SILVER)
            ui.arrow(cr,x+w,71,up=True,disabled=True)
            ui.arrow(cr,x+w,146,disabled=True)
        for row,label in enumerate(labels[self.offset[key]:self.offset[key]+ROWS]):
            i,y = row+self.offset[key],71+row*STEP
            self.targets.append(((x,y,w,STEP),(key,i)))
            indent = 19 if key=="family" else 0
            if indent and label!="Fixedsys":
                _truetype(cr,x,y)
            selected = i==self.selected[key]
            if selected:
                ui.rect(cr,x+indent,y,w-indent,STEP,ui.NAVY)
            cr.save()
            cr.rectangle(x+indent,y,w-indent,STEP)
            cr.clip()
            font.draw(cr,label,x+indent+1,y+2,ui.WHITE if selected else ui.BLACK)
            cr.restore()

    def sample(self,cr):
        try:
            desc = self.description()
        except ValueError:
            return
        cr.save()
        cr.rectangle(171,193,135,54)
        cr.clip()
        if desc.get_family()==FIXED:
            opts = cairo.FontOptions()
            opts.set_antialias(cairo.ANTIALIAS_NONE)
            opts.set_hint_metrics(cairo.HINT_METRICS_ON)
            cr.set_font_options(opts)
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(desc)
        layout.set_text(SAMPLES[SCRIPTS[self.script]],-1)
        w,h = layout.get_pixel_size()
        cr.move_to(238-w//2,220-h//2)
        cr.set_source_rgb(0,0,0)
        PangoCairo.show_layout(cr,layout)
        cr.restore()
        if desc.get_family()==FIXED:
            font.draw(cr,"This is a screen font.",14,310)
            return
        for i,text in enumerate(("This is a TrueType font.  This font will be used on both your",
                                 "printer and screen.")):
            font.draw(cr,text,14,310+13*i)

    def paint(self,_,cr,width,height):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        frame(cr,(0,0,width,height),"Font",self.pressed,self.is_active())
        self.targets = []
        for key,label,mnemonic in (("family","Font:",0),("style","Font style:",7),("size","Size:",0)):
            font.draw(cr,label,FIELDS[key][0]+1,35,mnemonic=mnemonic)
            self.draw_list(cr,key)
        for key,label in (("ok","OK"),("cancel","Cancel")):
            ui.button(cr,BUTTONS[key],label,default=key==("cancel" if self.focus=="cancel" else "ok"),
                      down=self.pressed==key,focus=self.focus==key)
        ui.group(cr,(168,186,141,64),"Sample")
        self.sample(cr)
        font.draw(cr,"Script:",169,263,mnemonic=3)
        combo(cr,BUTTONS["script"],SCRIPTS[self.script],self.focus=="script",self.menu is not None)
        if self.menu is not None:
            x,y,w,h = MENU
            ui.rect(cr,x,y,w,h,ui.BLACK)
            for i,label in enumerate(SCRIPTS):
                top = y+1+i*STEP
                ui.rect(cr,x+1,top,w-2,STEP,ui.NAVY if i==self.menu else ui.WHITE)
                font.draw(cr,label,x+4,top+2,ui.WHITE if i==self.menu else ui.BLACK)

    def hit(self,x,y):
        if self.menu is not None:
            if ui.contains(MENU,x,y):
                return min(len(SCRIPTS)-1,max(0,int(y-MENU[1]-1)//STEP))
            return None
        for bounds,key in self.targets:
            if ui.contains(bounds,x,y):
                return key
        return next((k for k,b in BUTTONS.items() if ui.contains(b,x,y)),None)

    def press(self,gesture,count,x,y):
        hit = self.hit(x,y)
        if self.menu is not None:
            if isinstance(hit,int):
                self.script = hit
            self.menu = None
        elif isinstance(hit,tuple):
            key,op = hit
            self.column = key
            if isinstance(op,int):
                self.select(key,op)
                if count==2:
                    return self.accept()
            elif op=="drag":
                self.drag = key,y,self.offset[key]
            else:
                self.scroll(key,self.offset[key]+{"up":-1,"down":1,"prev":-ROWS,"next":ROWS}[op])
        elif not hit and 3 <= y < 21:
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,
                                          gesture.get_current_event_time())
        else:
            self.pressed = hit
        self.canvas.queue_draw()

    def release(self,gesture,count,x,y):
        key,self.pressed,self.drag = self.pressed,None,None
        self.canvas.queue_draw()
        if not key or key!=self.hit(x,y):
            return
        if key in ("close","cancel"):
            self.destroy()
        elif key=="ok":
            self.accept()
        elif key=="script":
            self.focus_field("script")
            self.menu = self.script
        elif key=="help":
            Message(self,"Select a font, style and point size. Script changes the sample alphabet. "
                    "Choose OK to use this font in Notepad.",title="Font Help")

    def motion(self,_,x,y):
        if self.drag:
            key,start,offset = self.drag
            self.scroll(key,offset+(y-start)*self.ratios[key])
        elif self.menu is not None:
            index = self.hit(x,y)
            if isinstance(index,int) and index!=self.menu:
                self.menu = index
                self.canvas.queue_draw()
        else:
            for key,(left,_,w,_) in FIELDS.items():
                if left<=x<left+w:
                    self.column = key

    def wheel(self,_,dx,dy):
        if self.menu is None:
            self.scroll(self.column,self.offset[self.column]+dy*3)
        else:
            self.menu = max(0,min(len(SCRIPTS)-1,self.menu+int(dy)))
            self.canvas.queue_draw()
        return True

    def key(self,_,keyval,code,mods):
        name = Gdk.keyval_name(keyval) or ""
        alt = mods & Gdk.ModifierType.ALT_MASK
        delta = {"Up":-1,"Down":1,"Page_Up":-ROWS,"Page_Down":ROWS}
        if self.menu is not None:
            if name in delta:
                self.menu = max(0,min(len(SCRIPTS)-1,self.menu+delta[name]))
            elif name in ("Escape","F4","Return","KP_Enter","Tab"):
                if name!="Escape":
                    self.script = self.menu
                self.menu = None
            self.canvas.queue_draw()
        elif name=="Escape":
            self.destroy()
        elif name in ("Tab","ISO_Left_Tab"):
            direction = -1 if name=="ISO_Left_Tab" or mods&Gdk.ModifierType.SHIFT_MASK else 1
            self.focus_field(TAB_ORDER[(TAB_ORDER.index(self.focus)+direction)%len(TAB_ORDER)])
        elif name in ("Return","KP_Enter") or (name=="space" and self.focus in ("ok","cancel")):
            self.destroy() if self.focus=="cancel" else self.accept()
        elif alt and name.lower() in ("f","s","y","i"):
            self.focus_field({"f":"family","s":"size","y":"style","i":"script"}[name.lower()])
        elif name=="F4" or (self.focus=="script" and (name=="space" or (alt and name=="Down"))):
            self.focus_field("script")
            self.menu = self.script
        elif name in delta and self.focus in FIELDS:
            value = self.selected[self.focus]
            self.select(self.focus,self.offset[self.focus] if value is None else value+delta[name])
        elif name in delta and self.focus=="script":
            self.script = max(0,min(len(SCRIPTS)-1,self.script+delta[name]))
            self.canvas.queue_draw()
        else:
            return False
        return True
