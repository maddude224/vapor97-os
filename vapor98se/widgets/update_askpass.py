#!/usr/bin/python3 -IB
"""Graphical sudo -A helper for the Memphis Omarchy updater only."""
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["GTK_THEME"] = "Adwaita"
os.environ.setdefault("GSK_RENDERER", "cairo")
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gtk, Gdk, Gio

import display_controls as ui
import display_type as font
import keyboard_face as sheet
from lock_face import SIZE, FIELD, OK, CANCEL

CLOSE = SIZE[0]-21, 5, 16, 14
ITEMS = {"ok": OK, "cancel": CANCEL, "dismiss": CLOSE}


def paint(cr, pressed=None, focused=None):
    sheet.frame(cr, (0, 0, *SIZE), "Memphis Update - sudo", pressed,
                help_button=False, icon="panel:passwords")
    font.draw(cr, "Enter your password to update:", 15, 36)
    ui.bevel(cr, FIELD, inset=True, fill=ui.WHITE)
    ui.button(cr, OK, "OK", default=True, down=pressed == "ok", focus=focused == "ok")
    ui.button(cr, CANCEL, "Cancel", down=pressed == "cancel", focus=focused == "cancel")


class Prompt(Gtk.ApplicationWindow):
    def __init__(self, app, pipe):
        super().__init__(application=app, title="Memphis Update - sudo", decorated=False,
                         resizable=False, default_width=SIZE[0], default_height=SIZE[1])
        self.pipe, self.pressed, self.focused = pipe, None, None
        self.sent = False
        overlay = Gtk.Overlay()
        self.set_child(overlay)
        area = Gtk.DrawingArea(content_width=SIZE[0], content_height=SIZE[1])
        area.set_draw_func(lambda _, cr, *a: paint(cr, self.pressed, self.focused))
        overlay.set_child(area)
        self.field = Gtk.PasswordEntry(show_peek_icon=False, hexpand=False,
                                       halign=Gtk.Align.START, valign=Gtk.Align.START)
        x, y, width, height = FIELD
        self.field.set_margin_start(x+2)
        self.field.set_margin_top(y+2)
        self.field.set_size_request(width-4, height-4)
        self.field.set_property("width-chars", 1)
        self.field.set_property("max-width-chars", 1)
        self.field.add_css_class("memphis-auth")
        self.field.connect("activate", lambda *_: self.respond("ok"))
        self.connect("notify::focus-widget", self.focus_changed)
        style = Gtk.CssProvider()
        style.load_from_data(b"""
            .memphis-auth, .memphis-auth text { background: white; color: black;
              min-width: 0; min-height: 0; padding: 0; margin: 0; border: none;
              box-shadow: none; outline: none; border-radius: 0; caret-color: black; transition: none;
              font: 14px "Liberation Sans"; }
            .memphis-auth text { padding-left: 2px; }
        """)
        Gtk.StyleContext.add_provider_for_display(self.get_display(), style, Gtk.STYLE_PROVIDER_PRIORITY_USER+1)
        overlay.add_overlay(self.field)
        self.field.grab_focus()
        clicks = Gtk.GestureClick(button=1)
        clicks.connect("pressed", self.press)
        clicks.connect("released", self.release)
        area.add_controller(clicks)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)

    def focus_changed(self, *_):
        if self.get_focus():
            self.focused = None
            self.queue_draw()

    def press(self, gesture, count, x, y):
        key = self.pressed = sheet.hit(ITEMS, x, y)
        if not key and y < 22:
            self.get_surface().begin_move(gesture.get_current_event_device(), 1, x, y,
                                          gesture.get_current_event_time())
        self.queue_draw()

    def release(self, gesture, count, x, y):
        key, self.pressed = self.pressed, None
        if key and key == sheet.hit(ITEMS, x, y):
            self.respond(key)
        self.queue_draw()

    def key(self, controller, code, hardware, state):
        key = Gdk.keyval_name(code)
        if key == "Escape":
            self.respond("cancel")
        elif key in ("Tab", "ISO_Left_Tab"):
            order = (None, "ok", "cancel")
            self.focused = order[(order.index(self.focused) + (-1 if key != "Tab" else 1)) % 3]
            if self.focused:
                self.set_focus(None)
            else:
                self.field.grab_focus()
            self.queue_draw()
        elif self.focused and key in ("Return", "KP_Enter", "space"):
            self.respond(self.focused)
        else:
            return False
        return True

    def respond(self, key):
        if key == "ok" and not self.sent:
            if not self.field.get_text():
                self.field.grab_focus()
                return
            # The only recipient is sudo's anonymous askpass pipe. GTK owns the
            # masked input buffer. Never put passwords into argv, files or the PTY.
            try:
                os.write(self.pipe, self.field.get_text().encode() + b"\n")
                self.sent = True
            except OSError:
                pass
        self.field.set_text("")
        self.close()


def main():
    if (not stat.S_ISFIFO(os.fstat(1).st_mode) or
            Path(f"/proc/{os.getppid()}/comm").read_text().strip() != "sudo"):
        return 1
    pipe = os.dup(1)
    os.dup2(2, 1)
    app = Gtk.Application(application_id="org.vapor98se.UpdateAuth", flags=Gio.ApplicationFlags.NON_UNIQUE)
    def activate(app):
        app.dialog = Prompt(app, pipe)
        app.dialog.present()
    app.connect("activate", activate)
    app.run([sys.argv[0]])
    os.close(pipe)
    return 0 if app.dialog.sent else 1


if __name__ == "__main__":
    raise SystemExit(main())
