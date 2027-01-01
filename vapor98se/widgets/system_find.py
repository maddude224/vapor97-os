#!/usr/bin/env python3
"""Windows Memphis Find: All Files, backed by a cancellable local search."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from calendar import monthrange
from fnmatch import fnmatchcase
from pathlib import Path
import os
import re
import stat
import subprocess
import sys
from threading import Event, Thread

os.environ.setdefault("GSK_RENDERER","cairo")
import cairo
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
from gi.repository import Gtk, Gdk, GLib

import bar_face
import bar_system as system
import display_controls as ui
import display_type as font
import explorer_face
import explorer_icons
from explorer_menu import Row, Popup
from explorer_model import _file_type
import notepad_controls as controls

APP_ID = "org.vapor98se.Find"
WIDTH, HEIGHT = 438, 236
LIMIT = 2000
TABS = ((17,109,"Name & Location"), (109,153,"Date"), (153,213,"Advanced"))
MENUS = {"File":(4,23,29,18), "Edit":(33,23,29,18), "View":(62,23,35,18),
         "Options":(97,23,49,18), "Help":(146,23,34,18)}
BUTTONS = {"find":((349,71,75,23),"Find Now",0), "stop":((349,99,75,23),"Stop",0),
           "new":((349,127,75,23),"New Search",2), "browse":((248,181,75,23),"Browse...",0)}
TYPE = ("All Files and Folders","File Folder","Text Document","Picture","Sound","Video","Archive")
KINDS = ("","folder","text","pictures","audio","video","archive")
SIZES = ("","at least","at most")
DATES = ("Modified","Last accessed")
FIELDS = {"named":(112,93,211,21), "text":(112,121,211,23), "where":(112,151,211,22),
          "since":(112,130,91,23), "until":(235,130,91,23),
          "months":(162,157,39,22), "days":(162,184,39,22), "kb":(184,124,62,23)}
CHOICES = {"date":(112,104,105,21), "kind":(109,95,214,21), "size":(109,124,68,21)}
RADIOS = {"all":(31,87,"All files"), "dates":(31,109,"Find all files"),
          "between":(47,135,"between"), "months":(47,162,"during the previous"),
          "days":(47,189,"during the previous")}
HOME = Path.home()


def mounts():
    """Identify mount boundaries without touching automounted or network shares."""
    blocked = {Path("/proc"),Path("/sys"),Path("/dev")}
    boundaries = set()
    try:
        for row in Path("/proc/self/mountinfo").read_text(errors="replace").splitlines():
            info, driver = row.split(" - ",1)
            path = Path(re.sub(r"\\([0-7]{3})",lambda m: chr(int(m[1],8)),info.split()[4]))
            boundaries.add(path)
            if driver.split()[0] not in {"ext2","ext3","ext4","btrfs","xfs","f2fs","zfs","tmpfs",
                                          "overlay","vfat","exfat","ntfs3","squashfs","iso9660"}:
                blocked.add(path)
    except (ValueError, OSError, IndexError) as e:
        raise ValueError("Cannot verify the local file systems.") from e
    return boundaries, blocked


def local_directory(text, blocked):
    if not text or "://" in text or text.startswith("//") or (text.startswith("~") and text != "~" and not text.startswith("~/")):
        raise ValueError("Enter a local folder.")
    path = Path(os.path.abspath(HOME / Path(text).expanduser()))
    for parent in [*reversed(path.parents),path]:
        if parent in blocked or stat.S_ISLNK(parent.lstat().st_mode):
            raise ValueError("Choose a local folder without symbolic links.")
    if not path.is_dir():
        raise ValueError("Choose a folder.")
    return path


def since_months(today,n):
    year, month = divmod(today.year*12+today.month-1-n,12)
    return date(year,month+1,min(today.day,monthrange(year,month+1)[1]))


def parse_date(value):
    for fmt in ("%m/%d/%y","%m/%d/%Y","%Y-%m-%d"):
        try:
            return datetime.strptime(value,fmt).date()
        except ValueError:
            continue
    raise ValueError("Enter dates as mm/dd/yyyy.")


def contains_text(path, needle, sensitive, stop):
    # No commands, special files, or unbounded allocations for a content search.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as src:
        if not stat.S_ISREG(os.fstat(src.fileno()).st_mode):
            return False
        tail = b""
        while not stop.is_set():
            chunk = src.read(65536)
            if not chunk or b"\0" in chunk:
                break
            data = tail + (chunk if sensitive else chunk.lower())
            if needle in data:
                return True
            tail = data[-len(needle):]
    return False


@dataclass(frozen=True)
class Query:
    where: str
    named: str = ""
    text: str = ""
    recursive: bool = True
    hidden: bool = False
    sensitive: bool = False
    kind: int = 0
    size: int = 0
    kb: int = 0
    field: int = 0
    start: date = date.min
    end: date = date.max


def matches(query, stop):
    """Yield (location, icon, size, modified). Do not leave the selected file system."""
    boundaries, blocked = mounts()
    root = local_directory(query.where,blocked)
    patterns = []
    for value in query.named.split(";"):
        name = value.strip() if query.sensitive else value.strip().casefold()
        if name and name not in ("*", "*.*"):
            patterns.append(name if "*" in name or "?" in name else "*"+name+"*")
    needle = query.text.encode()
    if not query.sensitive:
        needle = needle.lower()
    pending = [root]
    while pending and not stop.is_set():
        folder = pending.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if stop.is_set():
                        return
                    if not query.hidden and entry.name.startswith("."):
                        continue
                    path = Path(entry.path)
                    if path in boundaries or path in blocked or os.fsencode(path).decode(errors="ignore") != str(path):
                        continue
                    try:
                        info = entry.stat(follow_symlinks=False)
                        is_dir = stat.S_ISDIR(info.st_mode)
                        if not is_dir and not stat.S_ISREG(info.st_mode):
                            continue
                        if is_dir and query.recursive:
                            pending.append(path)
                        name = entry.name if query.sensitive else entry.name.casefold()
                        if patterns and not any(fnmatchcase(name,p) for p in patterns):
                            continue
                        icon = "folder" if is_dir else _file_type(entry.name)[0]
                        if query.kind and icon != KINDS[query.kind]:
                            continue
                        if query.size and (is_dir or (query.size==1 and info.st_size < query.kb*1024)
                                           or (query.size==2 and info.st_size > query.kb*1024)):
                            continue
                        stamp = info.st_atime if query.field else info.st_mtime
                        if not query.start <= date.fromtimestamp(stamp) <= query.end:
                            continue
                        if needle and (is_dir or not contains_text(path,needle,query.sensitive,stop)):
                            continue
                        yield path, icon, info.st_size, info.st_mtime
                    except (ValueError, OSError, OverflowError):
                        continue
        except OSError:
            if folder == root:
                raise


def tab_strip(cr, tab):
    ui.bevel(cr,(15,73,323,149),scroll=True)
    for i in [j for j in range(3) if j != tab] + [tab]:
        x, end, name = TABS[i]
        top = 53 if tab==i else 55
        left = x-2 if i==tab else x
        right = end+2 if i==tab else end
        ui.rect(cr,left+1,top+1,right-left-2,74-top,ui.SILVER)
        ui.rect(cr,left+2,top,right-left-4,1,ui.WHITE)
        ui.rect(cr,left+1,top+1,1,1,ui.WHITE)
        ui.rect(cr,left,top+2,1,71-top,ui.WHITE)
        ui.rect(cr,right-2,top+1,1,1,ui.BLACK)
        ui.rect(cr,right-1,top+2,1,71-top,ui.BLACK)
        ui.rect(cr,right-2,top+2,1,71-top,ui.GRAY)
        if i==tab:
            ui.rect(cr,left+2,73,right-left-4,2,ui.SILVER)
        font.draw(cr,name,x+6,top+5)
        if tab == i and tab:
            ui.focus_rect(cr,(x+4,top+3,font.width(name)+5,15))


def paint(app,cr,w,h):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    ui.bevel(cr,(0,0,w,h),scroll=True)
    cells = explorer_face.layout(w,h)
    explorer_face._caption(cr,cells,w,app.get_title(),"file",app.is_active(),app.large,app.pressed)
    ui.rect(cr,6,5,16,16,ui.NAVY if app.is_active() else ui.GRAY)
    bar_face.icon(cr,"find",6,5,16)
    ui.rect(cr,3,42,w-6,1,ui.GRAY)
    ui.rect(cr,3,43,w-6,1,ui.WHITE)
    for key,bounds in MENUS.items():
        if app.popup and app.popup.key == key:
            ui.bevel(cr,bounds,inset=True)
        font.draw(cr,key,bounds[0]+6,27,0,0)
    tab_strip(cr,app.tab)
    for key,(bounds,name,mnemonic) in BUTTONS.items():
        if app.tab and key=="browse":
            continue
        ui.button(cr,bounds,name,default=key=="find",mnemonic=mnemonic,
                  disabled=key in app.disabled(),down=app.pressed==key)
    bar_face.icon(cr,"find",361+app.phase,156,32)
    if app.tab==0:
        for name,top,at in (("Named:",98,0),("Containing text:",127,0),("Look in:",157,0)):
            font.draw(cr,name,30,top,0,at)
        controls.checkbox(cr,76,185,app.recursive)
        font.draw(cr,"Include subfolders",94,187,0,8)
    elif app.tab==1:
        for key,(x,y,name) in RADIOS.items():
            chosen = (app.date_mode==key or key=="dates" and app.date_mode!="all")
            controls.radio(cr,x,y,chosen)
            font.draw(cr,name,x+17,y+1,0,0)
        controls.combo(cr,CHOICES["date"],DATES[app.field],disabled=app.date_mode=="all")
        font.draw(cr,"and",208,136)
        font.draw(cr,"month(s)",222,162)
        font.draw(cr,"day(s)",222,189)
    else:
        font.draw(cr,"Of type:",30,100,0,3)
        controls.combo(cr,CHOICES["kind"],TYPE[app.kind])
        font.draw(cr,"Size is:",30,131,0,0)
        controls.combo(cr,CHOICES["size"],SIZES[app.size])
        font.draw(cr,"KB",256,131)
    for key,field in app.fields.items():
        if not field.get_visible():
            continue
        x,y,width,height = FIELDS[key]
        ui.bevel(cr,(x,y,width,height),inset=True,fill=ui.WHITE if field.get_sensitive() else ui.SILVER)
        if key in ("named","where","since","until"):
            ui.arrow(cr,x+width-18,y+2,h=height-4,disabled=not field.get_sensitive())
            if key=="where":
                explorer_icons.draw(cr,"folder",x+3,y+2,16)
        elif key in ("months","days","kb"):
            for i in range(2):
                ui.bevel(cr,(x+width-17,y+i*10+1,16,10),scroll=True)
                for n in range(3):
                    ui.rect(cr,x+width-9-n,y+i*10+4+(2-n if i else n),1+2*n,1,0)
    if app.expanded and h>310:
        app.paint_results(cr,w,h)
    if app.popup:
        app.popup.draw(cr)


class Find(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app,title="Find: All Files",decorated=False,
                         default_width=WIDTH,default_height=HEIGHT)
        self.set_size_request(WIDTH,HEIGHT)
        self.add_css_class("notepad")
        self.popup = self.pressed = self.worker = None
        self.large = False
        self.tab = self.phase = 0
        self.history = []
        self.fields = {}
        self.sensitive = self.hidden = False
        self.results = []
        self.selected = -1
        root = Gtk.Overlay()
        self.set_child(root)
        self.area = Gtk.DrawingArea(focusable=True)
        self.area.set_draw_func(lambda _,cr,w,h: paint(self,cr,w,h))
        root.set_child(self.area)
        for key,(x,y,w,h) in FIELDS.items():
            left = 16 if key=="where" else 0
            field = controls.entry(root,(x+left,y,w-left-(0 if key=="text" else 16),h))
            field.set_max_length(1024 if key in ("named","where","text") else 12)
            field.connect("activate",lambda *_: self.action("find"))
            self.fields[key] = field
        click = Gtk.GestureClick(button=0)
        click.connect("pressed",self.press)
        click.connect("released",self.release)
        self.area.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion",self.motion)
        self.area.add_controller(motion)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed",self.key)
        self.add_controller(keys)
        scroll = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        scroll.connect("scroll",self.scroll)
        self.area.add_controller(scroll)
        self.connect("notify::is-active",lambda *_: self.area.queue_draw())
        self.connect("close-request",lambda *_: self.stop())
        self.reset()

    def reset(self):
        self.stop()
        self.results = []
        self.selected,self.top = -1,0
        self.expanded,self.recursive = False,True
        self.kind = self.size = self.field = 0
        self.date_mode = "all"
        today = date.today()
        defaults = {"where":str(HOME),"months":"1","days":"1",
                    "since":since_months(today,3).strftime("%m/%d/%y"),"until":today.strftime("%m/%d/%y")}
        for key,field in self.fields.items():
            field.set_text(defaults.get(key,""))
        self.set_size_request(WIDTH,HEIGHT)
        self.set_default_size(WIDTH,HEIGHT)
        self.tab = 0
        self.sync()
        self.fields["named"].grab_focus()

    def sync(self):
        for key,field in self.fields.items():
            visible = (key in (("named","text","where"), ("since","until","months","days"), ("kb",))[self.tab])
            field.set_visible(visible)
            field.set_opacity(0 if self.popup else 1)
            field.set_can_target(self.popup is None)
            field.set_sensitive(self.tab!=1 or ("between" if key in ("since","until") else key)==self.date_mode)
        self.area.queue_draw()

    def disabled(self):
        result = {"find"} if self.worker else {"stop"}
        if not (0<=self.selected<len(self.results)):
            result.update(("open","copy"))
        return result

    def choices(self,key):
        if key=="File":
            return [Row("&Find Now","find"),Row("&Stop","stop"),Row("&New Search","new"),
                    None,Row("Open &Containing Folder","open"),None,Row("&Close","close","Alt+F4")]
        if key=="Edit":
            return [Row("&Copy Path","copy","Ctrl+C"),Row("Select &All Text","select","Ctrl+A")]
        if key=="View":
            return [Row("Sort by &Name","sort-name"),Row("Sort by &Folder","sort-folder"),
                    Row("&Refresh","find","F5")]
        if key=="Options":
            return [Row("Case &Sensitive","sensitive",mark=self.sensitive),
                    Row("Show &Hidden Files","hidden",mark=self.hidden)]
        if key=="Help":
            return [Row("&Help Topics","help","F1")]
        if key=="browse":
            boundaries,blocked = mounts()
            current = local_directory(self.value("where"),blocked)
            skip = boundaries|blocked
            rows = [Row("Up One Level",("where",str(current.parent)),icon="up"),None]
            with os.scandir(current) as entries:
                items = [entry for entry in entries if (self.hidden or not entry.name.startswith("."))
                         and Path(entry.path) not in skip and entry.is_dir(follow_symlinks=False)]
            rows.extend(Row(item.name,("where",item.path),icon="folder")
                        for item in sorted(items,key=lambda e:e.name.casefold()))
            return rows
        if key=="where":
            _,blocked = mounts()
            rows = []
            for p in (HOME,HOME/"Documents",HOME/"Downloads",HOME/"Pictures",Path("/")):
                try:
                    local_directory(str(p),blocked)
                except (OSError,ValueError):
                    continue
                rows.append(Row(str(p),("where",str(p)),icon="folder"))
            return rows
        if key in ("since","until"):
            return [Row((date.today()-timedelta(days=n)).strftime("%m/%d/%y"),
                        (key,(date.today()-timedelta(days=n)).strftime("%m/%d/%y"))) for n in (0,1,7,30,90,365)]
        if key=="named":
            return [Row(name,("named",name)) for name in self.history or ["*.*"]]
        names = {"kind":TYPE,"date":DATES, "size":SIZES}[key]
        return [Row(name or "(None)",("field" if key=="date" else key,i)) for i,name in enumerate(names)]

    def show_menu(self,key):
        rows = self.choices(key)
        x,y,_,h = MENUS.get(key,CHOICES.get(key,FIELDS.get(key,BUTTONS["browse"][0])))
        self.popup = Popup(self,key,rows,x,y+h)
        self.area.grab_focus()

    def value(self,key):
        return self.fields[key].get_text()

    def query(self):
        start,end = date.min,date.max
        if self.date_mode=="between":
            start,end = parse_date(self.value("since")),parse_date(self.value("until"))
            if end<start:
                raise ValueError("The start date must precede the end date.")
        elif self.date_mode!="all":
            n = int(self.value(self.date_mode))
            if not 1<=n<=999:
                raise ValueError("Enter a number from 1 to 999.")
            today = date.today()
            start = since_months(today,n) if self.date_mode=="months" else today-timedelta(days=n)
        kb = int(self.value("kb") or "0") if self.size else 0
        if kb < 0:
            raise ValueError("Enter a size of zero or more.")
        return Query(self.value("where"),self.value("named"),self.value("text"),self.recursive,
                     self.hidden,self.sensitive,self.kind,self.size,kb,self.field,start,end)

    def stop(self):
        if self.worker:
            self.worker.set()
            self.worker = None
            self.status = "Search stopped"
            self.phase = 0
            self.area.queue_draw()
        return False

    def find(self):
        query = self.query()
        self.history = ([query.named]+[s for s in self.history if s!=query.named])[:10] if query.named else self.history
        self.expanded = True
        self.set_default_size(max(self.get_width(),550),max(self.get_height(),440))
        self.set_size_request(WIDTH,394)
        self.results = []
        self.selected,self.top = -1,0
        self.status = "Searching..."
        self.worker = token = Event()
        self.area.grab_focus()

        def update(batch,status):
            if self.worker is token:
                self.results.extend(batch)
                if status:
                    self.status = status
                    self.worker = None
                    self.phase = 0
                self.area.queue_draw()
            return False

        def scan():
            total, batch = 0, []
            try:
                for row in matches(query,token):
                    batch.append(row)
                    total += 1
                    if total == LIMIT:
                        break
                    if len(batch)==64:
                        GLib.idle_add(update,batch,None)
                        batch = []
                status = f"{total:,} object(s) found" if total<LIMIT else f"First {LIMIT:,} matches shown"
            except (ValueError, OSError, RuntimeError) as exc:
                status = str(exc)
            GLib.idle_add(update,batch,status)

        def animate():
            if self.worker is not token:
                return False
            self.phase = -3 if self.phase==3 else self.phase+1
            self.area.queue_draw()
            return True

        GLib.timeout_add(100,animate)
        Thread(target=scan,name="Local Find",daemon=True).start()

    def paint_results(self,cr,w,h):
        ui.bevel(cr,(6,231,w-12,h-258),inset=True,fill=ui.WHITE)
        ui.bevel(cr,(8,233,161,20))
        ui.bevel(cr,(169,233,w-177,20))
        font.draw(cr,"Name",14,238)
        font.draw(cr,"In Folder",174,238)
        for row, (path,icon,_,_) in enumerate(self.results[self.top:self.top+self.visible()]):
            y = 254+18*row
            selected = self.top+row==self.selected
            if selected:
                ui.rect(cr,8,y,w-32,18,ui.NAVY)
            ink = ui.WHITE if selected else ui.BLACK
            explorer_icons.draw(cr,icon,11,y+1,16)
            font.draw(cr,ui.clipped(path.name,135),30,y+4,ink)
            font.draw(cr,ui.clipped(str(path.parent),w-202),174,y+4,ink)
        if len(self.results)>self.visible():
            ui.rect(cr,w-24,253,16,h-282,ui.SILVER)
            ui.arrow(cr,w-24,253,up=True)
            ui.arrow(cr,w-24,h-45)
            y = 269+round((h-326)*self.top/(len(self.results)-self.visible()))
            ui.bevel(cr,(w-24,y,16,12))
        ui.bevel(cr,(4,h-23,w-8,19),inset=True)
        font.draw(cr,ui.clipped(self.status,w-20),9,h-18)

    def visible(self):
        return max(1,(self.get_height()-283)//18)

    def shift(self, delta):
        self.top = max(0,min(self.top+delta,len(self.results)-self.visible()))
        self.area.queue_draw()

    def pick(self,index):
        self.selected = max(-1,min(index,len(self.results)-1))
        self.top = max(0,min(max(self.top,self.selected-self.visible()+1),self.selected))
        self.area.queue_draw()

    def action(self,key):
        if not key or key in self.disabled():
            return
        try:
            if isinstance(key,tuple):
                name,value = key
                if name=="tab":
                    self.tab = value
                elif name in self.fields:
                    self.fields[name].set_text(value)
                else:
                    setattr(self,name,value)
            elif key in MENUS or key in CHOICES or key in ("where","named","since","until","browse"):
                self.show_menu(key)
            elif key=="new":
                self.reset()
            elif key=="stop":
                self.stop()
            elif key=="find":
                self.find()
            elif key=="close":
                self.close()
            elif key in ("maximize","minimize"):
                client = None
                if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
                    client = next((c for c in system.hypr("clients")
                                   if c["pid"]==os.getpid() and c["class"]==APP_ID),None)
                if client:
                    if key=="maximize" and client.get("fullscreen"):
                        key = "restore"
                    system.window_action(client["address"],key)
                    if key!="minimize":
                        self.large = key=="maximize"
                elif key=="minimize":
                    self.minimize()
                else:
                    self.large = not self.is_maximized()
                    self.maximize() if self.large else self.unmaximize()
            elif key in ("hidden","sensitive","recursive"):
                setattr(self,key,not getattr(self,key))
            elif key in ("copy","open"):
                path,icon,*_ = self.results[self.selected]
                if key=="copy":
                    self.get_clipboard().set(str(path))
                else:
                    system.explorer(str(path if icon=="folder" else path.parent))
            elif key in ("sort-folder","sort-name"):
                self.results.sort(key=lambda row:str(row[0] if key=="sort-folder" else row[0].name).casefold())
                self.pick(0)
            elif key=="select":
                self.fields["named"].grab_focus()
                self.fields["named"].select_region(0,-1)
            elif key=="help":
                self.info("Search a local folder. Use * and ? for wildcards and ; for multiple patterns. "
                          "Double-click a result to visit its folder in Explorer. "
                          "Mounted shares and symbolic links are skipped.")
        except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
            self.info(str(exc))
        self.sync()

    def info(self,text):
        Gtk.AlertDialog(message="Find: All Files",detail=text).show(self)

    def hit(self,x,y):
        cells = explorer_face.layout(self.get_width(),self.get_height())
        for key in ("title","minimize","maximize","close"):
            if ui.contains(cells[key],x,y):
                return key
        for key,bounds in MENUS.items():
            if ui.contains(bounds,x,y):
                return key
        for i,(left,right,_) in enumerate(TABS):
            if left<=x<right and 53<=y<74:
                return ("tab",i)
        for key,(bounds,*_) in BUTTONS.items():
            if ui.contains(bounds,x,y) and (not self.tab or key!="browse"):
                return key
        for key,(a,b,w,h) in FIELDS.items():
            if self.fields[key].get_visible() and self.fields[key].get_sensitive() and key!="text" and ui.contains((a+w-18,b,18,h),x,y):
                if key in ("days","months","kb"):
                    return ("step",(key,1 if y<b+h/2 else -1))
                return key
        if self.tab==0 and ui.contains((76,184,120,17),x,y):
            return "recursive"
        if self.tab==1:
            if ui.contains(CHOICES["date"],x,y) and self.date_mode!="all":
                return "date"
            for key,(a,b,label) in RADIOS.items():
                if ui.contains((a,b,font.width(label)+22,15),x,y):
                    return ("date_mode","between" if key=="dates" else key)
        if self.tab==2:
            for key in ("kind","size"):
                if ui.contains(CHOICES[key],x,y):
                    return key
        if self.expanded and 233<=y<253:
            return "sort-name" if x<169 else "sort-folder"

    def press(self,g,count,x,y):
        if self.popup:
            menu = self.popup.track(self,x,y)
            if menu:
                menu.pick(self)
            else:
                self.popup = None
            self.sync()
            return
        if g.get_current_button()!=1:
            return
        self.area.grab_focus()
        key = self.hit(x,y)
        if key=="title":
            if count==2:
                self.action("maximize")
            else:
                self.get_surface().begin_move(g.get_current_event_device(),1,x,y,g.get_current_event_time())
        elif self.expanded and 253<=y<self.get_height()-29:
            if x>=self.get_width()-24:
                self.shift(-1 if y<269 else 1 if y>=self.get_height()-45 else
                           self.visible()*(-1 if y<(self.get_height()+224)/2 else 1))
            else:
                index = int((y-254)//18)+self.top
                if 0<=index<len(self.results):
                    self.pick(index)
                    if count==2:
                        self.action("open")
        else:
            self.pressed = key
        self.area.queue_draw()

    def release(self,g,count,x,y):
        key,self.pressed = self.pressed,None
        if key and key==self.hit(x,y):
            if key[0]=="step":
                field,delta = key[1]
                old = self.value(field)
                self.fields[field].set_text(str(max(int(field!="kb"),(int(old) if old.isdigit() else 0)+delta)))
            else:
                self.action(key)
        self.area.queue_draw()

    def motion(self,controller,x,y):
        if self.popup:
            self.popup.track(self,x,y)
            self.area.queue_draw()

    def scroll(self,ctrl,dx,dy):
        if self.popup:
            self.popup.scroll(1 if dy>0 else -1)
            self.area.queue_draw()
        elif self.expanded:
            self.shift(3 if dy>0 else -3)
        return True

    def key(self,ctrl,code,hardware,state):
        key = Gdk.keyval_name(code)
        control = state&Gdk.ModifierType.CONTROL_MASK
        if self.popup:
            self.popup.keypress(self,key)
            self.sync()
        elif control and key in ("Tab","ISO_Left_Tab"):
            self.action(("tab",(self.tab+(1 if key=="Tab" else -1))%3))
        elif key=="Escape":
            self.stop() if self.worker else self.close()
        elif key in ("F5","F1"):
            self.action("find" if key=="F5" else "help")
        elif state&Gdk.ModifierType.ALT_MASK:
            lookup = {"f":"File","e":"Edit","v":"View","o":"Options","h":"Help",
                      "b":"browse","s":"stop","w":"new"}
            action = lookup.get(key.lower())
            if not action:
                return False
            self.action(action)
        elif self.area.has_focus() and self.results:
            if key in ("Down","Up","Page_Down","Page_Up"):
                self.pick(max(0,self.selected+{"Down":1,"Up":-1,"Page_Down":self.visible(),"Page_Up":-self.visible()}[key]))
            elif key in ("Return","KP_Enter"):
                self.action("open" if self.selected>=0 else "find")
            elif control and key=="c":
                self.action("copy")
            else:
                return False
        elif key in ("Return","KP_Enter"):
            self.action("find")
        else:
            return False
        return True


def activate(app):
    if app.get_active_window():
        app.get_active_window().present()
        GLib.idle_add(system.recall_applet,APP_ID)
        return
    from notepad import CSS
    style = Gtk.CssProvider()
    style.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),style,Gtk.STYLE_PROVIDER_PRIORITY_USER)
    Find(app).present()


if __name__=="__main__":
    app = Gtk.Application(application_id=APP_ID)
    app.connect("activate",activate)
    raise SystemExit(app.run(sys.argv))
