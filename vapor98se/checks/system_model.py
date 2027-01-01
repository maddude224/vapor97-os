"""No hardware or power profile is changed. All state comes from fixtures."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"widgets"))
import system_model as model

POWER = """
* balanced:
    PlatformDriver: placeholder

  power-saver:
    PlatformDriver: placeholder
"""

PCI = "Slot:\t0000:00:02.0\nClass:\tVGA controller\nVendor:\tExample\nDevice:\tVirtual GPU\n"


class System(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.run = self.enterContext(patch.object(model, "_run", return_value=""))
        self.enterContext(patch.multiple(model, SYS=self.root/"sys", PROC=self.root/"proc",
                                         _graphics_at=0., _last_cpu=(0,0)))
        self.enterContext(patch.object(model.platform, "freedesktop_os_release",
                                       return_value={"NAME":"Omarchy","VERSION_ID":"4.6.3"}))
        self.enterContext(patch.object(model.shutil, "disk_usage",
                                       return_value=Mock(total=8<<30, used=3<<30, free=5<<30)))

    def write(self, name, value):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)

    def test_identity_performance(self):
        self.write("proc/cpuinfo", "model name\t: Example   CPU\n")
        self.write("sys/class/dmi/id/product_name", "VirtualBox")
        self.write("proc/uptime", "93600.00 0.10")
        self.write("proc/self/mounts", "/dev/sda2 / btrfs rw 0 0\n")
        self.write("proc/meminfo", "MemTotal: 4096000 kB\nMemAvailable: 1024000 kB\n"
                   "SwapTotal: 1024000 kB\nSwapFree: 512000 kB")
        self.write("proc/stat", "cpu 10 0 10 80 0 0 0 0 0 0")
        self.write("sys/class/net/enp0s3/operstate","up")
        self.run.side_effect = lambda *args: {"hyprctl":'[{"name":"Virtual-1","width":5120,'
                                             '"height":1440,"refreshRate":60.0}]',
                                             "powerprofilesctl":POWER}.get(args[0],"")
        snap = model.load()
        perf = snap.performance
        self.assertEqual((snap.os_name, snap.version, snap.machine, snap.cpu),
                         ("Omarchy","4.6.3","VirtualBox","Example CPU"))
        self.assertEqual(snap.profile, "balanced")
        self.assertEqual(snap.profiles, ("balanced","power-saver"))
        self.assertEqual(snap.profile_details["balanced"], (("PlatformDriver", "placeholder"),))
        self.assertEqual((perf.memory, perf.resources, perf.virtual_memory),
                         ("4000 MB RAM","25% free","1000 MB swap"))
        self.assertEqual((perf.network, perf.filesystem, perf.disk, perf.uptime),
                         ("enp0s3 connected","btrfs","5.0 GiB free","1d 02:00"))
        self.assertEqual(perf.cpu, "20% in use")
        self.write("proc/stat","cpu 20 0 10 90 0 0 0 0 0 0")
        self.assertEqual(model.performance().cpu,"50% in use")
        self.assertIn(("Used","500 MB"),perf.swap)
        self.assertIn(("Resolution","5120 x 1440"),perf.graphics)

    def test_devices(self):
        self.write("sys/class/input/input0/name", "USB Tablet")
        self.write("sys/class/input/input1/name", "AT Keyboard")
        self.write("sys/class/block/sda/device/model", "Virtual Disk")
        self.write("sys/class/block/sda/size","2097152")
        self.write("sys/class/block/sda1/partition","1")
        self.write("sys/class/drm/card0-Virtual-1/status","connected")
        self.write("sys/class/drm/card0-Virtual-2/status","disconnected")
        devices = {d.category: d for d in model.devices()}
        self.assertEqual(set(devices),{"Keyboard","Disk drives","Monitors","Mouse"})
        self.assertEqual(devices["Monitors"].name, "Virtual-1")
        self.assertIn(("Capacity","1.0 GiB"), devices["Disk drives"].details)
        self.assertEqual(devices["Keyboard"].name,"AT Keyboard")

    def test_pci_resources(self):
        self.run.return_value = PCI
        self.assertEqual(model._pci_info()["0000:00:02.0"]["Device"],"Virtual GPU")
        self.write("sys/device/irq","15")
        self.write("sys/device/resource","0x1000 0x2fff 0x200\n0x3f8 0x3ff 0x100\n0x0 0x0 0x0")
        self.assertEqual(model._resources(model.SYS/"device"),
                         (("IRQ","15"), ("Memory range","1000 - 2FFF"), ("I/O range","03F8 - 03FF")))

    def test_no_services(self):
        self.run.side_effect = FileNotFoundError
        snapshot = model.load()
        self.assertFalse(snapshot.profiles)
        self.assertFalse(snapshot.devices)
        self.assertEqual(snapshot.performance.virtual_memory,"Disabled")
        with self.assertRaises(ValueError):
            model.set_profile("balanced")

    def test_profile_validation(self):
        self.run.return_value = POWER
        with self.assertRaises(ValueError):
            model.set_profile("performance")
        with self.assertRaises(ValueError):
            model.set_profile("--help")
        model.set_profile("balanced")
        self.assertTrue(all(call.args[-1] == "list" for call in self.run.call_args_list))
        self.run.side_effect = [POWER,"","power-saver"]
        model.set_profile("power-saver")
        self.assertEqual(self.run.call_args_list[-2].args, ("powerprofilesctl","set","power-saver"))
        self.run.side_effect = [POWER,"","balanced"]
        with self.assertRaises(RuntimeError):
            model.set_profile("power-saver")


if __name__ == "__main__":
    unittest.main()
