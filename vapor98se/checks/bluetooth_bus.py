"""Exercise the real Bluetooth client on a disposable D-Bus session.

Run python3 -B checks/bluetooth_bus.py. This script starts dbus-run-session
itself unless already on a temporary session. No hardware or BlueZ required.
"""
import os
from pathlib import Path
import sys
import time

# Fail closed even if a future regression accidentally requests the system bus.
if __name__ == "__main__":
    os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = "unix:path=/dev/null"
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS", "").startswith(
            ("unix:path=/tmp/dbus-", "unix:abstract=/tmp/dbus-")):
        if "--private" in sys.argv:
            raise SystemExit("Expected a temporary D-Bus session")
        os.execvp("dbus-run-session", ["dbus-run-session", "--", sys.executable, "-B",
                                       str(Path(__file__).resolve()), "--private"])

from gi.repository import Gio, GLib
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bluetooth_model as model

NAME = "org.vapor98se.TestBluez"
ROOT = "/org/bluez"
RADIO = ROOT + "/hci0"
HEADSET = RADIO + "/dev_02_00_00_00_00_97"
OBJECTS = "org.freedesktop.DBus.ObjectManager"
ADAPTER = "org.bluez.Adapter1"
DEVICE = "org.bluez.Device1"
BATTERY = "org.bluez.Battery1"
V = GLib.Variant

XML = """
<node>
  <interface name="org.freedesktop.DBus.ObjectManager">
    <method name="GetManagedObjects"><arg type="a{oa{sa{sv}}}" direction="out"/></method>
  </interface>
  <interface name="org.bluez.AgentManager1">
    <method name="RegisterAgent"><arg type="o"/><arg type="s"/></method>
    <method name="UnregisterAgent"><arg type="o"/></method>
  </interface>
  <interface name="org.bluez.Adapter1">
    <method name="StartDiscovery"/>
    <method name="StopDiscovery"/>
    <method name="RemoveDevice"><arg type="o"/></method>
    <property name="Powered" type="b" access="readwrite"/>
    <property name="Discoverable" type="b" access="readwrite"/>
    <property name="DiscoverableTimeout" type="u" access="readwrite"/>
  </interface>
  <interface name="org.bluez.Device1">
    <method name="Pair"/>
    <method name="Connect"/>
    <method name="Disconnect"/>
    <property name="Trusted" type="b" access="readwrite"/>
    <property name="Blocked" type="b" access="readwrite"/>
  </interface>
</node>
"""


