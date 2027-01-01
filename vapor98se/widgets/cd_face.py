"""Native-size Windows Memphis CD Player text and recessed metadata fields."""
import cairo
import gi

gi.require_version("Gtk","4.0")
gi.require_version("PangoCairo","1.0")
from gi.repository import Gtk,Pango,PangoCairo
from display_controls import BLACK,WHITE,GRAY,LIGHT,rect
import display_type as font

BROWSE = "Open Library..."


def cut(text,width):
    # Bound the work for long stream metadata. Reserve room for three dots.
    if font.width(text)<=width:
        return text
    room = width-font.width("...")
    for i,char in enumerate(text):
        room -= font._advance(char)
        if room<0:
            return text[:i]+"..."
    return text


def value(cr,text,x,y,width):
    cr.save()
    cr.rectangle(x-1,y-2,width+1,16)
    cr.clip()
    if all(c in font._COLUMNS for c in text):
        font.draw(cr,cut(text,width),x,y)
    else:
        # Keep accents and joined scripts intact for international track names.
        layout = PangoCairo.create_layout(cr)
        opts = cairo.FontOptions()
        opts.set_antialias(cairo.ANTIALIAS_NONE)
        PangoCairo.context_set_font_options(layout.get_context(),opts)
        layout.set_font_description(Pango.FontDescription("Liberation Sans 11px"))
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        layout.set_width(width*Pango.SCALE)
        layout.set_text(text,-1)
        cr.set_source_rgb(0,0,0)
        cr.move_to(x,y+9-round(layout.get_baseline()/Pango.SCALE))
        PangoCairo.show_layout(cr,layout)
    cr.restore()


def draw(cr,w,h,text,caption="",align=0,pressed=False):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    y = (h-11)//2
    if caption:
        font.draw(cr,caption,0,y)
        x = 43
        rect(cr,x,0,w-x,h,WHITE)
        rect(cr,x,0,w-x-1,h-1,GRAY)
        rect(cr,x+1,1,w-x-2,h-2,LIGHT)
        rect(cr,x+1,1,w-x-3,h-3,BLACK)
        rect(cr,x+2,2,w-x-4,h-4,WHITE)
        value(cr,text,x+5,y,w-x-10)
    else:
        font.draw(cr,text,round((w-font.width(text))*align)+int(pressed),y+int(pressed))


class Line(Gtk.DrawingArea):
    def __init__(self,text="",caption="",align=0):
        super().__init__(content_height=20 if caption else 13,hexpand=True)
        self.caption,self.align,self.text = caption,align,None
        self.set_draw_func(self.paint)
        self.set_text(text)

    def set_text(self,text):
        text = " ".join((text or "").replace("\0","").splitlines()).strip()
        if self.text!=text:
            self.text = text
            self.update_property([Gtk.AccessibleProperty.LABEL],[(self.caption+" "+text).strip()])
            if self.caption:
                self.set_tooltip_text(text or None)
            self.queue_draw()

    def paint(self,area,cr,w,h):
        parent = self.get_parent()
        down = isinstance(parent,Gtk.Button) and bool(parent.get_state_flags() & Gtk.StateFlags.ACTIVE)
        draw(cr,w,h,self.text,self.caption,self.align,down)


def library_button():
    button = Gtk.Button()
    button.add_css_class("library")
    button.set_child(Line(BROWSE,align=.5))
    button.update_property([Gtk.AccessibleProperty.LABEL],[BROWSE])
    button.connect("state-flags-changed",lambda b,*_: b.get_child().queue_draw())
    button.set_valign(Gtk.Align.END)
    button.set_vexpand(True)
    return button
