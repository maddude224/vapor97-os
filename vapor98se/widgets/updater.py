#!/usr/bin/env python3
"""Windows Memphis property sheet for the installed Omarchy updater."""
from datetime import datetime
import os
from pathlib import Path
import shlex
import sys
from threading import Thread

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ["GTK_THEME"] = "Adwaita"
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Vte", "3.91")
from gi.repository import Gtk, Gdk, Gio, GLib, Vte

import bar_system
import prompt
import update_face as face
import update_model as model
import update_watch as watch
from display_controls import contains

APP_ID = bar_system.UPDATE_ID
ASKPASS = Path(__file__).resolve().with_name("update_askpass.py")


def interactive_command(channel):
    """Share a single script(1) PTY between sudo's askpass and the native tool.

    Omarchy normally creates this PTY itself. A separate preflight terminal
    would lose sudo's per-terminal timestamp as soon as Omarchy starts.
    """
    argv = model.command(channel)
    if not os.access(ASKPASS, os.X_OK):
        raise RuntimeError("Reinstall the update applet to enable the password dialog.")
    authorize = shlex.join(["/usr/bin/env", "SUDO_ASKPASS=" + str(ASKPASS),
                            "/usr/bin/sudo", "-A", "/usr/bin/true"])
    run = shlex.join(["/usr/bin/env", "OMARCHY_UPDATE_LOGGED=1", "OMARCHY_UPDATE_UNATTENDED=0",
                      "SHELL=" + os.environ.get("SHELL", "/usr/bin/bash"), *argv])
    # Keep a shell as the session leader, as in omarchy-update. script records
    # output only. The authentication helper communicates directly with sudo.
    script = authorize + " && " + run + "; exit $?"
    env = ["SHELL=/usr/bin/bash", "OMARCHY_PATH=" + model.ROOT,
           "PATH=" + model.ROOT + "/bin:" + os.environ.get("PATH", "/usr/bin")]
    return ["/usr/bin/script", "-qefc", script, "/tmp/omarchy-update.log"], env