class TestBluez:
    """Run the service on its own connection, separate from the client's."""
    def __init__(self):
        address = os.environ["DBUS_SESSION_BUS_ADDRESS"]
        if not address.startswith(("unix:path=/tmp/dbus-", "unix:abstract=/tmp/dbus-")):
            raise RuntimeError("Only run this fixture under dbus-run-session")
        flags = Gio.DBusConnectionFlags
        self.bus = Gio.DBusConnection.new_for_address_sync(
            address, flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, None)
        self.agent = None
        self.watch = None
        self.calls = []
        self.objects = {RADIO: {ADAPTER: {
            "Alias": V("s","Memphis Bluetooth"), "Address": V("s","02:00:00:00:00:01"),
            "Powered": V("b",False), "Pairable": V("b",True),
            "Discoverable": V("b",False), "DiscoverableTimeout": V("u",0),
            "Discovering": V("b",False)}}}
        self.node = Gio.DBusNodeInfo.new_for_xml(XML)
        for path, interface in (("/",OBJECTS), (ROOT,"org.bluez.AgentManager1"),
                                (RADIO,ADAPTER), (HEADSET,DEVICE)):
            self.bus.register_object(path, self.node.lookup_interface(interface),
                                     self.method, self.get, self.set)
        response = self.bus.call_sync(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
            "RequestName", V("(su)", (NAME,4)), None, Gio.DBusCallFlags.NONE, 2000, None)
        assert response.unpack() == (1,), "Test name already in use"

    def close(self):
        if self.watch is not None:
            Gio.bus_unwatch_name(self.watch)
        self.bus.close_sync(None)

    def vanished(self,bus,sender,*_):
        # BlueZ releases a discovery session when its owning client goes away.
        self.calls.append(("SenderGone",sender))
        self.agent = None
        self.set(bus,sender,RADIO,ADAPTER,"Discovering",V("b",False))
        Gio.bus_unwatch_name(self.watch)
        self.watch = None

    def get(self, bus, sender, path, iface, key):
        return self.objects[path][iface][key]

    def set(self, bus, sender, path, iface, key, value):
        self.calls.append((key,value.unpack()))
        self.objects[path][iface][key] = value
        self.bus.emit_signal(None, path, "org.freedesktop.DBus.Properties", "PropertiesChanged",
                             V("(sa{sv}as)", (iface,{key:value},[])))
        return True

    def add_device(self):
        if HEADSET in self.objects:
            return
        device = self.objects[HEADSET] = {
            DEVICE: {"Adapter": V("o",RADIO), "Address": V("s","02:00:00:00:00:97"),
                     "Alias": V("s","Memphis Headphones"), "Icon": V("s","audio-headphones"),
                     "Paired": V("b",False), "Trusted": V("b",False),
                     "Connected": V("b",False), "Blocked": V("b",False), "RSSI": V("n",-44)},
            BATTERY: {"Percentage": V("y",87)}}
        self.bus.emit_signal(None, "/", OBJECTS, "InterfacesAdded", V("(oa{sa{sv}})", (HEADSET,device)))

    def method(self, bus, sender, path, iface, method, args, call):
        self.calls.append((method,args.unpack()))
        if method == "GetManagedObjects":
            return call.return_value(V("(a{oa{sa{sv}}})",(self.objects,)))
        if method == "RegisterAgent":
            agent, capability = args.unpack()
            if self.agent or capability != "KeyboardDisplay":
                return call.return_dbus_error("org.bluez.Error.InvalidArguments","Bad agent")
            self.agent = sender,agent
        elif method == "UnregisterAgent":
            if self.agent != (sender,args.unpack()[0]):
                return call.return_dbus_error("org.bluez.Error.DoesNotExist","Wrong agent")
            self.agent = None
        elif method in ("StartDiscovery","StopDiscovery"):
            if not self.objects[RADIO][ADAPTER]["Powered"].unpack():
                return call.return_dbus_error("org.bluez.Error.NotReady","Radio disabled")
            scan = method == "StartDiscovery"
            self.set(bus,sender,path,iface,"Discovering",V("b",scan))
            if scan:
                if self.watch is None:
                    self.watch = Gio.bus_watch_name_on_connection(
                        bus,sender,Gio.BusNameWatcherFlags.NONE,None,self.vanished)
                self.add_device()
            elif self.watch is not None:
                Gio.bus_unwatch_name(self.watch)
                self.watch = None
        elif method == "Pair":
            if not self.agent or self.agent[0] != sender:
                return call.return_dbus_error("org.bluez.Error.NotAuthorized","Missing agent")

            def confirmation(connection,result,*_):
                try:
                    connection.call_finish(result)
                except GLib.Error as exc:
                    code = ("AuthenticationRejected" if Gio.DBusError.get_remote_error(exc)
                            == "org.bluez.Error.Rejected" else "AuthenticationFailed")
                    return call.return_dbus_error("org.bluez.Error."+code,"Confirmation failed")
                self.set(bus,sender,path,iface,"Paired",V("b",True))
                call.return_value(None)

            return bus.call(*self.agent,"org.bluez.Agent1","RequestConfirmation",
                            V("(ou)",(path,9876)), None, Gio.DBusCallFlags.NO_AUTO_START,
                            4000, None, confirmation, None)
        elif method in ("Connect","Disconnect"):
            self.set(bus,sender,path,iface,"Connected",V("b",method=="Connect"))
        elif method == "RemoveDevice":
            device, = args.unpack()
            data = self.objects.pop(device)
            bus.emit_signal(None, "/", OBJECTS,"InterfacesRemoved",V("(oas)",(device,list(data))))
        call.return_value(None)


