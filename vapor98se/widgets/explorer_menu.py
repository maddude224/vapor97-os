"""Explorer menu definitions and keyboard / mouse tracking for in-window popups."""
from dataclasses import dataclass

import display_controls as ui
import display_type as font
import explorer_face as face
import explorer_icons as icons
import explorer_model as model
from explorer_view import VIEWS, COLUMNS, clean


@dataclass
class Row:
    label: str
    action: object = None
    hint: str = ""
    mark: bool = False
    icon: str = ""
    indent: int = 0


def choices(app, key):
    folder, view = app.folder, app.view
    trash = folder.location.startswith(model.TRASH)
    views = [Row("As &Web Page", "web", mark=view.web), None]
    for k,label in VIEWS.items():
        index = {"large":3, "small":1, "list":0, "details":0}[k]
        views.append(Row(label[:index]+"&"+label[index:], ("view", k), mark=k==view.mode))
    sort = [Row("by " + name, ("sort", k), mark=k==app.sort) for k,name in COLUMNS.items()]
    sort += [None, Row("Auto Arrange", mark=True)]
    tools = [Row("Standard Buttons", "toolbar", mark=app.bars["toolbar"]),
             Row("Address Bar", "address", mark=app.bars["address"]), Row("Links"),
             None, Row("Text Labels", mark=True)]
    properties = Row("P&roperties", "properties", "Alt+Enter")
    copy = Row("&Copy", "copy", "Ctrl+C")
    delete = Row("&Delete", None, "Del")
    open_item = Row("&Open", "open", "Enter")
    refresh = Row("&Refresh", "refresh", "F5")
    new = Row("Ne&w", [Row("Folder"), Row("Shortcut"), None, Row("Text Document")])
    restore = [Row("&Restore"), Row("Empty Recycle &Bin"), None] if trash else []
    if key == "file":
        return [open_item, Row("E&xplore", "explore"), None] + restore + [
            new, Row("Send &To", [Row("Desktop (create shortcut)"), Row("Mail Recipient")]),
            None, Row("Create &Shortcut"), delete, Row("Rena&me", None, "F2"),
            properties, None, Row("&Close", "close", "Alt+F4")]
    if key == "edit":
        return [Row("&Undo", None, "Ctrl+Z"), None, Row("Cu&t", None, "Ctrl+X"), copy,
                Row("&Paste", None, "Ctrl+V"), Row("Paste &Shortcut"), None,
                Row("Select &All", "all", "Ctrl+A"), Row("&Invert Selection", "invert")]
    if key == "view":
        if folder.location == model.PANEL:
            return [Row("&Toolbars", tools), Row("&Status Bar", "statusbar", mark=app.bars["statusbar"]),
                    None, *views, None, Row("Arrange &Icons", sort), refresh, None,
                    Row("&Desktop Widgets", [Row("Restore All","restore-all"),
                        Row("Minimize All","roll-all"),Row("Close All","close-all")])]
        return [Row("&Toolbars", tools), Row("&Status Bar", "statusbar", mark=app.bars["statusbar"]),
                Row("&Explorer Bar", [Row("Search"),Row("Favorites"),Row("History"),Row("Folders")]), None,
                *views, None, Row("&Customize this Folder..."), Row("Arrange &Icons", sort),
                Row("Line &Up Icons"), None, refresh,
                Row("Show &Hidden Files", "hidden", "Ctrl+H", app.hidden), Row("Folder &Options...")]
    if key in ("views_drop", "views"):
        return views
    if key == "go":
        return [Row("&Back", "back", "Alt+Left", icon="back"),
                Row("&Forward", "forward", "Alt+Right", icon="forward"),
                Row("&Up One Level", "up", "Backspace", icon="up"), None,
                Row("&Home", ("path", model.HOME), "Alt+Home", icon="home"),
                Row("&My Computer", ("path", model.COMPUTER), icon="computer"),
                Row("&Recycle Bin", ("path", model.TRASH), icon="trash"), None,
                Row("Go to &Address...", "entry", "Alt+D"), None,
                *history(app, range(len(app.history)-1, max(-1,len(app.history)-6), -1))]
    if key == "favorites":
        return [Row("&Add to Favorites...", "favorite", "Ctrl+D"), Row("&Organize Favorites..."), None,
                *[Row(clean(name), ("path", path), icon=icon)
                  for path,(name,icon) in app.favorites.items()]]
    if key == "help":
        return [Row("&Help Topics", "topics", "F1"), None, Row("&About Vapor97 OS...", "about")]
    if key == "icon":
        return [Row("&Restore", "maximize" if app.large else None), Row("&Move"), Row("&Size"),
                Row("Mi&nimize", "minimize"), Row("Ma&ximize", None if app.large else "maximize"),
                None, Row("&Close", "close", "Alt+F4")]
    if key == "overflow":
        return [Row(k.title(), views if k=="views" else k, icon=k)
                for k in face.overflow(app.area.get_width())]
    if key == "context":
        if app.selected:
            return [open_item, Row("E&xplore", "explore"), None, *restore,
                    Row("Cu&t"), copy, None, delete, Row("Rena&me"), properties]
        return [Row("&View", views), Row("Arrange &Icons", sort), refresh,
                None, Row("Paste"), Row("Paste Shortcut"), None, new, None, properties]
    if key == "bars":
        return tools
    if key in ("back_drop", "forward_drop"):
        i = app.position
        return history(app, range(i-1, -1, -1) if key == "back_drop" else range(i+1,len(app.history)))
    if key == "drop":
        rows = []
        path = folder.location
        parents = []
        places = model.places()
        while path and path not in {p.location for p in places}:
            parents.append(path)
            path = model.parent(path)
        for entry in places:
            indent = 0 if entry.location == model.COMPUTER else 13
            label = clean(entry.name)
            if entry.location.startswith("/") and entry.location != "/":
                label += "  (" + clean(entry.location) + ")"
            rows.append(Row(label, ("path",entry.location), icon=entry.icon, indent=indent))
            if entry.location == path:
                for level, sub in enumerate(reversed(parents)):
                    rows.append(Row(clean(model.display_name(sub)), ("path",sub),
                                    icon="folder", indent=min(100,26+level*13)))
        extra = model.user_folders()
        home_index = next((i for i,r in enumerate(rows) if r.action==("path",model.HOME)),None)
        if home_index is not None:
            rows[home_index+1:home_index+1] = [
                Row(clean(entry.name), ("path",entry.location), icon=entry.icon, indent=26)
                for entry in extra if entry.location not in parents]
        return rows
    return []


