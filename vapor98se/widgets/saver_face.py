"""Screen Saver page on Display Properties' 404 x 448 pixel grid."""
from functools import lru_cache
import random
import time

import cairo
import display_controls as ui
import display_type as font
from keyboard_face import frame, hit
from saver_config import SAVERS

PAGE = {"choice": (33,253,173,21), "setup": (211,251,75,23), "preview": (292,251,75,23),
        "protect": (33,284,117,17), "change": (157,280,75,23), "wait": (273,282,28,20),
        "up": (301,283,16,9), "down": (301,292,16,9), "power": (291,373,75,23)}
BUTTONS = {"setup": ("Settings...", 0), "preview": ("Preview", 3), "change": ("Change...", 0),
           "power": ("Settings...", 2)}
OPTIONS = {"dismiss": (336,137,16,14), "speed": (72,186,174,36),
           "count": (206,253,46,21), "done": (270,165,75,23),
           "back": (270,194,75,23), "info": (270,229,75,23)}
# Indexed pixels of the original Energy Star control-panel emblem.
ENERGY = (
    "00000000000000000000000000002211111122222200000000000000000000000000000",
    "00000000000000000000000002222222411114222222220000000000000000000000000",
    "00000000000000000000000222222222241111422222222200000000000000000000000",
    "00000000000000000000222222222222221111112222222222200000000000000000000",
    "00000000000000000022222222222222222111142222222222222000000000000000000",
    "00000000000000000222222222222222222211142222222222222200000000000000000",
    "00000000000000022222222222222222222222122222222222222222000000000000000",
    "00000000000000222222222222212222222222222222222222222222200000000000000",
    "00000000000002221111221222211222222222222222222222222222220000000000000",
    "00000000000022111111111121111122222222222222222222222221111000000000000",
    "00000000000222111111111111112221222222222222222222222211111100000000000",
    "00000000002221111111111111112221142222222222222222221111422220000000000",
    "00000000022211122111111111112221114222222222222222411144222222000000000",
    "00000000222111222221111111111424111422222222222222881422222221200000000",
    "00000002222122222221111111111141111142222222222222384222222212210000000",
    "00000002222222222221111111111111111112222222222223838222221212221000000",
    "00000022222222222222111111111111111422222222222228888222222222221000000",
    "00000222222222222222211111111111111122222222222283428822222222111200000",
    "00000122222222222222111111111111111122222222222238228822222221112200000",
    "00002112222222222222111111111111111222222222222288223822222221144110000",
    "00001221222222222222111111111111112222222222222834224722228244411110000",
    "00011221222222222222111111111111142224222222222884224722228211111110000",
    "00011122222222222222111111111111112222888888888884224888888888881111000",
    "00011122222222222222111111111111142222838383838384224838383838381111000",
    "00111112222288822222211111111111122222423875424222222221115788611111100",
    "00111112222884822222221111111141428886282835222888842211111386111111100",
    "01111112228824822222212188812222288282882288288844422411118811111111100",
    "01111112288227882422222882812822382828822823884422222111683711111111110",
    "01141122882788225848228828818882828888223888336222222116887111111111110",
    "11142222882884258838228288288282888228888842688222222113861111111111110",
    "11112228848824584733228882882888382222288422288824224438311111111111110",
    "11111228388225827828483828823828882222838422238422224218861111111111111",
    "11188883842287228828882838228288282243882222384222552241731111111111111",
    "11233338822887228424822222222882882288282244882744885544884444111111111",
    "11424444388812884222222222223828322882882223842287448822118222441111111",
    "21122222888422442222222222228288222828822228826887224488118222224111111",
    "22142222444222222222222222228831222888221128722822222238118822224111111",
    "22412222222222222222222222222222122222211188288222222228318824224111111",
    "22214222222222222222222222222222114111111184882222222222884884224111111",
    "21441172242222222222222222222222221611111888844224222222238382422221222",
    "21112222222222222222222222222222211111114881112221422222222882222222222",
    "22222222222222222222222222222222211111111111111444222222222222222222222",
)


@lru_cache(maxsize=1)
def energy():
    colors = (ui.SILVER, 0x008000, 0x0000ff, ui.WHITE, ui.NAVY, ui.GRAY, 0x808000, 0, 0xffff00)
    image = cairo.ImageSurface(cairo.FORMAT_RGB24, 71, 42)
    cr = cairo.Context(image)
    for y, line in enumerate(ENERGY):
        for x, index in enumerate(line):
            ui.rect(cr, x,y,1,1, colors[int(index)])
    return image


class Field:
    def __init__(self):
        self.last = 0
        self.stars = []

    def spawn(self, first=False):
        x,y = random.uniform(-.24,.24), random.uniform(-.24,.24)
        edge = max(abs(x),abs(y),.0001)
        return [x,y,edge,random.uniform(edge,1) if first else 1.]

    def paint(self, cr, options):
        now = time.monotonic()
        step = min(.1, now-self.last) * (.055 + .032*options.speed)
        self.last = now
        if len(self.stars) != options.stars:
            self.stars = [self.spawn(True) for _ in range(options.stars)]
        cr.save()
        cr.rectangle(126,77,152,112)
        cr.clip()
        cr.set_source_rgb(0,0,0)
        cr.paint()
        cr.set_source_rgb(1,1,1)
        for i, star in enumerate(self.stars):
            star[3] -= step
            if star[3] <= star[2]:
                self.stars[i] = self.spawn()
            x,y,_,z = self.stars[i]
            size = 1+int((1-z)**2*2.2)
            cr.rectangle(round(202+x/z*76-size/2),round(133+y/z*56-size/2),size,size)
        cr.fill()
        cr.restore()


