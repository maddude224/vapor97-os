"""Run with python -B checks/keyboard_model.py. No live settings are changed."""
from dataclasses import replace
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import keyboard_model as model
from keyboard_model import Layout, Settings

US, INTL, TH = Layout("us"), Layout("us", "intl"), Layout("th")
XML = """<xkbConfigRegistry><layoutList>
<layout>
 <configItem><name>us</name><shortDescription>en</shortDescription>
  <description>English (US)</description>
  <languageList><iso639Id>eng</iso639Id></languageList></configItem>
 <variantList>
  <variant><configItem><name>intl</name>
   <description>English (US, intl., with dead keys)</description></configItem></variant>
  <variant><configItem><name>rus</name><shortDescription>ru</shortDescription>
   <description>Russian (US, phonetic)</description></configItem></variant>
 </variantList>
</layout>
<layout><configItem><name>th</name><shortDescription>th</shortDescription>
 <description>Thai</description></configItem></layout>
</layoutList>
<optionList><group>
 <option><configItem><name>grp:lalt_lshift_toggle</name></configItem></option>
 <option><configItem><name>grp:alt_shift_toggle</name></configItem></option>
 <option><configItem><name>grp:ctrl_shift_toggle</name></configItem></option>
</group></optionList>
</xkbConfigRegistry>"""


class Desktop:
    """Minimal Hyprland 0.57 and GSettings responses, including a virtual keyboard."""
    def __init__(self):
        self.options = dict(kb_layout="us", kb_variant="", repeat_delay=250, repeat_rate=40,
                            kb_options="omarchy:shift_caps_compose,grp:win_space_toggle")
        self.index = 0
        self.blink = {"cursor-blink": "true", "cursor-blink-time": "1200"}
        self.reject = None

    def __call__(self, *cmd):
        match cmd:
            case "hyprctl", "-j", "getoption", field:
                value = self.options[field.removeprefix("input.")]
                return json.dumps({"option": field, type(value).__name__: value, "set": True})
            case "hyprctl", "-j", "devices":
                device = dict(layout=self.options["kb_layout"], variant=self.options["kb_variant"])
                return json.dumps({"keyboards": [
                    dict(device, name="hl-virtual-keyboard-fcitx5", main=True, active_layout_index=0),
                    dict(device, name="at-translated-set-2-keyboard", main=False,
                         active_layout_index=self.index)]})
            case "hyprctl", "eval", lua:
                self.assert_config(lua)
                self.index = 0
                return "ok"
            case "hyprctl", "switchxkblayout", "all", index:
                if index != self.reject:
                    self.index = int(index)
                return "ok"
            case "gsettings", "get", "org.gnome.desktop.interface", key:
                if self.blink is None:
                    raise RuntimeError("No schemas")
                return self.blink[key]
            case "gsettings", "set", "org.gnome.desktop.interface", key, value:
                if value == self.reject:
                    raise RuntimeError("Read only")
                self.blink[key] = value
                return ""
        raise AssertionError(cmd)

    def assert_config(self, lua):
        assert lua.startswith("hl.config({ input = { ") and lua.endswith(" } })")
        items = re.findall(r'(\w+) = ("[^"]*"|[0-9]+)', lua)
        assert set(k for k, _ in items) == set(self.options)
        for key, value in items:
            if key != self.reject:
                self.options[key] = json.loads(value)