def wait_for(predicate, description):
    context = GLib.MainContext.default()
    deadline = time.monotonic()+5
    while not predicate():
        if time.monotonic()>deadline:
            raise AssertionError(f"Timed out waiting for {description}")
        if not context.iteration(False):
            time.sleep(.003)


def exercise(service, client, finished, prompts):
    def run(action,path=RADIO,expected=""):
        client.run(action,path)
        done(action,path,expected)

    def done(action,path,expected=""):
        wait_for(lambda: finished,action)
        result = finished.pop(0)
        assert result == (action,path,expected), result

    client.start()
    wait_for(lambda: RADIO in client.adapters,"GetManagedObjects")
    assert not client.global_power and not client.devices and not client.adapters[RADIO].powered
    run("power-on")
    run("discoverable-on")
    assert service.calls[-2:] == [("DiscoverableTimeout",180),("Discoverable",True)]
    wait_for(lambda: client.adapters[RADIO].discoverable,"visibility")
    run("discoverable-off")
    run("scan")
    wait_for(lambda: HEADSET in client.devices and client.adapters[RADIO].discovering,"device discovery")
    assert RADIO in client.scanning
    device = client.devices[HEADSET]
    assert (device.name,device.rssi,device.battery) == ("Memphis Headphones",-44,87)
    run("stop")
    assert not client.scanning
    print("PASS power, timed visibility, discovery, signal, battery and stop")

    for consent in (False,True):
        client.run("pair",HEADSET)
        wait_for(lambda: prompts or finished,"pairing confirmation")
        assert prompts and not finished,finished
        request = prompts.pop(0)
        assert (request.path,request.kind,request.code)==(HEADSET,"confirm","009876")
        assert not client.devices[HEADSET].paired
        assert client.answer(request,consent)
        assert not client.answer(request,True)
        done("pair",HEADSET,"" if consent else model.ERRORS["AuthenticationRejected"])
        wait_for(lambda: service.agent is None,"agent removal")
        assert prompts == [None],prompts
        prompts.clear()
        wait_for(lambda: client.devices[HEADSET].paired == consent,"pairing state")
    print("PASS temporary Agent1, reject, confirm, duplicate-answer rejection and cleanup")

    for action,attr,value in (("trust","trusted",True), ("connect","connected",True),
                              ("disconnect","connected",False), ("untrust","trusted",False),
                              ("block","blocked",True), ("unblock","blocked",False)):
        run(action,HEADSET)
        wait_for(lambda: getattr(client.devices[HEADSET],attr)==value,action)
    run("forget",HEADSET)
    wait_for(lambda: not client.devices,"device removal")
    run("power-off")
    wait_for(lambda: not client.adapters[RADIO].powered,"power off")
    print("PASS trust, connect, disconnect, block, forget and power off")

    run("power-on")
    run("scan")
    assert RADIO in client.scanning, (client.adapters, client.scanning)
    marker = len(service.calls)
    client.close()
    wait_for(lambda: not service.objects[RADIO][ADAPTER]["Discovering"].unpack(),"stop on close")
    assert ("StopDiscovery",()) in service.calls[marker:]
    print("PASS close releases discovery")


if __name__ == "__main__":
    finished, prompts = [], []
    service = TestBluez()
    client = model.Client(lambda: None,lambda *result: finished.append(result),prompts.append,
                          bus_type=Gio.BusType.SESSION,name=NAME)
    try:
        exercise(service,client,finished,prompts)
    except BaseException:
        print("Client status:",client.status,"Service calls:",service.calls,file=sys.stderr)
        raise
    finally:
        client.close()
        service.close()
