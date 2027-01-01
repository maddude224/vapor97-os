"""Bluetooth Devices, painted with the same 96-dpi controls as the SE applets."""
import cairo
import bar_face
import bluetooth_icons as logo
import bluetooth_status as status
import display_controls as ui
import display_type as font
import explorer_icons as icons
import keyboard_face as frame
from bar_properties_face import check
from explorer_view import scrollbar

TABS = ((11,65,"Devices"),(65,126,"Hardware"))
ROWS = 7
STEP = 19
ICONS = {"computer":"system","input-keyboard":"keyboard","input-mouse":"mouse",
         "input-gaming":"games","input-joystick":"games","printer":"printer",
         "video-display":"monitor","phone":"telephony","modem":"modems",
         "network-wireless":"network","multimedia-player":"player"}


def device_icon(cr,device,x,y):
    key = "sounds" if device.icon.startswith("audio") else ICONS.get(device.icon)
    if key:
        icons.draw(cr,"panel:"+key,x,y,16)
    else:
        logo.draw(cr,x,y,16,"connected" if device.connected else "on")


def state(d):
    return ("Blocked" if d.blocked else "Connected" if d.connected else
            "Paired" if d.paired else "Trusted" if d.trusted else "Available")


def bold(cr,text,x,y,width):
    bar_face._task_text(cr,text,x,y,width,True)


def text(cr,value,x,y,width,ink=ui.BLACK):
    font.draw(cr,ui.clipped(value,width),x,y,ink)


def lines(cr,value,x,y,width,limit=3):
    words = str(value).split()
    for i in range(limit):
        if not words:
            break
        line = words.pop(0)
        while words and font.width(line+" "+words[0])<=width:
            line += " "+words.pop(0)
        text(cr,line if i<limit-1 else " ".join([line,*words]),x,y+i*15,width)


def button(cr,w,key,label,x,y,width=75,enabled=True,default=False,mnemonic=None):
    box = (x,y,width,23)
    ui.button(cr,box,label,down=w.pressed==key,focus=w.focused==key,disabled=not enabled,
              default=default,mnemonic=mnemonic)
    if enabled:
        w.targets.append((box,key))


def checkbox(cr,w,key,label,x,y,on):
    ui.bevel(cr,(x,y,13,13),inset=True,fill=ui.SILVER if w.pressed==key else ui.WHITE)
    if on:
        check(cr,x+3,y+3,ui.BLACK)
    font.draw(cr,label,x+18,y+2)
    if w.focused==key:
        ui.focus_rect(cr,(x+16,y-1,font.width(label)+5,16))
    w.targets.append(((x,y-2,20+font.width(label),18),key))


