"""Common native-pixel controls for the Notepad dialogs."""
from bar_face import _task_text
import display_controls as ui
import display_type as font
from shutdown_face import RADIO, COLORS


def frame(cr, bounds, title, pressed, active=True, *, resizable=False):
    """The common dialogs have a three-pixel inset, four on the file picker."""
    from display_settings import custom_caption
    original = title
    x,y,w,h = bounds
    edge = 4 if resizable else 3
    cr.save()
    cr.translate(x,y)
    ui.bevel(cr,(0,0,w,h),scroll=True)
    span = w-2*edge-36
    if active:
        # Native captions interpolate in pairs of pixels, ending at the ? button.
        # Fixed dialogs start the ramp underneath their thin outer frame.
        ramp = span if resizable else w-36
        steps = [channel*256//ramp for channel in (16,132,80)]
        for i in range((span+1)//2):
            r,g,b = ((i+int(not resizable))*step//128 for step in steps)
            ui.rect(cr,edge+2*i,edge,2,18,(r<<16)|(g<<8)|(128+b))
        ui.rect(cr,edge+span,edge,36,18,0x1084d0)
    else:
        ui.rect(cr,edge,edge,w-2*edge,18,ui.GRAY)
    cr.push_group()
    left = edge+3
    if title.startswith("F"):
        # The bold MS Sans Serif F has a seven-pixel advance in Font and Find.
        _task_text(cr,"F",left,edge+4,12,True)
        title = title[1:]
        left += 7
    _task_text(cr,title,left,edge+4,span-5,True)
    mask = cr.pop_group()
    shade = 1 if active else 192/255
    cr.set_source_rgb(shade,shade,shade)
    cr.mask(mask)
    custom_caption(cr,(edge,edge,w-2*edge,18),original,active)
    for key,left in (("help",w-edge-36),("close",w-edge-18)):
        down = int(pressed==key)
        ui.bevel(cr,(left,edge+2,16,14),inset=bool(down))
        if key=="help":
            for j,(offset,length) in enumerate(((6,4),(5,6),(5,6),(8,2),(7,2),(7,2),(0,0),(7,2),(7,2))):
                ui.rect(cr,left+offset+down,edge+4+j+down,length,1,ui.BLACK)
                if j in (1,2):
                    ui.rect(cr,left+7+down,edge+4+j+down,2,1,ui.SILVER)
        else:
            for i in range(7):
                for dx in (4+i,10-i):
                    ui.rect(cr,left+dx+down,edge+5+i+down,2,1,ui.BLACK)
    cr.restore()


def radio(cr, x, y, chosen, pressed=False, disabled=False):
    # Win98's 12-pixel option button has a stepped rim with a white highlight.
    for j, row in enumerate(RADIO):
        for i, px in enumerate(row):
            if px == ".":
                continue
            inside = px == "W" and 1 < i < 10 and 1 < j < 10
            ink = ui.SILVER if inside and (pressed or disabled) else COLORS[px]
            ui.rect(cr, x+i, y+j, 1, 1, ink)
    if chosen:
        for j, width in enumerate((2, 4, 4, 2)):
            ui.rect(cr, x+6-width//2, y+4+j, width, 1, ui.GRAY if disabled else ui.BLACK)


def checkbox(cr, x, y, checked, pressed=False):
    ui.bevel(cr, (x,y,13,13), inset=True, fill=ui.SILVER if pressed else ui.WHITE)
    if checked:
        for i, dy in enumerate((0,1,2,1,0,-1,-2)):
            ui.rect(cr, x+3+i, y+5+dy, 1, 3, ui.BLACK)


def combo(cr, bounds, label, focused=False, pressed=False, disabled=False):
    x, y, w, h = bounds
    ui.bevel(cr, bounds, inset=True, fill=ui.SILVER if disabled else ui.WHITE)
    ui.arrow(cr, x+w-18, y+2, down=pressed, disabled=disabled, h=h-4)
    ink = ui.GRAY if disabled else ui.BLACK
    if focused and not disabled:
        box = (x+3, y+3, w-22, h-6)
        ui.rect(cr, *box, ui.NAVY)
        ui.focus_rect(cr, box, 0xffff7f)
        ink = ui.WHITE
    font.draw(cr, ui.clipped(label,w-27), x+5, y+(h-11)//2, ink)


def entry(layer, bounds, text=""):
    """Place an editable GTK field inside an inset frame on the lower canvas."""
    from gi.repository import Gtk
    x, y, w, h = bounds
    field = Gtk.Text(halign=Gtk.Align.START, valign=Gtk.Align.START)
    field.add_css_class("find")
    field.set_width_chars(1)
    field.set_max_width_chars(1)
    field.set_margin_start(x+4)
    field.set_margin_top(y+2)
    field.set_size_request(w-8, h-4)
    field.set_text(text)
    layer.add_overlay(field)
    return field
