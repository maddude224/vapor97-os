"""Modal controls on the Display Properties canvas."""
import time
from pathlib import Path

import display_settings as ds
import display_type as font
import keyboard_face as frame
from display_controls import (button, bevel, arrow, focus_rect, clipped, contains, rect,
                              BLACK, WHITE, NAVY, SILVER)

PALETTE = (0x000000,0x800000,0x008000,0x808000,0x000080,0x800080,0x008080,0x808080,
           0xc0c0c0,0xff0000,0x00ff00,0xffff00,0x0000ff,0xff00ff,0x00ffff,0xffffff,
           0x404040,0xc06060,0xc0dcc0,0xfffbf0,0x1084d0,0xa6caf0,0x8080c0,0xdfdfdf)


class Dialog:
    """An action returns a value to the owning sheet only after OK."""
    def __init__(self, title, callback=None, *, lines=(), choices=(), name=None, confirm=False):
        self.title, self.callback, self.lines = title, callback, lines
        self.name = name
        self.choices = list(choices)
        self.confirm = confirm
        self.ready = False
        self.pressed = self.result = None
        self.deadline = 0
        self.controls = {"dismiss": (351, 133, 16, 14)}
        y = 165 + len(lines)*16
        if self.name is not None:
            self.controls["name"] = (49, y, 305, 21)
        for i, _ in enumerate(choices):
            self.controls[i] = (156, y+i*27, 195, 21)
        self.controls["done"] = (197 if callback else 164, 278, 75, 23)
        if callback:
            self.controls["back"] = (278, 278, 75, 23)
        self.order = list(self.controls)[1:]
        self.focused = "back" if confirm else self.order[0]
        self.menu = None

    def draw(self, cr):
        frame.frame(cr, (31, 128, 341, 185), self.title, self.pressed, help_button=False)
        for i, text in enumerate(self.lines):
            font.draw(cr, clipped(text, 303), 49, 163+i*16)
        if self.deadline:
            left = max(0, int(self.deadline-time.monotonic()+.99))
            font.draw(cr, f"Reverting to the previous settings in {left} seconds.", 49, 239)
        if self.name is not None:
            x,y,w,h = self.controls["name"]
            bevel(cr,(x,y,w,h),inset=True,fill=WHITE)
            font.draw(cr,self.name,x+4,y+6)
            if self.focused == "name":
                rect(cr,x+5+font.width(self.name),y+4,1,13,BLACK)
        for i, (label, choices, index) in enumerate(self.choices):
            x,y,w,h = self.controls[i]
            font.draw(cr, label, 49, y+6)
            bevel(cr,(x,y,w,h),inset=True,fill=WHITE)
            if self.focused == i:
                rect(cr,x+3,y+3,w-22,15,NAVY)
                focus_rect(cr,(x+3,y+3,w-22,15),WHITE)
            font.draw(cr,choices[index],x+5,y+6,WHITE if self.focused==i else BLACK)
            arrow(cr,x+w-18,y+2,h=17,down=self.pressed==i)
        for k, text in zip(("done","back"), ("Yes","No") if self.confirm else ("OK","Cancel")):
            if k in self.controls:
                button(cr,self.controls[k],text,down=self.pressed==k,focus=self.focused==k,
                       default=k==("back" if self.confirm else "done"))
        if self.menu:
            frame.focus_rect(cr,self.controls[self.menu[0]])
            from display_controls import popup
            popup(cr,*self.menu[1:])

    def hit(self, x,y):
        if self.menu:
            i,bounds,choices,_ = self.menu
            if contains(bounds,x,y):
                return ("pick", min(len(choices)-1,max(0,int(y-bounds[1]-1)//16)))
            return "outside"
        return frame.hit(self.controls,x,y)

    def press(self,x,y):
        self.pressed = self.hit(x,y)
        if self.pressed in self.order:
            self.focused = self.pressed

    def release(self,x,y):
        key, self.pressed = self.pressed, None
        if key is not None and key == self.hit(x,y):
            self.action(key)

    def action(self,key):
        if key in ("dismiss","back"):
            self.result = False
        elif key == "done":
            self.result = True
        elif key == "outside":
            self.menu = None
        elif isinstance(key,tuple):
            i = self.menu[0]
            self.choices[i] = (*self.choices[i][:2],key[1])
            self.menu = None
        elif isinstance(key,int):
            x,y,w,h = self.controls[key]
            _, options, index = self.choices[key]
            height = 16*len(options)+2
            self.menu = key,(x,y+h if y+h+height<446 else max(4,y-height),w,height),options,index

    def complete(self):
        if self.callback:
            self.callback(self.result, self.name if self.name is not None else [c[2] for c in self.choices])

    def scroll(self,amount):
        i = self.focused
        if self.menu:
            self.menu = (*self.menu[:3],max(0,min(len(self.menu[2])-1,self.menu[3]+amount)))
        elif isinstance(i,int):
            label, options, index = self.choices[i]
            self.choices[i] = label,options,max(0,min(len(options)-1,index+amount))

    def key(self,key,shift=False,alt=False):
        if key in ("Down","Right","Up","Left"):
            self.scroll(1 if key in ("Down","Right") else -1)
        elif self.menu:
            if key in ("Return","KP_Enter","space"):
                self.action(("pick",self.menu[3]))
            else:
                self.menu = None
        elif key == "Escape" or (self.confirm and key.lower()=="n"):
            self.action("back")
        elif key in ("Tab","ISO_Left_Tab"):
            self.focused = self.order[(self.order.index(self.focused)+(-1 if shift else 1))%len(self.order)]
        elif self.confirm and key.lower()=="y":
            self.action("done")
        elif key in ("Return","KP_Enter"):
            self.action("back" if self.focused=="back" else "done")
        elif self.focused == "name":
            if key == "BackSpace":
                self.name = self.name[:-1]
            else:
                char = {"space":" ", "minus":"-", "underscore":"_", "period":"."}.get(key,key)
                if len(char)==1 and len(self.name)<30 and font.width(self.name+char)<293:
                    self.name += char
        elif key in ("space","F4"):
            self.action(self.focused)


def web_properties(item, callback):
    path, _, position, percent = item
    return Dialog("Properties", callback, lines=(Path(path).name, str(Path(path).parent)),
                  choices=(("Position:",ds.PLACEMENTS,position),
                           ("Size:",tuple(f"{n}%" for n in ds.SIZES),ds.SIZES.index(percent))))


class Palette(Dialog):
    def __init__(self, color, callback):
        super().__init__("Color", callback, name=f"{color:06X}")
        self.controls["name"] = (171,234,90,21)
        for i in range(len(PALETTE)):
            self.controls[("color",i)] = (52+i%8*38,158+i//8*23,33,20)

    def draw(self,cr):
        super().draw(cr)
        font.draw(cr,"Custom color (RGB):",53,240)
        for i,color in enumerate(PALETTE):
            bounds = self.controls[("color",i)]
            bevel(cr,bounds,inset=True,fill=color)
            if self.name == f"{color:06X}":
                x,y,w,h = bounds
                focus_rect(cr,(x-1,y-1,w+2,h+2))
        bevel(cr,(278,231,69,29),inset=True,fill=int(self.name or "0",16))

    def action(self,key):
        if isinstance(key,tuple):
            self.name = f"{PALETTE[key[1]]:06X}"
            self.result = True
        elif key != "done" or len(self.name)==6:
            super().action(key)

    def key(self,key,shift=False,alt=False):
        if self.focused == "name" and key=="Delete":
            self.name = ""
        elif self.focused == "name" and len(key)==1:
            if key.upper() in "0123456789ABCDEF":
                self.name = (self.name if len(self.name)<6 else "") + key.upper()
        elif key!="space" or self.focused!="name":
            super().key(key,shift,alt)
