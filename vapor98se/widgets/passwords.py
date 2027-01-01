#!/usr/bin/env python3
"""Password Properties. Omarchy and passwd own the lock and all authentication."""
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys

import bar_system

APP_ID = "org.vapor98se.Passwords"
TITLE = "Password Properties"
TABS = ((11, 122, "Change Passwords"), (122, 214, "Lock Computer"))
LOCK = {"lock": ((239, 137, 124, 23), "Lock Now", 0)}
CHANGE = {"change": ((189, 161, 174, 23), "Change Password...", 0)}
SPIN = {"minutes": (124, 255, 58, 20), "seconds": (242, 255, 42, 20)}
LIMIT = 24 * 60 * 60
ERRORS = (OSError, ValueError, subprocess.SubprocessError)
# Use Omarchy's own atomic configuration writer, like bar_system.dock_visibility.
# Compare against the original delay so another app's change is not overwritten.
SAVE = """
    set -eu
    source omarchy-shell-config
    commit 'if (.idle.lock // $old) == $old then .idle.lock = $delay
            else error("The lock delay has changed") end' \
        --argjson old "$1" --argjson delay "$2"
"""


def status():
    current = json.loads(bar_system.query("omarchy-shell", "idle", "status"))
    if not isinstance(current, dict) or type(current.get("lock")) is not int or current["lock"] < 0:
        raise ValueError("Invalid lock timeout.")
    return current


def save(old, delay):
    if type(delay) is not int or not 0 < delay <= LIMIT:
        raise ValueError("Invalid lock timeout.")
    if old == delay:
        return
    if status()["lock"] != old:
        raise ValueError("The lock delay has changed.")
    bar_system.query("bash", "-c", SAVE, "memphis", str(old), str(delay))
    data = json.loads(bar_system.SHELL.read_text())
    if not isinstance(data, dict) or not isinstance(data.get("idle"), dict) or data["idle"].get("lock") != delay:
        raise ValueError("Omarchy did not save the lock timeout.")


