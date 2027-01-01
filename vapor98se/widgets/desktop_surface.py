"""A single shell surface for the desktop, with real multi-selection and drag."""
from pathlib import Path
import subprocess
import sys
import threading
import time

import bar_system
import desktop_files as files
import display_settings as prefs
from desktop import SHORTCUTS, launch
from desktop_items import Board, label, box, outline, read_name, name_computer
from desktop_menu import Popup, layer
from mouse_face import MouseTrails
from mouse_model import double_click_ms

ERRORS = (ValueError, OSError, RuntimeError, subprocess.SubprocessError)


class Desktop:
    def __init__(self, w, monitor, manager, plan):
        self.w, self.monitor, self.manager = w, monitor, manager
        read_name()
        self.win = layer(w, monitor, "vapor98se-icons", False)
        self.paper = w.Gtk.DrawingArea(focusable=True)
        self.paper.set_cursor_from_name("default")
        self.win.set_child(self.paper)
        self.paper.set_draw_func(self.draw)
        self.trails = MouseTrails(self.paper)
        self.selected, self.focus = set(), None
        self.popup = self.dialog = self.board = self.last = self.anchor = None
        self.delta, self.dragging = (0, 0), False
        self.point = (0, 0)
        self.plan = plan
        self.watched = None
        click = w.Gtk.GestureClick(button=0)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        click.connect("cancel", lambda *_: self.cancel())
        self.paper.add_controller(click)
        motion = w.Gtk.EventControllerMotion()
        motion.connect("motion", self.motion)
        self.paper.add_controller(motion)
        keys = w.Gtk.EventControllerKey()
        keys.connect("key-pressed", self.keyboard)
        self.paper.add_controller(keys)
        self.paper.connect("resize", lambda *_: self.refresh())
        self.win.present()
        w.GLib.timeout_add(650, self.poll)

    def watch(self):
        try:
            return prefs.stamp(), files.folder().stat().st_mtime_ns
        except (OSError, ValueError):
            return prefs.stamp(), None

    def poll(self):
        if not self.popup and not self.anchor and self.watch() != self.watched:
            self.refresh()
        return True

    def refresh(self, added=()):
        w, h = self.paper.get_width(), self.paper.get_height()
        if not w or not h:
            return
        self.watched = self.watch()
        style = prefs.load()
        items = {key: "system" for key in SHORTCUTS}
        try:
            items.update(files.entries())
        except ERRORS as exc:
            print("Desktop folder:", exc, file=sys.stderr)
        if style.web and style.hide_icons:
            items.clear()
        reserved = [(w-x-dx if right else x, y, dx, dy) for key, x, y, dx, dy, right in self.plan
                    if key.endswith("Card")]
        self.board = b = Board(w, h, reserved, style, items)
        self.selected.intersection_update(b.positions)
        if added:
            self.selected = set(map(str, added)) & b.positions.keys()
            self.focus = next(iter(self.selected), None)
            if self.focus and not b.auto:
                pos = self.point[0]-b.dx//2, self.point[1]-b.size//2
                if b.valid(pos) and not b.conflict(pos, {self.focus}):
                    b.positions[self.focus] = pos
                b.save()
        if self.focus not in b.positions:
            self.focus = None
        self.paper.queue_draw()

    def draw(self, _, cr, width, height):
        if not self.board:
            return
        cr.set_antialias(self.w.cairo.ANTIALIAS_NONE)
        b = self.board
        prefs.paint_web(cr, width, height, b.prefs)
        full_drag = self.anchor and self.dragging and self.hit and b.prefs.drag_full
        for key in b.positions:
            if not (full_drag and key in self.selected):
                b.draw(cr, key, key in self.selected, key == self.focus)
        if self.anchor and self.dragging:
            if self.hit:
                cr.save()
                cr.translate(*self.delta)
                for key in self.selected:
                    b.draw(cr, key, True, key == self.focus, ghost=not full_drag)
                cr.restore()
            else:
                outline(cr, box(self.anchor, self.point))
        self.trails.draw(cr)

    def press(self, gesture, count, x, y):
        if self.popup or self.dialog or not self.board:
            return
        self.paper.grab_focus()
        self.point = int(x), int(y)
        key = next(iter(self.board.hits((*self.point, 1, 1))), None)
        self.focus = key
        button = gesture.get_current_button()
        if button == 3:
            if key not in self.selected:
                self.selected = {key} if key else set()
            self.last = None
        elif button == 1:
            self.anchor, self.hit = self.point, key
            self.dragging = False
            state = gesture.get_current_event_state()
            mods = self.w.Gdk.ModifierType
            self.ctrl, self.shift = bool(state & mods.CONTROL_MASK), bool(state & mods.SHIFT_MASK)
            self.base = self.selected.copy() if self.ctrl or self.shift else set()
            if key:
                if self.ctrl:
                    self.selected ^= {key}
                elif self.shift:
                    self.selected.add(key)
                elif key not in self.selected:
                    self.selected = {key}
            else:
                self.selected = self.base.copy()
        self.paper.queue_draw()

    def motion(self, _, x, y):
        if self.anchor is None:
            return
        self.point = int(x), int(y)
        dx, dy = self.point[0]-self.anchor[0], self.point[1]-self.anchor[1]
        if not self.dragging and max(abs(dx), abs(dy)) < 4:
            return
        self.dragging, self.delta, self.last = True, (dx, dy), None
        if not self.hit:
            inside = self.board.hits(box(self.anchor, self.point))
            self.selected = self.base ^ inside if self.ctrl else self.base | inside
        self.paper.queue_draw()

    def cancel(self):
        self.anchor = None
        self.dragging = False
        self.paper.queue_draw()

    def release(self, gesture, count, x, y):
        if self.popup or self.dialog:
            return
        if gesture.get_current_button() == 3:
            self.popup = Popup(self, self.point, self.focus)
            return
        if not self.anchor or gesture.get_current_button() != 1:
            return
        self.motion(None, x, y)
        if self.dragging:
            if self.hit:
                try:
                    self.board.move(self.selected, self.delta)
                except ERRORS as exc:
                    self.error(exc)
        elif self.hit and not (self.ctrl or self.shift):
            self.selected = {self.hit}
            now = time.monotonic()
            if self.board.prefs.single_click or (self.last and self.last[0] == self.hit
                    and now-self.last[1] <= double_click_ms()/1000
                    and max(abs(a-b) for a, b in zip(self.point, self.last[2])) <= 4):
                self.last = None
                self.perform("open")
            else:
                self.last = self.hit, now, self.point
        else:
            self.last = None
        self.cancel()

    def keyboard(self, _, code, hardware, state):
        key = self.w.Gdk.keyval_name(code)
        mods = self.w.Gdk.ModifierType
        if self.popup or self.dialog:
            return False
        if key == "Escape":
            self.cancel()
            self.selected.clear()
        elif key == "Menu" or (key == "F10" and state & mods.SHIFT_MASK):
            self.popup = Popup(self, self.point, self.focus if self.focus in self.selected else None)
        elif key == "F5":
            self.perform("refresh")
        elif key == "F2" and self.selected=={"home"}:
            self.perform("rename-home")
        elif key == "F2" and len(self.selected) == 1 and self.selected.isdisjoint(SHORTCUTS):
            self.focus = next(iter(self.selected))
            self.perform("rename")
        elif key in ("Return","KP_Enter") and state & mods.ALT_MASK and self.selected=={"home"}:
            self.perform("system-properties")
        elif key in ("Return", "KP_Enter"):
            self.perform("open")
        elif state & mods.CONTROL_MASK:
            if key == "a":
                self.selected = set(self.board.positions)
            elif key == "z":
                self.perform("undo")
            elif key == "c":
                self.perform("copy")
            elif key == "v":
                files.clipboard_files(self.win.get_clipboard(), lambda paths: self.perform("paste", paths))
            else:
                return False
        else:
            return False
        self.paper.queue_draw()
        return True

    def perform(self, action, paths=()):
        b = self.board
        try:
            if action == "open":
                for key in self.selected:
                    if key == "panels":
                        self.manager.open()
                    elif key in SHORTCUTS:
                        launch(key)
                    else:
                        files.open_item(key)
            elif action in ("find","system-properties","map-drive","disconnect-drive"):
                bar_system.launch(action)
            elif action == "explore":
                bar_system.explorer("/")
            elif action == "computer-link":
                self.refresh([files.create("computer")])
            elif action == "rename-home":
                def set_name(value):
                    name_computer(value)
                    self.paper.queue_draw()
                self.ask("Rename","Type a new name for this desktop icon:",label("home"),set_name)
            elif action == "properties" or action.startswith("--"):
                args = [] if action == "properties" else [action]
                bar_system.spawn([sys.executable, "-B", str(Path(__file__).with_name("display.py")), *args])
            elif action == "icon-properties":
                if self.focus in SHORTCUTS:
                    self.perform("--effects")
                elif self.focus:
                    path = Path(self.focus)
                    self.ask(label(self.focus)+" Properties", f"{path}\n\nSize: {path.lstat().st_size:,} bytes")
            elif action == "web":
                prefs.update(web=not b.prefs.web)
                self.refresh()
            elif action.startswith("web:"):
                i = int(action.split(":")[1])
                links = list(b.prefs.web_items)
                path, show, pos, scale = links[i]
                links[i] = (path, not show, pos, scale)
                prefs.update(web=True, web_items=tuple(links))
                self.refresh()
            elif action == "refresh":
                prefs._web_image.cache_clear()
                self.refresh()
            elif action == "undo":
                b.restore()
            elif action in ("line", "auto") or action.startswith("sort:"):
                b.snapshot()
                if action == "auto":
                    b.auto = not b.auto
                    if b.auto:
                        b.layout()
                elif action == "line":
                    b.layout("line")
                else:
                    b.order = action.split(":")[1]
                    b.layout("sort")
                b.save()
            elif action == "copy":
                items = [k for k in self.selected if k not in SHORTCUTS]
                if items:
                    self.win.get_clipboard().set("\n".join(items))
            elif action in ("paste", "paste-link") and paths:
                def copy():
                    try:
                        added = files.paste(paths, action == "paste-link")
                        self.w.GLib.idle_add(self.refresh, added)
                    except ERRORS as exc:
                        self.w.GLib.idle_add(self.error, str(exc))
                threading.Thread(target=copy, daemon=True).start()
            elif action == "new:shortcut":
                self.ask("Create Shortcut", "Type the location of the item:", "",
                         lambda value: self.refresh([files.create("shortcut", value)]))
            elif action.startswith("new:"):
                path = files.create(action.split(":")[1])
                self.refresh([path])
                self.rename(str(path))
            elif action == "rename":
                self.rename(self.focus)
        except ERRORS as exc:
            self.error(exc)
        self.paper.queue_draw()

    def rename(self, key):
        self.ask("Rename", "Type a name for this item:", label(key),
                 lambda value: self.refresh([files.rename(key, value)]) if value != label(key) else None)

    def error(self, error):
        self.ask("Desktop", str(error))

    def ask(self, title, message, initial=None, callback=None):
        from panels import box
        import chrome
        Gtk, Gdk = self.w.Gtk, self.w.Gdk
        if self.dialog:
            self.dialog.destroy()
        self.dialog = win = layer(self.w, self.monitor, "memphis-desktop-dialog", True)
        def done(save=False):
            text = field.get_text() if callback else ""
            win.destroy()
            self.dialog = None
            if save and callback:
                try:
                    callback(text)
                except ERRORS as exc:
                    self.error(exc)
        frame = box("card", True, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, width_request=338)
        win.set_child(frame)
        frame.append(chrome.caption(title, done, lambda: None, done))
        body = box("body", True, spacing=10)
        frame.append(body)
        body.append(Gtk.Label(label=message, wrap=True, max_width_chars=55, xalign=0))
        if callback:
            field = Gtk.Entry(text=initial)
            field.add_css_class("t-entry")
            body.append(field)
            field.connect("activate", lambda *_: done(True))
        row = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        body.append(row)
        for name in (("OK", "Cancel") if callback else ("OK",)):
            btn = Gtk.Button(label=name, width_request=75)
            btn.connect("clicked", lambda _, ok=name == "OK": done(ok))
            row.append(btn)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _, k, *a: k == Gdk.KEY_Escape and not done())
        win.add_controller(keys)
        win.present()
        if callback:
            field.grab_focus()
            field.select_region(0, -1)