class Updater(Gtk.ApplicationWindow):
    def __init__(self, app, backend=model, launch=interactive_command):
        super().__init__(application=app, title="Memphis Update", decorated=False,
                         resizable=False, default_width=face.SIZE[0], default_height=face.SIZE[1])
        self.backend, self.launch = backend, launch
        self.info = model.Status("unknown", "unknown", [], False)
        self.reading = self.checking = self.running = self.closed = False
        self.check_on_ready = False
        self.tab = self.filter = self.highlight = self.first = self.limit = self.phase = 0
        self.visible = 5
        self.popup = False
        self.pressed = self.thumb = self.dialog = self.choice = self.pending = self.term = None
        self.targets = []
        self.table = None
        self.error = self.checked = self.result = ""
        self.focused = "check"
        self.layer = Gtk.Overlay()
        self.area = Gtk.DrawingArea(content_width=face.SIZE[0], content_height=face.SIZE[1], focusable=True)
        self.layer.set_child(self.area)
        self.set_child(self.layer)
        self.area.set_has_tooltip(True)
        self.area.connect("query-tooltip", self.tooltip)
        self.area.set_draw_func(lambda _, cr, width, height: face.paint(self, cr, width, height))
        clicks = Gtk.GestureClick(button=1)
        clicks.connect("pressed", self.press)
        clicks.connect("released", self.release)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.motion)
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL |
                                              Gtk.EventControllerScrollFlags.DISCRETE)
        wheel.connect("scroll", self.scroll)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key)
        for controller in (clicks, motion, wheel, keys):
            self.area.add_controller(controller)
        self.connect("notify::is-active", self.activation)
        self.connect("close-request", self.closing)
        self.refresh()

    @property
    def ready(self):
        return not (self.reading or self.checking or self.term) and self.info.channel in model.CHANNELS

    @property
    def channel(self):
        return face.NAMES.get(self.info.channel, "Unknown")

    def redraw(self):
        self.area.queue_draw()

    def activation(self, *_):
        self.pressed = self.thumb = None
        self.popup = False
        self.redraw()

    def closing(self, *_):
        if self.running:
            self.result = "Wait for Omarchy to finish before closing this window."
            self.redraw()
            return True
        if self.dialog:
            self.action("cancel")
            return True
        self.closed = True
        return False

    def pulse(self):
        if self.closed or not (self.checking or self.running):
            return False
        self.phase += 1
        self.redraw()
        return True

    def query(self, scan):
        def worker():
            result, error = None, ""
            try:
                if scan:
                    result = watch.scan(manual=True) if self.backend is model else self.backend.check()
                else:
                    result = self.backend.status()
            except (OSError, RuntimeError, ValueError) as exc:
                error = str(exc)
            GLib.idle_add(self.received, scan, result, error)
        Thread(target=worker, daemon=True).start()

    def received(self, scan, result, error):
        if self.closed:
            return
        if scan:
            self.checking = False
            self.pending = result
            self.error = error
            if not error:
                self.checked = datetime.now().strftime("%x %H:%M")
        else:
            self.reading = False
            if result is None or result.channel not in model.CHANNELS:
                self.error = error or "Could not read the Omarchy channel. Press F5 to retry."
            if result:
                if result.channel != self.info.channel or result.version != self.info.version:
                    self.pending, self.checked = None, ""
                    self.choice = result.channel
                self.info = result
                self.use_report()
            if self.check_on_ready:
                self.check_on_ready = False
                self.check()
        self.redraw()

    def use_report(self):
        if self.backend is not model or not self.ready:
            return
        report = watch.load()
        if report.channel == self.info.channel and report.current() and report.rows:
            self.pending = list(report.rows)
            self.first = 0
            self.checked = datetime.fromtimestamp(report.checked).strftime("%x %H:%M")
        elif self.pending:
            self.pending, self.checked = None, ""

    def refresh(self):
        if self.term or self.reading or self.checking:
            return
        self.reading, self.error = True, ""
        self.query(False)

    def check(self):
        if not self.ready:
            return
        self.pending, self.first, self.phase = None, 0, 0
        self.checking, self.error, self.checked = True, "", ""
        GLib.timeout_add(115, self.pulse)
        self.query(True)

    def resize_for(self, size):
        self.area.set_content_width(size[0])
        self.area.set_content_height(size[1])
        self.set_default_size(*size)

    def start(self, channel):
        try:
            argv, env = self.launch(channel)
        except (RuntimeError, ValueError, OSError) as exc:
            self.page(0)
            self.pending, self.error = None, str(exc)
            return
        self.running = True
        self.result = "Follow the Omarchy prompts above. Keep this window open until the update finishes."
        self.resize_for(face.CONSOLE)
        self.term = Vte.Terminal()
        self.term.set_scrollback_lines(10000)
        prompt.apply_terminal_style(self.term)
        self.term.set_margin_top(32)
        self.term.set_margin_bottom(63)
        self.term.set_margin_start(11)
        self.term.set_margin_end(11)
        self.term.set_halign(Gtk.Align.FILL)
        self.term.set_valign(Gtk.Align.FILL)
        self.term.connect("child-exited", self.exited)
        self.layer.add_overlay(self.term)
        if self.get_mapped():
            self.term.grab_focus()
        self.phase = 0
        GLib.timeout_add(110, self.pulse)
        self.term.spawn_async(Vte.PtyFlags.DEFAULT, str(Path.home()), argv, env,
                              GLib.SpawnFlags.DEFAULT, None, None, -1, None, self.spawned, None)

    def spawned(self, term, pid, error, *_):
        if error:
            self.finished("Could not start the Omarchy updater. " + str(error))

    def exited(self, term, status):
        code = os.waitstatus_to_exitcode(status)
        if code:
            self.finished(f"Omarchy stopped or was cancelled (exit {code}). Review the messages above.")
        else:
            self.finished("Command finished. Review the messages above, then click Done to refresh.")

    def finished(self, message):
        self.running, self.result, self.focused = False, message, "done"
        if self.term.get_mapped():
            self.term.set_input_enabled(False)
        self.area.grab_focus()
        self.redraw()

    def done(self):
        self.layer.remove_overlay(self.term)
        self.term = self.pending = self.choice = None
        self.info = model.Status("unknown", "unknown", [], False)
        self.checked = ""
        self.resize_for(face.SIZE)
        self.page(0)
        self.refresh()
        self.area.grab_focus()

    def page(self, index):
        self.tab, self.first, self.focused, self.popup = index, 0, "tabs", False
        self.redraw()

    def shift(self, amount):
        self.first = min(self.limit, max(0, self.first+amount))
        self.redraw()

    def action(self, key):
        if self.term:
            if key in ("done", "dismiss") and not self.running:
                self.done()
            elif self.running:
                if key == "dismiss":
                    self.closing()
                self.term.grab_focus()
            return
        if self.dialog:
            dialog, self.dialog = self.dialog, None
            self.focused = "tabs"
            if key == "confirm" and self.ready:
                if dialog == "update":
                    self.start(None)
                elif dialog == "switch" and self.choice in model.CHANNELS and self.choice != self.info.channel:
                    self.start(self.choice)
        elif self.popup:
            if isinstance(key, tuple) and key[0] == "item":
                self.filter, self.first = key[1], 0
            self.popup, self.focused = False, "filter"
        elif isinstance(key, tuple):
            if key[0] == "tab":
                self.page(key[1])
            elif key[0] == "scroll":
                self.shift({"up": -1, "down": 1, "prev": -self.visible, "next": self.visible}[key[1]])
        elif key == "close":
            self.close()
        elif key == "help":
            self.dialog, self.focused = "help", "cancel"
        elif key == "check":
            self.check()
        elif key == "refresh":
            self.refresh()
        elif key == "filter":
            self.popup, self.highlight = True, self.filter
        elif key.startswith("radio-"):
            self.choice = key[6:]
        elif key == "apply" and self.tab == 1 and self.ready and self.choice in model.CHANNELS and self.choice != self.info.channel:
            self.dialog, self.focused = "switch", "cancel"
        elif key == "update" and self.tab == 0 and self.ready:
            self.dialog, self.focused = "update", "cancel"
        self.redraw()

    def hit(self, x, y):
        return next((key for box, key in self.targets if contains(box, x, y)), None)

    def tooltip(self, area, x, y, keyboard, tip):
        if keyboard or self.term or self.dialog or self.popup or not self.table:
            return False
        box, rows, step = self.table
        i = self.first + (y-box[1])//step
        if not contains(box, x, y) or not 0 <= i < len(rows):
            return False
        a, b, c = rows[i]
        tip.set_text(f"{a}   {b} -> {c}" if not self.tab and c else f"{a}   {b}   {c}")
        return True

    def press(self, gesture, count, x, y):
        key = self.hit(x, y)
        if self.popup and not key:
            self.action("cancel")
        elif key == "drag":
            self.get_surface().begin_move(gesture.get_current_event_device(), 1, x, y,
                                          gesture.get_current_event_time())
        elif key == ("scroll", "drag"):
            self.thumb = y, self.first
        elif key:
            self.pressed = key
            if isinstance(key, str):
                self.focused = key
        self.redraw()

    def release(self, gesture, count, x, y):
        key, self.pressed, self.thumb = self.pressed, None, None
        if key and key == self.hit(x, y):
            self.action(key)
        self.redraw()

    def motion(self, controller, x, y):
        if self.thumb:
            top, first = self.thumb
            self.shift(first + round((y-top)*self.ratio) - self.first)
        elif self.popup:
            key = self.hit(x, y)
            if isinstance(key, tuple) and key[0] == "item":
                self.highlight = key[1]
                self.redraw()

    def scroll(self, controller, dx, dy):
        if not (self.popup or self.dialog):
            self.shift(round(dy*3))
        return True

    def key(self, controller, code, hardware, state):
        key = Gdk.keyval_name(code)
        step = -1 if key in ("Left", "Up", "ISO_Left_Tab", "Page_Up") else 1
        enter = key in ("Return", "KP_Enter", "space")
        if self.term:
            if not self.running and (enter or key == "Escape"):
                self.done()
            return True
        if self.popup:
            if enter:
                self.action(("item", self.highlight))
            elif key in ("Up", "Down"):
                self.highlight = (self.highlight+step) % len(face.FILTERS)
            elif key in ("Escape", "F4", "Tab"):
                self.action("cancel")
        elif self.dialog:
            if key == "Escape":
                self.action("cancel")
            elif key in ("Left", "Right", "Tab", "ISO_Left_Tab") and self.dialog != "help":
                self.focused = "cancel" if self.focused == "confirm" else "confirm"
            elif enter:
                self.action(self.focused)
        elif key == "Escape":
            self.close()
        elif key == "F1":
            self.action("help")
        elif key == "F5":
            self.action("check" if self.tab == 0 and self.ready else "refresh")
        elif key in ("Tab", "ISO_Left_Tab"):
            if state & Gdk.ModifierType.CONTROL_MASK:
                self.page((self.tab+step) % 3)
            else:
                keys = [k for _, k in self.targets if isinstance(k, str) and k != "drag"]
                order = ["tabs"] + list(dict.fromkeys(keys[2:]))
                i = order.index(self.focused) if self.focused in order else 0
                self.focused = order[(i+step) % len(order)]
        elif key in ("Left", "Right", "Up", "Down") and self.focused.startswith("radio-"):
            self.choice = model.CHANNELS[(model.CHANNELS.index(self.focused[6:])+step) % len(model.CHANNELS)]
            self.focused = "radio-" + self.choice
        elif key in ("Left", "Right") and self.focused == "tabs":
            self.page((self.tab+step) % 3)
        elif key in ("Page_Up", "Page_Down", "Up", "Down"):
            self.shift(step * (self.visible if key.startswith("Page") else 1))
        elif key == "F4" and self.tab == 2:
            self.action("filter")
        elif state & Gdk.ModifierType.ALT_MASK:
            action = ({"c": "check", "u": "update"}, {}, {"s": "filter", "r": "refresh"})[self.tab].get(key.lower())
            if action:
                self.action(action)
        elif enter:
            if self.focused == "tabs" and self.tab == 0:
                self.action("check")
            elif any(k == self.focused for _, k in self.targets):
                self.action(self.focused)
        self.redraw()
        return True


def command_line(app, request):
    win = app.get_active_window()
    if win is None:
        win = Updater(app)
    else:
        bar_system.recall_applet(APP_ID)
        if not (win.term or win.dialog or win.checking):
            win.page(0)
            win.use_report()
    if "--check" in request.get_arguments()[1:] and not (win.term or win.dialog or win.checking):
        if win.reading:
            win.check_on_ready = True
        else:
            win.check()
    win.present()
    return 0


if __name__ == "__main__":
    prompt.register_font()
    app = Gtk.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    app.connect("command-line", command_line)
    raise SystemExit(app.run(sys.argv))
