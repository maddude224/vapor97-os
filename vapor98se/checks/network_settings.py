"""Offline rendering and simulated NetworkManager operations. No access to a real network."""
from dataclasses import replace
from pathlib import Path
import sys
from unittest.mock import Mock, patch

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import network_settings as app
import network_settings_face as ui
import network_settings_model as model


class Window:
    for method in ("description", "disabled", "device", "wireless", "profile", "point", "select", "list_data",
                   "dialog", "target", "loaded", "action", "confirm", "accept", "position", "key"):
        locals()[method] = getattr(app.NetworkSettings, method)

    def __init__(self):
        self.state = model.Snapshot()
        self.items = self.points = self.lines = ()
        self.pressed = None
        self.message = self.password = self.modal = ""
        self.tab = self.top = self.selected = self.index = self.offset = 0
        self.busy = self.automatic = False
        self.focused = "list"
        self.profiles = {}
        self.paper = self.network = self.start = self.applied = Mock()

    def is_active(self):
        return True


def render(w):
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, ui.WIDTH, ui.HEIGHT)
    ui.draw(cairo.Context(surface), w)
    return bytes(surface.get_data())


def check():
    w = Window()
    render(w)
    wired = model.Profile("/settings/1", "test", "Wired connection 1", True, "auto")
    eth = model.Device("/device/1", "enp0s3", "Ethernet", "Connected", (wired,),
                       "/active/1", wired.path, address="192.0.2.10", speed=1000)
    wifi = model.Device("/device/2", "wlan0", "Wi-Fi", "Disconnected")
    snap = model.Snapshot((eth, wifi), eth.active, True, True, ("yes", "yes", "auth", "no"), "station")
    w.loaded((w.network, snap))
    assert w.device == eth and w.profile == wired and w.wireless == wifi
    assert w.disabled("connect") and not w.disabled("disconnect")
    assert w.target(122, 40) == "tab1" and w.target(185, 40) == "tab2"
    assert w.target(290, 220) == "properties" and w.target(33, 106) == "item1"
    states = set()
    for tab in (1, 2, 0):
        w.action(f"tab{tab}")
        states.add(render(w))
    assert len(states) == 3
    w.action("properties")
    assert w.automatic and w.modal == "properties"
    render(w)
    w.action("auto")
    assert not w.automatic
    w.action("back")
    w.start.assert_not_called()
    w.action("disconnect")
    assert w.modal == "confirm" and w.focused == "back"
    render(w)
    w.action("back")
    w.start.assert_not_called()
    w.action("profile")
    render(w)
    w.action("accept")
    assert w.profile == wired
    ap = model.AccessPoint("/ap/1", b"Test", "WPA2", 65)
    w.points = (ap,) * 9
    w.dialog("wifi", focus="list")
    w.select(8)
    assert w.offset == 3
    render(w)
    w.action("accept")
    render(w)
    assert w.modal == "join" and w.disabled("accept")
    w.password = "fixture-only"
    assert not w.disabled("accept")
    w.action("back")
    assert not w.password
    w.start.assert_not_called()
    assert model.security({"WpaFlags": 0, "RsnFlags": 0x100, "Flags": 1}) == "WPA2"
    assert model.security({"WpaFlags": 0, "RsnFlags": 0x400, "Flags": 1}) == "WPA3"
    assert model.security({"WpaFlags": 0, "RsnFlags": 0, "Flags": 0}) == "Open"
    net = model.Network.__new__(model.Network)
    net.device = Mock(return_value=wifi)
    net.point = Mock(return_value=ap)
    net.call = Mock()
    net.apply("join", wifi, point=ap, password="fixture-only")
    args = net.call.call_args.args
    assert args[2] == "AddAndActivateConnection2"
    settings, device, access, options = args[3].unpack()
    assert not settings["connection"]["autoconnect"] and options["persist"] == "volatile"
    assert settings["802-11-wireless-security"]["psk-flags"] == 2
    assert device == wifi.path and access == ap.path
    net.call.reset_mock()
    net.device.return_value = replace(eth, active="/active/2")
    try:
        net.apply("disconnect", eth)
    except model.Changed:
        pass
    else:
        raise AssertionError("A stale confirmation was accepted")
    net.call.assert_not_called()
    net.device.return_value = eth
    with patch.object(model.subprocess, "run") as run:
        net.apply("automatic", eth, profile=wired, automatic=False)
        assert run.call_args.args[0][-3:] == ["test", "connection.autoconnect", "no"]
    print("PASS Network sheet, tabs, profiles, cancel, stale adapter guard and simulated Wi-Fi")


if __name__ == "__main__":
    check()
