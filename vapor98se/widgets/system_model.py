"""Read Linux System Properties. Only set_profile changes a system preference."""
from dataclasses import dataclass
import getpass
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import time

SYS = Path("/sys")
PROC = Path("/proc")
PROFILE_NAMES = ("performance", "balanced", "power-saver")
PCI_SLOT = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")

Rows = tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Device:
    name: str
    category: str
    connection: str
    driver: str
    path: str
    status: str
    details: Rows
    drivers: Rows
    resources: Rows


@dataclass(frozen=True)
class Performance:
    memory: str
    resources: str
    filesystem: str
    virtual_memory: str
    network: str
    disk: str
    cpu: str
    uptime: str
    storage: Rows
    graphics: Rows
    swap: Rows


@dataclass(frozen=True)
class Snapshot:
    os_name: str
    version: str
    kernel: str
    machine: str
    cpu: str
    memory: str
    user: str
    hostname: str
    architecture: str
    profile: str
    profile_backend: str
    profiles: tuple[str, ...]
    profile_details: dict[str, Rows]
    devices: tuple[Device, ...]
    performance: Performance


def _read(path):
    # Hotplug and permissions can change while a property page is open.
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _number(text, base=10):
    try:
        return int(text, base)
    except ValueError:
        return 0


def _rows(*pairs):
    return tuple((k, str(v)) for k, v in pairs if v != "" and v is not None)


def _run(*argv):
    result = subprocess.run(argv, text=True, errors="replace", capture_output=True, timeout=3,
                            env={**os.environ, "LC_ALL": "C", "NO_COLOR": "1"})
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"{argv[0]} failed.")
    return result.stdout.strip()


def _optional(*argv):
    try:
        return _run(*argv)
    except (OSError, subprocess.SubprocessError, RuntimeError):
        return ""


def power_profiles():
    """Only expose selections that the local Power Profiles Daemon advertises."""
    active, entries, key = "", {}, ""
    for row in _optional("powerprofilesctl", "list").splitlines():
        line = row.strip()
        name = line.lstrip("* ").removesuffix(":")
        if name in PROFILE_NAMES and line.endswith(":"):
            key = name
            entries[key] = []
            if line.startswith("*"):
                active = key
        elif key and ":" in line:
            field, value = line.split(":", 1)
            if value.strip():
                entries[key].append((field.strip(), value.strip()))
    if not active and entries:
        active = _optional("powerprofilesctl", "get")
    if active not in entries:
        return "", {}
    return active, {k: tuple(v) for k, v in entries.items()}


def set_profile(name):
    """Called only on Apply or OK. Never write CPU, device or firmware controls."""
    previous, available = power_profiles()
    if name not in PROFILE_NAMES or name not in available:
        raise ValueError("This power profile is unavailable. Refresh the list and try again.")
    if previous == name:
        return
    try:
        _run("powerprofilesctl", "set", name)
        if _run("powerprofilesctl", "get") != name:
            raise RuntimeError("Power Profiles Daemon did not activate the selected profile.")
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Could not reach Power Profiles Daemon.") from exc


def _pci_info():
    # Human names from the local PCI ID database, never a network lookup.
    result = {}
    for record in _optional("lspci", "-D", "-vmm").split("\n\n"):
        fields = dict(row.split(":\t", 1) for row in record.splitlines() if ":\t" in row)
        if "Slot" in fields:
            result[fields["Slot"]] = fields
    return result


def _bus(path):
    for part in reversed(path.resolve().parts):
        if part.startswith("usb") and part[3:].isdigit():
            return "USB bus " + part[3:]
        if part.startswith("serio"):
            return "PS/2 controller"
        if PCI_SLOT.fullmatch(part):
            return "PCI bus " + part.split(":")[1]
        if part == "virtual":
            return "Virtual devices"
    return "System board"


def _driver(path):
    # A keyboard's driver may be attached to its parent USB interface or PS/2 port.
    dev = path.resolve()
    for node in (dev, *dev.parents):
        if node == SYS or node == SYS / "devices":
            break
        link = node / "driver"
        if link.is_symlink():
            module = link / "module"
            name = link.resolve().name
            return name, _rows(("Driver", name), ("Module", module.resolve().name if module.is_symlink() else ""),
                               ("Version", _read(module/"version")), ("Kernel", platform.release()))
        if PCI_SLOT.fullmatch(node.name):
            break  # Don't attribute the upstream PCI bridge's driver to a child.
    return "", (("Kernel", platform.release()),)


