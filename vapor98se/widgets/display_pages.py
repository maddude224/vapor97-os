"""Appearance, Effects, Web and Settings pages of the Memphis property sheet."""
from dataclasses import replace
from pathlib import Path

import cairo
import display_background as bg
import display_controls as ui
import display_dialogs as dialogs
import display_face as face
import display_modes as modes
import display_preview as preview
import display_settings as ds
import display_type as font
from display_controls import BLACK, WHITE, GRAY, LIGHT, NAVY, SILVER, rect, bevel, contains

# Positions on the 404 x 448 property sheet. Controls are in Tab order.
APPEARANCE = {
    "scheme": (24,279,197,21), "save_as": (226,279,75,23), "delete_scheme": (306,279,75,23),
    "item": (24,326,197,21), "size": (226,326,57,21), "primary": (289,326,42,21),
    "gradient": (337,326,42,21), "font": (24,373,197,21), "pt": (226,373,57,21),
    "ink": (289,373,42,21), "bold": (337,373,21,21), "italic": (358,373,21,21),
}
ICONS = (("home","My Computer"), ("music","My Music"), ("pictures","Wallpapers"),
         ("trash","Recycle Bin"), ("terminal","MS-DOS\nPrompt"), ("panels","Control Panel"))
CHECKS = {
    "hide_icons": (218,"Hide icons when the desktop is viewed as a Web page",0),
    "large_icons": (278,"Use large icons",4),
    "high_color": (297,"Show icons using all possible colors",5),
    "animate": (317,"Animate windows, menus and lists",0),
    "smooth": (336,"Smooth edges of screen fonts",0),
    "drag_full": (356,"Show window contents while dragging",5),
}
EFFECTS = {
    "icons": (36,79,332,91), "change_icon": (180,179,90,24), "restore_icon": (277,179,90,24),
    **{key:(36,y,font.width(label)+21,13) for key,(y,label,_) in CHECKS.items()}
}
WEB = {
    "web": (34,235,208,16), "web_list": (34,253,252,106), "new": (295,253,75,23),
    "delete_web": (295,280,75,23), "properties": (295,308,75,23), "reset": (295,335,75,23),
    "folders": (285,376,96,23),
}
SETTINGS = {"colors": (33,318,155,21), "area": (253,318,75,25),
            "monitors": (24,376,114,23), "advanced": (301,376,78,23)}
CONTROLS = {2:APPEARANCE,3:EFFECTS,4:WEB,5:SETTINGS}
BUTTONS = {
    "monitors": ("Multiple Monitors...",0),
    "save_as": ("Save As...",1), "delete_scheme": ("Delete",0),
    "change_icon": ("Change Icon...",0), "restore_icon": ("Default Icon",0),
    "new": ("New...",0), "delete_web": ("Delete",0), "properties": ("Properties",0),
    "reset": ("Reset All",0), "folders": ("Folder Options",0), "advanced": ("Advanced...",0),
}
HELP = {
    2: ("Select part of the sample or choose an item to edit.", "Changes affect this desktop and its menus.",
        "Choose Desktop to change the background color.", "Save As keeps a copy of your custom scheme."),
    3: ("Choose a shortcut and select Change Icon for a PNG.", "Hide icons applies in Active Desktop mode.",
        "Animation and dragging apply to the Memphis desktop.", "Click the Background monitor for wallpaper effects."),
    4: ("New adds a local picture or the first picture from a local",
        "HTML file. Scripts and remote content are never opened.", "Use Properties to place an item. Delete and Reset All",
        "remove desktop entries only. The files stay on disk."),
    5: ("Slide to a supported screen area. Advanced sets the", "refresh rate. Color depth is set by your graphics driver.",
        "Apply runs a 15-second test on a single display.", "Choose Yes to keep the mode. No restores the old mode."),
}
FIRST = {2:"scheme",3:"icons",4:"web",5:"colors"}


def check(cr,x,y,text,on,focused=False,down=False,mnemonic=None,disabled=False):
    bevel(cr,(x,y,13,13),inset=True,fill=SILVER if down or disabled else WHITE)
    if on:
        for i, dy in enumerate((5,6,7,6,5,4,3)):
            rect(cr,x+3+i,y+dy,1,3,GRAY if disabled else BLACK)
    if disabled:
        font.draw(cr,text,x+20,y+3,WHITE,mnemonic)
    font.draw(cr,text,x+19-int(text.startswith("Animate")),y+2,GRAY if disabled else BLACK,mnemonic)
    if focused:
        ui.focus_rect(cr,(x+17,y-1,font.width(text)+4,15))


