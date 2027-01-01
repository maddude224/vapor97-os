"""Modal Memphis shutdown window, measured at the original 322 by 192 pixels."""
from functools import lru_cache
import textwrap

import cairo
import bar_face
import display_type as font
from display_controls import (BLACK, WHITE, SILVER, GRAY, LIGHT, bevel, button,
                              contains, rect, clipped)
from keyboard_face import sprite

SIZE = (322,192)
CHOICES = (("standby","Stand by",1,67), ("shutdown","Shut down",0,86),
           ("restart","Restart",0,106), ("console","Restart in MS-DOS mode",11,125))
BUTTONS = {"ok":((62,158,78,23),"OK"), "cancel":((146,158,78,23),"Cancel"),
           "help":((230,158,78,23),"Help")}
CLOSE = (302,5,16,14)
INFO_OK = (230,158,78,23)
RADIO = ("....SSSS....","..SSKKKKSS..",".SKKWWWWKKW.",".SKWWWWWWLW.",
         *("SKWWWWWWWWLW",)*4,".SKWWWWWWLW.",".SLLWWWWLLW.","..WWLLLLWW..","....WWWW....")
COLORS = dict(S=GRAY,K=BLACK,W=WHITE,L=LIGHT)
HELP = (
    "Stand by suspends the computer.",
    "Shut down turns off the computer.",
    "Restart reboots into your usual desktop.",
    "",
    "MS-DOS mode ends Hyprland and opens a Linux",
    "console. Save your work first. Sign in to use Bash.",
    "Type exit to sign out, then press Ctrl+Alt+F1",
    "to return to the Omarchy login screen.",
)


@lru_cache(maxsize=1)
def _stipple():
    tile = cairo.ImageSurface(cairo.FORMAT_ARGB32,2,2)
    cr = cairo.Context(tile)
    rect(cr,0,0,1,1,BLACK)
    rect(cr,1,1,1,1,BLACK)
    pattern = cairo.SurfacePattern(tile)
    pattern.set_filter(cairo.FILTER_NEAREST)
    pattern.set_extend(cairo.EXTEND_REPEAT)
    return pattern


def backdrop(area,cr,width,height):
    cr.set_source(_stipple())
    cr.paint()


