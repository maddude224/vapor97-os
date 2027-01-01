"""Offline pixel, status, navigation and confirmation checks. No live link changes."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import sys
from unittest.mock import Mock, patch

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bar_face
from bar_network import State
import bar_system
import network_face as face
import network_status as app


def check():
    state = State(True, "enp0s3", "Test Ethernet", "Ethernet", "192.0.2.20", "255.255.255.0",
                  "192.0.2.1", speed_mbps=1000, duration=201, rx_bytes=2475, tx_bytes=2808,
                  active_path="/org/freedesktop/NetworkManager/ActiveConnection/42")
    assert face.summary(state) == ("Connected at 1,000,000,000 bps", "Duration:  000:03:21",
                                   "Bytes received:  2,475", "Bytes sent:  2,808")
    assert "192.0.2.20" in dict(face.details(state)).values()
    assert face.summary(State())[0] == "Not connected"
    assert face.caption(state) == "Connected to Test Ethernet"
    assert (face.WIDTH, face.HEIGHT) == (327, 131)
    assert face.target("", 294, 10) == "help"
    assert face.target("", 168, 9) == "drag"
    assert face.target("", 314, 10) == "close"
    assert face.target("", 251, 100) == "details"
    assert face.target("confirm", 251, 68) == "no"
    assert face.target("", 251, 68) == "link"
    assert face.target("", 251, 52) == "ok"

    screens = [replace(state, sending=bool(i & 1), receiving=bool(i & 2)) for i in range(4)]
    assert [bar_face.network_icon(s) for s in screens+[State()]] == [
        "rnaapp_110", "rnaapp_111", "rnaapp_112", "rnaapp_113", "rasapi32_110"]
    for icon in (*bar_face.NETWORK_ICONS, "rasapi32_104-1", "rasapi32_104-0"):
        surface = bar_face._glyph(icon)
        size = 32 if icon.endswith("-0") else 16
        assert (surface.get_width(), surface.get_height()) == (size, size)
    assert bar_face.app_icon(bar_system.NETWORK_ID) == "rasapi32_104-1"
    assert bar_face._glyph("network") is bar_face._glyph("rnaapp_110")
    with patch.object(bar_system, "spawn") as spawn:
        bar_system.launch("network-status")
        spawn.assert_called_once_with([sys.executable, "-B", str(bar_system.HERE / "network_status.py")])

    for page in ("", "confirm", "help", "busy", "Connection changed."):
        for sample in (state, State(), replace(state, name="Test"*100, duration=86400*100)):
            for expanded in (False, True):
                img = cairo.ImageSurface(cairo.FORMAT_RGB24, 327, face.EXPANDED if expanded else 131)
                face.draw(cairo.Context(img), sample, expanded=expanded, page=page)
    win = SimpleNamespace(state=state, page="", paper=Mock(), worker=Mock())
    win.message = lambda text="": app.Status.message(win, text)
    app.Status.action(win, "link")
    assert win.page == "confirm" and win.focused == "no"
    app.Status.action(win, "no")
    assert not win.page and not win.confirming
    win.worker.submit.assert_not_called()
    monitor = Mock()
    with patch.object(app.Gio, "bus_get_sync") as bus:
        monitor.sample.return_value = State()
        assert app.disconnect(monitor, state.active_path) == "Connection changed."
        bus.assert_not_called()
        monitor.sample.return_value = state
        assert app.disconnect(monitor, state.active_path) == ""
        args = bus.return_value.call_sync.call_args.args
        assert args[3] == "DeactivateConnection" and args[4].unpack() == (state.active_path,)
    print("PASS native tray states, compact and expanded status, launcher and mocked confirmation")


if __name__ == "__main__":
    check()
