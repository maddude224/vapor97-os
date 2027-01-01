"""Native 404 x 448 Keyboard Properties sheet, using the SE pixel controls."""
from functools import lru_cache
from pathlib import Path
import cairo

import bar_face
import display_type as font
from display_controls import (BLACK, WHITE, GRAY, LIGHT, NAVY, SILVER, arrow, bevel,
                              button, clipped, contains, focus_rect, group, rect)
from display_face import _bevel, _bold
import keyboard_model as kb

WIDTH, HEIGHT = 404, 448
TABS = ((11, 53, "Speed"), (53, 114, "Language"))
FOOT = {"ok": ((158, 415, 75, 23), "OK", None),
        "cancel": ((239, 415, 75, 23), "Cancel", None),
        "apply": ((320, 415, 75, 23), "Apply", 0)}
BUTTONS = {"add": ((33, 202, 108, 23), "Add...", 1),
           "properties": ((147, 202, 108, 23), "Properties", 1),
           "remove": ((261, 202, 108, 23), "Remove", 2),
           "default": ((261, 236, 108, 23), "Set as Default", 0)}
SHORTCUTS = {"alt_shift": (34, "Left Alt+Shift", 5),
             "ctrl_shift": (130, "Ctrl+Shift", 0), "none": (209, "None", 0)}
LANGUAGE = {"list": (33, 98, 336, 85), "indicator": (25, 341, 157, 15),
            **{k: v[0] for k, v in BUTTONS.items()},
            **{k: (x, 300, font.width(name)+20, 18) for k,(x,name,_) in SHORTCUTS.items()}}
# Long to short, slow to fast. Include Omarchy's stock 40 characters/sec.
SLIDERS = {"delay": (111, (1000, 750, 500, 250)),
           "rate": (188, tuple(range(2, 32)) + (35, 40)),
           "blink": (337, (0, 2000, 1800, 1600, 1400, 1200, 1000, 900, 800, 600, 400))}
SPEED = {k: (127, y, 205, 29) for k, (y, _) in SLIDERS.items()}
SPEED["test"] = (46, 253, 311, 22)
SHEET = {"help": (365, 5, 16, 14), "close": (383, 5, 16, 14),
         "speed": (9, 29, 44, 21), "language": (53, 29, 64, 21),
         "drag": (3, 3, 398, 18), **{k: v[0] for k, v in FOOT.items()}}
DIALOG = (22, 131, 360, 166)
FIELDS = {"lang": (128, 172, 238, 21), "layout": (128, 209, 238, 21)}
DIALOG_KEYS = {"dismiss": (361, 136, 16, 14), **FIELDS,
               "confirm": (206, 259, 75, 23), "back": (291, 259, 75, 23)}
ROWS = 10
STEP = 16


def hit(items, x, y):
    return next((k for k, bounds in items.items() if contains(bounds, x, y)), None)


def frame(cr, bounds, title, pressed, active=True, help_button=True, icon=None):
    from display_settings import custom_caption
    x,y,w,h = bounds
    cr.save()
    cr.translate(x,y)
    rect(cr,0,0,w,h,SILVER)
    _bevel(cr,0,0,w,h,LIGHT,BLACK)
    _bevel(cr,1,1,w-2,h-2,WHITE,GRAY)
    if active:
        gradient = cairo.LinearGradient(3,0,w-39,0)
        gradient.add_color_stop_rgb(0,0,0,128/255)
        gradient.add_color_stop_rgb(1,16/255,132/255,208/255)
        cr.set_source(gradient)
        cr.rectangle(3,3,w-6,18)
        cr.fill()
    else:
        rect(cr,3,3,w-6,18,GRAY)
    if icon:
        bar_face.icon(cr,icon,5,4)
    cr.push_group()
    left = 24 if icon else 6
    bar_face._task_text(cr,title,left,7,w-46-left,True)
    mask = cr.pop_group()
    tint = 1 if active else 192/255
    cr.set_source_rgb(tint,tint,tint)
    cr.mask(mask)
    if custom_caption(cr, (3,3,w-6,18), title, active, left-3, 36 if help_button else 18) and icon:
        bar_face.icon(cr,icon,5,4)
    if help_button:
        down = int(pressed=="help")
        bevel(cr,(w-39,5,16,14),inset=bool(down))
        _bold(cr,"?",w-34+down,7+down,BLACK)
    down = int(pressed==("close" if help_button else "dismiss"))
    bevel(cr,(w-21,5,16,14),inset=bool(down))
    for i in range(7):
        rect(cr,w-17+i+down,8+i+down,2,1,BLACK)
        rect(cr,w-11-i+down,8+i+down,2,1,BLACK)
    cr.restore()


