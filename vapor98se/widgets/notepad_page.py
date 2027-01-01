"""Memphis Notepad Page Setup. Commit the private draft only on OK."""
import math

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gtk, Gdk

import display_controls as ui
import display_type as font
from keyboard_face import hit
from notepad_controls import combo, radio, entry, frame
from notepad_dialogs import Message
from notepad_print import HEADER, FOOTER, MARGINS, default_page

W, H = 537, 343
PAPERS = {"Letter": "na_letter", "A4": "iso_a4", "Legal": "na_legal",
          "Executive": "na_executive", "A3": "iso_a3", "A5": "iso_a5",
          "B5 (JIS)": "jis_b5", "Tabloid": "na_ledger", "Envelope #10": "na_number-10"}
SOURCES = {"Automatically Select": None, "Manual Feed": "manual",
           "Upper Tray": "upper", "Lower Tray": "lower", "Envelope": "envelope"}
FIELDS = {"left": (183,155,42,21), "right": (296,155,42,21),
          "top": (183,189,42,21), "bottom": (296,189,42,21),
          "header": (86,239,262,21), "footer": (86,270,262,21)}
BUTTONS = {"ok": (287,304,75,23), "cancel": (368,304,75,23), "printer": (449,304,75,23)}
TARGETS = {**FIELDS, **BUTTONS, "help": (W-39,5,16,14), "close": (W-21,5,16,14),
           "size": (99,59,238,21), "source": (99,90,238,21),
           "portrait": (27,154,79,20), "landscape": (27,188,79,20)}
SHORTCUTS = {"z":"size", "s":"source", "p":"portrait", "l":"landscape", "e":"left",
             "r":"right", "t":"top", "b":"bottom", "h":"header", "f":"footer", "n":"printer"}
ORIENT = ("portrait", "landscape")


def preview(cr, page, margins):
    """Draw the scaled sheet, offset shadow and tiny blocks of sample text."""
    width, height = page.get_paper_width(Gtk.Unit.INCH), page.get_paper_height(Gtk.Unit.INCH)
    scale = min(130/max(width,height), 132/width, 216/height)
    w, h = round(scale*width), round(scale*height)
    x, y = 443-w//2, 161-h//2
    ui.rect(cr, x+8, y+8, w, h, ui.GRAY)
    ui.rect(cr, x, y, w, h, ui.BLACK)
    ui.rect(cr, x+1, y+1, w-2, h-2, ui.WHITE)
    if not margins:
        return
    left = x+max(2,round(scale*margins["left"]))
    top = y+max(2,round(scale*margins["top"]))
    right = x+w-max(2,round(scale*margins["right"]))
    bottom = y+h-max(2,round(scale*margins["bottom"]))
    for i in range(left,right,2):
        for j in (top,bottom):
            ui.rect(cr,i,j,1,1,ui.GRAY)
    for j in range(top,bottom,2):
        for i in (left,right):
            ui.rect(cr,i,j,1,1,ui.GRAY)
    for row, yy in enumerate(range(top+2,bottom-1,3)):
        # Resemble the tiny broken lines on the original preview, without
        # exposing any of the document being edited.
        line = (52, 78, 39, 63, 95, 57, 44, 80, 50, 68, 34, 66, 97)[row % 13]
        end = left+round((right-left-2)*line/100)
        xx = left+2
        while xx < end:
            length = min(end-xx, 2+(row*3+xx*7)%9)
            ui.rect(cr,xx,yy,length,1,ui.BLACK)
            if (xx+row)%3:
                ui.rect(cr,xx,yy+1,max(1,length-1),1,ui.GRAY)
            xx += length+1


