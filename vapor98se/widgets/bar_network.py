"""Read-only connection snapshots for the tray and Connection Status worker."""
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path
from socket import AF_INET, AF_INET6
import json
import re
import subprocess
import sys
import time


@dataclass(frozen=True)
class State:
    connected: bool = False
    interface: str = ""
    name: str = ""
    kind: str = "Network"
    address: str = ""
    netmask: str = ""
    gateway: str = ""
    mac: str = ""
    speed_mbps: int = 0
    duration: int = 0
    rx_bytes: int = 0
    tx_bytes: int = 0
    rx_packets: int = 0
    tx_packets: int = 0
    receiving: bool = False
    sending: bool = False
    active_path: str = ""


def _primary():
    """Read only the active profile's public properties. Never activate NM."""
    try:
        from gi.repository import Gio, GLib
    except ImportError:
        return None
    service = "org.freedesktop.NetworkManager"
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)

        def get(path, interface, key):
            return bus.call_sync(
                service, path, "org.freedesktop.DBus.Properties", "Get",
                GLib.Variant("(ss)", (service + interface, key)), None,
                Gio.DBusCallFlags.NO_AUTO_START, 250, None).unpack()[0]

        path = get("/org/freedesktop/NetworkManager", "", "PrimaryConnection")
        if path != "/":
            active = ".Connection.Active"
            devices = get(path, active, "Devices")
            if devices:
                interface = get(devices[0], ".Device", "IpInterface")
                return interface, get(path, active, "Id"), get(path, active, "Type"), path
    except (OSError, GLib.Error):
        pass  # NetworkManager unavailable or connection changed mid-sample.


def _routes():
    """Lowest metric usable default gateway per (interface, address family)."""
    result = {}
    for family, filename in ((AF_INET, "route"), (AF_INET6, "ipv6_route")):
        try:
            lines = (Path("/proc/net") / filename).read_text(errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            fields = line.split()
            try:
                if family == AF_INET:
                    if fields[1] != "00000000" or fields[7] != "00000000":
                        continue
                    iface, metric, flags = fields[0], int(fields[6]), int(fields[3], 16)
                    gateway = ip_address(int(fields[2], 16).to_bytes(4, sys.byteorder))
                else:
                    if int(fields[0] + fields[1], 16) != 0:
                        continue
                    iface, metric, flags = fields[9], int(fields[5], 16), int(fields[8], 16)
                    gateway = ip_address(bytes.fromhex(fields[4]))
            except (IndexError, ValueError, OverflowError):
                continue
            key = iface, family
            if flags & 1 and not flags & 0x200 and (key not in result or metric < result[key][0]):
                result[key] = (metric, "" if gateway.is_unspecified else str(gateway))
    return result


def _activation(interface, now):
    """Recover an already-active link's start time if the current boot log is readable."""
    try:
        line = subprocess.check_output([
            "journalctl", "-q", "-b", "-u", "NetworkManager.service", "-n", "1",
            "--no-pager", "--grep", rf"device \({re.escape(interface)}\): Activation: successful",
            "-o", "json", "--output-fields=__MONOTONIC_TIMESTAMP",
        ], timeout=0.5, stderr=subprocess.DEVNULL)
        started = int(json.loads(line)["__MONOTONIC_TIMESTAMP"]) / 1_000_000
        if 0 < started <= now:
            return started
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        pass
    return now


def _kind(iface, profile_type):
    if profile_type in ("vpn", "wireguard", "tun") or iface.startswith(("tun", "tap", "wg")):
        return "VPN"
    if profile_type == "802-11-wireless" or iface.startswith("wl"):
        return "Wi-Fi"
    if profile_type == "802-3-ethernet" or iface.startswith(("en", "eth")):
        return "Ethernet"
    return "Network"


class Monitor:
    """One instance per worker. Interface totals come directly from the kernel."""
    def __init__(self, backend=None):
        if backend is None:
            import psutil as backend
        self.net = backend
        self.previous = None
        self.profile = self.topology = None
        self.refresh = 0
        self.started = 0

    def sample(self):
        now = time.monotonic()
        try:
            stats = self.net.net_if_stats()
            addresses = self.net.net_if_addrs()
            counters = self.net.net_io_counters(pernic=True, nowrap=False)
        except OSError:
            self.previous = State()
            return self.previous

        routes = _routes()
        links = {}
        for iface, entries in addresses.items():
            if iface not in counters or iface not in stats or not stats[iface].isup:
                continue
            for entry in entries:
                if entry.family not in (AF_INET, AF_INET6):
                    continue
                try:
                    ip = ip_address(entry.address.split("%")[0])
                except ValueError:
                    continue
                if not (ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast):
                    links.setdefault((iface, entry.family), entry)

        topology = routes, links
        old_profile = self.profile
        if topology != self.topology or now >= self.refresh:
            self.profile = _primary() if links else None
            self.topology, self.refresh = topology, now + 5
        primary, name, profile_type, active_path = self.profile or ("", "", "", "")
        choices = []
        for key in links:
            iface, family = key
            routed = key in routes
            if not routed and iface != primary and _kind(iface, "") == "Network":
                continue  # Ignore internal bridges and container-only networks.
            metric = routes[key][0] if routed else 0
            choices.append((not routed, iface != primary, family != AF_INET, metric, key))
        if not choices:
            self.previous = State()
            return self.previous
        key = min(choices)[-1]
        iface, _ = key
        if iface != primary:
            name, profile_type, active_path = "", "", ""
        entry, counts, prev = links[key], counters[iface], self.previous
        mac = next((a.address for a in addresses[iface] if a.family == self.net.AF_LINK), "")
        same = (prev is not None and prev.interface == iface and prev.address == entry.address
                and counts.bytes_recv >= prev.rx_bytes and counts.bytes_sent >= prev.tx_bytes
                and not (iface == primary and old_profile and old_profile[-1] != self.profile[-1]))
        if not same:
            self.started = _activation(iface, now) if prev is None and iface == primary else now
        self.previous = State(
            connected=True, interface=iface, name=name or iface, kind=_kind(iface, profile_type),
            active_path=active_path,
            address=entry.address, netmask=entry.netmask or "", gateway=routes.get(key, (0, ""))[1],
            mac=mac, speed_mbps=max(0, stats[iface].speed), duration=int(now - self.started),
            rx_bytes=counts.bytes_recv, tx_bytes=counts.bytes_sent,
            rx_packets=counts.packets_recv, tx_packets=counts.packets_sent,
            receiving=same and counts.bytes_recv > prev.rx_bytes,
            sending=same and counts.bytes_sent > prev.tx_bytes)
        return self.previous
