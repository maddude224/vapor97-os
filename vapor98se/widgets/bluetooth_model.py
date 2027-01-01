"""Async BlueZ discovery and consent-bound Agent1 for the Memphis desktop.

Client.start observes cached objects on the calling GLib main context. Only
run() begins an action. Completion: finished(action, original_path, error).
"""
from dataclasses import dataclass
import os
import subprocess
import threading

from gi.repository import Gio, GLib

BLUEZ = "org.bluez"
ADAPTER = "org.bluez.Adapter1"
DEVICE = "org.bluez.Device1"
BATTERY = "org.bluez.Battery1"
MANAGER = "org.bluez.AgentManager1"
PROPS = "org.freedesktop.DBus.Properties"
POWER_HELPER = "/usr/share/omarchy/bin/omarchy-bluetooth-power"
GLOBAL_POWER = os.path.isfile(POWER_HELPER) and os.access(POWER_HELPER, os.X_OK)
DISCOVERABLE_TIMEOUT = 180
UNAVAILABLE = "Bluetooth service is not running."
GONE = "The Bluetooth device is no longer available."
VAR = GLib.Variant


@dataclass(frozen=True)
class Adapter:
    path: str
    name: str
    address: str
    powered: bool = False
    discoverable: bool = False
    discovering: bool = False
    pairable: bool = False


@dataclass(frozen=True)
class Device:
    path: str
    adapter: str
    name: str
    address: str
    kind: str = "Bluetooth device"
    icon: str = "bluetooth"
    paired: bool = False
    trusted: bool = False
    connected: bool = False
    blocked: bool = False
    rssi: int | None = None
    battery: int | None = None


@dataclass(frozen=True)
class Prompt:
    path: str
    kind: str
    code: str = ""
    entered: int = 0
    service: str = ""


TYPES = {
    "audio-card": "Audio device", "audio-headphones": "Headphones",
    "audio-headset": "Headset", "audio-speakers": "Speaker",
    "audio-input-microphone": "Microphone", "computer": "Computer",
    "input-keyboard": "Keyboard", "input-mouse": "Mouse", "input-gaming": "Game controller",
    "input-tablet": "Tablet", "input-touchpad": "Touchpad", "input-joystick": "Joystick",
    "phone": "Phone", "modem": "Modem", "printer": "Printer", "camera-photo": "Camera",
    "camera-video": "Video camera", "video-display": "Display", "multimedia-player": "Media player",
    "network-wireless": "Network", "watch": "Watch",
}


def prop(proxy, key, default=None):
    value = proxy.get_cached_property(key) if proxy is not None else None
    return value.unpack() if value is not None else default


def identity(proxy, path):
    address = prop(proxy, "Address", "")
    for value in (prop(proxy, "Alias"), prop(proxy, "Name"), address, path.rsplit("/", 1)[-1]):
        if value:
            # Names come from nearby radios. Strip control and bidi override characters.
            label = "".join(c for c in value if c.isprintable()).strip()
            if label:
                return label[:248], address


def snapshot(objects):
    """Only read BlueZ properties used by the UI. No synchronous IPC."""
    adapters, devices = {}, {}
    for obj in objects:
        adapter = obj.get_interface(ADAPTER)
        device = obj.get_interface(DEVICE)
        path = obj.get_object_path()
        if adapter is not None:
            flags = ("Powered", "Discoverable", "Discovering", "Pairable")
            adapters[path] = Adapter(path, *identity(adapter, path),
                                     *(prop(adapter, key, False) for key in flags))
        if device is not None:
            flags = ("Paired", "Trusted", "Connected", "Blocked")
            icon = prop(device, "Icon", "bluetooth")
            devices[path] = Device(path, prop(device, "Adapter"), *identity(device, path),
                                   TYPES.get(icon, "Bluetooth device"), icon,
                                   *(prop(device, key, False) for key in flags),
                                   prop(device, "RSSI"), prop(obj.get_interface(BATTERY), "Percentage"))
    return adapters, {k: v for k,v in devices.items() if v.adapter in adapters}


