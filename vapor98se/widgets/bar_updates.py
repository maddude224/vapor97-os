"""Memphis taskbar update checks and a non-focusable notification balloon."""
import json
import subprocess
import sys
import time
from gi.repository import Gtk, GLib, Gtk4LayerShell as LS

import bar_face
import bar_system
from display_controls import contains
import update_balloon as art
import update_watch as watch


def desktop_available():
    # Only queried when there's a new result, off the GTK thread. Delay the
    # balloon across lock, screen saver, and fullscreen sessions.
    try:
        state = json.loads(bar_system.query("omarchy-shell", "lock", "status"))
        if state.get("locked") or state.get("requested") or state.get("sessionLocked"):
            return False
        if "memphis-starfield" in bar_system.query("hyprctl", "-j", "layers"):
            return False
        return bar_system.hypr("activewindow").get("fullscreen") != 2
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


class TrayUpdates:
    def __init__(self, bar):
        self.bar = bar
        self.report = watch.load()
        self.stamp = watch.stamp()
        self.count = len(self.report.rows) if self.report.current() else 0
        self.job = self.window = self.timer = None
        self.validating = self.hover = self.pressed = False
        self.last_shown = None
        self.next_try = self.next_notice = 0
        GLib.timeout_add_seconds(3, self.tick)

    @property
    def tooltip(self):
        label = "1 update available" if self.count == 1 else f"{self.count} updates available"
        note = " (last successful check)" if self.report.failed else ""
        return "Memphis Update - " + label + note

    def tick(self):
        if not self.bar.running:
            return False
        now = int(time.time())
        stamp = watch.stamp()
        if stamp != self.stamp:
            self.stamp = stamp
            self.report = watch.load()
            self.next_try = self.next_notice = 0
        db = watch.installed()
        count = len(self.report.rows) if self.report.database == db else 0
        if count != self.count:
            self.hide()
            self.count = count
            self.bar.strip.queue_draw()
        if self.job and self.job.poll() is not None:
            self.job = None
        if not self.job and now >= self.next_try and self.report.due(now, db):
            # Refresh after package transactions, but wait for the database
            # lock and any adjacent migrations to finish.
            if not watch.DB_LOCK.exists() and (not db or now-db//10**9 >= 30 or db//10**9 > now):
                self.next_try = now+60
                try:
                    self.job = subprocess.Popen([sys.executable, "-B", watch.__file__],
                                                stdin=subprocess.DEVNULL)
                except OSError as exc:
                    print(f"Memphis Update: {exc}", file=sys.stderr)
        if self.window:
            self.position()
        elif (self.count and self.report.notify and self.last_shown != self.report.checked
              and not self.validating and now >= self.next_notice and not self.bar.popup):
            self.validating = True
            self.next_notice = now+15
            self.bar.submit(desktop_available, done=self.checked)
        return True

    def checked(self, available):
        self.validating = False
        if available and self.report.notify and not self.bar.popup and self.count:
            self.show()

    def acknowledge(self):
        if self.report.notify and self.last_shown != self.report.checked:
            self.last_shown = self.report.checked
            self.bar.submit(watch.acknowledge, self.report)

    def show(self):
        if not self.bar.running or not self.count or "updates" not in self.bar.buttons():
            return
        self.hide()
        self.bar.reveal()
        self.hover = self.pressed = False
        win = self.window = Gtk.Window(decorated=False, focusable=False)
        win.add_css_class("memphis")
        win.set_default_size(art.WIDTH, art.HEIGHT)
        LS.init_for_window(win)
        LS.set_monitor(win, self.bar.monitor)
        LS.set_layer(win, LS.Layer.OVERLAY)
        LS.set_namespace(win, "memphis-updates")
        LS.set_anchor(win, LS.Edge.BOTTOM, True)
        LS.set_anchor(win, LS.Edge.RIGHT, True)
        LS.set_keyboard_mode(win, LS.KeyboardMode.NONE)
        LS.set_exclusive_zone(win, -1)
        LS.set_margin(win, LS.Edge.BOTTOM, bar_face.HEIGHT-3)
        area = Gtk.DrawingArea(content_width=art.WIDTH, content_height=art.HEIGHT)
        area.set_draw_func(lambda _, cr, *_args: art.draw(cr, self.count, self.tip, self.pressed))
        win.set_child(area)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        area.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", lambda *_: setattr(self, "hover", True))
        motion.connect("leave", lambda *_: setattr(self, "hover", False))
        area.add_controller(motion)
        win.connect("map", self.mapped)
        self.position()
        win.set_visible(True)
        self.timer = GLib.timeout_add_seconds(15, self.expire)

    def position(self):
        box = self.bar.buttons().get("updates")
        if not box:
            self.hide()
            return
        anchor = box[0]+9
        left = max(0, min(anchor-art.WIDTH+36, self.bar.width-art.WIDTH-3))
        self.tip = anchor-left
        LS.set_margin(self.window, LS.Edge.RIGHT, self.bar.width-left-art.WIDTH)
        if self.window.get_mapped():
            self.window.get_surface().set_input_region(art.region(self.tip))
            self.window.queue_draw()

    def mapped(self, win):
        win.get_surface().set_input_region(art.region(self.tip))
        self.acknowledge()

    def press(self, gesture, n, x, y):
        self.pressed = contains(art.CLOSE, x, y)
        self.window.queue_draw()

    def release(self, gesture, n, x, y):
        open_sheet = not self.pressed and not contains(art.CLOSE, x, y)
        within = 0 <= x < art.WIDTH and 0 <= y < art.HEIGHT
        self.hide()
        if open_sheet and within:
            self.bar.action("update")

    def expire(self):
        if self.hover:
            return True
        self.timer = None
        self.hide()
        return False

    def hide(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        if self.window:
            self.window.destroy()
            self.window = None
            self.bar.schedule_hide()
