"""Windows Memphis desktop context menu. One dismissible layer for all cascades."""
import time
from pathlib import Path

import bar_face
import display_controls as ui
import display_type as font
from desktop import SHORTCUTS


def tree(board, paste):
    prefs = board.prefs
    check = lambda enabled: "checked" if enabled else ""
    web = [(check(prefs.web), "&View as Web Page", "web"),
           ("", "&Customize My Desktop...", "--web"),
           ("", "&Update Now", "refresh" if prefs.web else None), None,
           ("", "&New Desktop Item...", "--web-new")]
    for i, (path, checked, *_) in enumerate(prefs.web_items):
        if i == 0:
            web.append(None)
        web.append((check(checked), ui.clipped(Path(path).name.replace("&", ""), 165), f"web:{i}"))
    arrange = [(check(board.order == name.lower()), "by &"+name, "sort:"+name.lower())
               for name in ("Name", "Type", "Size", "Date")]
    arrange.extend([None, (check(board.auto), "&Auto Arrange", "auto")])
    new = [("folder", "&Folder", "new:folder"), ("link", "&Shortcut", "new:shortcut"), None,
           ("pictures", "&Bitmap Image", "new:bitmap"), ("archive", "Brief&case", "new:briefcase"),
           ("text", "&Rich Text Document", "new:richtext"),
           ("text", "&Text Document", "new:text"), ("audio", "&Wave Sound", "new:wave")]
    rows = [("", "&Active Desktop", web), None, ("", "Arrange &Icons", arrange),
            ("", "Line &Up Icons", None if board.auto else "line"), ("", "R&efresh", "refresh"), None,
            ("", "&Paste", "paste" if paste else None),
            ("", "Paste &Shortcut", "paste-link" if paste else None)]
    if board.undo:
        rows.append(("", "&Undo Move\tCtrl+Z", "undo"))
    return rows + [None, ("", "Ne&w", new), None, ("", "P&roperties", "properties")]


def icon_tree(key):
    if key == "home":
        return [("default","&Open","open"), ("","E&xplore","explore"), ("","&Find...","find"), None,
                ("","Map &Network Drive...","map-drive"), ("","&Disconnect Network Drive...","disconnect-drive"),
                None, ("","Create &Shortcut","computer-link"), ("","Rena&me","rename-home"),
                None, ("","P&roperties","system-properties")]
    rows = [("default", "&Open", "open")]
    if key not in SHORTCUTS:
        rows.extend([None, ("", "&Copy", "copy"), ("", "Rena&me", "rename")])
    return rows + [None, ("", "P&roperties", "icon-properties")]


def layer(w, monitor, name, popup):
    ls = w.LS
    win = w.Gtk.Window(decorated=False)
    win.add_css_class("shortcut")
    ls.init_for_window(win)
    ls.set_namespace(win, name)
    ls.set_monitor(win, monitor)
    ls.set_layer(win, ls.Layer.OVERLAY if popup else ls.Layer.BOTTOM)
    for edge in (ls.Edge.TOP, ls.Edge.BOTTOM, ls.Edge.LEFT, ls.Edge.RIGHT):
        ls.set_anchor(win, edge, True)
    ls.set_keyboard_mode(win, ls.KeyboardMode.EXCLUSIVE if popup else ls.KeyboardMode.ON_DEMAND)
    ls.set_exclusive_zone(win, -1 if popup else 0)
    return win