class PageSetup(Gtk.Window):
    def __init__(self, parent):
        super().__init__(application=parent.get_application(), transient_for=parent,
                         title="Page Setup", decorated=False, modal=True, resizable=False,
                         destroy_with_parent=True, default_width=W, default_height=H)
        self.owner = parent
        self.add_css_class("notepad")
        old = getattr(parent, "_page_setup", None)
        self.page = old.copy() if old else default_page()
        old = getattr(parent, "_print_settings", None)
        self.settings = old.copy() if old else Gtk.PrintSettings()
        self.papers = {key: Gtk.PaperSize.new(name) for key,name in PAPERS.items()}
        paper = self.page.get_paper_size()
        self.paper = next((k for k,p in self.papers.items() if p.get_name()==paper.get_name()),
                          paper.get_display_name())
        self.papers[self.paper] = paper
        self.sources = dict(SOURCES)
        source = self.settings.get_default_source() or None
        self.source = next((k for k,v in SOURCES.items() if v==source), source)
        self.sources[self.source] = source
        self.printer = self.settings.get_printer() or "System Default"
        self.printers = list(dict.fromkeys(("System Default",self.printer)))
        self.discovering = False
        self.menu = self.pressed = None
        self.focus = "size"
        self.layer = Gtk.Overlay()
        self.set_child(self.layer)
        self.canvas = Gtk.DrawingArea(content_width=W, content_height=H, focusable=True)
        self.canvas.set_draw_func(self.paint)
        self.layer.set_child(self.canvas)
        self.fields = {}
        initial = {key: f'{getattr(self.page, f"get_{key}_margin")(Gtk.Unit.INCH):.4f}'.rstrip("0").rstrip(".")
                   for key in MARGINS}
        initial.update(header=getattr(parent,"_header",HEADER), footer=getattr(parent,"_footer",FOOTER))
        for key,bounds in FIELDS.items():
            field = entry(self.layer,bounds,initial[key])
            field.connect("notify::has-focus",self.field_focus,key)
            field.connect("changed",lambda *_:self.canvas.queue_draw())
            self.fields[key] = field
        # A top layer lets dropdowns cover the actual text entries.
        self.sheet = Gtk.DrawingArea(visible=False)
        self.sheet.set_draw_func(self.draw_menu)
        self.layer.add_overlay(self.sheet)
        for area in (self.sheet,self.canvas):
            click = Gtk.GestureClick(button=1)
            click.connect("pressed",self.press)
            click.connect("released",self.release)
            area.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion",self.motion)
        self.sheet.add_controller(motion)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed",self.key)
        self.add_controller(keys)
        self.connect("notify::is-active",lambda *_:self.canvas.queue_draw())

    @property
    def orientation(self):
        landscape = (Gtk.PageOrientation.LANDSCAPE,Gtk.PageOrientation.REVERSE_LANDSCAPE)
        return "landscape" if self.page.get_orientation() in landscape else "portrait"

    def margins(self):
        values = {}
        for key in MARGINS:
            try:
                n = float(self.fields[key].get_text().strip().replace(",","."))
                if not math.isfinite(n) or n < 0:
                    raise ValueError
            except ValueError:
                raise ValueError(f"Enter a non-negative number for the {key} margin.") from None
            values[key] = n
        if (values["left"]+values["right"] > self.page.get_paper_width(Gtk.Unit.INCH)-.5 or
                values["top"]+values["bottom"] > self.page.get_paper_height(Gtk.Unit.INCH)-1):
            raise ValueError("The margins are too large for the selected paper size.")
        return values

    def accept(self):
        try:
            values = self.margins()
        except ValueError as error:
            Message(self,str(error))
            return
        for side,inches in values.items():
            getattr(self.page,f"set_{side}_margin")(inches,Gtk.Unit.INCH)
        self.settings.set_paper_size(self.page.get_paper_size())
        self.settings.set_orientation(self.page.get_orientation())
        if self.sources[self.source]:
            self.settings.set_default_source(self.sources[self.source])
        else:
            self.settings.unset("default-source")
        if self.printer == "System Default":
            self.settings.unset("printer")
        else:
            self.settings.set_printer(self.printer)
        self.owner._page_setup, self.owner._print_settings = self.page,self.settings
        self.owner._header = self.fields["header"].get_text()
        self.owner._footer = self.fields["footer"].get_text()
        self.destroy()

    def paint(self, _, cr, w, h):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        frame(cr,(0,0,w,h),self.get_title(),self.pressed,self.is_active())
        for bounds,title in (((15,40,335,85),"Paper"), ((361,40,162,251),"Preview"),
                             ((15,139,96,85),"Orientation"), ((123,139,227,85),"Margins (inches)")):
            ui.group(cr,bounds,title)
        for label,x,y,mnemonic in (("Size:",27,64,2), ("Source:",27,95,0),
                                      ("Left:",134,160,1), ("Right:",248,160,0),
                                      ("Top:",134,194,0), ("Bottom:",248,194,0),
                                      ("Header:",15,244,0), ("Footer:",15,275,0)):
            font.draw(cr,label,x,y,mnemonic=mnemonic)
        for key,value in (("size",self.paper),("source",self.source)):
            combo(cr,TARGETS[key],value,self.focus==key,self.menu==key or self.pressed==key)
        for key in ORIENT:
            x,y = TARGETS[key][:2]
            radio(cr,x,y+4,self.orientation==key,self.pressed==key)
            label = key.title()
            font.draw(cr,label,x+18,y+5,mnemonic=0)
            if self.focus==key:
                ui.focus_rect(cr,(x+16,y+3,font.width(label)+4,15))
        for bounds in FIELDS.values():
            ui.bevel(cr,bounds,inset=True,fill=ui.WHITE)
        for key,label in (("ok","OK"), ("cancel","Cancel"), ("printer","Printer...")):
            default = self.focus if self.focus in BUTTONS else "ok"
            ui.button(cr,BUTTONS[key],label,down=self.pressed==key,default=key==default,
                      focus=self.focus==key,mnemonic=3 if key=="printer" else None)
        try:
            margins = self.margins()
        except ValueError:
            margins = None
        preview(cr,self.page,margins)

    def field_focus(self, field, _, key):
        if field.has_focus():
            self.focus = key
            self.canvas.queue_draw()

    def select(self, key):
        self.focus = key
        if key in self.fields:
            self.fields[key].grab_focus()
            self.fields[key].select_region(0,-1)
        else:
            self.canvas.grab_focus()
        self.canvas.queue_draw()

    def choose(self, key):
        if key in ("cancel","close"):
            self.destroy()
            return
        if key=="ok":
            self.accept()
            return
        self.select(key)
        if key in ORIENT:
            self.page.set_orientation(Gtk.PageOrientation.LANDSCAPE if key=="landscape"
                                      else Gtk.PageOrientation.PORTRAIT)
        elif key in ("size","source","printer","help"):
            if key=="printer" and not self.discovering:
                self.discovering = True
                Gtk.enumerate_printers(self.found_printer,None,False)
            self.menu = key
            self.index = 0
            if key!="help":
                current = {"size":self.paper,"source":self.source,"printer":self.printer}
                self.index = self.options().index(current[key])
            self.sheet.set_visible(True)
            self.sheet.queue_draw()
        self.canvas.queue_draw()

    def found_printer(self, printer, *_):
        if not self.get_visible():
            return True
        name = printer.get_name()
        if name and name not in self.printers:
            self.printers.append(name)
            self.sheet.queue_draw()
        return False

    def options(self):
        return {"size":list(self.papers),"source":list(self.sources),"printer":self.printers}[self.menu]

    def dismiss(self):
        self.menu = None
        self.sheet.set_visible(False)
        self.canvas.queue_draw()

    def pick(self, index):
        label = self.options()[index]
        if self.menu=="size":
            self.paper = label
            self.page.set_paper_size(self.papers[label])
        elif self.menu=="source":
            self.source = label
        else:
            self.printer = label
        self.dismiss()

    def list_area(self):
        rows = min(16,len(self.options()))
        h = rows*16+2
        if self.menu=="printer":
            return 286,304-h,238,h
        x,y,w,height = TARGETS[self.menu]
        return x,y+height,w,h

    def draw_menu(self, _, cr, w, h):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        if self.menu=="help":
            lines = ("Header and footer commands", "&f   File name        &p   Page number",
                     "&d   Date               &t   Time", "&l   Left     &c   Center     &r   Right",
                     "&&   Print an ampersand")
            ui.rect(cr,113,124,240,84,ui.BLACK)
            ui.rect(cr,110,121,240,84,ui.BLACK)
            ui.rect(cr,111,122,238,82,0xffffe1)
            for i,line in enumerate(lines):
                font.draw(cr,line,119,128+15*i)
        elif self.menu:
            first = max(0,self.index-15)
            ui.popup(cr,self.list_area(),[ui.clipped(s,227) for s in self.options()[first:first+16]],
                     self.index-first)

    def row_at(self, x, y):
        if self.menu!="help":
            box = self.list_area()
            if ui.contains(box,x,y):
                index = int((y-box[1]-1)//16)
                if 0 <= index < min(len(self.options()),16):
                    return max(0,self.index-15)+index
        return None

    def motion(self, _, x, y):
        if self.menu and (i := self.row_at(x,y)) is not None:
            self.index = i
            self.sheet.queue_draw()

    def press(self, gesture, count, x, y):
        if self.menu:
            i = self.row_at(x,y)
            self.dismiss() if i is None else self.pick(i)
            return
        key = hit(TARGETS,x,y)
        if not key and 3 <= y < 21:
            self.get_surface().begin_move(gesture.get_current_event_device(),1,x,y,
                                          gesture.get_current_event_time())
        self.pressed = key
        self.canvas.queue_draw()

    def release(self, gesture, count, x, y):
        key, self.pressed = self.pressed,None
        self.canvas.queue_draw()
        if key and key==hit(TARGETS,x,y):
            self.choose(key)

    def key(self, _, keyval, code, mods):
        name = Gdk.keyval_name(keyval) or ""
        if self.menu=="help":
            self.dismiss()
        elif self.menu:
            if name in ("Return","KP_Enter","space"):
                self.pick(self.index)
            elif name in ("Escape","Tab","F4"):
                self.dismiss()
            elif name in ("Up","Down","Home","End"):
                n = len(self.options())
                self.index = {"Up":max(0,self.index-1),"Down":min(n-1,self.index+1),
                              "Home":0,"End":n-1}[name]
                self.sheet.queue_draw()
        elif name=="Escape":
            self.destroy()
        elif name=="F1":
            self.choose("help")
        elif name in ("Return","KP_Enter"):
            self.choose(self.focus if self.focus in BUTTONS else "ok")
        elif mods & Gdk.ModifierType.ALT_MASK and name.lower() in SHORTCUTS:
            self.choose(SHORTCUTS[name.lower()])
        elif name in ("Tab","ISO_Left_Tab"):
            order = ["size","source",self.orientation,*FIELDS,*BUTTONS]
            idx = order.index(self.focus) if self.focus in order else -1
            self.select(order[(idx+(-1 if mods & Gdk.ModifierType.SHIFT_MASK else 1))%len(order)])
        elif self.focus in ORIENT and name in ("Up","Down","Left","Right"):
            self.choose("landscape" if self.orientation=="portrait" else "portrait")
        elif self.focus in ("size","source") and name in ("F4","Down","Up","space"):
            self.choose(self.focus)
        elif name=="space" and self.focus in (*BUTTONS,*ORIENT):
            self.choose(self.focus)
        else:
            return False
        return True