def _frame(cr,info,down):
    # The original sheet ends at the inner shadow on the right and black below.
    rect(cr,0,0,322,192,BLACK)
    rect(cr,0,0,322,191,LIGHT)
    rect(cr,1,1,321,190,GRAY)
    rect(cr,1,1,320,189,WHITE)
    rect(cr,2,2,319,188,SILVER)
    # Caption uses two-pixel, integer-color bands, as in the Run dialog.
    rect(cr,3,3,317,18,0x1084d0)
    for i in range(1,150):
        r,g,b = (i*step//128 for step in (13,111,67))
        rect(cr,max(3,2*i),3,1 if i==1 else 2,18,(r<<16)|(g<<8)|(128+b))
    cr.push_group()
    if info:
        bar_face._task_text(cr,"Windows Memphis",6,7,285,True)
    else:
        bar_face._task_text(cr,"Shut Down",6,7,65,True)
        bar_face._task_text(cr,"Windows",71,7,100,True)
    mask = cr.pop_group()
    cr.set_source_rgb(1,1,1)
    cr.mask(mask)
    bevel(cr,CLOSE,inset=down)
    for i in range(7):
        rect(cr,306+i+down,8+i+down,2,1,BLACK)
        rect(cr,312-i+down,8+i+down,2,1,BLACK)


def _radio(cr,y,on,pressed):
    for j,row in enumerate(RADIO):
        for i,char in enumerate(row):
            if char!=".":
                fill = SILVER if pressed and char=="W" and 1<i<10 and 1<j<10 else COLORS[char]
                rect(cr,61+i,y+j,1,1,fill)
    if on:
        for j,w in enumerate((2,4,4,2)):
            rect(cr,67-w//2,y+4+j,w,1,BLACK)


class Dialog:
    def __init__(self):
        self.index = 0
        self.focus = "options"
        self.pressed = self.drag = self.message = None
        self.busy = False

    def draw(self,cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        _frame(cr,self.message,self.pressed=="dismiss")
        cr.set_source_surface(sprite("shut_down_with_computer-0"),14,40)
        cr.paint()
        if self.message:
            lines = HELP if self.message=="help" else (
                "The request could not be completed.","",
                *textwrap.wrap(" ".join(self.message.split()),width=46)[:6])
            for i,line in enumerate(lines):
                font.draw(cr,clipped(line,246),60,36+14*i)
            button(cr,INFO_OK,"OK",default=True,focus=True,down=self.pressed=="back")
            return
        font.draw(cr,"What do you want the computer to do?",60,42)
        for i,(_,label,m,y) in enumerate(CHOICES):
            selected = self.index==i
            _radio(cr,y,selected,self.pressed==i)
            if i==3:
                # The DOS option uses a two-pixel hyphen on this sheet.
                font.draw(cr,label.split("-")[0],79,y+2,mnemonic=m)
                rect(cr,143,y+7,2,1,BLACK)
                font.draw(cr,"DOS mode",146,y+2)
            else:
                font.draw(cr,label,79,y+2,mnemonic=m)
            if i==0:
                # The underline under the lower-case t starts one column early.
                rect(cr,85,y+12,1,1,BLACK)
                rect(cr,88,y+12,1,1,SILVER)
            if selected and self.focus=="options":
                w = font.width(label)+3-(i==3)
                for dx in range(w):
                    rect(cr,77+dx,y-1+15*(dx%2),1,1,BLACK)
                for dy in range(1,15):
                    rect(cr,77+(w-1)*(dy%2),y-1+dy,1,1,BLACK)
        for key,(box,label) in BUTTONS.items():
            default = key==("ok" if self.focus=="options" else self.focus)
            button(cr,box,label,default=default,disabled=self.busy,focus=self.focus==key,
                   down=self.pressed==key,mnemonic=0 if key=="help" else None)

    def hit(self,x,y):
        if contains(CLOSE,x,y):
            return "dismiss"
        if contains((3,3,316,18),x,y):
            return "title"
        if self.message:
            return "back" if contains(INFO_OK,x,y) else None
        for i,(_,label,_,top) in enumerate(CHOICES):
            if contains((59,top-3,25+font.width(label),18),x,y):
                return i
        return next((k for k,(box,_) in BUTTONS.items() if contains(box,x,y)),None)

    def press(self,x,y):
        if self.busy:
            return
        self.pressed = self.hit(x,y)
        if self.pressed=="title":
            self.drag = x,y
        elif self.pressed in BUTTONS:
            self.focus = self.pressed

    def release(self,x,y):
        key,self.pressed,self.drag = self.pressed,None,None
        if key is not None and key==self.hit(x,y):
            return self.activate(key)

    def activate(self,key):
        if self.busy:
            return
        if self.message:
            if key in ("back","dismiss","ok","cancel"):
                self.message = None
                self.focus = "options"
        elif isinstance(key,int):
            self.index,self.focus = key,"options"
        elif key in ("cancel","dismiss"):
            return "cancel"
        elif key=="help":
            self.message = "help"
        elif key=="ok":
            self.busy = True
            return CHOICES[self.index][0]

    def key(self,key,reverse=False):
        if self.busy:
            return
        if key=="Escape":
            return self.activate("cancel")
        if self.message:
            if key in ("Return","KP_Enter","space"):
                self.activate("back")
        elif key in ("Tab","ISO_Left_Tab"):
            keys = ("options",*BUTTONS)
            self.focus = keys[(keys.index(self.focus)+(-1 if reverse else 1))%len(keys)]
        elif key in ("Down","Up","Left","Right"):
            step = 1 if key in ("Down","Right") else -1
            self.activate((self.index+step)%len(CHOICES))
        elif key in ("Return","KP_Enter"):
            return self.activate("ok" if self.focus=="options" else self.focus)
        elif key=="space" and self.focus!="options":
            return self.activate(self.focus)
        elif key=="F1" or key.lower()=="h":
            self.activate("help")
        elif len(key)==1:
            for i,(_,label,m,_) in enumerate(CHOICES):
                if label[m].lower()==key.lower():
                    self.activate(i)
                    break