def tabs(cr, active, focus, labels=TABS, width=WIDTH, height=HEIGHT):
    _bevel(cr,9,49,width-18,height-88,WHITE,BLACK)
    _bevel(cr,10,50,width-20,height-90,LIGHT,GRAY)
    for i in [n for n in range(len(labels)) if n != active] + [active]:
        x,end,label = labels[i]
        on = i==active
        top = 31-2*on
        x -= 2*on
        w = end+2*on-x
        if on:
            rect(cr,x+2,top+2,w-4,49-top,SILVER)
        rect(cr,x+2,top,w-4,1,WHITE)
        rect(cr,x+1,top+1,1,1,WHITE)
        rect(cr,x,top+2,1,47-top+on,WHITE)
        rect(cr,x+2,top+1,w-4,1,LIGHT)
        rect(cr,x+1,top+2,1,47-top+on,LIGHT)
        rect(cr,x+w-2,top+1,1,1,BLACK)
        rect(cr,x+w-1,top+2,1,47-top+on,BLACK)
        rect(cr,x+w-2,top+2,1,47-top+on,GRAY)
        if on:
            rect(cr,x+2,49,w-4,2,SILVER)
            if focus:
                focus_rect(cr,(x+4,32,w-8,15))
        font.draw(cr,label,x+(8 if on else 7),top+5)


def buttons(cr, window, items):
    for key,(bounds,name,mnemonic) in items.items():
        button(cr,bounds,name,down=key==window.pressed,focus=key==window.focused,
               default=key=="ok",disabled=window.disabled(key),mnemonic=mnemonic)


