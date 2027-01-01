"""Power Management Properties for the Screen Saver sheet.

Only the monitor timeout is returned to the parent. System sleep and storage
power policy remain entirely under the control of the operating system.
"""
from base64 import b64decode
from io import BytesIO
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import cairo
import display_controls as ui
import display_type as font
import keyboard_face as sheet


PATH = Path.home()/".config/vapor98se/power-schemes.json"
PRESETS = {"Always On": 15, "Home/Office Desk": 15, "Portable/Laptop": 10}
MINUTES = (1, 2, 3, 5, 10, 15, 20, 25, 30, 45, 60, 120, 180, 240, 300, 0)
ROWS = 17
TABS = ((11, 100, "Power Schemes"), (100, 161, "Advanced"))
BUTTONS = {**sheet.FOOT, "save": ((214, 165, 75, 23), "Save As...", 1),
           "delete": ((295, 165, 75, 23), "Delete", 0)}
FIELDS = {"scheme": (34, 132, 336, 21), "monitor": (150, 303, 221, 21)}
HITS = {"help": sheet.SHEET["help"], "close": sheet.SHEET["close"],
        "schemes": (9, 29, 92, 22), "advanced": (101, 29, 61, 22)}
MODAL = (41, 158, 322, 132)
ACTIONS = {"dismiss": (342, 163, 16, 14), "confirm": (190, 255, 75, 23),
           "back": (275, 255, 75, 23)}
EDIT = (54, 214, 296, 21)

# Original 32px powercfg_202-3.png from the Alex Meub archive.
POWER = cairo.ImageSurface.create_from_png(BytesIO(b64decode(
    b"iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAEH0lEQVR42t2Xz0sbaRjHP1MnFbQmJFKppbunBfeQ"
    b"w4KIEA/jIRcXsgdhEQTZQ6GF4j8woSRtKKMXb1owBy/BPerB0MCu0HkRoqXYy1pdkRW2a7O67gozJkFjYPbQzDTj"
    b"jyS6etn3Mj/eH8/n/b7P+zzvC/+HommapWmadZW+8n8xar+rqooQAlmWrUQiAUA0GpUaApBl2UVeLpelRgyrqgrA"
    b"2NiYqz4YDOL1etE0zYrFYnXHk3RddwGEw+ELO2maZqmq6hgNhUKYpsna2prTJhQKkclk8Pl8qKqKx+OpCSEriuL6"
    b"sbi4SDgctmp1Oj37UCgEgGmaZLNZxsfHAXj+XKq7ynK1hPbA9YoQAkVR3O0lCSyLSCRCMinR3agTnnIWS1XVuioo"
    b"yiagAEmE6Kp8AzxGiGG6gdUGAW5dZQcI0fUZpr8fpMcVFZIo/f2sQsMKXAlAUfqrNJtG6Hrl/RFC1x0F3r///mYA"
    b"trd/Y3t721HDXgIhhlGUH/npH41s9geOjo5uJhC1tbVxeHjoLEUyCUxPw+Ym6+vfYBi/NzzWrdN7XAhRMxYAHB8f"
    b"XzhgU1MTPp+PYrF4cz5QrxiGQUtLy80BNDc316y/cQVqLcFlFbhyNuzq6nJ9T01NuRTY3d29HEAlItaMhIZhOPH/"
    b"5OTENZDH4+HazgOKojgQdn6vzhemabKzs0M+nwegUCiwsrKC3++nra3tjL+0t7dbF6V66byUa2e3bDbrSjj7+/uO"
    b"D5RKJUqlEoVCwQExTROAg4NPz0DAy8GByevXPzM7O9sYQPWhwzAMfD4fACMjI6421QCtra3s7e05AHZJp9McHx9T"
    b"LBaZn58/F+DcXRCNRqVoNCrZh4qRkREmJycdw/aMAfx+P4VCwWU8nU6TTqcBmJ2dvZ5dMDo6SiqVclQJBoNnpN7Y"
    b"+MXVZ2ZmhqdPy7x4MX8927B6GVKplPOey7nb+f1+1tfXAXjy5C+gA4Bnz64pDuTzeYaGhlhaWq4AfMAwDCYmJpw2"
    b"AwMDANy9O1+BAOiwKiBSwwBCCLLZrDP7fD7P7du3WVpapre3m62tLTY2PjtrLpfj5csOYIFMRmZhoZOenr+5d2+J"
    b"eHzaPjk5IHUBwuGwKxCNjo6Sz+fp7e3mzZtVAgEvPp8PwzCcGcfj0+zsfAt8wbt33+H16rx920lPz1d8/LhEPA5C"
    b"6Mhy2KoJUH1ejMVilh1mDcOgr6+PYPBr1tZ+dcIvwMJCJ5HInzx48IqHD/+gubm5ogh4vTp37nRfzQfsPVwNcnBg"
    b"Egh4XUswODjI3NwcAJHIKwDi8UcIMeyoubio1w5EDV6prEQiwf37X5LLfWB5+ZNDZjIZ1x3DNE0ikbQDUC6XJfs2"
    b"Vu/W1BCEpmlWJBKxZFm2Tl/z7H+6rlu6rp+pv5ZynuHLtPkXmpgUzpu/PhcAAAAASUVORK5CYII="
)))


