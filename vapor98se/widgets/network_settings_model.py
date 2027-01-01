"""NetworkManager operations for the Memphis Network sheet, run off the GTK thread."""
from dataclasses import dataclass
import os
import pwd
import socket
import subprocess
import time

from gi.repository import Gio, GLib

NM = "org.freedesktop.NetworkManager"
ROOT = "/org/freedesktop/NetworkManager"
DEVICE = NM + ".Device"
WIRELESS = DEVICE + ".Wireless"
PROPERTIES = "org.freedesktop.DBus.Properties"
SETTINGS = NM + ".Settings.Connection"
VAR = GLib.Variant


class Changed(Exception):
    """The object selected in the UI no longer represents the same connection."""


@dataclass(frozen=True)
class Profile:
    path: str
    uuid: str
    name: str
    automatic: bool
    method: str
    temporary: bool = False


@dataclass(frozen=True)
class Device:
    path: str
    name: str
    kind: str
    state: str
    profiles: tuple = ()
    active: str = ""
    profile: str = ""
    mac: str = ""
    address: str = ""
    gateway: str = ""
    dns: str = ""
    speed: int = 0


@dataclass(frozen=True)
class AccessPoint:
    path: str
    ssid: bytes
    security: str
    strength: int

    @property
    def name(self):
        return self.ssid.decode("utf-8", "replace")


@dataclass(frozen=True)
class Snapshot:
    devices: tuple = ()
    primary: str = ""
    wireless: bool = False
    hardware: bool = False
    permissions: tuple = ()
    hostname: str = ""


def security(values):
    # NM80211ApSecurityFlags. Prefer SAE on WPA3 transition networks.
    flags = values["WpaFlags"] | values["RsnFlags"]
    if flags & 0x400:
        return "WPA3"
    if flags & 0x100:
        return "WPA2" if values["RsnFlags"] & 0x100 else "WPA"
    if not flags and not values["Flags"] & 1:
        return "Open"
    return "Other"


def valid_key(mode, password):
    if mode == "Open":
        return not password
    if mode == "WPA3":
        return 1 <= len(password.encode("utf-8")) <= 63
    if mode in ("WPA", "WPA2"):
        return (password.isascii() and 8 <= len(password) <= 63) or (
            len(password) == 64 and all(c in "0123456789abcdefABCDEF" for c in password))
    return False


def temporary_settings(point=None, password=""):
    """Use a per-user, non-autoconnecting, volatile profile for a new link."""
    user = pwd.getpwuid(os.getuid()).pw_name
    kind = "802-11-wireless" if point else "802-3-ethernet"
    settings = {"connection": {
        "id": VAR("s", point.name if point else "Wired connection"),
        "type": VAR("s", kind), "autoconnect": VAR("b", False),
        "permissions": VAR("as", [f"user:{user}:"]),
    }}
    if point:
        if not valid_key(point.security, password):
            raise Changed()
        settings[kind] = {"ssid": VAR("ay", point.ssid), "mode": VAR("s", "infrastructure")}
        if password:
            settings["802-11-wireless-security"] = {
                "key-mgmt": VAR("s", "sae" if point.security == "WPA3" else "wpa-psk"),
                "psk": VAR("s", password), "psk-flags": VAR("u", 2),
            }
    return settings