def radio(cr,x,y,chosen,pressed):
    for dy,width in enumerate((5,9,11,11,13,13,13,13,13,11,11,9,5)):
        dx = (13-width)//2
        rect(cr,x+dx,y+dy,width,1,GRAY if dy<7 else WHITE)
        if 1 <= dy <= 11:
            rect(cr,x+dx+1,y+dy,width-2,1,BLACK if dy<7 else LIGHT)
        if 2 <= dy <= 10:
            n = (5,7,9,9,9,9,9,7,5)[dy-2]
            rect(cr,x+(13-n)//2,y+dy,n,1,SILVER if pressed else WHITE)
    if chosen:
        rect(cr,x+5,y+4,3,5,BLACK)
        rect(cr,x+4,y+5,5,3,BLACK)


def language_page(cr, w):
    settings = w.settings
    group(cr,(24,68,356,204),"Installed keyboard languages and layouts")
    font.draw(cr,"Language:",34,84,mnemonic=0)
    font.draw(cr,"Layout:",335,84)
    bevel(cr,LANGUAGE["list"],inset=True,fill=WHITE)
    for i,layout in enumerate(settings.layouts):
        y = 100+i*20
        selected = i==w.selected
        if selected:
            rect(cr,35,y,332,20,NAVY)
            if w.focused=="list":
                focus_rect(cr,(35,y,332,20),WHITE)
        code = kb.badge(layout).capitalize()
        if selected and font.width(code)<=16:
            rect(cr,41,y+2,16,16,WHITE)
            font.draw(cr,code,41+(16-font.width(code))//2,y+5,NAVY)
        else:
            bar_face.language_badge(cr,code,41,y+2)
        color = WHITE if selected else BLACK
        left = clipped(kb.language(layout),151)
        right = clipped("United States 101" if layout==kb.Layout("us") else kb.label(layout),
                        295-font.width(left))
        font.draw(cr,left,59,y+5,color)
        font.draw(cr,right,365-font.width(right),y+5,color)
    buttons(cr,w,BUTTONS)
    font.draw(cr,"Default language:",34,243)
    font.draw(cr,clipped(kb.language(settings.layouts[0]),127),127,243)
    group(cr,(24,285,357,46),"Switch languages")
    for key,(x,text,mnemonic) in SHORTCUTS.items():
        radio(cr,x,302,settings.shortcut==key,w.pressed==key)
        font.draw(cr,text,x+18,304,mnemonic=mnemonic)
        if key==w.focused:
            focus_rect(cr,(x+16,301,font.width(text)+5,15))
    bevel(cr,(25,342,13,13),inset=True,fill=SILVER if w.pressed=="indicator" else WHITE)
    if settings.indicator:
        for i,dy in enumerate((5,6,7,6,5,4,3)):
            rect(cr,28+i,342+dy,1,3,BLACK)
    font.draw(cr,"Enable indicator on taskbar",44,343,mnemonic=0)
    if w.focused=="indicator":
        focus_rect(cr,(42,340,134,16))


@lru_cache(maxsize=2)
def sprite(name):
    return cairo.ImageSurface.create_from_png(str(Path(__file__).with_name(name+".png")))


def tick(index,count):
    return 139+round(178*index/(count-1))


def nearest(key,value):
    values = SLIDERS[key][1]
    return min(range(len(values)), key=lambda i: abs(values[i]-value))


def slider(cr,key,value,focused):
    y,values = SLIDERS[key]
    n = len(values)
    if focused:
        focus_rect(cr,SPEED[key])
    _bevel(cr,133,y+9,191,4,GRAY,WHITE)
    _bevel(cr,134,y+10,189,2,BLACK,LIGHT)
    for i in range(n):
        rect(cr,tick(i,n),y+24,1,4,BLACK)
    x = tick(nearest(key,value),n)-5
    rect(cr,x,y+1,11,15,SILVER)
    _bevel(cr,x,y+1,11,16,WHITE,BLACK)
    _bevel(cr,x+1,y+2,9,14,LIGHT,GRAY)
    for k in range(6):
        rect(cr,x+k,y+15+k,11-2*k,1,SILVER)
        rect(cr,x+k,y+15+k,1,1,WHITE)
        rect(cr,x+10-k,y+15+k,1,1,BLACK)


def speed_page(cr,w):
    group(cr,(24,68,356,231),"Character repeat")
    group(cr,(24,312,356,74),"Cursor blink rate")
    for name,y in (("keyboard_delay",91),("keyboard_repeat_rate",165)):
        cr.set_source_surface(sprite(name),45,y)
        cr.paint()
    font.draw(cr,"Repeat delay:",97,91,mnemonic=7)
    font.draw(cr,"Repeat rate:",97,166,mnemonic=7)
    for y,a,b in ((115,"Long","Short"),(191,"Slow","Fast"),(341,"Slow","Fast")):
        font.draw(cr,a,97,y)
        font.draw(cr,b,332,y)
    font.draw(cr,"Click here and hold down a key to test repeat rate:",46,231,mnemonic=0)
    for key in SLIDERS:
        slider(cr,key,getattr(w.settings,key),w.focused==key)
    bevel(cr,SPEED["test"],inset=True,fill=WHITE)
    if w.cursor_on:
        rect(cr,57,344,12,13,BLACK)
    w.draw_sample(cr)


def dialog(cr,w):
    adding = w.dialog=="add"
    title = "Add Language" if adding else "Keyboard Layout Properties"
    frame(cr,DIALOG,title,w.pressed,True,False)
    for key,(x,y,b,h) in FIELDS.items():
        font.draw(cr,"Language:" if key=="lang" else "Keyboard layout:",38,y+6,mnemonic=0)
        item = w.choices(key)[w.index] if key==w.menu else w.choice
        text = kb.language(item) if key=="lang" else kb.label(item)
        if key=="lang" and not adding:
            font.draw(cr,clipped(text,b),x+3,y+6)
            continue
        bevel(cr,(x,y,b,h),inset=True,fill=WHITE)
        focused = key==w.dialog_focus
        if focused:
            rect(cr,x+3,y+3,b-22,h-6,NAVY)
            focus_rect(cr,(x+3,y+3,b-22,h-6),WHITE)
        font.draw(cr,clipped(text,b-29),x+5,y+6,WHITE if focused else BLACK)
        arrow(cr,x+b-18,y+2,down=w.menu==key,h=17)
    for key,label in (("confirm","OK"),("back","Cancel")):
        button(cr,DIALOG_KEYS[key],label,default=key=="confirm",
               focus=w.dialog_focus==key,down=w.pressed==key)
    if w.menu:
        values=w.choices(w.menu)
        x,y,b,h = w.popup_bounds()
        rect(cr,x,y,b,h,BLACK)
        rect(cr,x+1,y+1,b-2,h-2,WHITE)
        scroll = len(values)>ROWS
        width = b-2-16*scroll
        for n,layout in enumerate(values[w.top:w.top+ROWS]):
            ty = y+1+n*STEP
            selected = w.index==w.top+n
            if selected:
                rect(cr,x+1,ty,width,STEP,NAVY)
            label = kb.language(layout) if w.menu=="lang" else kb.label(layout)
            font.draw(cr,clipped(label,width-8),x+5,ty+3,WHITE if selected else BLACK)
        if scroll:
            x += b-17
            rect(cr,x,y+1,16,h-2,LIGHT)
            arrow(cr,x,y+1,up=True)
            arrow(cr,x,y+h-17)
            size,offset = w.thumb()
            bevel(cr,(x,y+17+offset,16,size),scroll=True)


def draw(cr,w):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    frame(cr,(0,0,WIDTH,HEIGHT),"Keyboard Properties",w.pressed,
          w.is_active() and not w.dialog)
    tabs(cr,w.tab,w.focused=="tabs")
    (language_page if w.tab else speed_page)(cr,w)
    buttons(cr,w,FOOT)
    if w.dialog:
        dialog(cr,w)