def delay_label(minutes):
    if not minutes:
        return "Never"
    n, unit = (minutes//60, "hour") if minutes % 60 == 0 else (minutes, "min")
    return f"After {n} {unit}" + ("s" if n != 1 else "")


def read_schemes():
    schemes = PRESETS.copy()
    selected = "Always On"
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("schemes"), dict):
            for name, value in data["schemes"].items():
                if (name.strip() and name.isprintable() and len(name) <= 64
                        and type(value) is int and 0 <= value <= 1440):
                    schemes[name] = value
            if isinstance(data.get("selected"), str) and data["selected"] in schemes:
                selected = data["selected"]
    except (OSError, ValueError):
        pass
    return schemes, selected


def store_schemes(schemes, selected):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    if PATH.is_symlink():
        raise OSError("Cannot write a link.")
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=PATH.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump({"schemes": schemes, "selected": selected}, f, indent=2)
            f.close()
            tmp.replace(PATH)
        finally:
            tmp.unlink(missing_ok=True)


def combo(cr, bounds, label, focused=False, down=False, disabled=False):
    x, y, w, h = bounds
    ui.bevel(cr, bounds, inset=True, fill=ui.SILVER if disabled else ui.WHITE)
    if focused:
        area = (x+3, y+3, w-22, h-6)
        ui.rect(cr, *area, ui.NAVY)
        ui.focus_rect(cr, area, ui.WHITE)
    color = ui.GRAY if disabled else ui.WHITE if focused else ui.BLACK
    font.draw(cr, ui.clipped(label, w-27), x+5, y+6, color)
    ui.arrow(cr, x+w-18, y+2, down=down, disabled=disabled, h=17)