class Network:
    """Bind each operation to the same NetworkManager service that listed the devices."""
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self.owner = self.bus.call_sync(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
            "GetNameOwner", VAR("(s)", (NM,)), None, Gio.DBusCallFlags.NO_AUTO_START,
            1000, None).unpack()[0]

    def call(self, path, interface, method, params=None, timeout=1500):
        return self.bus.call_sync(self.owner, path, interface, method, params, None,
                                  Gio.DBusCallFlags.NO_AUTO_START, timeout, None).unpack()

    def get(self, path, interface, key):
        return self.call(path, PROPERTIES, "Get", VAR("(ss)", (interface, key)))[0]

    def fields(self, path, interface):
        return self.call(path, PROPERTIES, "GetAll", VAR("(s)", (interface,)))[0]

    def profile(self, path):
        # GetSettings excludes secrets. Never request GetSecrets.
        data = self.call(path, SETTINGS, "GetSettings")[0]
        c = data["connection"]
        return Profile(path, c["uuid"], c["id"], c.get("autoconnect", True),
                       data.get("ipv4", {}).get("method", ""), bool(self.get(path, SETTINGS, "Flags") & 4))

    def device(self, path):
        data = self.fields(path, DEVICE)
        kind = {1: "Ethernet", 2: "Wi-Fi"}.get(data["DeviceType"])
        if not kind:
            return None
        state = data["State"]
        status = {10: "Unmanaged", 20: "Unavailable", 30: "Disconnected",
                  100: "Connected", 110: "Disconnecting", 120: "Connection failed"}.get(state, "Connecting")
        active = data["ActiveConnection"]
        current = self.get(active, NM + ".Connection.Active", "Connection") if active != "/" else ""
        profiles = []
        for entry in dict.fromkeys([current, *data["AvailableConnections"]]):
            if entry and entry != "/":
                try:
                    profiles.append(self.profile(entry))
                except GLib.Error:
                    continue
        ip = self.fields(data["Ip4Config"], NM + ".IP4Config") if data["Ip4Config"] != "/" else {}
        addresses = ip.get("AddressData", ())
        speed = (self.get(path, DEVICE + ".Wired", "Speed") if kind == "Ethernet" else
                 self.get(path, WIRELESS, "Bitrate") // 1000)
        return Device(path, data["Interface"], kind, status, tuple(profiles),
                      active if active != "/" else "", current, data.get("HwAddress", ""),
                      addresses[0]["address"] if addresses else "", ip.get("Gateway", ""),
                      ", ".join(n["address"] for n in ip.get("NameserverData", ()) if "address" in n),
                      speed)

    def snapshot(self):
        info = self.fields(ROOT, NM)
        devices = []
        for path in info["Devices"]:
            try:
                device = self.device(path)
            except GLib.Error:
                continue
            if device:
                devices.append(device)
        try:
            rights = self.call(ROOT, NM, "GetPermissions")[0]
        except GLib.Error:
            rights = {}
        permissions = tuple(rights.get(NM + "." + key, "") for key in
                            ("network-control", "settings.modify.own", "settings.modify.system", "enable-disable-wifi"))
        return Snapshot(tuple(devices), info["PrimaryConnection"], info["WirelessEnabled"],
                        info["WirelessHardwareEnabled"], permissions, socket.gethostname())

    def point(self, path):
        fields = self.fields(path, NM + ".AccessPoint")
        return AccessPoint(path, bytes(fields["Ssid"]), security(fields), fields["Strength"])

    def networks(self, device, rescan=False):
        if rescan:
            before = self.get(device.path, WIRELESS, "LastScan")
            self.call(device.path, WIRELESS, "RequestScan", VAR("(a{sv})", ({},)))
            for _ in range(15):
                time.sleep(.2)
                if self.get(device.path, WIRELESS, "LastScan") != before:
                    break
        points = {}
        for path in self.get(device.path, WIRELESS, "AccessPoints"):
            try:
                ap = self.point(path)
            except GLib.Error:
                continue
            key = ap.ssid, ap.security
            if ap.ssid and (key not in points or points[key].strength < ap.strength):
                points[key] = ap
        return tuple(sorted(points.values(), key=lambda p: (-p.strength, p.name)))

    def apply(self, action, device, *, profile=None, point=None, password="", automatic=None):
        """Called only after the user accepts the associated properties or confirmation dialog."""
        if action in ("enable", "disable"):
            self.call(ROOT, PROPERTIES, "Set",
                      VAR("(ssv)", (NM, "WirelessEnabled", VAR("b", action == "enable"))), 10000)
            return
        fresh = self.device(device.path)
        if (not fresh or fresh.name != device.name or fresh.active != device.active
                or (profile and profile not in fresh.profiles)):
            raise Changed()
        if action == "automatic" and profile and not profile.temporary and isinstance(automatic, bool):
            subprocess.run(["nmcli", "--wait", "8", "connection", "modify", "uuid", profile.uuid,
                            "connection.autoconnect", "yes" if automatic else "no"], check=True,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=10)
        elif action == "disconnect" and fresh.active:
            self.call(ROOT, NM, "DeactivateConnection", VAR("(o)", (fresh.active,)), 10000)
        elif action == "connect" and profile:
            self.call(ROOT, NM, "ActivateConnection", VAR("(ooo)", (profile.path, fresh.path, "/")), 10000)
        elif (action == "join" and point) or (action == "wired" and fresh.kind == "Ethernet"):
            if point:
                ap = self.point(point.path)
                if fresh.kind != "Wi-Fi" or (ap.ssid, ap.security) != (point.ssid, point.security):
                    raise Changed()
            settings = temporary_settings(point, password)
            options = {"persist": VAR("s", "volatile")}
            self.call(ROOT, NM, "AddAndActivateConnection2", VAR("(a{sa{sv}}ooa{sv})",
                      (settings, fresh.path, point.path if point else "/", options)), 10000)
        else:
            raise Changed()
