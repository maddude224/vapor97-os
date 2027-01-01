"""Windows 98 SE Mouse Properties, painted at native dialog coordinates."""
from collections import deque
from functools import lru_cache
import json
import time
import cairo
import cursor_sync

import display_controls as ui
import display_type as font
from display_controls import BLACK, WHITE, SILVER, LIGHT, GRAY, NAVY, rect
from display_face import _bevel
import keyboard_face as sheet
import mouse_model as model
import mouse_pointers as pointers
from mouse_pointers import memphis

WIDTH, HEIGHT = 404, 448
TABS = ((11, 59, "Buttons"), (59, 108, "Pointers"), (108, 153, "Motion"))
SHEET = {"help": (365,5,16,14), "close": (383,5,16,14), "drag": (3,3,398,18),
         **{name: (x-1,29,end-x+1,21) for x,end,name in TABS},
         **{key: value[0] for key,value in sheet.FOOT.items()}}
POINTER_BUTTONS = {"save": ((124,114,75,23), "Save As...", 1),
                   "delete": ((205,114,75,23), "Delete", 0),
                   "default": ((223,370,75,23), "Use Default", 0),
                   "browse": ((304,370,75,23), "Browse...", 0)}
SLIDERS = {"click": (77,203,287), "speed": (139,313,95), "length": (139,313,207)}
PAGES = ({"right": (33,85,90,18), "left": (133,85,89,18),
          "click": (64,285,152,27), "test": (268,285,80,85)},
         {"scheme": (33,85,248,21), "list": (26,157,336,204),
          "up": (362,157,16,16), "scroll": (362,173,16,172), "down": (362,345,16,16),
          **{key: value[0] for key,value in POINTER_BUTTONS.items()}},
         {"speed": (126,93,201,26), "trail": (97,178,112,18), "length": (126,205,201,26)})
DIALOG = (37,121,330,196)
DIALOG_KEYS = {"dismiss": (346,126,16,14), "confirm": (201,284,75,23), "back": (282,284,75,23)}
BROWSE = (51,155,302,117)
SCHEME_ROWS = 12
VISIBLE = 6


def thumb(top):
    return 173 + round(103*top / (len(pointers.ROLES)-VISIBLE))


def slider(cr, w, key):
    x1,x2,y = SLIDERS[key]
    n = len(model.STEPS[key])
    tick = lambda i: x1 + round((x2-x1) * i / (n-1))
    if w.focused == key:
        ui.focus_rect(cr,PAGES[w.tab][key])
    _bevel(cr,x1-5,y+7,x2-x1+11,4,GRAY,WHITE)
    _bevel(cr,x1-4,y+8,x2-x1+9,2,BLACK,LIGHT)
    for i in (range(n) if key == "length" else (0,n-1)):
        rect(cr,tick(i),y+22,1,2,BLACK)
    x = tick(model.position(w.settings,key))-5
    rect(cr,x,y,11,16,SILVER)
    rect(cr,x,y,10,1,WHITE)
    rect(cr,x,y,1,16,WHITE)
    rect(cr,x+1,y+1,1,15,LIGHT)
    rect(cr,x+9,y+1,1,15,GRAY)
    rect(cr,x+10,y,1,16,BLACK)
    for i in range(6):
        rect(cr,x+i,y+15+i,11-2*i,1,SILVER)
        rect(cr,x+i,y+15+i,1,1,WHITE)
        rect(cr,x+10-i,y+15+i,1,1,BLACK)
    if w.disabled(key) or w.pressed == key:
        for i in range(1,16):
            for j in range(1+i%2,9,2):
                rect(cr,x+j,y+i,1,1,WHITE)


def _path(cr, color, strokes, outline=None):
    for command,args in strokes:
        getattr(cr,command)(*args)
    cr.close_path()
    cr.set_source_rgb((color>>16)/255,(color>>8&255)/255,(color&255)/255)
    cr.fill_preserve()
    if outline is not None:
        cr.set_source_rgb((outline>>16)/255,(outline>>8&255)/255,(outline&255)/255)
        cr.set_line_width(1)
        cr.stroke()
    else:
        cr.new_path()


