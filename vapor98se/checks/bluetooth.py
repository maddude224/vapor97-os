"""Drive the Memphis sheet against a private mock BlueZ service. Needs GTK 4."""
import functools
import os
from pathlib import Path
import sys
from unittest.mock import Mock

if __name__ == "__main__":
    os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = "unix:path=/dev/null"
    os.environ["GTK_A11Y"] = "none"
    os.environ["GIO_USE_VFS"] = "local"
    os.environ["GDK_DEBUG"] = "no-portals"
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS","").startswith(
            ("unix:path=/tmp/dbus-", "unix:abstract=/tmp/dbus-")):
        if "--private" in sys.argv:
            raise SystemExit("Expected a temporary D-Bus session")
        os.execvp("dbus-run-session", ["dbus-run-session", "--", sys.executable, "-B",
                  str(Path(__file__).resolve()), "--private", *sys.argv[1:]])

import cairo
import bluetooth_bus as f
import bluetooth as ui
import bar_properties_face as menu


def exercise(w):
    def draw(name=None):
        image = cairo.ImageSurface(cairo.FORMAT_RGB24,404,448)
        ui.face.paint(w,cairo.Context(image))
        if name and "--screens" in sys.argv:
            image.write_to_png("Bluetooth"+name+".png")
        return {key:box for box,key in w.targets}

    def click(key):
        targets = draw()
        assert key in targets,(key,targets,w.dialog,w.error,w.busy)
        x,y,width,height = targets[key]
        x,y = x+width//2,y+height//2
        assert w.hit(x,y)==key
        w.press(None,1,x,y)
        w.release(None,1,x,y)

    def ready(predicate):
        f.wait_for(lambda: not w.busy and predicate(),"action completion")

    ready(lambda: w.adapter is not None)
    assert ui.status.tray(w.client)[0]=="off"
    entries = ui.status.menu(w.client)
    label = entries[0][1]
    assert menu.geometry(entries)[0] >= menu.font.width(label)+len(label)+42
    click("power-on")
    ready(lambda: w.adapter.powered)
    click(("tab",1))
    click("show")
    click("accept")
    ready(lambda: w.adapter.discoverable)
    draw("Adapter")
    click("hide")
    ready(lambda: not w.adapter.discoverable)
    click(("tab",0))
    click("add")
    ready(lambda: w.scanning and w.rows())
    assert w.timer
    click(("row",f.HEADSET))
    click("stop")
    ready(lambda: not w.scanning)
    assert not w.timer and w.selected==f.HEADSET
    click("scan")
    ready(lambda: w.scanning)
    click(("row",f.HEADSET))
    draw("Discovery")
    click("pair")
    click("dismiss-cancel")
    assert w.scanning and not w.busy and not w.device.paired
    click("pair")
    assert not w.trust_choice and w.connect_choice
    click("trust-choice")
    click("accept")
    f.wait_for(lambda: w.request is not None,"passkey prompt")
    assert not w.scanning and not w.timer and "009876" in w.question()[1]
    draw("Pair")
    click("accept")
    ready(lambda: w.device and w.device.connected and w.device.trusted)
    assert w.sound.call_count==1 and w.device.paired and not w.search
    assert ui.status.tray(w.client)==("connected","Bluetooth - Memphis Headphones (87%)")
    address = w.device.address
    name = "bluez_output."+address.replace(":","_")+".1"
    nodes = [{"id":41,"type":"PipeWire:Interface:Node",
              "info":{"props":{"media.class":"Audio/Sink","node.name":name}}}]
    assert ui.status.sink(nodes,address)==("41",name)
    assert ui.status.sink(nodes,"02:00:00:00:00:99") is None
    nodes[0]["info"]["props"]["media.class"] = "Audio/Source"
    assert ui.status.sink(nodes,address) is None
    draw("Connected")
    click("info")
    assert "audio" in draw("Properties")
    click("untrust")
    ready(lambda: not w.device.trusted)
    click("disconnect")
    ready(lambda: not w.device.connected)
    click("info")
    click("block")
    click("accept")
    ready(lambda: w.device.blocked)
    assert "connect" not in draw()
    click("info")
    click("unblock")
    ready(lambda: not w.device.blocked)
    click("forget")
    click("dismiss-cancel")
    assert w.device
    click("forget")
    click("accept")
    ready(lambda: not w.rows())
    w.open_page("--off")
    click("accept")
    ready(lambda: not w.adapter.powered)
    print("PASS GTK hardware, search, stop, pair, trust, battery, audio, disconnect, block and remove")


if __name__=="__main__":
    service = f.TestBluez()
    win = ui.Bluetooth(None,client_factory=functools.partial(
        ui.bt.Client,bus_type=f.Gio.BusType.SESSION,name=f.NAME))
    win.sound = Mock()
    win.is_active = lambda: True
    try:
        exercise(win)
    finally:
        win.shutdown()
        win.destroy()
        service.close()
