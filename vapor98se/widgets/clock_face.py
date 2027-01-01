"""Win98 Date and Time property sheet for the expanded desktop clock."""
from datetime import timezone
from math import cos, pi, sin

import cairo

import bar_face
import clock_zone
import display_type as font
from display_controls import BLACK, WHITE, SILVER, GRAY, NAVY, bevel, clipped, group, rect


def dial(cr, x, y, radius, now):
    """Two stepped bevels, cyan minute dots and the classic triangular hands."""
    cr.save()
    cr.translate(x, y)
    def point(ticks, length):
        return round(sin(ticks*pi/30)*length), -round(cos(ticks*pi/30)*length)

    for inset, dark, light in ((0, GRAY, WHITE), (1, BLACK, 0xDFDFDF)):
        for angle, color in ((.75*pi, dark), (1.75*pi, light)):
            cr.set_source_rgb((color>>16)/255, ((color>>8)&255)/255, (color&255)/255)
            cr.arc(0, 0, radius-inset, angle, angle+pi)
            cr.fill()
    cr.set_source_rgb(1, 1, 1)
    cr.arc(0, 0, radius-2, 0, 2*pi)
    cr.fill()
    for i in range(60):
        a,b = point(i, radius-9)
        if i % 5 == 0:
            rect(cr, a-2, b-2, 5, 5, 0x008080)
            rect(cr, a-2, b-2, 4, 4, 0x00D7D7)
        else:
            rect(cr, a-1, b-1, 2, 2, 0x008080)
    for ticks, length in ((now.hour*5 + now.minute/12, .54), (now.minute+now.second/60, .77)):
        cr.set_source_rgb(0, 0, .35)
        cr.move_to(*point(ticks, radius*length))
        for shift in (15, 30, 45):
            cr.line_to(*point(ticks+shift, 7 if shift==30 else 4))
        cr.fill()
    cr.set_line_width(1)
    cr.set_source_rgb(.85, 0, 0)
    cr.move_to(*point(now.second+30, radius*.22))
    cr.line_to(*point(now.second, radius*.83))
    cr.stroke()
    rect(cr, -2, -2, 5, 5, BLACK)
    rect(cr, -1, -1, 3, 3, SILVER)
    cr.restore()


def centered(cr, value, x, y, scale=1, color=BLACK):
    cr.save()
    cr.translate(x-font.width(value)*scale//2, y)
    cr.scale(scale, scale)
    font.draw(cr, value, 0, 0, color)
    cr.restore()


def readout(cr, box, title, now):
    x,y,w,h = box
    group(cr, box, title)
    wide = w >= 300
    if wide:
        radius = min((h-34)//2, (w-165)//2, 85)
        dial(cr, x+radius+14, y+h//2+2, radius, now)
        x += 2*radius+20
        w -= 2*radius+20
    mid, baseline = x+w//2, y+h//2
    scale = 3 if w > 175 else 2
    length = min(w-18, 51*scale)
    bevel(cr, (mid-length//2, baseline-24, length, 11*scale+10), inset=True, fill=WHITE)
    centered(cr, now.strftime("%H:%M:%S"), mid, baseline-18, scale)
    centered(cr, now.strftime("%A"), mid, baseline-42, color=NAVY)
    centered(cr, now.strftime("%d %B %Y"), mid, baseline+28)


class WorldClock:
    def __init__(self):
        self.chart = self.key = None

    def draw(self, area, cr, width, height):
        if width < 230 or height < 295:
            return
        name, local = clock_zone.local_time()
        utc = local.astimezone(timezone.utc)
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        rect(cr, 0, 0, width, height, SILVER)
        clocks = 214 if width >= 760 else 154 if width >= 615 else 111
        top = height-clocks
        group(cr, (0, 6, width, top-19), "Time Zone")
        bevel(cr, (11, 20, width-22, 25), inset=True, fill=WHITE)
        bar_face.icon(cr, "clock", 16, 24)
        label = clock_zone.offset(local)
        font.draw(cr, clipped(name, width-68-font.width(label)), 38, 27)
        font.draw(cr, label, width-20-font.width(label), 27, NAVY)
        w, h = width-26, top-80
        bevel(cr, (11, 53, w+4, h+4), inset=True, fill=BLACK)
        key = w, h, name, int(utc.timestamp())//300, local.utcoffset()
        if self.key != key:
            from clock_map import render
            self.chart = render(w, h, name, clock_zone.locations().get(name), local)
            self.key = key
        cr.set_source_surface(self.chart, 13, 55)
        cr.paint()
        half = (width-9)//2
        readout(cr, (0, top, half, clocks), "Local time", local)
        readout(cr, (half+9, top, width-half-9, clocks), "Universal time (UTC)", utc)