def mouse(cr, left):
    # Cord, shell, side seam and the two individual buttons.
    cr.save()
    cr.translate(.5,.5)
    for dx,dy,color in ((0,1,0),(0,0,1)):
        cr.move_to(170+dx,128+dy)
        cr.curve_to(160,134+dy,164,140+dy,176,142+dy)
        cr.set_source_rgb(color,color,color)
        cr.set_line_width(3)
        cr.stroke()
    shell = [("move_to",(161,154)),("curve_to",(162,130,212,135,232,160)),
             ("curve_to",(260,198,226,214,194,201)),("line_to",(163,170)),
             ("curve_to",(159,166,161,162,161,154))]
    cr.save()
    cr.translate(0,2)
    _path(cr,GRAY,shell,BLACK)
    cr.restore()
    _path(cr,LIGHT,shell,BLACK)
    cr.save()
    cr.move_to(162,154)
    cr.curve_to(162,130,211,136,231,161)
    cr.curve_to(259,198,226,213,194,200)
    cr.line_to(163,169)
    cr.clip()
    for j in range(156,205):
        for i in range(161+j%2,243,2):
            rect(cr,i,j,1,1,WHITE if j<=194 else SILVER)
    cr.restore()
    _path(cr,WHITE,[("move_to",(162,155)),("curve_to",(168,131,207,134,230,158)),
                    ("curve_to",(261,191,208,209,194,188)),
                    ("curve_to",(185,172,175,165,162,162))],GRAY)
    _path(cr,NAVY if left else WHITE,[("move_to",(175,141)),
               ("curve_to",(185,137,199,138,212,145)),
               ("line_to",(192,146)),("line_to",(175,141))],BLACK)
    _path(cr,WHITE if left else NAVY,[("move_to",(161,155)),
               ("curve_to",(161,144,174,135,193,146)),
               ("curve_to",(182,149,173,155,169,162)),("line_to",(161,158))],BLACK)
    for i in range(22):
        rect(cr,163+i,169+i,1,1,GRAY if i%2 else WHITE)
    cr.restore()


def jack(cr, raised):
    # A tiny jack-in-the-box. Each accepted pair opens or closes the lid.
    cr.save()
    cr.translate(300,333)
    pink = 0xff00ff
    if raised:
        for n in range(4):
            rect(cr,4,-14+4*n,6,1,BLACK)
            rect(cr,5+n%2*2,-13+4*n,1,3,BLACK)
        rect(cr,2,-25,10,10,BLACK)
        rect(cr,3,-24,8,8,0xffff80)
        rect(cr,4,-22,1,2,BLACK)
        rect(cr,9,-22,1,2,BLACK)
        rect(cr,5,-18,4,1,0xff0000)
        rect(cr,1,-27,12,3,NAVY)
        rect(cr,4,-30,6,3,0xff0000)
        rect(cr,6,-32,2,2,0xffff00)
        rect(cr,13,-15,3,14,BLACK)
        rect(cr,14,-14,1,12,pink)
    else:
        for i in range(5):
            rect(cr,4-i,i-5,13,1,BLACK)
            for j in range(1,12):
                rect(cr,4-i+j,i-5,1,1,pink if j%3 else 0x800080)
    rect(cr,-1,-1,14,13,BLACK)
    rect(cr,0,0,12,11,pink)
    for i in range(11):
        rect(cr,i,i,1,1,0x800080)
        rect(cr,11-i,i,1,1,0x800080)
    for i in range(4):
        rect(cr,13+i,-1-i,1,12,BLACK)
        rect(cr,13+i,-i,1,10,0x800080)
    rect(cr,17,2,5,1,BLACK)
    rect(cr,19,0,4,3,BLACK)
    rect(cr,20,1,2,1,0xff0000)
    cr.restore()


def buttons_page(cr, w):
    ui.group(cr,(24,68,356,166),"Button configuration")
    for x,key,label in ((33,"right","Right-handed"),(133,"left","Left-handed")):
        sheet.radio(cr,x,88,w.settings.left == (key == "left"),w.pressed == key)
        font.draw(cr,label,x+21,89,mnemonic=0)
        if key == w.focused:
            ui.focus_rect(cr,(x+17,87,font.width(label)+5,15))
    for x,label,primary in ((33,"Left Button:",not w.settings.left),(268,"Right Button:",w.settings.left)):
        font.draw(cr,label,x,120)
        font.draw(cr,"-  Normal Select" if primary else "-  Context Menu",x+9,136)
        font.draw(cr,"-  Normal Drag" if primary else "-  Special Drag",x+9,149)
    mouse(cr,w.settings.left)
    ui.group(cr,(24,247,356,139),"Double-click speed")
    font.draw(cr,"Slow",33,287)
    font.draw(cr,"Fast",223,287)
    font.draw(cr,"Test area:",269,269)
    slider(cr,w,"click")
    ui.bevel(cr,PAGES[0]["test"],inset=True)
    jack(cr,w.jack)


@lru_cache(maxsize=len(pointers.ROLES))
def system_image(role):
    try:
        name,size = (json.loads(cursor_sync.PREVIOUS.read_text())
                     if cursor_sync.PREVIOUS.exists() else ("default",24))
        width,height,hx,hy,pixels = cursor_sync.cursor_image(name,size,role)
        return (cairo.ImageSurface.create_for_data(bytearray(pixels),cairo.FORMAT_ARGB32,
                                                   width,height),hx,hy)
    except (OSError,ValueError,TypeError):
        return None