def _resources(node):
    irq = _read(node/"irq")
    rows = [("IRQ", irq)] if irq.isdigit() and int(irq) else []
    for line in _read(node/"resource").splitlines():
        if len(line.split()) != 3:
            continue
        start, end, flags = (_number(word, 16) for word in line.split())
        if start and end >= start and flags & 0x300:
            rows.append(("I/O range" if flags & 0x100 else "Memory range", f"{start:04X} - {end:04X}"))
    return tuple(rows)


def _device(node, category, name, details=(), resources=(), status="Detected by Linux"):
    driver, drivers = _driver(node)
    return Device(name, category, _bus(node), driver, str(node), status,
                  details, drivers, resources)


def _pci_devices():
    labels = _pci_info()
    for dev in (SYS/"bus/pci/devices").glob("*"):
        props = labels.get(dev.name, {})
        code = _number(_read(dev/"class"), 16)
        category = {
            1: "Hard disk controllers", 2: "Network adapters", 3: "Display adapters",
            4: "Sound, video and game controllers", 7: "Ports (COM & LPT)",
        }.get(code >> 16, "System devices")
        if code >> 8 == 0x0c03:
            category = "Universal Serial Bus controllers"
        ids = ":".join(_read(dev/key).removeprefix("0x") for key in ("vendor", "device"))
        name = props.get("Device") or f"{props.get('Class','PCI device')} ({ids})"
        interfaces = ", ".join(sorted(p.name for p in (dev/"net").glob("*")))
        details = _rows(("Manufacturer", props.get("Vendor")), ("Type", props.get("Class")),
                        ("Location", dev.name), ("PCI ID", ids), ("Interface", interfaces))
        yield _device(dev, category, name, details, _resources(dev))


def _other_devices():
    for dev in (SYS/"class/block").glob("*"):
        if (dev/"partition").exists() or not (dev/"device").exists():
            continue
        model = _read(dev/"device/model")
        size = _number(_read(dev/"size")) * 512
        category = "CDROM" if dev.name.startswith("sr") else "Disk drives"
        name = f"{model} ({dev.name})" if model else dev.name
        yield _device(dev, category, name, _rows(("Device", "/dev/"+dev.name),
                      ("Manufacturer", _read(dev/"device/vendor")), ("Model", model),
                      ("Capacity", _gib(size) if size else "")))
    for dev in (SYS/"class/drm").glob("card*-*"):
        if _read(dev/"status") != "connected":
            continue
        name = dev.name.partition("-")[2]
        modes = _read(dev/"modes").splitlines()
        yield _device(dev, "Monitors", name, _rows(("Connector", name),
                      ("Preferred mode", modes[0] if modes else "")), status="Connected")
    for dev in (SYS/"class/input").glob("input[0-9]*"):
        name = _read(dev/"name")
        if not name:
            continue
        lower = name.lower()
        if any(w in lower for w in ("mouse", "touchpad", "tablet", "trackpoint")):
            category = "Mouse"
        elif "keyboard" in lower:
            category = "Keyboard"
        elif "joystick" in lower or "gamepad" in lower:
            category = "Sound, video and game controllers"
        else:
            category = "Human Interface Devices"
        yield _device(dev, category, name, _rows(("Input device", dev.name), ("Port", _read(dev/"phys"))))
    for dev in (SYS/"bus/usb/devices").glob("[0-9]*-*"):
        if ":" in dev.name:  # Skip separate USB interfaces.
            continue
        vendor, product = _read(dev/"idVendor"), _read(dev/"idProduct")
        if vendor and product:
            ids = vendor + ":" + product
            name = _read(dev/"product") or "USB device " + ids
            yield _device(dev, "Universal Serial Bus controllers", name,
                          _rows(("Manufacturer", _read(dev/"manufacturer")), ("USB ID", ids),
                                ("Port", dev.name), ("USB version", _read(dev/"version"))))


def devices():
    found = []
    for source in (_pci_devices, _other_devices):
        try:
            found.extend(source())
        except OSError:
            continue
    return tuple(sorted(found, key=lambda d: (d.category, d.name.casefold(), d.path)))


def _gib(amount):
    return f"{amount/(1 << 30):.1f} GiB"


def _disk():
    fs, device = "Unknown", ""
    for row in _read(PROC/"self/mounts").splitlines():
        parts = row.split()
        if len(parts) >= 3 and parts[1] == "/":
            device, fs = parts[0], parts[2]
            if not device.startswith("/dev/"):
                device = ""  # Don't expose remote mount URLs.
            break
    rows = _rows(("File system", fs), ("Device", device))
    try:
        usage = shutil.disk_usage("/")
    except OSError:
        return fs, "Unknown", rows
    return fs, _gib(usage.free)+" free", rows + _rows(
        ("Capacity", _gib(usage.total)), ("Used", _gib(usage.used)), ("Free", _gib(usage.free)))


