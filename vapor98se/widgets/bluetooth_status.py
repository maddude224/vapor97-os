"""Shared tray states and PipeWire routing after an explicit Bluetooth connection."""
import json
from pathlib import Path
import re
import subprocess


def tray(client):
    radios = list(client.adapters.values())
    if not radios:
        return "absent", "Bluetooth - No adapter found"
    if not any(a.powered for a in radios):
        return "off","Bluetooth is turned off"
    connected = [d for d in client.devices.values() if d.connected]
    if any(a.discovering for a in radios):
        return "scanning","Bluetooth - Searching for devices"
    if not connected:
        return "on","Bluetooth Devices"
    names = []
    for d in connected:
        names.append(d.name + (f" ({d.battery}%)" if d.battery is not None else ""))
    return "connected","Bluetooth - " + ", ".join(names)


def menu(client):
    on = any(a.powered for a in client.adapters.values())
    rows = [("default","Bluetooth Devices","bluetooth"),
            ("","Add a Device...","bluetooth-add" if on else None),
            None, ("","Adapter Settings...","bluetooth-adapter")]
    if client.adapters:
        rows += [("", "Turn Bluetooth Off" if on else "Turn Bluetooth On",
                  "bluetooth-off" if on else "bluetooth-on")]
    return rows


def sink(nodes,address):
    # Do not select a similarly named headset or any virtual effects output.
    if not re.fullmatch(r"(?:[A-Fa-f0-9]{2}:){5}[A-Fa-f0-9]{2}", address):
        return None
    for node in nodes:
        props = (node.get("info") or {}).get("props",{})
        name = props.get("node.name","")
        if (node.get("type")!="PipeWire:Interface:Node" or props.get("media.class")!="Audio/Sink"
                or not name.startswith("bluez_output.") or type(node.get("id")) is not int):
            continue
        mac = props.get("api.bluez5.address","") or name.split(".")[1].replace("_",":")
        if mac.casefold()==address.casefold():
            return str(node["id"]),name
    return None


def route(address,stop):
    """Run off the GTK thread, waiting briefly for the newly connected sink."""
    helper = Path("/usr/share/omarchy/bin/omarchy-audio-output-set-default")
    if not helper.is_file():
        return
    for _ in range(8):
        if stop.wait(.55):
            return
        try:
            nodes = subprocess.check_output(["pw-dump"],timeout=2,stderr=subprocess.DEVNULL)
            selected = sink(json.loads(nodes),address)
            if selected and not stop.is_set():
                subprocess.run([str(helper),*selected],timeout=8,check=True)
                return
        except (OSError,ValueError,subprocess.SubprocessError):
            return