def cursor(cr, role, x, y, system=False, center=False):
    if system and (frame := system_image(role)):
        surface = frame[0]
        cr.save()
        cr.translate(x,y)
        scale = min(1,32/max(surface.get_width(),surface.get_height()))
        cr.scale(scale,scale)
        cr.set_source_surface(surface,-(surface.get_width()//2),-(surface.get_height()//2))
        cr.paint()
        cr.restore()
        return
    # The original property sheet centers the whole native 32x32 canvas,
    # including the asymmetric transparent region around the hotspot.
    if center:
        l,t,width,height = memphis.bounds(role)
        memphis.draw(cr,role,x-l-width//2,y-t-height//2)
    else:
        memphis.draw(cr,role,x-16,y-16)


def pointers_page(cr, w):
    ui.group(cr,(24,68,267,80),"Scheme")
    box = PAGES[1]["scheme"]
    ui.bevel(cr,box,inset=True,fill=WHITE)
    focused = w.focused == "scheme"
    if focused:
        rect(cr,36,88,226,15,NAVY)
        ui.focus_rect(cr,(36,88,226,15),WHITE)
    label = w.schemes[w.settings.scheme].name if not w.modified() else ""
    font.draw(cr,ui.clipped(label,219),39,91,WHITE if focused else BLACK)
    ui.arrow(cr,263,87,down=w.menu,h=17)
    _bevel(cr,300,69,80,78,GRAY,WHITE)
    system = w.settings.scheme == pointers.SYSTEM
    cursor(cr,w.roles[w.selected],340,108,system)
    sheet.buttons(cr,w,POINTER_BUTTONS)
    ui.bevel(cr,(24,155,356,208),inset=True,fill=WHITE)
    for i in range(w.top,w.top+VISIBLE):
        y = 157 + (i-w.top)*34
        if w.selected == i:
            rect(cr,26,y,336,34,NAVY)
            if w.focused == "list":
                ui.focus_rect(cr,(26,y,336,34),WHITE)
        font.draw(cr,pointers.LABELS[i],31,y+12,WHITE if i==w.selected else BLACK)
        cursor(cr,w.roles[i],341,y+17,system)
    ui.arrow(cr,362,157,True,w.pressed == "up")
    ui.arrow(cr,362,345,False,w.pressed == "down")
    for i in range(172):
        for j in range(1-i%2,16,2):
            rect(cr,362+j,173+i,1,1,SILVER)
    ui.bevel(cr,(362,thumb(w.top),16,69),scroll=True)
    if w.menu:
        labels = [ui.clipped(s.name,238) for s in w.schemes.values()]
        ui.popup(cr,(33,106,248,2+16*min(SCHEME_ROWS,len(labels))),
                 labels[w.first:w.first+SCHEME_ROWS],w.index-w.first)


def motion_arrow(cr, x, y, scale=1):
    cr.save()
    cr.translate(x+.5,y+.5)
    cr.scale(scale,scale)
    shape = (("move_to",(0,0)), ("line_to",(0,17)), ("line_to",(4,13)),
             ("line_to",(8,21)), ("line_to",(11,20)), ("line_to",(7,12)),
             ("line_to",(13,12)))
    cr.translate(1,1)
    _path(cr,BLACK,shape,BLACK)
    cr.translate(-1,-1)
    _path(cr,WHITE,shape,GRAY)
    cr.restore()


def motion_page(cr, w):
    ui.group(cr,(24,68,356,74),"Pointer speed")
    ui.group(cr,(24,155,356,96),"Pointer trail")
    font.draw(cr,"Slow",97,95)
    font.draw(cr,"Fast",327,95)
    slider(cr,w,"speed")
    for i in range(7):
        for j in range(6-i,26):
            rect(cr,49+j,94+4*i,1,1,BLACK if j<13 and i<5 else (GRAY,LIGHT,SILVER)[j%3])
    motion_arrow(cr,47,94,1.15)
    for i in range(5):
        motion_arrow(cr,61-i*4,180+i*2,.8)
    ui.bevel(cr,(97,180,13,13),inset=True,fill=SILVER if w.pressed=="trail" else WHITE)
    if w.settings.trail:
        for i in range(7):
            rect(cr,100+i,186-abs(i-2),1,3,BLACK)
    font.draw(cr,"Show pointer trails",118,181,mnemonic=0)
    if w.focused == "trail":
        ui.focus_rect(cr,(116,179,91,15))
    for x,label in ((97,"Short"),(328,"Long")):
        if not w.settings.trail:
            font.draw(cr,label,x+1,208,WHITE)
        font.draw(cr,label,x,207,BLACK if w.settings.trail else GRAY)
    slider(cr,w,"length")


def dialog(cr,w):
    title = {"save":"Save Scheme", "delete":"Delete Scheme", "browse":"Browse",
             "help":"Mouse Properties"}[w.dialog]
    sheet.frame(cr,DIALOG,title,w.pressed,help_button=False)
    if w.dialog == "browse":
        ui.bevel(cr,BROWSE,inset=True,fill=WHITE)
        for i,role in enumerate(pointers.ROLES):
            x,y = 53+(i%5)*59,157+(i//5)*37
            if i == w.choice:
                rect(cr,x,y,59,37,NAVY)
                ui.focus_rect(cr,(x,y,59,37),WHITE)
            cursor(cr,role,x+30,y+18,center=True)
        font.draw(cr,pointers.LABELS[w.choice],51,290)
    elif w.dialog == "save":
        font.draw(cr,"Save this cursor scheme as:",52,176)
        ui.bevel(cr,(51,196,300,22),inset=True,fill=WHITE)
        font.draw(cr,w.label,55,202)
        rect(cr,56+font.width(w.label),200,1,14,BLACK)
    elif w.dialog == "delete":
        font.draw(cr,"Delete this pointer scheme?",52,176)
        font.draw(cr,ui.clipped(w.schemes[w.settings.scheme].name,290),52,201)
    else:
        for i,line in enumerate((
                "Buttons switches the primary mouse button.",
                "Double-click the box to try your speed.",
                "Pointers assigns classic cursor shapes.",
                "Motion changes Hyprland's pointer speed.",
                "Trails are visible on the Memphis desktop and",
                "in this window. Other applications draw their",
                "own pointers.")):
            font.draw(cr,line,52,159+i*16)
    ui.button(cr,DIALOG_KEYS["confirm"],"OK",default=True,down=w.pressed=="confirm")
    if w.dialog != "help":
        ui.button(cr,DIALOG_KEYS["back"],"Cancel",down=w.pressed=="back")


def draw(cr, w):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    sheet.frame(cr,(0,0,WIDTH,HEIGHT),"Mouse Properties",w.pressed,
                active=w.is_active() and not w.dialog)
    sheet.tabs(cr,w.tab,w.focused=="tabs",TABS)
    (buttons_page,pointers_page,motion_page)[w.tab](cr,w)
    sheet.buttons(cr,w,sheet.FOOT)
    if w.dialog:
        dialog(cr,w)
    w.trails.draw(cr)


class MouseTrails:
    """Wayland permits us to draw trailing pointers only on our own surfaces."""
    def __init__(self, paper, current=None):
        from gi.repository import Gtk
        self.paper = paper
        self.current = current
        self.history = deque(maxlen=7)
        self.settings = model.Settings()
        self.scheme = None
        self.role = "left_ptr"
        self.hotspot = 0,0
        self.next_read = self.timer = 0
        motion = Gtk.EventControllerMotion()
        motion.connect("motion",self.motion)
        motion.connect("leave",self.clear)
        paper.add_controller(motion)
        paper.connect("unmap",self.clear)

    def motion(self, controller, x, y):
        from gi.repository import GLib
        now = time.monotonic()
        if self.current:
            self.settings = self.current()
        elif now >= self.next_read:
            self.next_read = now + .25
            try:
                self.settings = model._saved() or model.Settings()
            except model.ERROR:
                self.settings = model.Settings()
        if self.settings.trail:
            if self.scheme != self.settings.scheme:
                self.scheme = self.settings.scheme
                self.role,self.hotspot = pointers.arrow(self.scheme)
            self.history.append((int(x),int(y)))
            if not self.timer:
                self.timer = GLib.timeout_add(20,self.step)
        elif self.history:
            self.clear()

    def step(self):
        if self.history:
            self.history.popleft()
        self.paper.queue_draw()
        if self.history:
            return True
        self.timer = 0
        return False

    def clear(self, *args):
        from gi.repository import GLib
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.history:
            self.history.clear()
            self.paper.queue_draw()

    def draw(self, cr):
        if not self.history:
            return
        frame = system_image("left_ptr") if self.scheme==pointers.SYSTEM else None
        for x,y in list(self.history)[-self.settings.length:]:
            if frame:
                image,hx,hy = frame
                cr.save()
                cr.set_source_surface(image,x-hx,y-hy)
                cr.paint()
                cr.restore()
            else:
                hx,hy = self.hotspot
                memphis.draw(cr,self.role,x-hx,y-hy)
