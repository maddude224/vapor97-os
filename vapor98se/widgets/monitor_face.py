"""Paint the numbered CRTs and controls of the Memphis monitor property sheet."""
from colorsys import hsv_to_rgb

import cairo
import bar_face
import display_type as font
import keyboard_face as frame
import monitor_icons
import monitor_model as model
import display_controls as ui
from display_controls import BLACK,WHITE,SILVER,LIGHT,GRAY,NAVY,rect,bevel,focus_rect
from display_pages import combo,check
from explorer_view import scrollbar

TABS = ((11,64,"Settings"),(64,129,"Advanced"))
CANVAS = (24,88,356,145)
SLIDER = (249,303,88,28)
VISIBLE = 8


def number(cr,label,bounds,active=True):
    x,y,w,h = bounds
    cr.save()
    cr.rectangle(x+2,y+2,w-4,h-4)
    cr.clip()
    cr.select_font_face("Liberation Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
    options = cr.get_font_options()
    options.set_antialias(cairo.ANTIALIAS_NONE)
    cr.set_font_options(options)
    size = max(8,min(57,h-4,int((w-6)*1.5/len(label))))
    cr.set_font_size(size)
    a,b,tw,th,_,_ = cr.text_extents(label)
    for offset,v in ((max(1,size//22),0),(0,1 if active else .75)):
        cr.set_source_rgb(v,v,v)
        cr.move_to(round(x+(w-tw)/2-a)+offset,round(y+(h-th)/2-b)+offset)
        cr.show_text(label)
    cr.restore()


def crt(cr,box,label,on,selected):
    x,y,w,h = box
    # Keep the small chin and foot of a beige CRT out of the screen area.
    base = min(7,h//7)
    h -= base
    rect(cr,x+2,y+2,w,h,0x404040)
    bevel(cr,(x,y,w,h))
    if base:
        bw = min(w-4,max(12,w//2))
        bx = x+(w-bw)//2
        rect(cr,bx+3,y+h,bw-6,base,GRAY)
        bevel(cr,(bx,y+h+base-4,bw,4))
    rim = min(5,w//8,h//8)
    screen = x+rim,y+rim,w-2*rim,h-2*rim-1
    bevel(cr,screen,inset=True,fill=(NAVY if selected else 0x008080) if on else GRAY)
    if h>=30 and w>=32:
        rect(cr,x+w-12,y+h-4,5,2,BLACK)
        rect(cr,x+w-11,y+h-4,3,1,0x00ff00 if on else GRAY)
    number(cr,label,screen,on)
    if selected:
        focus_rect(cr,(x-2,y-2,w+4,h+base+4))


def boxes(rows):
    # A mirrored display occupies its source tile. A disabled one gets its own
    # gray tile in the tray underneath the desktop.
    x,y,w,h = CANVAS
    sources = [r for r in rows if not r["disabled"] and not r["mirror"]]
    off = [r for r in rows if r["disabled"]]
    result,scale = {},1.
    if sources:
        l,t = min(r["x"] for r in sources),min(r["y"] for r in sources)
        right = max(r["x"]+model.size(r)[0] for r in sources)
        bottom = max(r["y"]+model.size(r)[1] for r in sources)
        avail = h-(40 if off else 0)
        scale = min((w-30)/(right-l),(avail-23)/(bottom-t),272/(right-l))
        cx,cy = x+(w-(right-l)*scale)/2,y+(avail-(bottom-t)*scale)/2
        for r in sources:
            rw,rh = model.size(r)
            width,height = max(23,round(rw*scale)-5),max(23,round(rh*scale)-5)
            result[r["name"]] = (round(cx+(r["x"]-l+rw/2)*scale-width/2),
                                round(cy+(r["y"]-t+rh/2)*scale-height/2),width,height)
    for i,r in enumerate(off):
        slot = min(52,(w-10)//len(off))
        result[r["name"]] = (x+(w-slot*len(off))//2+i*slot+2,y+h-40,slot-5,32)
    return result,scale


def canvas(cr,w):
    x,y,width,height = CANVAS
    bevel(cr,CANVAS,inset=True,fill=GRAY)
    cr.save()
    cr.rectangle(x+2,y+2,width-4,height-4)
    cr.clip()
    tile = cairo.ImageSurface(cairo.FORMAT_RGB24,2,2)
    ctx = cairo.Context(tile)
    rect(ctx,0,0,2,2,SILVER)
    rect(ctx,0,0,1,1,WHITE)
    rect(ctx,1,1,1,1,WHITE)
    pattern = cairo.SurfacePattern(tile)
    pattern.set_extend(cairo.EXTEND_REPEAT)
    cr.set_source(pattern)
    cr.paint()
    layout,w.zoom = boxes(w.rows)
    if not layout:
        msg = w.busy or "No monitors found. Click Refresh to try again."
        font.draw(cr,msg,x+(width-font.width(msg))//2,y+66)
    for name,box in layout.items():
        indexes = [i for i,r in enumerate(w.rows,1) if r["name"]==name or r["mirror"]==name]
        label = str(indexes[0])
        on = not next(r["disabled"] for r in w.rows if r["name"]==name)
        active = w.index+1 in indexes
        if len(indexes)>1:
            label = "/".join(map(str,indexes))
        crt(cr,box,label,on,active)
        w.targets.append((box,("monitor",name)))
    if w.drag:
        name,_,_,dx,dy = w.drag
        if name in layout:
            a,b,c,d = layout[name]
            focus_rect(cr,(a+dx,b+dy,c,d))
            focus_rect(cr,(a+dx+1,b+dy+1,c-2,d-2))
    cr.restore()


def button(cr,w,key,label,x,y,width=75,enabled=True,default=False,mark=None):
    box = x,y,width,23
    ui.button(cr,box,label,down=w.pressed==key,focus=w.focused==key,disabled=not enabled,
              default=default,mnemonic=mark)
    if enabled:
        w.targets.append((box,key))


def field(cr,w,key,x,y,width,enabled=True):
    box = x,y,width,21
    items,current = w.items(key)
    ok = bool(enabled and items)
    combo(cr,box,items[current][0] if items else "",w.focused==key,w.popup==key,not ok)
    if ok:
        w.fields[key] = box
        w.targets.append((box,key))


def settings(cr,w):
    row = w.row
    font.draw(cr,"Drag the monitor icons to match the physical arrangement",24,59)
    font.draw(cr,"of your monitors.",24,72)
    canvas(cr,w)
    font.draw(cr,"Display:",24,242,mnemonic=0)
    field(cr,w,"display",24,257,268)
    button(cr,w,"identify","Identify",301,256,79,bool(row),mark=0)
    ui.group(cr,(24,291,172,62),"Colors")
    depth = "True Color (32 bit)" if not row or "10" not in row.get("format","") else "High Color (30 bit)"
    combo(cr,(33,303,154,21),depth,False,False,True)
    bevel(cr,(33,328,154,15),inset=True)
    for i in range(150):
        r,g,b = hsv_to_rgb((.66-i/92)%1,1 if i<92 else .65,1)
        rect(cr,35+i,330,1,11,int(r*255)<<16|int(g*255)<<8|int(b*255))
    ui.group(cr,(205,291,175,62),"Screen area")
    areas,n = w.items("area")
    can = row and not row["disabled"] and len(areas)>1
    font.draw(cr,"Less",215,309,BLACK if can else GRAY)
    font.draw(cr,"More",344,309,BLACK if can else GRAY)
    bevel(cr,(249,312,88,4),inset=True)
    left = 250+round(75*n/max(1,len(areas)-1))
    bevel(cr,(left,304,11,16),fill=SILVER if can else LIGHT)
    for k in range(6):
        rect(cr,left+k,319+k,11-2*k,1,SILVER)
        rect(cr,left+k,319+k,1,1,WHITE)
        rect(cr,left+10-k,319+k,1,1,BLACK)
    if can:
        w.targets.append((SLIDER,"area"))
        if w.focused=="area":
            focus_rect(cr,SLIDER)
    if areas:
        text = areas[n][0]
        font.draw(cr,text,291-font.width(text)//2,332)
    on = bool(row and not row["disabled"])
    extend = on and not row["mirror"]
    allow = bool(row and (not extend or w.can_detach()))
    check(cr,24,361,"Extend my Windows desktop onto this monitor.",extend,
          w.focused=="extend",w.pressed=="extend",0,not allow)
    if allow:
        w.targets.append(((24,359,257,18),"extend"))
    button(cr,w,"advanced","Advanced...",301,370,79,bool(row),mark=0)
    if row:
        font.draw(cr,ui.clipped(w.summary(),264),25,385)


def advanced(cr,w):
    row = w.row
    on = bool(row and not row["disabled"])
    monitor_icons.draw(cr,26,65,32)
    font.draw(cr,"Display:",71,64,mnemonic=0)
    field(cr,w,"display",71,79,308)
    ui.group(cr,(24,121,356,82),"Multiple displays")
    field(cr,w,"output",36,139,331)
    font.draw(cr,ui.clipped(w.summary(),325),37,173)
    ui.group(cr,(24,220,356,137),"Monitor settings")
    for i,(key,title) in enumerate((("area","Screen area:"),("rate","Refresh rate:"),
                                     ("scale","Scale:"),("transform","Orientation:"))):
        y = 236+i*28
        font.draw(cr,title,36,y+5,BLACK if on else GRAY)
        field(cr,w,key,133,y,234,on)
    font.draw(cr,"Windows Memphis remembers the settings you keep",25,370)
    font.draw(cr,"for this combination of monitors.",25,383)


def dropdown(cr,w):
    key = w.popup
    x,y,width,_ = w.fields[key]
    items,_ = w.items(key)
    count = min(len(items),VISIBLE)
    height = count*16
    top = y+21 if y+height+23<445 else y-height-1
    w.targets = []
    rect(cr,x,top,width,height+2,BLACK)
    rect(cr,x+1,top+1,width-2,height,WHITE)
    if count<len(items):
        w.ratio = scrollbar(cr,x+width-17,top+1,height,w.first*16,
                            (len(items)-count)*16,"scroll",w.targets)/16
        width -= 16
    for i in range(count):
        idx = i+w.first
        bounds = x+1,top+1+i*16,width-2,16
        if w.hover==idx:
            rect(cr,*bounds,NAVY)
            focus_rect(cr,bounds,WHITE)
        font.draw(cr,ui.clipped(items[idx][0],width-9),x+4,top+i*16+4,WHITE if idx==w.hover else BLACK)
        w.targets.append((bounds,("item",idx)))


def message(cr,w):
    keep = w.dialog=="keep"
    title = {"help":"Multiple Monitors Help","keep":"Monitor Settings",
             "error":"Multiple Monitors","recovery":"Restore Display Settings"}[w.dialog]
    frame.frame(cr,(19,118,366,202),title,w.pressed,w.is_active(),False,"monitors")
    w.targets = [((364,123,16,14),"dismiss")]
    monitor_icons.draw(cr,34,161,32)
    lines = w.notice.split()
    for i in range(6):
        if not lines:
            break
        line = lines.pop(0)
        while lines and font.width(line+" "+lines[0])<282:
            line += " "+lines.pop(0)
        font.draw(cr,ui.clipped(line,282),79,158+i*15)
    if keep:
        bar_face._task_text(cr,f"Restoring in {w.seconds} seconds.",79,254,280,True)
    if keep or w.dialog=="recovery":
        button(cr,w,"yes","Yes",124,282)
        button(cr,w,"no","No",205,282,default=True)
    else:
        button(cr,w,"dismiss-ok","OK",164,282,default=True)


def paint(w,cr):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    w.targets,w.fields = [],{}
    frame.frame(cr,(0,0,404,448),"Multiple Monitors",w.pressed,w.is_active() and not w.dialog,True,"monitors")
    frame.tabs(cr,w.tab,w.focused=="tabs",TABS)
    for key in ("help","close","drag"):
        w.targets.append((frame.SHEET[key],key))
    for i,(x,end,_) in enumerate(TABS):
        w.targets.append(((x,29,end-x,21),("tab",i)))
    (advanced if w.tab else settings)(cr,w)
    button(cr,w,"refresh","Refresh",9,415,mark=0)
    button(cr,w,"ok","OK",158,415,enabled=bool(w.rows),default=True)
    button(cr,w,"cancel","Cancel",239,415)
    button(cr,w,"apply","Apply",320,415,enabled=w.dirty(),mark=0)
    if w.busy:
        rect(cr,12,52,380,354,SILVER)
        font.draw(cr,w.busy,202-font.width(w.busy)//2,219)
        w.targets = []
    elif w.dialog:
        message(cr,w)
    elif w.popup in w.fields:
        dropdown(cr,w)
