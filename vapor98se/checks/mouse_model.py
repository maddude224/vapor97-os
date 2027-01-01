"""Exercise mouse settings with a disposable home and simulated GTK and Hyprland."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import mouse_model as model
import mouse_pointers as shapes
import cursor_sync


class GTK:
    def __init__(self):
        self.value = None

    def get_int(self,key):
        return 400 if self.value is None else self.value

    def get_user_value(self,key):
        return self.value

    def set_int(self,key,value):
        self.value = value
        return True

    def sync(self):
        pass

    def reset(self,key):
        self.value = None


class TestMouse(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.gtk = GTK()
        self.inputs = False,0.0
        self.theme = "Memphis97"
        for obj,attr,value in (
                (model,"CONFIG",home/"mouse.lua"),
                (model,"BACKUP",home/"backup"),
                (shapes,"ICONS",home/"icons"),
                (model,"_gtk",lambda:self.gtk),
                (model.bar_system,"enabled",lambda:True),
                (cursor_sync,"selected",lambda:self.theme),
                (cursor_sync,"apply",self.change_theme),
                (model,"_query",self.query),
                (model,"_command",self.command)):
            self.enterContext(patch.object(obj,attr,value))

    def change_theme(self,name):
        self.theme = name

    def query(self,cmd,field):
        self.assertEqual(cmd,"getoption")
        return {"input.left_handed":{"bool":self.inputs[0]},
                "input.sensitivity":{"float":self.inputs[1]}}[field]

    def command(self,cmd,lua):
        self.assertEqual(cmd,"eval")
        self.inputs = "left_handed = true" in lua,float(lua.split("sensitivity = ")[1].split()[0])

    def test_preferences(self):
        self.assertEqual(model.load(),model.Settings())
        self.assertEqual(model.double_click_ms(),400)
        settings = model.Settings(True,.4,300,True,4,"default")
        model.apply(settings)
        self.assertEqual(model.load(),settings)
        self.assertEqual(model.double_click_ms(),300)
        self.assertEqual(self.inputs,(True,.4))
        self.assertIn("left_handed = true, sensitivity = 0.4", model.CONFIG.read_text())
        self.assertEqual(self.gtk.value,300)
        model.apply(replace(settings,click=250))
        model.sync(True)
        self.assertEqual(self.gtk.value,250)
        model.sync(False)
        self.assertIsNone(self.gtk.value)
        self.assertFalse(model.BACKUP.exists())
        self.gtk.value = 450
        model.sync(True)
        self.assertEqual(self.gtk.value,250)
        model.sync(False)
        self.assertEqual(self.gtk.value,450)
        model.sync(True)
        self.gtk.value = 525
        model.sync(False)
        self.assertEqual(self.gtk.value,525)

    def test_rollback(self):
        with patch.object(model,"_write",side_effect=[None,OSError("Disk full")]):
            with self.assertRaises(OSError):
                model.apply(model.Settings(True,.5,350,True,3,"default"))
        self.assertEqual(self.inputs,(False,0.0))
        self.assertEqual(self.theme,"Memphis97")
        self.assertIsNone(self.gtk.value)
        self.assertFalse(model.CONFIG.exists())
        self.assertFalse(model.BACKUP.exists())

    def test_guard(self):
        for bad in (dict(left=1),dict(speed=1.01),dict(click=-50),dict(length=1)):
            with self.assertRaises(ValueError):
                model.apply(model.Settings(**bad))
        with patch.object(model.bar_system,"enabled",return_value=False):
            with self.assertRaises(RuntimeError):
                model.apply(model.Settings(True))
        model.CONFIG.write_text("unknown")
        with self.assertRaises(ValueError):
            model.apply(model.Settings(True))
        self.assertEqual(model.CONFIG.read_text(),"unknown")

    def test_pointer_scheme(self):
        roles = ("help",) + shapes.ROLES[1:]
        key = shapes.save("My pointers",roles)
        self.assertTrue(cursor_sync.SCHEME.fullmatch(key))
        self.assertEqual(shapes.catalog()[key].roles,roles)
        self.assertEqual(shapes.arrow(key),("help",(5,7)))
        folder = shapes.ICONS/key/"cursors"
        self.assertEqual((folder/"left_ptr").read_bytes(),(folder/"help").read_bytes())
        self.assertEqual((folder/"default").read_bytes(),(folder/"help").read_bytes())
        with self.assertRaises(ValueError):
            shapes.save("MY POINTERS",roles)
        with self.assertRaises(ValueError):
            shapes.remove("Memphis97")
        shapes.remove(key)
        self.assertNotIn(key,shapes.catalog())
        key = shapes.save("Keep mine",roles)
        (shapes.ICONS/key/"extra").write_text("preserved")
        with self.assertRaises(ValueError):
            shapes.remove(key)
        self.assertEqual((shapes.ICONS/key/"extra").read_text(),"preserved")


if __name__=="__main__":
    unittest.main()