def _network():
    names = sorted(d.name for d in (SYS/"class/net").glob("*") if d.name != "lo"
                   and _read(d/"operstate") == "up")
    if not names:
        return "Disconnected"
    return names[0]+" connected" if len(names) == 1 else f"{len(names)} active interfaces"


_last_cpu = (0, 0)


def _cpu():
    # The first reading is the average since boot. Subsequent readings are
    # deltas. Exclude guest and guest_nice, already counted in user and nice.
    global _last_cpu
    words = _read(PROC/"stat").partition("\n")[0].split()
    if len(words) < 5 or words[0] != "cpu":
        return "Unknown"
    values = [_number(word) for word in words[1:9]]
    total, idle = sum(values), sum(values[3:5])
    past, past_idle = _last_cpu
    if total <= past:
        past = past_idle = 0
    _last_cpu = total, idle
    percent = 100*(1-(idle-past_idle)/max(1,total-past))
    return f"{max(0,min(100,percent)):.0f}% in use"


def _uptime():
    try:
        minutes = int(float(_read(PROC/"uptime").partition(" ")[0])) // 60
        return f"{minutes//1440}d {minutes//60%24:02}:{minutes%60:02}"
    except (ValueError, OverflowError):
        return "Unknown"


_graphics_at, _graphics_rows = 0., ()


def _graphics():
    global _graphics_at, _graphics_rows
    now = time.monotonic()
    if _graphics_at and now - _graphics_at < 5:
        return _graphics_rows
    rows = []
    try:
        for screen in json.loads(_optional("hyprctl", "-j", "monitors")):
            rows.extend(_rows(("Display", screen["name"]), ("Adapter", screen.get("description")),
                              ("Resolution", f"{screen['width']} x {screen['height']}"),
                              ("Refresh rate", f"{screen['refreshRate']:.2f} Hz"),
                              ("Pixel format", screen.get("currentFormat"))))
    except (ValueError, KeyError, TypeError, AttributeError):
        rows = []
    _graphics_at, _graphics_rows = now, tuple(rows) or (("Display", "Unavailable"),)
    return _graphics_rows


def performance():
    # procfs publishes memory in KiB. Available includes reclaimable cache.
    info = {}
    for row in _read(PROC/"meminfo").splitlines():
        key, _, value = row.partition(":")
        info[key] = _number(value.strip().partition(" ")[0])
    total = info.get("MemTotal", 0)
    available = info.get("MemAvailable", info.get("MemFree", 0))
    swap, free = info.get("SwapTotal", 0), info.get("SwapFree", 0)
    sizes = _rows(("Total swap", f"{swap//1024} MB"), ("Used", f"{(swap-free)//1024} MB"),
                  ("Free", f"{free//1024} MB"), ("Swappiness", _read(PROC/"sys/vm/swappiness")))
    for row in _read(PROC/"swaps").splitlines()[1:]:
        cols = row.split()
        if len(cols) >= 4:
            sizes += (("Swap area", f"{cols[0]} ({_number(cols[2])//1024} MB)"),)
    fs, disk, storage = _disk()
    return Performance(f"{total//1024} MB RAM" if total else "Unknown",
                       f"{available*100//total}% free" if total else "Unknown", fs,
                       f"{swap//1024} MB swap" if swap else "Disabled", _network(), disk,
                       _cpu(), _uptime(), storage, _graphics(), sizes)


def load():
    """Refresh the device tree and system details without elevation."""
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        release = {}
    name = release.get("NAME", "Linux")
    version = release.get("VERSION_ID") or release.get("BUILD_ID") or "Rolling release"
    cpu = platform.machine()
    for line in _read(PROC/"cpuinfo").splitlines():
        k, _, v = line.partition(":")
        if k.strip() in ("model name", "Hardware") and v.strip():
            cpu = " ".join(v.split())
            break
    machine = _read(SYS/"class/dmi/id/product_name")
    if not machine or machine.casefold() in ("system product name", "to be filled by o.e.m.", "default string"):
        machine = _read(SYS/"class/dmi/id/board_name") or platform.machine()
    perf = performance()
    profile, details = power_profiles()
    return Snapshot(name, version, "Linux " + platform.release(), machine, cpu, perf.memory,
                    getpass.getuser(), socket.gethostname(), platform.machine(), profile,
                    "Power Profiles Daemon" if details else "Unavailable", tuple(details), details,
                    devices(), perf)