ERRORS = {
    "AccessDenied": "You do not have permission to change this setting.",
    "NotAuthorized": "Bluetooth did not authorize the operation.",
    "NotReady": "Turn on the Bluetooth adapter and try again.",
    "NotSupported": "This device does not support that operation.",
    "AuthenticationCanceled": "Pairing was canceled.",
    "AuthenticationFailed": "Pairing failed. Check the code and try again.",
    "AuthenticationRejected": "Pairing was rejected.",
    "AuthenticationTimeout": "Pairing timed out. Try again.",
    "ConnectionAttemptFailed": "Could not connect. Check that the device is nearby.",
    "AlreadyExists": "The device is already paired.",
    "AlreadyConnected": "The device is already connected.",
    "NotConnected": "The device is not connected.",
    "InProgress": "An operation is already in progress.",
    "DoesNotExist": GONE, "UnknownObject": GONE,
    "NameHasNoOwner": UNAVAILABLE, "ServiceUnknown": UNAVAILABLE,
    "NoReply": "Bluetooth did not respond. Try again.",
}


def error_text(exc):
    name = (Gio.DBusError.get_remote_error(exc) or "").rsplit(".", 1)[-1]
    if name in ERRORS:
        return ERRORS[name]
    if exc.matches(Gio.io_error_quark(), Gio.IOErrorEnum.TIMED_OUT):
        return ERRORS["NoReply"]
    message = " ".join(exc.message.split(": ")[-1].split())
    return message[:120] or "The Bluetooth operation failed."


AGENT_XML = """<node><interface name="org.bluez.Agent1">
  <method name="Release"/>
  <method name="Cancel"/>
  <method name="RequestPinCode"><arg type="o"/><arg type="s" direction="out"/></method>
  <method name="RequestPasskey"><arg type="o"/><arg type="u" direction="out"/></method>
  <method name="RequestConfirmation"><arg type="o"/><arg type="u"/></method>
  <method name="RequestAuthorization"><arg type="o"/></method>
  <method name="AuthorizeService"><arg type="o"/><arg type="s"/></method>
  <method name="DisplayPinCode"><arg type="o"/><arg type="s"/></method>
  <method name="DisplayPasskey"><arg type="o"/><arg type="u"/><arg type="q"/></method>
</interface></node>"""


def reject(call, canceled=False):
    if canceled:
        call.return_dbus_error("org.bluez.Error.Canceled", "Pairing canceled.")
    else:
        call.return_dbus_error("org.bluez.Error.Rejected", "Pairing request rejected.")


class Agent:
    """One temporary application agent, one device, one explicit Pair call."""
    def __init__(self, owner, device, prompt):
        self.owner, self.device, self.prompt = owner, device, prompt
        self.active = False
        self.current = self.pending = None
        self.path = "/org/vapor98se/Bluetooth/Agent"
        self.export = None

    def dismiss(self):
        if self.pending is not None:
            reject(self.pending, True)
            self.pending = None
        if self.current is not None:
            self.current = None
            self.prompt(None)

    def method(self, bus, sender, path, interface, method, parameters, call):
        if self.owner != sender:
            return reject(call)
        if method in ("Cancel", "Release"):
            if method == "Release":
                self.active = False
            self.dismiss()
            call.return_value(None)
            return
        args = parameters.unpack()
        if not self.active or not args or args[0] != self.device or self.pending is not None:
            return reject(call)
        if method == "RequestPinCode":
            request = Prompt(self.device, "pin")
        elif method == "RequestPasskey":
            request = Prompt(self.device, "passkey")
        elif method == "RequestConfirmation":
            request = Prompt(self.device, "confirm", f"{args[1]:06d}")
        elif method == "RequestAuthorization":
            request = Prompt(self.device, "authorize")
        elif method == "AuthorizeService":
            request = Prompt(self.device, "service", service=args[1])
        elif method == "DisplayPinCode":
            request = Prompt(self.device, "display", args[1])
        elif method == "DisplayPasskey":
            request = Prompt(self.device, "display", f"{args[1]:06d}", args[2])
        else:
            return reject(call)
        self.current = request
        if request.kind == "display":
            # Acknowledge receipt of display data only, never a consent request.
            call.return_value(None)
        else:
            self.pending = call
        self.prompt(request)

    def answer(self, request, value):
        if request is not self.current or self.pending is None or not self.active:
            return False
        if value is False or value is None:
            reject(self.pending, value is None)
        elif request.kind in ("pin", "passkey"):
            if not isinstance(value, str) or not value.isascii():
                return False
            if request.kind == "pin" and value.isalnum() and len(value) <= 16:
                self.pending.return_value(VAR("(s)", (value,)))
            elif request.kind == "passkey" and value.isdigit() and len(value) <= 6:
                self.pending.return_value(VAR("(u)", (int(value),)))
            else:
                return False
        elif value is True:
            self.pending.return_value(None)
        else:
            return False
        self.pending = None
        self.dismiss()
        return True