class Menu:
    def __init__(self, items, prefs, x, y, width, height, parent=None):
        self.items, self.selected, self.prefs = items, -1, prefs
        self.rows = []
        self.start = time.monotonic() if prefs.animate else 0
        self.face, self.pt, self.bold, self.italic = prefs.font("menu")
        self.custom = prefs.font("menu") != ("MS Sans Serif", 8, False, False) or prefs.smooth
        scale = self.pt/8 * 1.19 if self.custom else 1
        self.width = max(118, 48+round(scale*max(font.width(row[1].replace("&", "").replace("\t", "      "))
                                                 for row in items if row)))
        top = 3
        for row in items:
            h = max(16, prefs.menu_size-1, round(self.pt*1.45)+4) if row else 9
            self.rows.append((3, top, self.width-6, h))
            top += h
        self.height = top+3
        self.left = x+self.width > width
        if self.left:
            x = (parent.x+3 if parent else x) - self.width
        self.up = y+self.height > height
        if self.up:
            y -= self.height - (22 if parent else 0)
        self.x, self.y = max(0, x), max(0, y)

    def hit(self, x, y):
        if not ui.contains((self.x, self.y, self.width, self.height), x, y):
            return None
        return next((i for i, bounds in enumerate(self.rows)
                     if self.items[i] and ui.contains(bounds, x-self.x, y-self.y)), -1)

    def text(self, cr, label, x, y, color, at, bold=False):
        if not self.custom:
            if bold:
                bar_face._task_text(cr, label, x, y-1, self.width-x-3, True, color, at)
            else:
                font.draw(cr, label, x, y, color, at)
            return
        import cairo
        cr.save()
        cr.select_font_face("Sans" if self.face == "MS Sans Serif" else self.face,
                            int(self.italic), int(bold or self.bold))
        cr.set_font_size(self.pt*4/3)
        options = cr.get_font_options()
        options.set_antialias(cairo.ANTIALIAS_GRAY if self.prefs.smooth else cairo.ANTIALIAS_NONE)
        cr.set_font_options(options)
        cr.set_source_rgb((color>>16)/255, ((color>>8)&255)/255, (color&255)/255)
        y += round(5+self.pt/2)
        cr.move_to(x,y)
        cr.show_text(label)
        if at >= 0:
            ui.rect(cr, x+round(cr.text_extents(label[:at]).x_advance), y+1,
                    round(cr.text_extents(label[at]).x_advance), 1, color)
        cr.restore()

    def draw(self, _, cr, width, height):
        import cairo
        import explorer_icons
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        p = self.prefs
        progress = min(1, (time.monotonic()-self.start)/.145)
        # The visible part unrolls from the click point, with no alpha fade.
        cr.translate(round((1-progress)*width)*(1 if self.left else -1),
                     round((1-progress)*height)*(1 if self.up else -1))
        ui.bevel(cr, (0, 0, width, height), scroll=True, fill=p.menu)
        for i, (row, (x, y, w, h)) in enumerate(zip(self.items, self.rows)):
            if not row:
                ui.rect(cr, x, y+3, w, 1, ui.GRAY)
                ui.rect(cr, x, y+4, w, 1, ui.WHITE)
                continue
            mark, raw, action = row
            label, _, accel = raw.replace("&", "").partition("\t")
            at = raw.find("&")
            selected = i == self.selected
            color = p.selection_text if selected else p.menu_text
            if selected:
                ui.rect(cr, x, y, w, h, p.selection)
            base = y+(h-9)//2
            if action is None:
                color = ui.GRAY
                if not selected:
                    self.text(cr, label, 25, base+1, ui.WHITE, at)
            self.text(cr, label, 24, base, color, at, mark == "default")
            if accel:
                font.draw(cr, accel, width-14-font.width(accel), base, color)
            if mark == "checked":
                from bar_properties_face import check
                check(cr, 9, base, color)
            elif mark == "link":
                bar_face.icon(cr, "desktop", 5, y+(h-16)//2)
            elif mark and mark != "default":
                explorer_icons.draw(cr, mark, 5, y+(h-16)//2, 16)
            if isinstance(action, list):
                for j in range(4):
                    ui.rect(cr, width-13+j, base+1+j, 1, 7-2*j, color)


class Popup:
    def __init__(self, desktop, point, key):
        self.desktop, self.w = desktop, desktop.w
        self.closed = False
        self.stack, self.timer = [], 0
        self.win = layer(self.w, desktop.monitor, "memphis-desktop-menu", True)
        self.panel = self.w.Gtk.Fixed()
        self.win.set_child(self.panel)
        self.key = key
        self.open(icon_tree(key) if key else tree(desktop.board, False), *point)
        motion = self.w.Gtk.EventControllerMotion()
        motion.connect("motion", self.motion)
        self.win.add_controller(motion)
        click = self.w.Gtk.GestureClick(button=0)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        self.win.add_controller(click)
        keys = self.w.Gtk.EventControllerKey()
        keys.connect("key-pressed", self.keyboard)
        self.win.add_controller(keys)
        self.win.present()
        self.paths = []
        if not key:
            from desktop_files import clipboard_files
            clipboard_files(self.win.get_clipboard(), self.clipboard)

    def clipboard(self, paths):
        if paths and not self.closed:
            self.paths = paths
            self.stack[0].items = tree(self.desktop.board, True)
            self.stack[0].area.queue_draw()

    def open(self, items, x, y):
        m = Menu(items, self.desktop.board.prefs, x, y, self.desktop.paper.get_width(),
                 self.desktop.paper.get_height(), self.stack[-1] if self.stack else None)
        self.stack.append(m)
        m.area = self.w.Gtk.DrawingArea(content_width=m.width, content_height=m.height)
        m.area.set_draw_func(m.draw)
        self.panel.put(m.area, m.x, m.y)
        if m.start:
            m.area.connect("map", lambda *_: setattr(m, "start", time.monotonic()))
            def animate(area, frame):
                area.queue_draw()
                return time.monotonic() - m.start < .15 and not self.closed
            m.area.add_tick_callback(animate)

    def truncate(self, count):
        if self.timer:
            self.w.GLib.source_remove(self.timer)
            self.timer = 0
        while len(self.stack) > count:
            self.panel.remove(self.stack.pop().area)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.truncate(0)
        self.win.destroy()
        self.desktop.popup = None

    def hit(self, x, y):
        for menu in reversed(self.stack):
            i = menu.hit(int(x), int(y))
            if i is not None:
                return menu, i
        return None, -1

    def select(self, menu, i, hover=False):
        self.truncate(self.stack.index(menu)+1)
        menu.selected = i
        menu.area.queue_draw()
        if hover and i >= 0 and isinstance(menu.items[i][2], list):
            def later():
                self.timer = 0
                self.choose(menu, i)
                return False
            self.timer = self.w.GLib.timeout_add(300, later)

    def motion(self, _, x, y):
        menu, i = self.hit(x, y)
        if menu and i != menu.selected:
            self.select(menu, i, True)

    def press(self, _, count, x, y):
        if not self.hit(x, y)[0]:
            self.close()

    def release(self, _, count, x, y):
        self.choose(*self.hit(x, y))

    def choose(self, menu, i, keyboard=False):
        if not menu or i < 0:
            return
        action = menu.items[i][2]
        if isinstance(action, list):
            self.select(menu, i)
            self.open(action, menu.x+menu.width-3, menu.y+menu.rows[i][1]-3)
            if keyboard:
                self.select(self.stack[-1], 0)
        elif action:
            self.close()
            self.desktop.perform(action, self.paths)

    def keyboard(self, _, code, hardware, state):
        key = self.w.Gdk.keyval_name(code)
        menu = self.stack[-1]
        if key in ("Escape", "Left"):
            if len(self.stack) > 1:
                self.truncate(len(self.stack)-1)
            elif key == "Escape":
                self.close()
        elif key in ("Up", "Down"):
            i = menu.selected if menu.selected >= 0 or key == "Down" else 0
            while True:
                i = (i + (1 if key == "Down" else -1)) % len(menu.items)
                if menu.items[i]:
                    self.select(menu, i)
                    break
        elif key in ("Return", "KP_Enter", "Right"):
            if menu.selected >= 0 and (key != "Right" or isinstance(menu.items[menu.selected][2], list)):
                self.choose(menu, menu.selected, True)
        elif key and len(key) == 1:
            for i, row in enumerate(menu.items):
                if row and "&"+key.lower() in row[1].lower():
                    self.choose(menu, i, True)
                    break
        return True