class Keyboard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        xml = root / "evdev.xml"
        xml.write_text(XML, encoding="utf-8")
        self.desktop = Desktop()
        model._registry.cache_clear()
        self.addCleanup(model._registry.cache_clear)
        self.enterContext(patch.multiple(model, _REGISTRIES=(root / "missing", xml),
                                         CONFIG=root / "app" / "keyboard.lua", _run=self.desktop))
        self.initial = Settings((US,), "none", True, 250, 40, 1200)
        self.dual = Settings((US, TH), "alt_shift", False, 500, 25, 800)

    def test_registry(self):
        ru = Layout("us", "rus")
        self.assertEqual(model.catalog(), [US, INTL, ru, TH])
        self.assertEqual(model.language(INTL), "English (United States)")
        self.assertEqual(model.label(US), "US")
        self.assertIn("dead keys", model.label(INTL))
        self.assertEqual(model.language(ru), "Russian")
        self.assertEqual([model.badge(k) for k in model.catalog()], ["EN", "EN", "RU", "TH"])

    def test_invalid_input(self):
        for changes in (dict(layouts=()), dict(layouts=(TH,)), dict(layouts=(TH, TH)), dict(layouts=(US,) * 5),
                        dict(layouts=(Layout("us", "bogus"),)), dict(shortcut="alt"),
                        dict(blink=1), dict(delay=2001), dict(rate=-1), dict(indicator=1)):
            with self.assertRaises(ValueError):
                model.apply(replace(self.initial, **changes))
        for index in (-1, 1, "0"):
            with self.assertRaises(ValueError):
                model.switch(self.initial, index)
        self.assertFalse(model.CONFIG.exists())

    def test_apply_switch_and_external_change(self):
        self.assertEqual(model.load(), self.initial)
        old = self.desktop.options["kb_options"]
        model.apply(self.dual)
        self.assertEqual(self.desktop.options, dict(kb_layout="us,th", kb_variant=",",
                         kb_options=old + ",grp:lalt_lshift_toggle", repeat_delay=500, repeat_rate=25))
        self.assertEqual(self.desktop.blink["cursor-blink-time"], "800")
        self.assertEqual(model.load(), self.dual)
        saved = model.CONFIG.read_bytes()
        model.switch(self.dual, 1)
        self.assertEqual(model.active(self.dual), 1)
        self.assertEqual(model.CONFIG.read_bytes(), saved)
        self.desktop.index = 0
        self.assertEqual(model.active(self.dual), 0)
        self.desktop.reject = "1"
        with self.assertRaises(RuntimeError):
            model.switch(self.dual, 1)
        self.assertEqual(model.active(self.dual), 0)

    def test_reorder_variants_and_shortcut(self):
        old = self.desktop.options["kb_options"]
        model.apply(self.dual)
        model.switch(self.dual, 1)
        changed = replace(self.dual, layouts=(TH, INTL), shortcut="ctrl_shift", blink=0)
        model.apply(changed)
        self.assertEqual(model.active(changed), 0)
        self.assertEqual(self.desktop.options["kb_layout"], "us,th")
        self.assertEqual(self.desktop.options["kb_variant"], "intl,")
        self.assertEqual(self.desktop.options["kb_options"], old + ",grp:ctrl_shift_toggle")
        self.assertEqual(self.desktop.blink, {"cursor-blink": "false", "cursor-blink-time": "800"})
        model.apply(replace(changed, shortcut="none"))
        self.assertEqual(self.desktop.options["kb_options"], old)

    def test_group_order_and_default(self):
        model.apply(self.dual)
        thai_first = replace(self.dual, layouts=(TH, US))
        model.apply(thai_first)
        self.assertEqual(self.desktop.options["kb_layout"], "us,th")
        self.assertEqual(self.desktop.index, 1)
        self.assertEqual(model.active(thai_first), 0)
        self.assertEqual(model.load(), thai_first)
        self.assertIn("hyprctl switchxkblayout all 1", model.CONFIG.read_text())
        self.assertIn('hl.on("config.reloaded"', model.CONFIG.read_text())
        model.switch(thai_first, 1)
        self.assertEqual(self.desktop.index, 0)
        self.assertEqual(model.active(thai_first), 1)
        self.desktop.index = 1
        self.assertEqual(model.active(thai_first), 0)
        model.apply(self.dual)
        self.assertEqual(self.desktop.index, 0)
        self.assertTrue(model.is_latin(Layout("rs", "latin")))
        self.assertFalse(model.is_latin(Layout("rs", "latinunicode")))
        self.assertFalse(model.is_latin(Layout("us", "chr")))

    def test_existing_shortcut(self):
        self.desktop.options["kb_options"] += ",grp:alt_shift_toggle"
        saved = model.load()
        self.assertEqual(saved.shortcut, "alt_shift")
        model.apply(replace(saved, rate=20))
        self.assertTrue(self.desktop.options["kb_options"].endswith(",grp:alt_shift_toggle"))
        model.apply(replace(saved, shortcut="none"))
        self.assertNotIn("alt_shift", self.desktop.options["kb_options"])

    def test_failure_restores_previous_state(self):
        model.apply(self.dual)
        model.switch(self.dual, 1)
        snapshot = self.desktop.options.copy(), self.desktop.blink.copy(), model.CONFIG.read_bytes()
        for reject in ("repeat_rate", "1200", None):
            self.desktop.reject = reject
            with patch.object(model, "_save", side_effect=OSError("Disk full")) as save:
                with self.assertRaises(RuntimeError):
                    model.apply(self.initial)
            self.assertEqual(save.called, reject is None)
            self.assertEqual(snapshot, (self.desktop.options, self.desktop.blink, model.CONFIG.read_bytes()))
            self.assertEqual(model.active(self.dual), 1)

    def test_missing_gsettings_and_unowned_file(self):
        self.desktop.blink = None
        self.assertEqual(model.load(), self.initial)
        model.apply(self.dual)
        self.assertEqual(model.load(), self.dual)
        model.CONFIG.write_text("unmanaged")
        with self.assertRaises(RuntimeError):
            model.apply(self.initial)
        self.assertEqual(model.CONFIG.read_text(), "unmanaged")
        self.assertEqual(self.desktop.options["kb_layout"], "us,th")


if __name__ == "__main__":
    unittest.main()