class Passwords:
    def __init__(self, app):
        from gi.repository import Gtk
        self.win = Gtk.ApplicationWindow(application=app, title=TITLE,
                                         decorated=False, resizable=False,
                                         default_width=404, default_height=448)
        self.paper = Gtk.DrawingArea(content_width=404, content_height=448, focusable=True)
        self.paper.set_draw_func(self.draw)
        self.win.set_child(self.paper)
        self.tab, self.focused = 1, "tabs"
        self.pressed = self.entry = None
        self.note = ()
        self.load()
        click = Gtk.GestureClick(button=1)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        self.paper.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key)
        self.win.add_controller(keys)
        self.win.connect("notify::is-active", self.activation)

    def load(self):
        try:
            self.idle = status()
        except ERRORS:
            self.idle = {}
        self.saved = self.idle.get("lock")
        self.parts = dict(zip(SPIN, divmod(self.saved or 0, 60)))

    def activation(self, *_):
        self.pressed = None
        if self.win.is_active() and self.delay() == self.saved:
            self.load()
        self.paper.queue_draw()

    def delay(self):
        if self.saved is None:
            return None
        return self.parts["minutes"] * 60 + self.parts["seconds"]

    def disabled(self, key):
        if key == "apply":
            return self.delay() == self.saved
        return key.split(".")[0] in SPIN and self.saved is None

    def edit(self, key):
        field = self.focused
        value = self.parts[field]
        limit = 1440 if field == "minutes" else 59
        if key in ("Up", "Down"):
            self.entry = None
            value = min(limit, max(0, value + (1 if key == "Up" else -1)))
        else:
            buf = self.entry or ""
            if key == "BackSpace":
                buf = (self.entry if self.entry is not None else str(value))[:-1]
            elif key == "Delete":
                buf = ""
            else:
                buf += key
            if len(buf) > len(str(limit)) or int(buf or "0") > limit:
                return
            self.entry, value = buf, int(buf or "0")
        self.parts[field] = value

    def action(self, key):
        if self.disabled(key):
            return
        self.entry = None
        if self.note:
            self.note = ()
        elif key in ("close", "cancel"):
            self.win.close()
        elif key in ("tab0", "tab1"):
            self.tab, self.focused = int(key[-1]), "tabs"
        elif key.split(".")[0] in SPIN:
            field, _, step = key.partition(".")
            self.focused = field
            if step:
                self.edit(step)
        elif key == "help":
            self.note = ("Choose a delay between 1 second and 24 hours.",
                         "Apply saves the delay. Lock Now locks immediately.",
                         "Change Password opens the Linux password tool.")
        elif key in ("lock", "change"):
            try:
                bar_system.spawn(["omarchy-system-lock"] if key == "lock" else
                                 ["xdg-terminal-exec", "-e", "/usr/bin/passwd"])
            except ERRORS:
                self.note = ("Could not start the system lock." if key == "lock" else
                             "Could not open the Linux password tool.",)
        elif key in ("ok", "apply"):
            if self.delay() != self.saved:
                if not 0 < self.delay() <= LIMIT:
                    self.tab, self.focused = 1, "minutes"
                    self.note = ("Choose a delay between 1 second and 24 hours.",)
                    return
                try:
                    save(self.saved, self.delay())
                except ERRORS:
                    self.note = ("Could not confirm the new lock delay.",
                                 "Reopen Password Properties to check the setting.")
                    return
                self.saved = self.delay()
                self.focused = "ok"
            if key == "ok":
                self.win.close()

    def hit(self, x, y):
        import keyboard_face as sheet
        if self.note:
            return sheet.hit({"dismiss": (361, 148, 16, 14), "done": (164, 243, 75, 23)}, x, y)
        items = {k: v for k, v in sheet.SHEET.items() if k not in ("speed", "language")}
        for i, (left, end, _) in enumerate(TABS):
            items["tab" + str(i)] = left, 29, end-left, 21
        for k, (bounds, *_) in (LOCK if self.tab else CHANGE).items():
            items[k] = bounds
        if self.tab:
            for k, (a,b,w,h) in SPIN.items():
                items[k+".Up"] = (a+w-17,b,17,10)
                items[k+".Down"] = (a+w-17,b+10,17,10)
                items[k] = (a,b,w,h)
        return sheet.hit(items, x, y)

    def press(self, gesture, count, x, y):
        key = self.hit(x,y)
        if not key or self.disabled(key):
            return
        if key == "drag":
            self.win.get_surface().begin_move(gesture.get_current_event_device(), 1, x, y,
                                              gesture.get_current_event_time())
            return
        self.pressed = key
        if key in ("ok", "cancel", "apply", "change", "lock"):
            self.focused = key
        self.paper.queue_draw()

    def release(self, gesture, count, x, y):
        key, self.pressed = self.pressed, None
        if key and key == self.hit(x,y):
            self.action(key)
        self.paper.queue_draw()

    def key(self, controller, value, code, state):
        from gi.repository import Gdk
        key = Gdk.keyval_name(value) or ""
        shift = state & Gdk.ModifierType.SHIFT_MASK
        ctrl = state & Gdk.ModifierType.CONTROL_MASK
        alt = state & Gdk.ModifierType.ALT_MASK
        if key.startswith("KP_"):
            key = key[3:]
        if self.note:
            if key in ("Return", "Enter", "Escape", "space"):
                self.action("done")
        elif key == "Escape":
            self.action("cancel")
        elif key == "F1":
            self.action("help")
        elif alt:
            short = {"a": "apply", **({"l": "lock", "m": "minutes", "s": "seconds"}
                                      if self.tab else {"c": "change"})}
            if key.lower() in short:
                self.action(short[key.lower()])
        elif ((ctrl and key in ("Tab", "ISO_Left_Tab", "Page_Up", "Page_Down")) or
              (self.focused == "tabs" and key in ("Left", "Right"))):
            self.action("tab" + str(1 - self.tab))
        elif key in ("Tab", "ISO_Left_Tab"):
            items = ("lock", *SPIN) if self.tab else ("change",)
            order = [k for k in ("tabs", *items, "ok", "cancel", "apply") if not self.disabled(k)]
            pos = order.index(self.focused) if self.focused in order else 0
            self.focused = order[(pos + (-1 if shift else 1)) % len(order)]
            self.entry = None
        elif key in ("Return", "Enter", "space"):
            if self.focused not in ("tabs", *SPIN):
                self.action(self.focused)
            elif key != "space":
                self.action("ok")
        elif self.focused in SPIN and (key in ("Up", "Down", "Delete", "BackSpace") or
                                       len(key) == 1 and key in "0123456789"):
            self.edit(key)
        self.paper.queue_draw()
        return True

    def draw(self, _, cr, width, height):
        import cairo
        import display_controls as ui
        import display_type as font
        import keyboard_face as sheet
        from saver_face import number

        def icon(name, x, y):
            path = Path(__file__).with_name("panel_icons") / (name + ".png")
            cr.set_source_surface(cairo.ImageSurface.create_from_png(str(path)), x, y)
            cr.paint()

        cr.set_antialias(cairo.ANTIALIAS_NONE)
        sheet.frame(cr, (0,0,404,448), TITLE, self.pressed, self.win.is_active() and not self.note,
                    icon="panel:passwords")
        sheet.tabs(cr, self.tab, self.focused == "tabs", TABS)
        if self.tab:
            ui.group(cr, (24,72,356,106), "Lock Computer")
            icon("general", 40,94)
            font.draw(cr, "Lock your computer when you leave your desk.", 85, 94)
            font.draw(cr, "Your programs will continue to run.", 85, 109)
            sheet.buttons(cr, self, LOCK)
            ui.group(cr, (24,200,356,185), "Automatic locking")
            font.draw(cr, "Lock the computer after it has been idle for:", 40, 225)
            font.draw(cr, "Wait:", 85, 260)
            for field, bounds in SPIN.items():
                focus = self.focused == field
                value = self.entry if focus and self.entry is not None else str(self.parts[field])
                arrow = (self.pressed or "").partition(".")
                number(cr, bounds, value if self.saved is not None else "", focus,
                       arrow[2].lower() if arrow[0] == field else "", self.disabled(field))
            font.draw(cr, "minutes", 189, 260, mnemonic=0)
            font.draw(cr, "seconds", 291, 260, mnemonic=0)
            if self.saved is None:
                state = "The idle timer is unavailable."
            elif not self.idle.get("enabled") or not self.saved:
                state = "The idle timer is turned off."
            elif self.idle.get("stayAwake") or self.idle.get("appInhibitors"):
                state = "Automatic locking is temporarily paused."
            else:
                state = "The idle timer is active."
            icon("passwords", 40, 308)
            font.draw(cr, state, 85, 304)
            font.draw(cr, "A password-protected screen saver may lock", 85, 329)
            font.draw(cr, "your computer sooner.", 85, 344)
        else:
            ui.group(cr, (24,72,356,131), "Change Passwords")
            icon("passwords", 40, 94)
            font.draw(cr, "To change your logon password, click Change", 85, 94)
            font.draw(cr, "Password. Follow the instructions in the", 85, 109)
            font.draw(cr, "terminal window.", 85, 124)
            sheet.buttons(cr, self, CHANGE)
            ui.group(cr, (24,225,356,117), "User account")
            icon("users", 40, 249)
            font.draw(cr, ui.clipped("Logged on as " + getpass.getuser(), 272), 85, 249)
            font.draw(cr, "This password also unlocks your computer", 85, 277)
            font.draw(cr, "and your password-protected screen saver.", 85, 292)
        sheet.buttons(cr, self, sheet.FOOT)
        if self.note:
            sheet.frame(cr, (22,143,360,136), TITLE, self.pressed, True, False)
            for i, line in enumerate(self.note):
                font.draw(cr, line, 40, 183 + 15*i)
            ui.button(cr, (164,243,75,23), "OK", default=True, focus=True,
                      down=self.pressed == "done")


def run():
    os.environ.setdefault("GSK_RENDERER", "cairo")
    os.environ["GTK_THEME"] = "Adwaita"
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import GLib, Gtk

    def activate(app):
        win = app.get_active_window()
        if win is None:
            win = Passwords(app).win
        else:
            GLib.idle_add(bar_system.recall_applet, APP_ID)
        win.present()

    app = Gtk.Application(application_id=APP_ID)
    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(run())
