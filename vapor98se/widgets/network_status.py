#!/usr/bin/env python3
"""Single-instance Windows Memphis connection status for the notification area."""
from concurrent.futures import ThreadPoolExecutor
import os
import sys

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ["GTK_THEME"] = "Adwaita"

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk

import bar_network
import bar_system
import network_face as face


def disconnect(monitor, expected):
    """Only the explicitly confirmed NetworkManager activation may be released."""
    current = monitor.sample()
    if not expected or current.active_path != expected:
        return "Connection changed."
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        bus.call_sync("org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager",
                      "org.freedesktop.NetworkManager", "DeactivateConnection",
                      GLib.Variant("(o)", (expected,)), None, Gio.DBusCallFlags.NO_AUTO_START,
                      5000, None)
    except GLib.Error:
        return "Could not disconnect."
    return ""


class Status(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Network Connection", decorated=False,
                         resizable=False, default_width=face.WIDTH, default_height=face.HEIGHT)
        self.monitor = bar_network.Monitor()
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.state = bar_network.State()
        self.loading = self.expanded = self.closed = False
        self.page = self.confirming = ""
        self.focused = "ok"
        self.pressed = None
        self.paper = Gtk.DrawingArea(content_width=face.WIDTH, content_height=face.HEIGHT)
        self.paper.set_draw_func(self.paint)
        self.set_child(self.paper)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        self.paper.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.connect("notify::is-active", lambda *_: self.paper.queue_draw())
        self.connect("close-request", self.cleanup)
        self.timer = GLib.timeout_add_seconds(1, self.refresh)
        self.refresh()

    def cleanup(self, *_):
        self.closed = True
        GLib.source_remove(self.timer)
        self.worker.shutdown(wait=False, cancel_futures=True)
        return False

    def refresh(self):
        if not self.loading and self.page != "busy":
            self.loading = True
            self.worker.submit(self.monitor.sample).add_done_callback(
                lambda job: GLib.idle_add(self.update_state, job))
        return True

    def update_state(self, job):
        if self.closed:
            return
        self.loading = False
        if job.exception():
            print(job.exception(), file=sys.stderr)
            return
        self.state = job.result()
        self.set_title(face.caption(self.state))
        if self.page == "confirm" and self.confirming != self.state.active_path:
            self.message("Connection changed.")
        self.paper.queue_draw()

    def paint(self, area, cr, width, height):
        face.draw(cr, self.state, expanded=self.expanded, page=self.page,
                  pressed=self.pressed, focused=self.focused, active=self.is_active())

    def message(self, page=""):
        self.page = page
        self.confirming = self.state.active_path if page == "confirm" else ""
        self.focused = "no" if page == "confirm" else "ok"
        self.pressed = None
        self.paper.queue_draw()

    def finished(self, job):
        if not self.closed:
            self.message("Could not disconnect." if job.exception() else job.result())
            self.refresh()

    def action(self, key):
        if key in ("close", "ok", "no"):
            if self.page and self.page != "busy":
                self.message()
            else:
                self.close()
        elif self.page == "busy":
            return
        elif key == "help":
            self.message("" if self.page == "help" else "help")
        elif key == "yes" and self.page == "confirm":
            target = self.confirming
            self.message("busy")
            self.worker.submit(disconnect, self.monitor, target).add_done_callback(
                lambda job: GLib.idle_add(self.finished, job))
        elif not self.page and key == "details":
            self.expanded = not self.expanded
            h = face.EXPANDED if self.expanded else face.HEIGHT
            self.paper.set_content_height(h)
            self.set_default_size(face.WIDTH, h)
            self.paper.queue_draw()
        elif not self.page and key == "link":
            if self.state.connected and self.state.active_path:
                self.message("confirm")
            else:
                try:
                    bar_system.launch("network")
                except (OSError, ValueError):
                    self.message("Settings unavailable.")

    def press(self, gesture, n, x, y):
        key = face.target(self.page, x, y)
        if key == "drag":
            self.get_surface().begin_move(gesture.get_current_event_device(), 1, x, y,
                                          gesture.get_current_event_time())
            return
        self.pressed = key
        if key in face.controls(self.page):
            self.focused = key
        self.paper.queue_draw()

    def release(self, gesture, n, x, y):
        key, self.pressed = self.pressed, None
        if key and key == face.target(self.page, x, y):
            self.action(key)
        self.paper.queue_draw()

    def key(self, controller, keyval, code, mods):
        key = Gdk.keyval_name(keyval)
        order = list(face.controls(self.page))
        if key == "Escape":
            self.action("close")
        elif key == "F1":
            self.action("help")
        elif key in ("Tab", "ISO_Left_Tab", "Left", "Right", "Down", "Up"):
            back = key in ("Left", "Up", "ISO_Left_Tab") or mods & Gdk.ModifierType.SHIFT_MASK
            self.focused = order[(order.index(self.focused) + (-1 if back else 1)) % len(order)]
            self.paper.queue_draw()
        elif key in ("Return", "KP_Enter", "space"):
            self.action(self.focused)
        elif mods & Gdk.ModifierType.ALT_MASK:
            keys = {"y": "yes", "n": "no", "d": "details", "c": "link"}
            target = keys.get((key or "").lower())
            if target in order:
                self.action(target)
        else:
            return False
        return True


def activate(app):
    existing = app.get_windows()
    window = existing[0] if existing else Status(app)
    window.present()
    if existing:
        GLib.idle_add(bar_system.recall_applet, bar_system.NETWORK_ID)


if __name__ == "__main__":
    app = Gtk.Application(application_id=bar_system.NETWORK_ID)
    app.connect("activate", activate)
    sys.exit(app.run(sys.argv))