def history(app, indexes):
    return [Row(clean(model.display_name(path)), ("history",i), mark=i==app.position)
            for i in indexes for path in (app.history[i],)]


class Popup:
    """One level of a cascading menu. A long list can scroll inside a small window."""
    def __init__(self, app, key, rows, x, y, anchor=None):
        self.key, self.rows, self.child = key, rows, None
        self.index, self.top = -1, 0
        self.combo = key == "drop"
        self.disabled = app.disabled()
        width, height = app.area.get_width(), app.area.get_height()
        self.room = height-10
        if self.combo:
            x, w = 58, width-69
            self.room = height-y-7
        else:
            w = min(width-8, max(112, max((font.width(r.label)+font.width(r.hint)+54
                                           for r in rows if r), default=0)))
        if anchor and x+w > width-4:
            x = anchor-w+3
        self.x = min(max(3,x), width-w-4)
        self.w = w
        self.h = min(self.room, sum(19 if row else 7 for row in rows))+4
        self.y = min(y, height-self.h-4)
        if self.combo:
            self.index = next((i for i,r in enumerate(rows)
                               if r.action == ("path",app.folder.location)),0)
            self.ensure_visible()

    def visible(self):
        y = self.y+2
        for i in range(self.top,len(self.rows)):
            height = 19 if self.rows[i] else 7
            if y+height > self.y+self.h-2:
                break
            yield i, (self.x+2,y,self.w-4,height)
            y += height

    def ensure_visible(self):
        self.top = min(self.top, max(0,self.index))
        while self.top < self.index and self.index not in (i for i,box in self.visible()):
            self.top += 1

    def scroll(self, step):
        if self.child:
            self.child.scroll(step)
        elif step < 0 or len(self.rows)-1 not in (i for i,box in self.visible()):
            self.top = max(0,min(len(self.rows)-1,self.top+step))

    def point(self, x, y):
        if self.child:
            result = self.child.point(x,y)
            if result:
                return result
        if ui.contains((self.x,self.y,self.w,self.h), x,y):
            return self, next((i for i,box in self.visible() if ui.contains(box,x,y)), -1)

    def track(self, app, x, y):
        hit = self.point(x,y)
        if not hit:
            return None
        menu,index = hit
        if menu.index != index:
            menu.index,menu.child = index,None
            if index >= 0 and menu.rows[index] and isinstance(menu.rows[index].action,list):
                menu.pick(app)
        return menu

    def enabled(self, row):
        return row and row.action and (isinstance(row.action,list) or row.action not in self.disabled)

    def pick(self, app, keyboard=False):
        if self.index < 0:
            return
        row = self.rows[self.index]
        if not self.enabled(row):
            return
        if isinstance(row.action,list):
            y = dict(self.visible())[self.index][1]
            self.child = Popup(app,"sub",row.action,self.x+self.w-4,y-2,self.x)
            if keyboard:
                self.child.move(1)
        else:
            app.popup = None
            app.action(row.action)

    def move(self, delta):
        for _ in self.rows:
            self.index = ((self.index if self.index>=0 else (-1 if delta>0 else 0))+delta)%len(self.rows)
            if self.rows[self.index]:
                break
        self.child = None
        self.ensure_visible()

    def keypress(self, app, key):
        parent, menu = None, self
        while menu.child:
            parent,menu = menu,menu.child
        if key in ("Up","Down"):
            menu.move(1 if key=="Down" else -1)
        elif key in ("Return","KP_Enter","space"):
            menu.pick(app,True)
        elif key == "Right" and menu.index >= 0 and menu.rows[menu.index] and isinstance(menu.rows[menu.index].action,list):
            menu.pick(app,True)
        elif key in ("Escape","Left") and parent:
            parent.child = None
        elif key in ("Left","Right") and self.key in face.MENUS:
            i = face.MENUS.index(self.key) + (1 if key=="Right" else -1)
            app.show_menu(face.MENUS[i%len(face.MENUS)], keyboard=True)
        elif key == "Escape":
            app.popup = None
        elif len(key)==1:
            for i,row in enumerate(menu.rows):
                if row and not literal(menu.key,row) and "&"+key.lower() in row.label.lower():
                    menu.index = i
                    menu.ensure_visible()
                    menu.pick(app,True)
                    break

    def draw(self, cr):
        if self.combo:
            ui.rect(cr, self.x,self.y,self.w,self.h,0)
            ui.rect(cr, self.x+1,self.y+1,self.w-2,self.h-2,ui.WHITE)
        else:
            ui.bevel(cr, (self.x,self.y,self.w,self.h))
        for index,box in self.visible():
            x,y,w,h = box
            row = self.rows[index]
            if not row:
                ui.rect(cr, x+1,y+2,w-2,1,ui.GRAY)
                ui.rect(cr, x+1,y+3,w-2,1,ui.WHITE)
                continue
            hot, live = index==self.index, self.enabled(row)
            if hot:
                ui.rect(cr, *box, ui.NAVY)
            fg = (ui.WHITE if hot else 0) if live else ui.GRAY
            if row.icon:
                icons.draw(cr, row.icon, x+2+row.indent, y+1, 16)
            elif row.mark:
                for i,dy in enumerate((0,1,2,1,0,-1,-2,-3)):
                    ui.rect(cr,x+6+i,y+8+dy,1,3,fg)
            mnemonic = -1 if literal(self.key,row) else row.label.find("&")
            label = row.label if mnemonic == -1 else row.label.replace("&","",1)
            xx = x+21+row.indent
            room = w-26-row.indent-font.width(row.hint)-(0 if self.combo else 15)
            for d,col in ([(1,ui.WHITE),(0,fg)] if not live and not hot else [(0,fg)]):
                font.draw(cr,ui.clipped(label,room),xx+d,y+5+d,col,mnemonic)
                font.draw(cr,row.hint,x+w-15-font.width(row.hint)+d,y+5+d,col)
            if isinstance(row.action,list):
                for i in range(4):
                    ui.rect(cr,x+w-10+i,y+6+i,1,7-i*2,fg)
        if self.child:
            self.child.draw(cr)


def literal(key, row):
    # Filenames containing ampersands are not access keys.
    action = row.action
    return isinstance(action,tuple) and (action[0]=="history" or key in ("favorites","drop"))