def combo(cr,bounds,text,focus,down,disabled=False):
    x,y,w,h = bounds
    bevel(cr,bounds,inset=True,fill=SILVER if disabled else WHITE)
    if focus and not disabled:
        rect(cr,x+3,y+3,w-22,15,BLACK)
        rect(cr,x+4,y+4,w-24,13,NAVY)
        ui.focus_rect(cr,(x+3,y+3,w-22,15),0xffff7f)
    font.draw(cr,ui.clipped(text,w-26),x+5-int(focus),y+6,GRAY if disabled else WHITE if focus else BLACK)
    ui.arrow(cr,x+w-18,y+2,down=down,disabled=disabled,h=17)


def horizontal(cr,x,y,left=False,down=False):
    bevel(cr,(x,y,16,16),inset=down,scroll=True)
    for i in range(4):
        rect(cr,x+(9-i if left else 6+i),y+4+i,1,7-2*i,BLACK)


class DisplayPages:
    def init_pages(self):
        self.saved_prefs = self.prefs = ds.load()
        self.appearance_item = "Desktop"
        self.icon_index, self.icon_offset, self.web_index = 0, 0, 0
        self.trial = None
        self.setup_modes()

    def setup_modes(self):
        self.modes = modes.available(self.info)
        self.areas = sorted({m[:2] for m in self.modes})
        self.output_mode = modes.current(self.info)
        self.area = self.areas.index(self.output_mode[:2])

    def select_area(self,index):
        self.area = min(max(index,0),len(self.areas)-1)
        choices = [m for m in self.modes if m[:2] == self.areas[self.area]]
        self.output_mode = min(choices,key=lambda m:abs(m[2]-self.output_mode[2]))
        self.repaint()

    @property
    def page_dirty(self):
        return self.prefs!=self.saved_prefs or self.output_mode!=modes.current(self.info)

    def page_order(self):
        return [key for key in CONTROLS[self.tab] if self.enabled(key)]

    def enabled(self,key):
        if key=="delete_scheme":
            return self.prefs.scheme in self.prefs.custom
        if key in ("size","primary","gradient","ink","font","pt","bold","italic"):
            index = {"size":0,"primary":1,"gradient":2,"ink":3}.get(key,4)
            return bool(ds.ITEMS[self.appearance_item][index])
        if key in ("delete_web","properties","reset"):
            return self.prefs.web and bool(self.prefs.web_items)
        if key in ("new","web_list"):
            return self.prefs.web and (key!="new" or len(self.prefs.web_items)<ds.MAX_WEB)
        if key=="area":
            return len(self.areas)>1
        return True

    def page_hit(self,x,y):
        if self.tab==2:
            name = preview.item_at(x,y)
            if name:
                return ("sample",name)
            if contains((265,327,17,19),x,y) and self.enabled("size"):
                return ("spin",1 if y<337 else -1)
        if self.tab==3 and contains(EFFECTS["icons"],x,y):
            if y>=152:
                return ("icon_scroll",-1 if x<54 or x<self.icon_offset*50+54 else 1)
            i = self.icon_offset+int((x-38)//75)
            if 0<=i<len(ICONS):
                return ("icon",i)
        if self.tab==4 and self.prefs.web and contains(WEB["web_list"],x,y):
            i = int((y-255)//17)
            if 0<=i<len(self.prefs.web_items):
                return ("web_check" if x<54 else "web_row",i)
        for key,bounds in CONTROLS[self.tab].items():
            if contains(bounds,x,y) and self.enabled(key):
                return key

    def page_order_choices(self,key):
        if key=="scheme":
            return tuple(ds.SCHEMES)+tuple(self.prefs.custom), self.prefs.scheme
        if key=="item":
            return tuple(ds.ITEMS), self.appearance_item
        if key=="colors":
            label = "True Color (30 bit)" if "2101010" in self.info.get("currentFormat","") else "True Color (32 bit)"
            return (label,),label
        if key=="effect":
            return bg.EFFECTS,self.options.effect
        name = ds.ITEMS[self.appearance_item][4]
        family,pt,_,_ = self.prefs.font(name)
        return (ds.FONTS,family) if key=="font" else (tuple(map(str,range(6,19))),str(pt))

    def page_popup(self,key):
        labels,value = self.page_order_choices(key)
        x,y,w,h = (126,77,152,0) if key=="effect" else CONTROLS[self.tab][key]
        height = len(labels)*16+2
        y = y+h if y+h+height<446 else y-height
        self.menu = key,(x,y,w,height),labels,labels.index(value) if value in labels else 0

    def style_change(self,**values):
        self.prefs = replace(self.prefs,scheme="",**values)

    def page_pick(self,key,value):
        if key=="item":
            self.appearance_item = value
        elif key=="scheme":
            self.prefs, desktop = self.prefs.select_scheme(value)
            self.options = replace(self.options,color=desktop)
            self.request_preview()
        elif key=="effect":
            self.options = replace(self.options,effect=value)
            self.request_preview()
        elif key in ("bold","italic","font","pt"):
            target = ds.ITEMS[self.appearance_item][4]
            attrs = list(self.prefs.font(target))
            index = ("font","pt","bold","italic").index(key)
            attrs[index] = not attrs[index] if index>1 else int(value) if index==1 else value
            self.style_change(fonts={**self.prefs.fonts,target:tuple(attrs)})

    def size_step(self,delta):
        field = ds.ITEMS[self.appearance_item][0]
        low,high = (16,48) if field=="icon_size" else (12,24)
        self.style_change(**{field:min(high,max(low,getattr(self.prefs,field)+delta))})

    def choose_icon(self,index):
        self.icon_index = max(0,min(len(ICONS)-1,index))
        self.icon_offset = max(0,min(self.icon_index,max(self.icon_offset,self.icon_index-3)))

    def change_icon(self,key,path=None):
        overrides = self.prefs.icon_overrides.copy()
        if path is None:
            overrides.pop(key,None)
        else:
            try:
                from PIL import Image
                with Image.open(path) as image:
                    if (path.suffix.lower()!=".png" or image.format!="PNG" or
                            max(image.size)>512 or image.width!=image.height):
                        raise ValueError("Choose a square PNG up to 512 by 512 pixels.")
                    image.verify()
                cairo.ImageSurface.create_from_png(str(path))
            except (OSError,ValueError,cairo.Error,Image.DecompressionBombError) as exc:
                self.message("Change Icon",str(exc))
                return
            overrides[key] = str(path.absolute())
        self.prefs = replace(self.prefs,icon_overrides=overrides)

    def set_web(self,items,index):
        self.prefs = replace(self.prefs,web_items=tuple(items))
        self.web_index = max(0,min(index,len(items)-1))
        self.repaint()

    def new_web(self,path):
        try:
            image = bg.browse_file(path)
            if image.suffix.lower() not in bg.IMAGES:
                raise ValueError("Please choose a local picture or HTML document.")
            ds._web_image(image,image.stat().st_mtime_ns,152,112)
        except (ValueError,OSError,RuntimeError) as exc:
            self.message("New Active Desktop Item",str(exc))
            return
        items = list(self.prefs.web_items)
        if len(items)>=ds.MAX_WEB:
            return
        n = len(items)
        items.append((str(path.absolute()),True,(4,2,8,0,6,1)[n],25))
        self.set_web(items,n)

    def page_action(self,key):
        if isinstance(key,tuple):
            action,n = key
            if action=="sample":
                self.appearance_item,self.focused = n,"item"
            elif action=="spin":
                self.focused = "size"
                self.size_step(n)
            elif action=="icon":
                self.focused = "icons"
                self.choose_icon(n)
            elif action=="icon_scroll":
                self.icon_offset = max(0,min(len(ICONS)-4,self.icon_offset+n))
            elif action in ("web_row","web_check"):
                self.focused,self.web_index = "web_list",n
                if action=="web_check":
                    items = list(self.prefs.web_items)
                    path,on,pos,size = items[n]
                    items[n] = (path,not on,pos,size)
                    self.set_web(items,n)
            return
        if key=="help":
            self.dialog = dialogs.Dialog("Display Properties",lines=HELP[self.tab])
        elif key in ("scheme","item","font","pt","colors","effect"):
            self.page_popup(key)
        elif key in ("bold","italic"):
            self.page_pick(key,None)
        elif key in ("primary","gradient","ink"):
            field = ds.ITEMS[self.appearance_item][{"primary":1,"gradient":2,"ink":3}[key]]
            color = self.options.color if field=="desktop" else getattr(self.prefs,field)
            def apply_color(ok,value):
                if ok:
                    if field=="desktop":
                        self.options = replace(self.options,color=int(value,16))
                        self.style_change()
                        self.request_preview()
                    else:
                        self.style_change(**{field:int(value,16)})
            self.dialog = dialogs.Palette(color,apply_color)
        elif key=="save_as":
            def save(ok,value):
                name = value.strip()
                if not ok:
                    return
                if not name or name in ds.SCHEMES or (len(self.prefs.custom)>=7 and name not in self.prefs.custom):
                    self.message("Save Scheme","Use a new name. Up to seven custom schemes are supported.")
                    return
                custom = {**self.prefs.custom,name:self.prefs.style(self.options.color)}
                self.prefs = replace(self.prefs,custom=custom,scheme=name)
            self.dialog = dialogs.Dialog("Save Scheme",save,lines=("Save this color scheme as:",),name="")
        elif key=="delete_scheme":
            name = self.prefs.scheme
            def delete(ok,_):
                if ok:
                    custom = self.prefs.custom.copy()
                    custom.pop(name,None)
                    self.prefs = replace(self.prefs,scheme="",custom=custom)
            self.dialog = dialogs.Dialog("Delete Scheme",delete,lines=(f"Delete the scheme {name}?",),confirm=True)
        elif key in CHECKS or key=="web":
            self.prefs = replace(self.prefs,**{key:not getattr(self.prefs,key)})
        elif key in ("change_icon","restore_icon"):
            icon = ICONS[self.icon_index][0]
            if key=="change_icon":
                self.browse(lambda path:self.change_icon(icon,path),("Icons (*.png)",{".png"}))
            else:
                self.change_icon(icon)
        elif key=="new":
            self.browse(self.new_web,("Pictures and HTML",bg.IMAGES|bg.HTML))
        elif key in ("reset","delete_web"):
            items = list(self.prefs.web_items)
            if key=="reset":
                items.clear()
            else:
                items.pop(self.web_index)
            self.set_web(items,self.web_index)
        elif key=="properties":
            n = self.web_index
            items = list(self.prefs.web_items)
            def edit(ok,values):
                if ok:
                    items[n] = (*items[n][:2],values[0],ds.SIZES[values[1]])
                    self.set_web(items,n)
            self.dialog = dialogs.web_properties(items[n],edit)
        elif key=="folders":
            def folder(ok,values):
                if ok:
                    self.prefs = replace(self.prefs,single_click=bool(values[0]))
            self.dialog = dialogs.Dialog("Folder Options",folder,
                lines=("Click items as follows on the Memphis desktop:",),
                choices=(("Open items:",("Double-click","Single-click"),int(self.prefs.single_click)),))
        elif key=="monitors":
            import bar_system
            bar_system.launch("monitors")
        elif key=="advanced":
            rates = [m for m in self.modes if m[:2]==self.output_mode[:2]]
            def apply_rate(ok,values):
                if ok:
                    self.output_mode = rates[values[0]]
            info = self.info
            self.dialog = dialogs.Dialog("Advanced Display Properties",apply_rate,
                lines=(info.get("description") or info["name"],
                       f"{self.output_mode[0]} by {self.output_mode[1]} pixels, scale {info['scale']:g}x",
                       f"Pixel format: {info.get('currentFormat','Default')}"),
                choices=(("Refresh rate:",tuple(f"{m[2]:g} Hz" for m in rates),rates.index(self.output_mode)),))

    def page_motion(self,x):
        if self.pressed=="area":
            self.select_area(round((x-261)*(len(self.areas)-1)/59))

    def page_key(self,key,alt):
        target = self.focused
        if alt:
            action = next((k for k in CONTROLS[self.tab] if k in BUTTONS and
                           BUTTONS[k][0][BUTTONS[k][1]].lower()==key.lower()),None)
            if action and self.enabled(action):
                self.focused = action
                self.page_action(action)
                return True
        if target not in CONTROLS[self.tab] or not self.enabled(target):
            return False
        step = {"Left":-1,"Up":-1,"Right":1,"Down":1,"Page_Up":-4,"Page_Down":4,
                "Home":-100,"End":100}.get(key)
        if target in ("scheme","item","font","pt","colors"):
            if key=="F4" or alt and key=="Down":
                self.page_popup(target)
            elif step:
                choices,current = self.page_order_choices(target)
                index = choices.index(current) if current in choices else 0
                self.page_pick(target,choices[max(0,min(len(choices)-1,index+step))])
            else:
                return False
        elif target=="icons" and step:
            self.choose_icon(self.icon_index+step)
        elif target=="area" and step:
            self.select_area(self.area+step)
        elif target=="size" and step:
            self.size_step(step)
        elif target=="web_list" and self.prefs.web_items:
            if key=="space":
                self.page_action(("web_check",self.web_index))
            elif step:
                self.set_web(self.prefs.web_items,self.web_index+step)
            elif key=="Delete":
                self.page_action("delete_web")
            else:
                return False
        else:
            return False
        return True

    def draw_page(self,cr):
        if self.tab==2:
            self.draw_appearance(cr)
        elif self.tab==3:
            self.draw_effects(cr)
        elif self.tab==4:
            self.draw_web(cr)
        else:
            self.draw_settings(cr)
        for key,bounds in CONTROLS[self.tab].items():
            if key in BUTTONS:
                text,mnemonic = BUTTONS[key]
                ui.button(cr,bounds,text,mnemonic=mnemonic,focus=key==self.focused,
                          down=key==self.pressed,disabled=not self.enabled(key))

    def draw_appearance(self,cr):
        prefs = self.prefs
        preview.appearance(cr,prefs,self.options.color)
        fields = ds.ITEMS[self.appearance_item]
        family,pt,bold,italic = prefs.font(fields[4])
        for key,text,mnemonic in (("scheme","Scheme:",0),("item","Item:",0),("size","Size:",2),
                ("primary","Color:",0),("gradient","Color 2:",6),("font","Font:",0),
                ("pt","Size:",1),("ink","Color:",2)):
            x,y,_,_ = APPEARANCE[key]
            enabled = key=="font" or self.enabled(key)
            ty = y-14 if y==373 else y-15
            if not enabled:
                font.draw(cr,text,x+2,ty+1,WHITE,mnemonic)
            font.draw(cr,text,x+1,ty,BLACK if enabled else GRAY,mnemonic)
        for key,value in (("scheme",prefs.scheme),("item",self.appearance_item),("font",family),("pt",str(pt))):
            combo(cr,APPEARANCE[key],value if self.enabled(key) else "",
                  self.focused==key,self.pressed==key,not self.enabled(key))
        bevel(cr,APPEARANCE["size"],inset=True,fill=WHITE if fields[0] else SILVER)
        if fields[0]:
            font.draw(cr,str(getattr(prefs,fields[0])),231,332)
        for i in range(2):
            y = 328+9*i
            bevel(cr,(266,y,15,8),scroll=True,inset=self.pressed==("spin",1-2*i))
            for j in range(3):
                rect(cr,271+j,y+(4-j if not i else 2+j),5-2*j,1,BLACK if fields[0] else GRAY)
        for key,field in zip(("primary","gradient","ink"),fields[1:4]):
            x,y,w,h = APPEARANCE[key]
            bevel(cr,(x,y,w,h),inset=self.pressed==key)
            if field:
                color = self.options.color if field=="desktop" else getattr(prefs,field)
                rect(cr,x+5,y+4,22,13,BLACK)
                rect(cr,x+6,y+5,20,11,color)
            rect(cr,x+30,y+4,1,13,GRAY)
            rect(cr,x+31,y+4,1,13,WHITE)
            for i in range(3):
                rect(cr,x+34+i,y+9+i,5-i*2,1,BLACK if field else GRAY)
            if key==self.focused:
                ui.focus_rect(cr,(x+3,y+3,w-6,h-6))
        for key,on in (("bold",bold),("italic",italic)):
            x,y,w,h = APPEARANCE[key]
            bevel(cr,(x,y,w,h),inset=on or self.pressed==key,fill=LIGHT if on else SILVER)
            for d,color in ([(0,BLACK)] if fields[4] else [(1,WHITE),(0,GRAY)]):
                cr.save()
                cr.translate(x+6+d,y+4+d)
                if key=="italic":
                    cr.transform(cairo.Matrix(1,0,-.4,1,5,0))
                for i in range(2):
                    font.draw(cr,"B" if key=="bold" else "I",i,0,color)
                cr.restore()
            if self.focused==key:
                ui.focus_rect(cr,(x+3,y+3,w-6,h-6))

    def draw_effects(self,cr):
        ui.group(cr,(24,65,356,178),"Desktop icons")
        bevel(cr,EFFECTS["icons"],inset=True,fill=WHITE)
        cr.save()
        cr.rectangle(38,81,328,71)
        cr.clip()
        for i,(key,title) in enumerate(ICONS):
            x = 75+75*(i-self.icon_offset)
            if x<38 or x>389:
                continue
            preview.icon(cr,self.prefs,key,x-16,83)
            for j,line in enumerate(title.splitlines()):
                y = 121+13*j
                w = font.width(line)
                selected = i==self.icon_index
                if selected:
                    rect(cr,x-w//2-2,y-2,w+5,15,NAVY)
                font.draw(cr,line,x-w//2,y,WHITE if selected else BLACK)
                if selected and self.focused=="icons":
                    ui.focus_rect(cr,(x-w//2-2,y-2,w+5,15),WHITE)
        cr.restore()
        for j in range(16):
            for i in range(54+j%2,350,2):
                rect(cr,i,152+j,1,1,SILVER)
        horizontal(cr,38,152,True,self.pressed==("icon_scroll",-1))
        horizontal(cr,350,152,False,self.pressed==("icon_scroll",1))
        bevel(cr,(54+50*self.icon_offset,152,196,16),scroll=True)
        ui.group(cr,(24,263,356,119),"Visual effects")
        for key,(y,label,mnemonic) in CHECKS.items():
            check(cr,36,y,label,getattr(self.prefs,key),self.focused==key,self.pressed==key,mnemonic)

    def draw_web(self,cr):
        face.monitor(cr)
        if self.preview_image:
            cr.set_source_surface(self.preview_image,126,77)
            cr.paint()
        cr.save()
        cr.translate(126,77)
        ds.paint_web(cr,152,112,self.prefs)
        cr.restore()
        ui.group(cr,(24,242,357,127),"")
        rect(cr,31,239,213,10,SILVER)
        check(cr,34,237,"",self.prefs.web,down=self.pressed=="web")
        font.draw(cr,"View my",52,238,mnemonic=0)
        font.draw(cr,"Active Desktop as a web page",94,238)
        if self.focused=="web":
            ui.focus_rect(cr,(51,236,190,15))
        bevel(cr,WEB["web_list"],inset=True,fill=WHITE if self.prefs.web else SILVER)
        if self.prefs.web:
            for i,(path,on,_,_) in enumerate(self.prefs.web_items):
                y=257+17*i
                check(cr,38,y,"",on)
                selected = self.web_index==i
                if selected:
                    rect(cr,54,y-1,229,15,NAVY)
                    if self.focused=="web_list":
                        ui.focus_rect(cr,(54,y-1,229,15),WHITE)
                font.draw(cr,ui.clipped(Path(path).name,222),57,y+2,WHITE if selected else BLACK)
        font.draw(cr,"To change the way you click on desktop icons, click:",25,381)

    def draw_settings(self,cr):
        preview.mini_desktop(cr,self.prefs,self.options.color,self.preview_image)
        font.draw(cr,"Display:",25,255)
        desc = self.info.get("description") or self.info["name"]
        font.draw(cr,ui.clipped(desc,354),25,271)
        ui.group(cr,(24,307,173,59),"Colors")
        ui.group(cr,(207,307,173,59),"Screen area")
        combo(cr,SETTINGS["colors"],self.page_order_choices("colors")[1],
              self.focused=="colors",self.pressed=="colors")
        from colorsys import hsv_to_rgb
        face._bevel(cr,33,344,155,15,GRAY,WHITE)
        for i in range(153):
            r,g,b = hsv_to_rgb((.66-i/94)%1,1 if i<91 else .7,1)
            rect(cr,34+i,345,1,13,int(r*255)<<16|int(g*255)<<8|int(b*255))
        font.draw(cr,"Less",217,320)
        font.draw(cr,"More",343,320)
        face._bevel(cr,255,327,71,4,GRAY,WHITE)
        face._bevel(cr,256,328,69,2,BLACK,LIGHT)
        x = 256+round(59*self.area/max(1,len(self.areas)-1))
        bevel(cr,(x,320,11,16))
        for k in range(6):
            rect(cr,x+k,335+k,11-2*k,1,SILVER)
            rect(cr,x+k,335+k,1,1,WHITE)
            rect(cr,x+10-k,335+k,1,1,BLACK)
        if self.focused=="area":
            ui.focus_rect(cr,SETTINGS["area"])
        label = f"{self.output_mode[0]} by {self.output_mode[1]} pixels"
        font.draw(cr,label,290-font.width(label)//2,349)
