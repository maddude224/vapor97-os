"""Bluetooth model fixtures. No radio, D-Bus, GI, or power helper required."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class Variant:
    def __init__(self, signature, value):
        self.signature, self.value = signature, value

    def unpack(self):
        return self.value


class Error(Exception):
    def __init__(self, name):
        self.message = self.name = name


Gio = SimpleNamespace(BusType=SimpleNamespace(SYSTEM=1, SESSION=2),
                      DBusObjectManagerClientFlags=SimpleNamespace(DO_NOT_AUTO_START=1),
                      DBusCallFlags=SimpleNamespace(NO_AUTO_START=1),
                      DBusObjectManagerClient=Mock(),
                      DBusNodeInfo=SimpleNamespace(new_for_xml=lambda text: SimpleNamespace(interfaces=[text])),
                      DBusError=SimpleNamespace(get_remote_error=lambda exc: exc.name))
GLib = SimpleNamespace(Variant=Variant, Error=Error, timeout_add=Mock(return_value=9),
                       source_remove=Mock())
fake = SimpleNamespace(Gio=Gio, GLib=GLib)
path = Path(__file__).resolve().parents[1] / "widgets/bluetooth_model.py"
spec = importlib.util.spec_from_file_location("bt_fixture", path)
bt = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"gi": SimpleNamespace(repository=fake), "gi.repository": fake,
                              spec.name: bt}):
    spec.loader.exec_module(bt)

A, B = "/org/bluez/hci0", "/org/bluez/hci1"
D = B + "/dev_00_01_02_03_04_05"


class Obj:
    def __init__(self, path, interfaces):
        self.path = path
        self.props = interfaces

    def get_object_path(self):
        return self.path

    def get_interface(self, iface):
        values = self.props.get(iface)
        if values is None:
            return None
        return SimpleNamespace(get_cached_property=lambda k: Variant(None, values[k]) if k in values else None)


class Model(unittest.TestCase):
    def setUp(self):
        self.objects = {
            A: Obj(A, {bt.ADAPTER: dict(Address="A", Name="First", Powered=True, Discovering=True)}),
            B: Obj(B, {bt.ADAPTER: dict(Address="B", Name="Second", Powered=True)}),
            D: Obj(D, {bt.DEVICE: dict(Adapter=B, Alias="Keys\n\u202e", Address="00:01:02:03:04:05",
                                        Name="Keyboard", Icon="input-keyboard", Connected=True,
                                        RSSI=-42), bt.BATTERY: dict(Percentage=0)})}
        self.manager = Mock()
        self.manager.get_name_owner.return_value = ":1.42"
        self.manager.get_objects.side_effect = lambda: list(self.objects.values())
        self.manager.get_interface.side_effect = lambda p,i: self.objects[p].get_interface(i) if p in self.objects else None
        self.bus = self.manager.get_connection.return_value
        self.changed, self.finished, self.prompt = Mock(), Mock(), Mock()
        self.enterContext(patch.object(bt, "GLOBAL_POWER", True))
        self.power = self.enterContext(patch.object(bt.subprocess, "run"))
        Gio.DBusObjectManagerClient.reset_mock()
        Gio.DBusObjectManagerClient.new_for_bus_finish.return_value = self.manager
        self.client = bt.Client(self.changed, self.finished, self.prompt, bus_type=Gio.BusType.SESSION)
        self.client.start()
        args = Gio.DBusObjectManagerClient.new_for_bus.call_args.args
        self.assertEqual(args[:4], (2,1,"org.bluez","/"))
        args[7](None, Mock(), None)
        self.addCleanup(self.client.close)

    def tearDown(self):
        self.power.assert_not_called()

    def complete(self, method, error=None):
        args = self.bus.call.call_args.args
        self.assertEqual((args[0],args[3]), (":1.42",method))
        self.bus.call_finish.side_effect = Error("org.bluez.Error." + error) if error else None
        args[9](self.bus, Mock(), None)

    def pair(self):
        self.client.run("pair", D)
        self.agent = self.bus.register_object.call_args.args[2]
        self.complete("RegisterAgent")
        self.pair_done = self.bus.call.call_args.args[9]
        self.assertEqual(self.bus.call.call_args.args[3], "Pair")

    def request(self, method, *values, sender=":1.42"):
        invocation = Mock()
        self.agent(self.bus, sender, "/agent", "org.bluez.Agent1", method,
                   Variant(None, values), invocation)
        return invocation

    def test_observe(self):
        self.assertFalse(self.client.global_power)
        self.assertEqual(len(self.client.adapters),2)
        self.assertEqual(self.client.devices[D],
                         bt.Device(D,B,"Keys","00:01:02:03:04:05","Keyboard","input-keyboard",
                                   connected=True,rssi=-42,battery=0))
        self.bus.call.assert_not_called()
        del self.objects[D].props[bt.BATTERY]
        del self.objects[D].props[bt.DEVICE]["RSSI"]
        self.client._event(self.manager, self.objects[D])
        self.client._flush()
        self.assertIsNone(self.client.devices[D].battery)
        self.assertIsNone(self.client.devices[D].rssi)
        del self.objects[B]
        self.client._flush()
        self.assertFalse(self.client.devices)

    def test_scan_ownership(self):
        self.client.run("stop", A)
        self.bus.call.assert_not_called()
        self.client.run("scan", B)
        self.assertFalse(self.client.scanning)
        self.complete("StartDiscovery")
        self.assertEqual(self.client.scanning, {B})
        self.client.close()
        self.assertEqual([(c.args[1],c.args[3]) for c in self.bus.call.call_args_list],
                         [(B,"StartDiscovery"),(B,"StopDiscovery")])

    def test_close_during_scan(self):
        self.client.run("scan", B)
        reply = self.bus.call.call_args.args[9]
        self.client.close()
        reply(self.bus,Mock())
        self.assertFalse(self.client.scanning)
        self.assertEqual([(c.args[1],c.args[3]) for c in self.bus.call.call_args_list],
                         [(B,"StartDiscovery"),(B,"StopDiscovery")])
        self.finished.assert_not_called()

    def test_close_after_power_on_before_signals(self):
        self.objects[B].props[bt.ADAPTER]["Powered"] = False
        self.client._flush()
        self.client.run("power-on", B)
        self.complete("Set")
        self.client.run("scan", B)
        self.complete("StartDiscovery")
        self.assertIn(B, self.client.scanning)
        self.client.close()
        self.complete("StopDiscovery")
        self.assertEqual(self.finished.call_count, 2)

    def test_close_before_visibility_reply(self):
        self.client.run("discoverable-on", B)
        self.client.close()
        self.complete("Set", "NotReady")
        self.bus.call.assert_called_once()
        self.finished.assert_not_called()

    def test_daemon_restart(self):
        self.client.run("scan", B)
        self.manager.get_name_owner.return_value = None
        self.client._owner_changed()
        self.assertFalse(self.client.adapters)
        self.assertEqual(self.client.status, bt.UNAVAILABLE)
        self.finished.assert_called_once_with("scan",B,bt.UNAVAILABLE)
        self.manager.get_name_owner.return_value = ":1.43"
        self.client._owner_changed()
        self.complete("StartDiscovery")
        self.assertFalse(self.client.scanning)
        self.assertEqual(self.client.status, "")
        self.finished.assert_called_once()

    def test_visibility_and_power(self):
        self.client.run("discoverable-on", A)
        values = self.bus.call.call_args.args[4].unpack()
        self.assertEqual((values[1],values[2].signature,values[2].value), ("DiscoverableTimeout","u",180))
        self.complete("Set","NotAuthorized")
        self.bus.call.assert_called_once()
        self.assertTrue(self.finished.call_args.args[2])
        self.client.run("discoverable-on", A)
        self.complete("Set")
        self.assertEqual(self.bus.call.call_args.args[4].value[1], "Discoverable")
        self.complete("Set")
        self.client.run("power-on", A)
        self.complete("Set")
        self.assertEqual(self.bus.call.call_args.args[4].value[1], "Powered")

    def test_device_operations(self):
        for action,method in (("connect","Connect"),("disconnect","Disconnect")):
            self.client.run(action,D)
            self.complete(method)
            self.assertEqual(self.bus.call.call_args.args[1:3], (D,bt.DEVICE))
        for action,name,setting in (("trust","Trusted",True), ("untrust","Trusted",False),
                                    ("block","Blocked",True), ("unblock","Blocked",False)):
            self.client.run(action,D)
            self.complete("Set")
            iface,key,value = self.bus.call.call_args.args[4].value
            self.assertEqual((iface,key,value.signature,value.value),(bt.DEVICE,name,"b",setting))
        self.client.run("forget",D)
        self.complete("RemoveDevice")
        self.assertEqual(self.bus.call.call_args.args[1],B)
        self.assertEqual(self.bus.call.call_args.args[4].value,(D,))
        self.bus.call.reset_mock()
        self.client.run("forget",A)
        self.objects[D].props[bt.DEVICE]["Address"] = "replacement"
        self.client.run("connect",D)
        self.bus.call.assert_not_called()

    def test_agent(self):
        self.pair()
        for path,sender in ((A,":1.42"),(D,":1.66")):
            self.request("RequestConfirmation", path, 1, sender=sender).return_dbus_error.assert_called_once()
        self.prompt.assert_not_called()
        req = self.request("RequestConfirmation",D,12)
        confirm = self.prompt.call_args.args[0]
        self.assertEqual(confirm, bt.Prompt(D,"confirm","000012"))
        req.return_value.assert_not_called()
        self.assertFalse(self.client.answer(confirm, "yes"))
        self.assertTrue(self.client.answer(confirm, True))
        self.assertFalse(self.client.answer(confirm, True))
        req.return_value.assert_called_once_with(None)
        for method,kind,value,expected in (("RequestPinCode","pin","00Ab","00Ab"),
                                           ("RequestPasskey","passkey","000012",12)):
            reply = self.request(method,D)
            prompt = self.prompt.call_args.args[0]
            self.assertEqual(prompt.kind,kind)
            for invalid in ("", "++", "1"*17, True):
                self.assertFalse(self.client.answer(prompt, invalid))
            self.assertTrue(self.client.answer(prompt,value))
            self.assertEqual(reply.return_value.call_args.args[0].value,(expected,))
        self.complete("Pair")
        self.assertIsNone(self.client.pairing)
        self.assertEqual([c.args[3] for c in self.bus.call.call_args_list],
                         ["RegisterAgent","Pair","UnregisterAgent"])

    def test_cancel_and_display(self):
        self.pair()
        self.request("DisplayPasskey",D,46,3).return_value.assert_called_once()
        self.assertEqual(self.prompt.call_args.args[0], bt.Prompt(D,"display","000046",3))
        self.request("Cancel")
        self.prompt.assert_called_with(None)
        auth = self.request("AuthorizeService",D,"0001")
        self.assertTrue(self.client.answer(self.prompt.call_args.args[0],False))
        auth.return_dbus_error.assert_called_once()
        req = self.request("RequestAuthorization",D)
        self.client.run("cancel",D)
        req.return_dbus_error.assert_called_once()
        self.complete("CancelPairing")
        self.bus.call_finish.side_effect = Error("org.bluez.Error.AuthenticationCanceled")
        self.pair_done(self.bus,Mock())
        self.assertIsNone(self.client.pairing)

    def test_cancel_before_agent_ready(self):
        self.client.run("pair",D)
        reply = self.bus.call.call_args.args[9]
        self.client.run("cancel",D)
        reply(self.bus,Mock())
        self.assertEqual([c.args[3] for c in self.bus.call.call_args_list],
                         ["RegisterAgent","UnregisterAgent"])

    def test_changed_device_during_registration(self):
        self.client.run("pair",D)
        self.objects[D].props[bt.DEVICE]["Address"] = "replacement"
        self.complete("RegisterAgent")
        self.assertIsNone(self.client.pairing)
        self.finished.assert_called_once_with("pair", D, bt.GONE)
        self.assertEqual([c.args[3] for c in self.bus.call.call_args_list],
                         ["RegisterAgent","UnregisterAgent"])


if __name__ == "__main__":
    unittest.main()