def enabled(key, prefs):
    if key in ("choice","power"):
        return True
    if key == "preview":
        return prefs.mode != 0
    return prefs.mode == 1 and (key != "change" or prefs.protect)


def label(cr, text, x, y, disabled=False, mnemonic=None):
    if disabled:
        font.draw(cr,text,x+1,y+1,ui.WHITE,mnemonic)
    font.draw(cr,text,x,y,ui.GRAY if disabled else ui.BLACK,mnemonic)


def number(cr, bounds, value, focus, pressed, disabled=False):
    x,y,w,h = bounds
    ui.bevel(cr,bounds,inset=True,fill=ui.SILVER if disabled else ui.WHITE)
    start = x+w-19-font.width(value)
    if focus:
        ui.rect(cr,start-1,y+3,font.width(value)+2,h-6,ui.NAVY)
    font.draw(cr,value,start,y+5,ui.WHITE if focus else ui.GRAY if disabled else ui.BLACK)
    for i, key in enumerate(("up","down")):
        dx,dy = x+w-17,y+1+9*i
        down = pressed == key
        ui.bevel(cr,(dx,dy,16,9),inset=down,scroll=True)
        for j in range(3):
            xx,yy = dx+5+j+down,dy+(3+j if i else 5-j)+down
            if disabled:
                ui.rect(cr,xx+1,yy+1,5-2*j,1,ui.WHITE)
            ui.rect(cr,xx,yy,5-2*j,1,ui.GRAY if disabled else ui.BLACK)


def draw(cr, w):
    prefs, focused, pressed = w.saver, w.focused, w.pressed
    if prefs.mode == 1:
        w.field.paint(cr,prefs)
    elif prefs.mode == 2:
        ui.rect(cr,126,77,152,112,ui.BLACK)
        font.draw(cr,"Omarchy",181,128,ui.WHITE)
    ui.group(cr,(24,241,357,72),"Screen Saver")
    ui.bevel(cr,PAGE["choice"],inset=True,fill=ui.WHITE)
    selected = focused=="choice"
    if selected:
        ui.rect(cr,36,256,151,15,ui.NAVY)
        ui.focus_rect(cr,(36,256,151,15),ui.WHITE)
    font.draw(cr,SAVERS[prefs.mode],38,259,ui.WHITE if selected else ui.BLACK)
    ui.arrow(cr,188,255,down=pressed=="choice",h=17)
    disabled = prefs.mode != 1
    ui.bevel(cr,(33,286,13,13),inset=True,fill=ui.SILVER if disabled or pressed=="protect" else ui.WHITE)
    if prefs.protect and not disabled:
        for i,dy in enumerate((2,3,4,3,2,1,0)):
            ui.rect(cr,36+i,289+dy,1,3,ui.BLACK)
    label(cr,"Password protected",51,287,disabled,0)
    if focused=="protect":
        ui.focus_rect(cr,(49,284,99,16))
    label(cr,"Wait:",244,287,disabled,0)
    number(cr,(273,282,45,20),w.wait_entry if focused=="wait" else str(prefs.wait),
           focused=="wait",pressed,disabled)
    label(cr,"minutes",325,287,disabled)
    ui.group(cr,(24,322,357,79),"Energy saving features of monitor")
    cr.set_source_surface(energy(),53,335)
    cr.paint()
    font.draw(cr,"To adjust the power settings for your monitor,",142,336)
    font.draw(cr,"click Settings.",142,349)
    for key,(text,mnemonic) in BUTTONS.items():
        ui.button(cr,PAGE[key],text,focus=focused==key,down=pressed==key,
                  disabled=not enabled(key,prefs),mnemonic=mnemonic)


def setup(cr, dialog):
    frame(cr,(51,132,306,166),"Starfield Simulation Setup",dialog.pressed,help_button=False)
    ui.group(cr,(62,166,198,65),"Warp Speed")
    font.draw(cr,"Slow",74,181)
    font.draw(cr,"Fast",222,181)
    ui.bevel(cr,(77,201,164,4),inset=True,fill=ui.GRAY)
    for i in range(11):
        ui.rect(cr,79+i*16,215,1,4 if i in (0,10) else 3,ui.BLACK)
    left = 74+dialog.speed*16
    ui.bevel(cr,(left,193,11,17),scroll=True)
    for i in range(5):
        ui.rect(cr,left+i,209+i,11-2*i,1,ui.GRAY)
        ui.rect(cr,left+i,209+i,10-2*i,1,ui.SILVER)
        ui.rect(cr,left+i,209+i,1,1,ui.WHITE)
    if dialog.focused=="speed":
        ui.focus_rect(cr,(70,191,179,32))
    ui.group(cr,(62,244,198,42),"Starfield Density")
    font.draw(cr,"Number of stars (10-200):",71,259,mnemonic=0)
    number(cr,OPTIONS["count"],dialog.count,dialog.focused=="count",dialog.pressed)
    for key,name in (("done","OK"),("back","Cancel"),("info","Help")):
        ui.button(cr,OPTIONS[key],name,focus=dialog.focused==key,
                  down=dialog.pressed==key,default=key=="done")
    if dialog.help:
        note(cr,"Starfield Simulation",("Use the slider to adjust the warp speed.",
                "Enter a density between 10 and 200 stars.", "Choose OK, then Preview to try it."),dialog.pressed)


def note(cr,title,lines,pressed):
    frame(cr,(52,151,300,144),title,pressed,help_button=False)
    for i,line in enumerate(lines):
        font.draw(cr,line,68,189+i*15)
    ui.button(cr,(164,259,75,23),"OK",default=True,focus=True,down=pressed=="done")