METHODS = {"scan": (ADAPTER, "StartDiscovery"), "stop": (ADAPTER, "StopDiscovery"),
           "connect": (DEVICE, "Connect"), "disconnect": (DEVICE, "Disconnect"),
           "cancel": (DEVICE, "CancelPairing")}
FLAGS = {"trust": (DEVICE, "Trusted", True), "untrust": (DEVICE, "Trusted", False),
         "block": (DEVICE, "Blocked", True), "unblock": (DEVICE, "Blocked", False),
         "power-on": (ADAPTER, "Powered", True), "power-off": (ADAPTER, "Powered", False),
         "discoverable-on": (ADAPTER, "Discoverable", True),
         "discoverable-off": (ADAPTER, "Discoverable", False)}


def setting(interface, key, value):
    return VAR("(ssv)", (interface, key, VAR("b" if type(value) is bool else "u", value)))


class Client:
    def __init__(self, changed, finished=None, prompt=None, *, bus_type=None, name=BLUEZ):
        self.changed, self.finished, self.prompt = changed, finished, prompt
        self.bus_type = Gio.BusType.SYSTEM if bus_type is None else bus_type
        self.name = name
        self.global_power = GLOBAL_POWER and name == BLUEZ and self.bus_type == Gio.BusType.SYSTEM
        self.adapters, self.devices, self.scanning = {}, {}, set()
        self.status = "Checking Bluetooth..."
        self.pairing = self.agent = None
        self.manager = self.bus = self.owner = None
        self._signals, self._pending = [], {}
        self._timer = 0
        self._started = self._closed = False

    def start(self):
        if self._started or self._closed:
            return
        self._started = True
        Gio.DBusObjectManagerClient.new_for_bus(
            self.bus_type, Gio.DBusObjectManagerClientFlags.DO_NOT_AUTO_START, self.name,
            "/", None, None, None, self._ready, None)

    def _ready(self, source, result, *_):
        try:
            manager = Gio.DBusObjectManagerClient.new_for_bus_finish(result)
        except GLib.Error as exc:
            if not self._closed:
                self.status = error_text(exc)
                self.changed()
            return
        if self._closed:
            return
        self.manager, self.bus = manager, manager.get_connection()
        self._signals.append(manager.connect("notify::name-owner", self._owner_changed))
        for name in ("object-added", "object-removed", "interface-added", "interface-removed",
                     "interface-proxy-properties-changed"):
            self._signals.append(manager.connect(name, self._event))
        self._owner_changed()

    def _owner_changed(self, *_):
        if self._closed:
            return
        # BlueZ may be stopped and restarted while the taskbar stays alive.
        self.owner = self.manager.get_name_owner()
        self.scanning.clear()
        if self.agent:
            self._unexport(unregister=False)
        self.pairing = None
        pending, self._pending = self._pending, {}
        self.status = "" if self.owner else UNAVAILABLE
        self._refresh(force=True)
        for action, path in pending:
            self._report(action, path, UNAVAILABLE)

    def _event(self, manager, obj, interface=None, *_):
        if self._closed:
            return
        if interface and interface.get_interface_name() not in (ADAPTER, DEVICE, BATTERY):
            return
        if not self._timer and self.owner:
            self._timer = GLib.timeout_add(80, self._flush)

    def _flush(self):
        self._timer = 0
        self._refresh()
        return False

    def _refresh(self, force=False):
        if self._closed:
            return
        data = snapshot(self.manager.get_objects()) if self.owner else ({}, {})
        if force or data != (self.adapters, self.devices):
            previous = self.adapters
            self.adapters, self.devices = data
            # A successful StartDiscovery owns a session even if the property
            # cache still says powered off. Only release on a real transition.
            for path in tuple(self.scanning):
                current = self.adapters.get(path)
                if not current or (not current.powered and path in previous
                                   and previous[path].powered):
                    self.scanning.discard(path)
            self.changed()

    def _report(self, action, path, error=""):
        if not self._closed and self.finished is not None:
            self.finished(action, path, error)

    def _call(self, path, iface, method, args=None, callback=None, timeout=20000):
        def reply(bus, result, *_):
            try:
                bus.call_finish(result)
            except GLib.Error as exc:
                error = error_text(exc)
            else:
                error = ""
            if callback is not None and not self._closed:
                callback(error)
        # Retain the connection for cleanup calls until they actually leave
        # the process. Closing the window can release its last manager proxy.
        self.bus.call(self.owner, path, iface, method, args, None,
                      Gio.DBusCallFlags.NO_AUTO_START, timeout, None, reply, None)

    def _unexport(self, unregister=True):
        agent, self.agent = self.agent, None
        agent.active = False
        agent.dismiss()
        if agent.export:
            if self.owner and unregister:
                self._call("/org/bluez", MANAGER, "UnregisterAgent", VAR("(o)", (agent.path,)))
            self.bus.unregister_object(agent.export)

    def _pair(self, device, done):
        path = self.pairing = device.path

        def begin(error):
            if self.pairing != path or self.agent is not agent:
                return
            current = self.manager.get_interface(path, DEVICE)
            if error or current is None or prop(current, "Address", "") != device.address:
                done(error or GONE)
                return
            agent.active = True
            self._call(path, DEVICE, "Pair", callback=done, timeout=120000)

        if self.prompt is None:
            # Use the existing system agent for clients without a pairing UI.
            self._call(path, DEVICE, "Pair", callback=done, timeout=120000)
            return
        agent = self.agent = Agent(self.owner, path, self.prompt)
        try:
            node = Gio.DBusNodeInfo.new_for_xml(AGENT_XML)
            agent.export = self.bus.register_object(agent.path, node.interfaces[0], agent.method, None, None)
        except GLib.Error as exc:
            done(error_text(exc))
            return
        self._call("/org/bluez", MANAGER, "RegisterAgent",
                   VAR("(os)", (agent.path, "KeyboardDisplay")), begin)

    def answer(self, request, value):
        if self.agent is None or request is None or request is not self.agent.current:
            return False
        if self.manager.get_interface(request.path, DEVICE) is None:
            self.agent.dismiss()
            return False
        if request.kind == "display" and value is None:
            self.run("cancel", request.path)
            return True
        return self.agent.answer(request, value)

    def _power(self, enabled, done):
        # Omarchy synchronizes the persistent radio and rfkill settings.
        def work():
            try:
                subprocess.run([POWER_HELPER, "on" if enabled else "off"],
                               check=True, timeout=25, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError):
                GLib.idle_add(done, "Omarchy could not change Bluetooth power.")
            else:
                GLib.idle_add(done, "")
        threading.Thread(target=work, daemon=True, name="bluetooth-power").start()

    def run(self, action, path):
        if self._closed:
            return
        if not self.owner:
            return self._report(action, path, self.status)
        key = (action, path)
        if key in self._pending:
            return self._report(action, path, ERRORS["InProgress"])
        if action == "pair" and self.pairing:
            return self._report(action, path, "Finish the current pairing first.")
        if action == "cancel" and self.pairing != path:
            return self._report(action, path, "No pairing in progress.")
        if action == "stop" and path not in self.scanning:
            return self._report(action, path, "No search to stop.")
        if action == "scan" and path in self.scanning:
            return self._report(action, path, ERRORS["InProgress"])
        if action in METHODS:
            target = METHODS[action][0]
        elif action in FLAGS:
            target = FLAGS[action][0]
        elif action in ("pair", "forget"):
            target = DEVICE
        else:
            return self._report(action, path, "Unknown Bluetooth operation.")
        record = (self.adapters if target == ADAPTER else self.devices).get(path)
        proxy = self.manager.get_interface(path, target) if record else None
        if proxy is None or prop(proxy, "Address", "") != record.address:
            return self._report(action, path, GONE)
        token = self._pending[key] = object()

        def done(error=""):
            if self._closed or self._pending.get(key) is not token:
                return
            del self._pending[key]
            if action == "pair":
                self.pairing = None
                if self.agent:
                    self._unexport()
            if not error:
                if action == "scan":
                    self.scanning.add(path)
                elif action == "power-off" and self.global_power:
                    self.scanning.clear()
                elif action in ("stop", "power-off"):
                    self.scanning.discard(path)
            self._refresh(force=True)
            self._report(action, path, error)

        if action == "pair":
            self._pair(record, done)
        elif action == "cancel" and self.agent and not self.agent.active:
            # Cancellation while RegisterAgent is in flight must never start Pair.
            self._pending.pop(("pair", path), None)
            self.pairing = None
            self._unexport()
            self._report("pair", path, ERRORS["AuthenticationCanceled"])
            done()
        elif action in METHODS:
            if action == "cancel" and self.agent:
                self.agent.dismiss()
            self._call(path, target, METHODS[action][1], callback=done,
                       timeout=60000 if action == "connect" else 20000)
        elif action == "forget":
            self._call(record.adapter, ADAPTER, "RemoveDevice", VAR("(o)", (path,)), done)
        elif self.global_power and action in ("power-on", "power-off"):
            self._power(action == "power-on", done)
        else:
            def apply(error):
                if self._closed or self._pending.get(key) is not token:
                    return
                current = self.manager.get_interface(path, target)
                if error or current is None or prop(current, "Address", "") != record.address:
                    done(error or GONE)
                    return
                self._call(path, PROPS, "Set", setting(*FLAGS[action]), done)

            if action == "discoverable-on":
                # Never expose a radio indefinitely if setting a timeout is denied.
                self._call(path, PROPS, "Set",
                           setting(ADAPTER, "DiscoverableTimeout", DISCOVERABLE_TIMEOUT), apply)
            else:
                apply("")

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._timer:
            GLib.source_remove(self._timer)
        for signal in self._signals:
            self.manager.disconnect(signal)
        if self.owner:
            # D-Bus preserves order for StartDiscovery and its matching stop,
            # including when the window closed before the reply arrived.
            scans = self.scanning | {p for a,p in self._pending if a == "scan"}
            for path in scans:
                if ("stop", path) not in self._pending:
                    self._call(path, ADAPTER, "StopDiscovery")
            if (self.pairing and ("cancel", self.pairing) not in self._pending
                    and (not self.agent or self.agent.active)):
                self._call(self.pairing, DEVICE, "CancelPairing")
        if self.agent:
            self._unexport()
        self._pending.clear()
        self.scanning.clear()
        self.pairing = self.bus = self.owner = self.manager = None
