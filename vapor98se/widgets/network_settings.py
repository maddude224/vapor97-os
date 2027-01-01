#!/usr/bin/env python3
"""The Memphis Network property sheet for Linux NetworkManager."""
from concurrent.futures import ThreadPoolExecutor
import os
import sys

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ["GTK_THEME"] = "Adwaita"

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk

import bar_system
import network_settings_model as model
import network_settings_face as ui

APP_ID = "org.vapor98se.NetworkSettings"


def entries(state):
    default = next((d for d in state.devices if d.active == state.primary), None)
    default = default or next(iter(state.devices), None)
    components = [(0, "NetworkManager", default)]
    for d in state.devices:
        components.extend(((1, f"{d.kind} Adapter ({d.name})", d), (2, "TCP/IP  ->  " + d.name, d)))
    return components


def load():
    network = model.Network()
    return network, network.snapshot()


class NetworkSettings(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Network", decorated=False, resizable=False,
                         default_width=ui.WIDTH, default_height=ui.HEIGHT)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.closed = self.busy = self.automatic = False
        self.network = self.pressed = None
        self.tab = self.selected = self.top = self.index = self.offset = 0
        self.focused = "list"
        self.modal = self.password = self.intent = self.message = ""
        self.items = self.lines = self.points = ()
        self.state = model.Snapshot()
        self.profiles = {}
        self.paper = Gtk.DrawingArea(content_width=ui.WIDTH, content_height=ui.HEIGHT)
        self.paper.set_draw_func(lambda _, cr, *_args: ui.draw(cr, self))
        self.set_child(self.paper)
        click = Gtk.GestureClick(button=1)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        self.paper.add_controller(click)
        scroll = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL |
                                               Gtk.EventControllerScrollFlags.DISCRETE)
        scroll.connect("scroll", self.scroll)
        self.paper.add_controller(scroll)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.connect("notify::is-active", lambda *_: self.paper.queue_draw())
        self.connect("close-request", self.cleanup)
        self.timer = GLib.timeout_add_seconds(8, self.refresh)
        self.refresh()

    @property
    def device(self):
        return self.items[self.selected][2] if self.items else None

    @property
    def wireless(self):
        if self.device and self.device.kind == "Wi-Fi":
            return self.device
        return next((d for d in self.state.devices if d.kind == "Wi-Fi"), None)

    @property
    def profile(self):
        d = self.device
        if d and d.profiles:
            path = self.profiles.get(d.path)
            return next((p for p in d.profiles if p.path == path), d.profiles[0])

    @property
    def point(self):
        return self.points[self.index] if self.index < len(self.points) else None

    def description(self):
        if self.message:
            return (self.message, "Press F5 to refresh.")
        d = self.device
        if not d:
            return ("No Ethernet or Wi-Fi adapter is available.",)
        p = next((p for p in d.profiles if p.path == d.profile), None)
        if self.items[self.selected][0] == 2:
            return ("TCP/IP provides access to local networks and the Internet.",
                    "IP address: " + (d.address or "Unavailable"), "Gateway: " + (d.gateway or "Unavailable"))
        return (f"{d.kind} ({d.name})   -   {d.state}",
                p.name if p else "Choose a connection to use this adapter.",
                f"IP address: {d.address}" if d.address else "")

    def cleanup(self, *_):
        self.closed = True
        self.password = ""
        GLib.source_remove(self.timer)
        self.worker.shutdown(wait=False, cancel_futures=True)
        return False

    def start(self, operation, done, *args, **kwargs):
        if self.busy:
            return
        self.busy = True
        self.worker.submit(operation, *args, **kwargs).add_done_callback(
            lambda job: GLib.idle_add(self.completed, job, done))
        if operation != load:
            self.paper.queue_draw()

    def completed(self, job, done):
        if self.closed:
            return
        self.busy = False
        if job.exception():
            # Never log exception details from a request carrying a network key.
            if done == self.loaded:
                self.message = "NetworkManager is unavailable."
                self.items = ()
                self.state = model.Snapshot()
            elif isinstance(job.exception(), model.Changed):
                self.dialog("message", ("The connection has changed.", "Refresh and try again."))
            else:
                self.dialog("message", ("NetworkManager could not complete the", "request. Check the adapter and your",
                                        "permissions on the Access Control tab."))
        else:
            done(job.result())
        self.paper.queue_draw()

    def refresh(self):
        if not self.modal and not self.busy and not self.pressed:
            self.start(load, self.loaded)
        return True

    def loaded(self, result):
        self.network, self.state = result
        self.message = ""
        old = self.items[self.selected] if self.items else None
        self.items = entries(self.state)
        self.selected = next((i for i, item in enumerate(self.items) if old and old[:2] == item[:2]), 0)
        self.top = min(self.selected, max(0, len(self.items)-6), max(0, self.top, self.selected-5))

    def dialog(self, modal="", lines=(), focus=None):
        self.modal, self.lines, self.password = modal, lines, ""
        self.focused = focus or ("back" if modal else "list")
        self.pressed = None
        if modal in ("profiles", "wifi"):
            self.index = self.offset = 0
        self.paper.queue_draw()

    def disabled(self, key):
        if key in ("close", "cancel", "ok", "help", "tabs", "drag"):
            return False
        if self.busy:
            return True
        d, p = self.device, self.profile
        if key == "connect":
            return not d or d.state in ("Unmanaged", "Connecting", "Disconnecting") or bool(
                d.active and (not p or d.profile == p.path))
        if key == "disconnect":
            return not d or not d.active
        if key == "wifi":
            return not self.wireless
        if key == "properties":
            return not d
        if key == "profile":
            return not p
        if key == "auto":
            return not p or p.temporary
        if key == "radio":
            return not self.state.hardware
        if key == "scan":
            return not self.state.wireless or not self.state.hardware
        if key == "accept" and self.modal == "wifi":
            return not self.point
        if key == "accept" and self.modal == "join":
            return not model.valid_key(self.point.security, self.password)
        return False

    def show_networks(self, rescan=False):
        self.points = ()
        self.dialog("wifi", focus="list")
        if not self.disabled("scan"):
            self.start(self.network.networks, self.found, self.wireless, rescan)

    def found(self, result):
        self.points = result

    def confirm(self, intent, name):
        self.intent = intent
        self.dialog("confirm", (name, "", "This may interrupt a network connection.",
                                "Do you want to continue?"))

    def applied(self, _):
        self.profiles.clear()
        self.dialog()
        self.refresh()
        # Activation is asynchronous even after the D-Bus call has returned.
        def check_state():
            if not self.closed:
                self.refresh()
            return False
        GLib.timeout_add(1400, check_state)

    def accept(self):
        d, p = self.device, self.profile
        if self.modal == "profiles":
            self.profiles[d.path] = d.profiles[self.index].path
            self.dialog(focus="profile")
        elif self.modal == "properties":
            if p and not p.temporary and self.automatic != p.automatic:
                self.start(self.network.apply, self.applied, "automatic", d, profile=p, automatic=self.automatic)
            else:
                self.dialog()
        elif self.modal == "wifi":
            ap = self.point
            if ap.security == "Other":
                self.dialog("message", ("This network requires a saved profile.", "Choose it on the Configuration tab."))
            else:
                self.dialog("join", (ap.name, f"Security: {ap.security}", "", "Connect for this session only?",
                                     "An existing wireless connection may", "be interrupted."),
                            "password" if ap.security != "Open" else "back")
        elif self.modal == "join":
            self.start(self.network.apply, self.applied, "join", self.wireless, point=self.point, password=self.password)
            self.password = ""
            self.dialog("message", ("Waiting for NetworkManager...",))
        elif self.modal == "confirm":
            self.start(self.network.apply, self.applied, self.intent, d,
                       profile=p if self.intent == "connect" else None)

    def action(self, key):
        if self.disabled(key):
            return
        if key in ("ok", "close", "cancel"):
            self.close()
        elif key == "back":
            self.dialog()
        elif key.startswith("tab") and key[-1].isdigit():
            self.tab = int(key[-1])
            self.focused = "tabs"
        elif key == "help":
            self.dialog("help", ("Select an adapter and saved connection.",
                                 "Use Properties to view TCP/IP settings",
                                 "or change automatic connection.", "",
                                 "Wi-Fi Networks joins a new network",
                                 "for the current session.", "",
                                 "Press F5 to refresh this window."))
        elif key == "profile":
            self.dialog("profiles", focus="list")
            self.select(self.device.profiles.index(self.profile))
        elif key == "properties":
            self.automatic = bool(self.profile and self.profile.automatic)
            self.dialog("properties", focus="accept")
        elif key == "auto":
            self.automatic = not self.automatic
        elif key == "status":
            try:
                bar_system.launch("network-status")
            except (ValueError, OSError):
                self.dialog("message", ("Could not open connection status.",))
        elif key == "connect":
            if self.profile:
                self.confirm("connect", "Connect to " + self.profile.name + "?")
            elif self.device.kind == "Wi-Fi":
                self.show_networks()
            else:
                self.confirm("wired", "Connect using automatic wired settings?")
        elif key == "disconnect":
            self.confirm("disconnect", "Disconnect " + self.device.name + "?")
        elif key in ("wifi", "scan"):
            self.show_networks(key == "scan")
        elif key == "radio":
            enable = not self.state.wireless
            self.confirm("enable" if enable else "disable", "Turn Wi-Fi on?" if enable else "Turn Wi-Fi off?")
        elif key == "accept":
            self.accept()
        elif key in ("up", "down"):
            self.select(self.position() + (1 if key == "down" else -1))
        self.paper.queue_draw()

    def list_data(self):
        if self.modal == "wifi":
            return ui.AP_LIST, len(self.points)
        if self.modal == "profiles":
            count = len(self.device.profiles)
            return ui.popup(count), count
        return ui.LIST, len(self.items)

    def position(self):
        return self.index if self.modal else self.selected

    def select(self, index):
        _, count = self.list_data()
        index = max(0, min(index, count-1))
        top = max(index-5, min(index, self.offset if self.modal else self.top))
        if self.modal:
            self.index, self.offset = index, top
        else:
            self.selected, self.top = index, top
        self.focused = "list"
        self.paper.queue_draw()

    def scroll(self, controller, dx, dy):
        if not self.busy and not self.tab and self.modal in ("", "wifi", "profiles"):
            self.select(self.position() + (1 if dy > 0 else -1))
            return True
        return False

    def target(self, x, y):
        if not self.tab and self.modal in ("", "wifi", "profiles"):
            box, count = self.list_data()
            if ui.contains(box, x, y):
                left, top, width, height = box
                if count > 6 and x >= left+width-18:
                    return "up" if y < top+height//2 else "down"
                row = int((y-top-2)//16)
                n = row + (self.offset if self.modal else self.top)
                return f"item{n}" if 0 <= row < 6 and n < count else None
        if self.modal == "profiles":
            return "back"
        if self.modal:
            controls = {"back": ui.BACK, "dismiss": ui.DISMISS}
            if self.modal not in ("help", "message"):
                controls["accept"] = ui.ACCEPT
            if self.modal == "wifi":
                controls.update({key: val[0] for key, val in ui.WIFI.items()})
            elif self.modal == "properties":
                controls["auto"] = ui.AUTO
            elif self.modal == "join" and self.point.security != "Open":
                controls["password"] = ui.SECRET
            return ui.hit(controls, x, y)
        controls = {k: v[0] for k, v in ui.FOOT.items()}
        if not self.tab:
            controls.update({k: v[0] for k, v in ui.MAIN.items()})
            controls["profile"] = ui.COMBO
        return ui.hit(ui.TOP, x, y) or ui.hit(controls, x, y)

    def press(self, gesture, n, x, y):
        key = self.target(x, y)
        if not key or self.disabled(key):
            return
        if key == "drag":
            self.get_surface().begin_move(gesture.get_current_event_device(), 1, x, y,
                                          gesture.get_current_event_time())
            return
        if key.startswith("item"):
            self.select(int(key[4:]))
        elif key not in ("up", "down", "help", "close", "dismiss"):
            self.focused = key
        self.pressed = key
        self.paper.queue_draw()

    def release(self, gesture, n, x, y):
        key, self.pressed = self.pressed, None
        if key and key == self.target(x, y):
            if key.startswith("item"):
                if self.modal == "profiles" or n == 2:
                    self.action("accept" if self.modal else "properties")
            else:
                self.action("back" if key == "dismiss" else key)
        self.paper.queue_draw()

    def key(self, controller, keyval, code, mods):
        k = Gdk.keyval_name(keyval) or ""
        if k == "Escape":
            self.action("back" if self.modal else "cancel")
        elif self.busy:
            return True
        elif k == "F5" and not self.modal:
            self.refresh()
        elif k == "F1" and not self.modal:
            self.action("help")
        elif k in ("Tab", "ISO_Left_Tab"):
            order = {"profiles": ["list"], "properties": ["auto", "accept", "back"],
                     "confirm": ["back", "accept"], "wifi": ["list", "radio", "scan", "accept", "back"],
                     "join": (["password"] if self.point and self.point.security != "Open" else []) +
                             ["accept", "back"]}.get(self.modal, ["back"])
            if not self.modal:
                page = ["list", "connect", "disconnect", "properties", "profile", "wifi", "status"]
                order = ["tabs", *([] if self.tab else page), "ok", "cancel"]
            order = [entry for entry in order if not self.disabled(entry)]
            current = order.index(self.focused) if self.focused in order else 0
            step = -1 if k == "ISO_Left_Tab" or mods & Gdk.ModifierType.SHIFT_MASK else 1
            self.focused = order[(current + step) % len(order)]
        elif self.focused == "tabs" and k in ("Left", "Right"):
            self.tab = (self.tab + (1 if k == "Right" else -1)) % len(ui.TABS)
        elif self.focused == "list" and k in ("Down", "Up", "Home", "End", "Page_Up", "Page_Down"):
            step = {"Down": 1, "Up": -1, "Home": -100000, "End": 100000, "Page_Up": -6, "Page_Down": 6}
            self.select(self.position() + step[k])
        elif self.focused == "profile" and k in ("Down", "Up", "F4"):
            self.action("profile")
        elif k in ("Return", "KP_Enter") or (k == "space" and self.focused != "password"):
            key = self.focused
            if key in ("list", "password", "tabs") or (key == "auto" and k != "space"):
                key = "accept" if self.modal else "properties" if key == "list" else "ok"
            self.action(key)
        elif self.focused == "password":
            char = chr(Gdk.keyval_to_unicode(keyval))
            if k == "BackSpace":
                self.password = self.password[:-1]
            elif char.isprintable() and len(self.password) < 64:
                self.password += char
        elif mods & Gdk.ModifierType.ALT_MASK and not self.modal and not self.tab:
            shortcut = {"c": "connect", "d": "disconnect", "p": "properties", "w": "wifi",
                        "s": "status", "n": "profile"}.get(k.lower())
            if shortcut:
                self.action(shortcut)
        else:
            return False
        self.paper.queue_draw()
        return True


def activate(app):
    existing = app.get_windows()
    window = existing[0] if existing else NetworkSettings(app)
    window.present()
    if existing:
        GLib.idle_add(bar_system.recall_applet, APP_ID)


if __name__ == "__main__":
    app = Gtk.Application(application_id=APP_ID)
    app.connect("activate", activate)
    sys.exit(app.run(sys.argv))