class Power:
    def __init__(self, minutes):
        self.schemes, self.name = read_schemes()
        self.schemes[self.name] = minutes
        self.delays = sorted(set(MINUTES).union(self.schemes.values()), key=lambda n: (not n, n))
        self.saved = (self.schemes.copy(), self.name)
        self.tab = self.index = self.top = 0
        self.focused = "scheme"
        self.result = self.pressed = self.menu = self.dialog = None
        self.entry = self.warning = ""

    def disabled(self, key):
        return ((key == "delete" and self.name in PRESETS) or
                (key == "apply" and (self.schemes, self.name) == self.saved))

    def choices(self, key):
        if key == "scheme":
            return list(self.schemes)
        return self.delays

    def index_of(self, key):
        value = self.name if key == "scheme" else self.schemes[self.name]
        return self.choices(key).index(value)

    def choose(self, key, index):
        choices = self.choices(key)
        value = choices[max(0, min(index, len(choices)-1))]
        if key == "scheme":
            self.name = value
        else:
            self.schemes[self.name] = value
        self.menu = None

    def popup(self):
        x, y, w, h = FIELDS[self.menu]
        rows = min(ROWS, len(self.choices(self.menu)))
        height = rows*16+2
        return x, y+h if y+h+height < 448 else y-height, w, height

    def scroll(self, step):
        if self.menu:
            n = len(self.choices(self.menu))
            self.index = min(max(0, self.index+step), n-1)
            self.top = max(0, min(self.index, max(self.top, self.index-ROWS+1)))
        elif self.focused in FIELDS:
            self.choose(self.focused, self.index_of(self.focused)+step)

    def draw(self, cr):
        cr.save()
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        sheet.frame(cr, (0, 0, 404, 448), "Power Management Properties", self.pressed,
                    active=not self.dialog)
        sheet.tabs(cr, self.tab, self.focused == "tabs", TABS)
        if self.tab:
            self.advanced(cr)
        else:
            self.power_schemes(cr)
        sheet.buttons(cr, self, sheet.FOOT if self.tab else BUTTONS)
        if self.menu:
            choices = self.choices(self.menu)
            x, y, w, h = self.popup()
            labels = [ui.clipped(v, w-29) if self.menu == "scheme" else delay_label(v)
                      for v in choices[self.top:self.top+ROWS]]
            ui.popup(cr, (x, y, w, h), labels, self.index-self.top)
            if len(choices) > ROWS:
                ui.rect(cr, x+w-17, y+1, 16, h-2, ui.LIGHT)
                ui.arrow(cr, x+w-17, y+1, up=True)
                ui.arrow(cr, x+w-17, y+h-17)
                size = max(10, (h-34)*ROWS//len(choices))
                offset = self.top*(h-34-size)//(len(choices)-ROWS)
                ui.bevel(cr, (x+w-17, y+17+offset, 16, size), scroll=True)
        if self.dialog:
            self.modal(cr)
        cr.restore()

    def power_schemes(self, cr):
        cr.set_source_surface(POWER, 24, 63)
        cr.paint()
        for i, line in enumerate(("Select the power scheme with the most appropriate settings for",
                                  "this computer. Note that changing the settings below will modify",
                                  "the selected scheme.")):
            font.draw(cr, line, 73, 64+i*13)
        ui.group(cr, (24, 119, 357, 82), "Power schemes")
        ui.group(cr, (24, 213, 357, 153), ui.clipped(f"Settings for {self.name} power scheme", 328))
        for key, value in (("scheme", self.name), ("monitor", delay_label(self.schemes[self.name]))):
            combo(cr, FIELDS[key], value, self.focused == key, self.menu == key)
        for y, label in ((227, "System standby:"), (332, "Turn off hard disks:")):
            font.draw(cr, label, 35, y+6, ui.WHITE)
            font.draw(cr, label, 34, y+5, ui.GRAY)
            combo(cr, (150, y, 221, 21), "System default", disabled=True)
        ui.rect(cr, 34, 288, 336, 1, ui.GRAY)
        ui.rect(cr, 34, 289, 336, 1, ui.WHITE)
        font.draw(cr, "Turn off monitor:", 34, 309, mnemonic=9)

    def advanced(self, cr):
        ui.group(cr, (24, 68, 357, 88), "Options")
        for y, label in ((86, "Always show icon on the taskbar."),
                         (111, "Prompt for password when computer goes off standby.")):
            ui.bevel(cr, (34, y, 13, 13), inset=True)
            font.draw(cr, label, 54, y+3, ui.WHITE)
            font.draw(cr, label, 53, y+2, ui.GRAY)
        ui.group(cr, (24, 175, 357, 138), "Power buttons")
        for y, label in ((192, "power"), (249, "sleep")):
            font.draw(cr, f"When I press the {label} button on my computer:", 34, y, ui.GRAY)
            combo(cr, (34, y+17, 336, 21), "System default", disabled=True)
        font.draw(cr, "Omarchy manages standby, disk and power button settings.", 34, 335)

    def modal(self, cr):
        save = self.dialog == "save"
        delete = self.dialog == "delete"
        title = "Save Scheme" if save else "Delete Scheme" if delete else "Power Management"
        sheet.frame(cr, MODAL, title, self.pressed, help_button=False)
        if save:
            font.draw(cr, "Save this power scheme as:", 54, 192)
            ui.bevel(cr, EDIT, inset=True, fill=ui.WHITE)
            shown = self.entry
            while font.width(shown) > 284:
                shown = shown[1:]
            font.draw(cr, shown, 59, 219)
            if self.focused == "edit":
                ui.rect(cr, 60+font.width(shown), 218, 1, 13, ui.BLACK)
            font.draw(cr, self.warning, 54, 238, 0x800000)
        elif delete:
            font.draw(cr, "Delete this power scheme?", 54, 197)
            font.draw(cr, ui.clipped(self.name, 293), 54, 216)
        else:
            for i, line in enumerate(("Choose when the monitor turns off after inactivity.",
                                      "Save As stores a copy with a new name.",
                                      "Omarchy manages the unavailable controls.")):
                font.draw(cr, self.warning or line, 54, 195+16*i)
                if self.warning:
                    break
        for key, text in (("confirm", "Yes" if delete else "OK"), ("back", "No" if delete else "Cancel")):
            if key == "back" and self.dialog == "help":
                continue
            ui.button(cr, ACTIONS[key], text, default=key == ("back" if delete else "confirm"),
                      down=self.pressed == key, focus=self.focused == key)

    def modal_action(self, key):
        if key == "edit":
            return
        if key == "confirm" and self.dialog == "save":
            name = self.entry.strip()
            if not name or name.casefold() in {v.casefold() for v in self.schemes}:
                self.warning = "Enter a unique name."
                self.focused = "edit"
                return
            self.schemes[name] = self.schemes[self.name]
            self.name = name
        if key == "confirm" and self.dialog == "delete" and self.name not in PRESETS:
            del self.schemes[self.name]
            self.name = "Always On"
        self.dialog = None
        self.focused = "tabs" if self.tab else "scheme"

    def action(self, key):
        if self.dialog:
            self.modal_action(key)
        elif key in ("close", "cancel"):
            self.result = False
        elif key in ("ok", "apply"):
            if not self.disabled("apply"):
                try:
                    store_schemes(self.schemes, self.name)
                except OSError:
                    self.action("help")
                    self.warning = "Could not save your power schemes."
                    return
            self.result = self.schemes[self.name]
        elif key in ("schemes", "advanced"):
            self.tab = int(key == "advanced")
            self.focused = "tabs"
        elif key in ("save", "delete", "help") and not self.disabled(key):
            self.dialog = key
            self.entry = self.warning = ""
            self.focused = {"save": "edit", "delete": "back", "help": "confirm"}[key]
        elif key in FIELDS:
            self.focused = self.menu = key
            self.index = self.index_of(key)
            self.top = max(0, self.index-ROWS+1)

    def hit(self, x, y):
        if self.dialog:
            key = sheet.hit(ACTIONS, x, y)
            if self.dialog == "save" and ui.contains(EDIT, x, y):
                return "edit"
            return None if key == "back" and self.dialog == "help" else key
        key = sheet.hit(HITS, x, y)
        if not self.tab:
            key = key or sheet.hit(FIELDS, x, y)
        for label, (bounds, _, _) in (sheet.FOOT if self.tab else BUTTONS).items():
            if ui.contains(bounds, x, y) and not self.disabled(label):
                return label
        return key

    def press(self, x, y):
        self.pressed = None
        if self.menu:
            bounds = self.popup()
            if ui.contains(bounds, x, y):
                n = len(self.choices(self.menu))
                if n > ROWS and x >= bounds[0]+bounds[2]-17:
                    pos = y-bounds[1]
                    step = 1 if min(pos, bounds[3]-pos) < 17 else ROWS
                    step = -step if pos < bounds[3]//2 else step
                    self.top = min(n-ROWS, max(0, self.top+step))
                    self.index = min(self.top+ROWS-1, max(self.top, self.index+step))
                    return
                row = int((y-bounds[1]-1)//16)
                self.choose(self.menu, self.top+row)
            self.menu = None
            return
        self.pressed = self.hit(x, y)
        if self.pressed in (*BUTTONS, *FIELDS, "edit", "confirm", "back"):
            self.focused = self.pressed

    def release(self, x, y):
        key, self.pressed = self.pressed, None
        if key and key == self.hit(x, y):
            self.action(key)

    def key(self, key, shift=False, alt=False):
        if self.menu:
            if key in ("Return", "KP_Enter", "space", "F4", "Tab") or alt and key == "Up":
                self.choose(self.menu, self.index)
            elif key == "Escape":
                self.menu = None
            else:
                n = len(self.choices(self.menu))
                self.scroll({"Down": 1, "Up": -1, "Home": -n, "End": n,
                             "Page_Down": 10, "Page_Up": -10}.get(key, 0))
            return
        focus = self.focused
        if key in ("Tab", "ISO_Left_Tab"):
            order = ["tabs", "ok", "cancel", "apply"]
            if not self.tab:
                order[1:1] = ["scheme", "save", "delete", "monitor"]
            if self.dialog:
                order = {"help": ["confirm"], "delete": ["confirm", "back"],
                         "save": ["edit", "confirm", "back"]}[self.dialog]
            order = [c for c in order if not self.disabled(c)]
            step = -1 if shift or key == "ISO_Left_Tab" else 1
            current = order.index(focus) if focus in order else 0
            self.focused = order[(current+step) % len(order)]
        elif key == "Escape":
            self.action("back" if self.dialog else "cancel")
        elif key in ("Return", "KP_Enter") or (key == "space" and focus != "edit"):
            if (focus in FIELDS and key != "space") or focus == "tabs":
                self.action("ok")
            else:
                self.action("confirm" if focus == "edit" else focus)
        elif self.dialog:
            if focus == "edit":
                if key == "BackSpace":
                    self.entry = self.entry[:-1]
                elif len(self.entry) < 64:
                    from gi.repository import Gdk
                    code = Gdk.keyval_to_unicode(Gdk.keyval_from_name(key))
                    if code and chr(code).isprintable():
                        self.entry += chr(code)
                self.warning = ""
        elif key == "F1":
            self.action("help")
        elif alt and not self.tab and key.lower() in ("a", "d", "m", "s"):
            self.action({"a": "save", "d": "delete", "m": "monitor", "s": "scheme"}[key.lower()])
        elif focus == "tabs" and key in ("Right", "Left"):
            self.tab = 1-self.tab
        elif focus in FIELDS:
            if key == "F4" or alt and key == "Down":
                self.action(focus)
            else:
                n = len(self.choices(focus))
                self.scroll({"Up": -1, "Down": 1, "Home": -n, "End": n}.get(key, 0))