def records(cr,w,rows,selected,hardware):
    x,y,width = 24,116,356
    height = ROWS*STEP+23
    ui.bevel(cr,(x,y,width,height),inset=True,fill=ui.WHITE)
    x,y,width = x+2,y+2,width-4
    if len(rows)>ROWS:
        width -= 16
        w.ratio = scrollbar(cr,x+width,y,height-4,w.top*STEP,(len(rows)-ROWS)*STEP,
                            "scroll",w.targets)/STEP
    for left,span,title in ((x,width-96,"Adapter" if hardware else "Name"),(x+width-96,96,"Status")):
        ui.bevel(cr,(left,y,span,19),scroll=True)
        font.draw(cr,title,left+6,y+4)
    y += 19
    for i,d in enumerate(rows[w.top:w.top+ROWS]):
        top = y+i*STEP
        current = d.path==selected
        bounds = x,top,width,STEP
        if current:
            ui.rect(cr,*bounds,ui.NAVY)
            if w.focused=="list":
                ui.focus_rect(cr,bounds,ui.WHITE)
        if hardware:
            logo.draw(cr,x+3,top+1,16,"on" if d.powered else "off")
            label = "Enabled" if d.powered else "Disabled"
        else:
            device_icon(cr,d,x+3,top+1)
            label = state(d)
        color = ui.WHITE if current else ui.BLACK
        text(cr,d.name,x+24,top+4,width-124,color)
        text(cr,label,x+width-90,top+4,86,color)
        w.targets.append((bounds,("row",d.path)))
    if not rows:
        if not w.adapter:
            msg = "No Bluetooth adapter found."
        elif not w.adapter.powered:
            msg = "Bluetooth is turned off."
        elif w.search:
            msg = "Searching for devices..." if w.scanning else "No devices found."
        else:
            msg = "No devices have been added."
        font.draw(cr,msg,x+(width-font.width(msg))//2,y+52,ui.GRAY)


def devices(cr,w):
    a = w.adapter
    rows = w.rows()
    d = w.device
    can = bool(a and a.powered and not w.busy)
    logo.draw(cr,28,68,32,"on" if not a else status.tray(w.client)[0])
    if not a:
        title = "Bluetooth Devices"
        note = "Connect a Bluetooth adapter to use this feature."
    elif not a.powered:
        title,note = "Bluetooth is turned off.","Click Turn On to find and connect to devices."
    elif w.search:
        title,note = "Add a Bluetooth Device","Put the device in pairing mode, then select it below."
    else:
        title,note = "Bluetooth Devices","To find a nearby Bluetooth device, click Add."
    bold(cr,title,74,70,300)
    text(cr,note,74,88,300)
    records(cr,w,rows,w.selected,False)
    if w.search:
        button(cr,w,"stop" if w.scanning else "scan","Stop" if w.scanning else "Find Again",
               24,281,81,can,mnemonic=0)
        button(cr,w,"back","< Back",115,281,81,not w.busy)
        button(cr,w,"info","Properties",206,281,81,bool(d and not w.busy))
        button(cr,w,"pair","Pair...",297,281,83,bool(can and d and not d.blocked),True,0)
    else:
        if a and not a.powered:
            button(cr,w,"power-on","Turn On",24,281,81,not w.busy,mnemonic=0)
        else:
            button(cr,w,"add","Add...",24,281,81,can,mnemonic=0)
        button(cr,w,"forget","Remove",115,281,81,bool(d and not w.busy),mnemonic=0)
        button(cr,w,"info","Properties",206,281,81,bool(d and not w.busy),mnemonic=0)
        action = "disconnect" if d and d.connected else "connect" if d and d.paired else "pair"
        button(cr,w,action,{"connect":"Connect","disconnect":"Disconnect","pair":"Pair..."}[action],
               297,281,83,bool(can and d and not d.blocked),mnemonic=0)
    ui.group(cr,(24,324,356,66),"Device status")
    if w.busy or w.message:
        lines(cr,w.message or "Please wait...",36,340,328)
    elif not a:
        text(cr,w.client.status or "There are no Bluetooth adapters installed.",36,340,328)
        font.draw(cr,"Click Hardware for more information.",36,358)
    elif d:
        text(cr,d.kind+"  -  "+d.address,36,339,328)
        info = [state(d)]
        if d.trusted:
            info.append("Trusted")
        if d.battery is not None:
            info.append(f"Battery {d.battery}%")
        if d.rssi is not None:
            info.append(f"Signal {d.rssi} dBm")
        text(cr,"     ".join(info),36,358,328)
    elif w.search:
        text(cr,"Searching for devices..." if w.scanning else "Search complete.",36,340,328)
        font.draw(cr,"Check that your device is nearby and in pairing mode.",36,358)
    else:
        text(cr,a.name,36,340,328)
        text(cr,"Bluetooth is turned "+("on." if a.powered else "off."),36,358,328)


def hardware(cr,w):
    a = w.adapter
    logo.draw(cr,28,68,32)
    bold(cr,"Bluetooth adapters",74,70,295)
    text(cr,"Select the adapter you want to use.",74,88,295)
    records(cr,w,w.rows(),w.adapter_path,True)
    on = bool(a and a.powered)
    yes = bool(a and not w.busy)
    button(cr,w,"power-off" if on else "power-on","Turn Off" if on else "Turn On",
           24,281,90,yes,mnemonic=0)
    visible = a and a.discoverable
    button(cr,w,"hide" if visible else "show","Stop Discovery" if visible else "Make Discoverable...",
           124,281,144,yes and on,mnemonic=0)
    button(cr,w,"refresh","Refresh",278,281,102,not w.busy,mnemonic=0)
    ui.group(cr,(24,324,356,66),"Adapter status")
    if w.busy or w.message:
        lines(cr,w.message or "Please wait...",36,340,328)
    elif a:
        text(cr,"Address:  "+a.address,36,339,328)
        text(cr,"Visible to nearby devices." if visible else "Hidden from nearby devices.",36,358,328)
    else:
        text(cr,w.client.status or "There are no Bluetooth adapters installed.",36,339,328)
        text(cr,"In VirtualBox, select a Bluetooth adapter under Devices > USB."
             if w.virtual else "Check the adapter and the Bluetooth service, then click Refresh.",
             36,358,328)


def properties(cr,w,d):
    frame.frame(cr,(16,63,372,314),"Bluetooth Device Properties",w.pressed,
                active=w.is_active(),help_button=False,icon="bluetooth")
    w.targets.append(((367,68,16,14),"dismiss"))
    device_icon(cr,d,34,101)
    bold(cr,d.name,60,104,302)
    ui.group(cr,(32,139,340,132),"General")
    fields = (("Device type",d.kind),("Address",d.address),("Status",state(d)),
              ("Trust","Trusted" if d.trusted else "Untrusted"),
              ("Battery",f"{d.battery}%" if d.battery is not None else "Not reported"),
              ("Signal",f"{d.rssi} dBm" if d.rssi is not None else "Not reported"))
    for i,(key,value) in enumerate(fields):
        font.draw(cr,key+":",45,154+18*i)
        text(cr,value,136,154+18*i,227)
    button(cr,w,"untrust" if d.trusted else "trust","Untrust" if d.trusted else "Trust",
           32,283,97,d.paired and not d.blocked)
    button(cr,w,"unblock" if d.blocked else "block","Unblock" if d.blocked else "Block",
           138,283,97)
    button(cr,w,"audio","Use for Sound",244,283,128,d.connected and w.audio_device(d))
    button(cr,w,"dismiss-ok","OK",297,340,75,default=True)


def modal(cr,w):
    if w.dialog=="info" and w.device:
        properties(cr,w,w.device)
        return
    title,body,accept = w.question()
    frame.frame(cr,(20,105,364,235),title,w.pressed,active=w.is_active(),help_button=False,
                icon="bluetooth")
    w.targets.append(((363,110,16,14),"dismiss"))
    logo.draw(cr,35,148,32)
    if w.dialog in ("help","error","show","power-off"):
        lines(cr,body,80,148,284,9)
    else:
        dev = w.client.devices.get(w.subject)
        bold(cr,dev.name if dev else "Bluetooth device",80,145,278)
        text(cr,dev.address if dev else "",80,162,278)
        lines(cr,body,80,188,284,5)
    if w.request and w.request.kind in ("pin","passkey"):
        ui.bevel(cr,(80,237,180,22),inset=True,fill=ui.WHITE)
        font.draw(cr,w.entry,85,243)
        ui.rect(cr,86+font.width(w.entry),241,1,14,ui.BLACK)
    elif w.dialog=="pair":
        checkbox(cr,w,"trust-choice","Trust this device for future connections",80,247,w.trust_choice)
        checkbox(cr,w,"connect-choice","Connect after pairing",80,269,w.connect_choice)
    cautious = w.dialog in ("forget","block","trust","power-off","show") or (
        w.request and w.request.kind not in ("pin","passkey"))
    if accept:
        button(cr,w,"accept",accept,208 if w.dialog not in ("help","error") else 294,303,75,
               w.valid_entry(),default=not cautious)
    if w.dialog not in ("help","error"):
        button(cr,w,"dismiss-cancel","Cancel",294,303,75,default=cautious)


def paint(w,cr):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    w.targets = []
    frame.frame(cr,(0,0,404,448),"Bluetooth Devices",w.pressed,
                active=w.is_active() and not w.dialog,icon="bluetooth")
    frame.tabs(cr,w.tab,w.focused=="tabs",TABS)
    for key in ("help","close","drag"):
        w.targets.append((frame.SHEET[key],key))
    for i,(x,end,_) in enumerate(TABS):
        w.targets.append(((x,29,end-x,21),("tab",i)))
    (hardware if w.tab else devices)(cr,w)
    button(cr,w,"help-button","Help",24,415)
    if w.busy and w.busy[0]=="pair":
        button(cr,w,"cancel","Cancel Pairing",286,415,108)
    else:
        button(cr,w,"close-button","Close",320,415,75,default=not w.search)
    if w.dialog:
        w.targets = []
        modal(cr,w)
