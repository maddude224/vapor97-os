"""Control Panel for desktop panels and settings."""
import os
from pathlib import Path
import subprocess
import sys

from gi.repository import Gdk, Gtk

import bar_system as system
from explorer import CSS, Explorer
import explorer_model as model
from panel_catalog import APPLETS, WIDGETS

HERE = Path(__file__).resolve().parent
EXISTING = {"themes": ("display", "--appearance"), "power": ("display", "--power")}
CLASSES = {"display":system.DISPLAY_ID, "keyboard":system.KEYBOARD_ID, "mouse":system.MOUSE_ID,
           "network_settings":system.NETWORK_SETTINGS_ID, "system_properties":system.SYSTEM_ID,
           "passwords":"org.vapor98se.Passwords","bluetooth":system.BLUETOOTH_ID,
           "updater":system.UPDATE_ID}


def applet(stem, module):
    name,*args = EXISTING.get(stem,(module,))
    if name:
        # GTK activation can switch workspaces before an older applet gets
        # the command. Bring its existing sheet to this Control Panel first.
        try:
            existing = next((w for w in system.hypr("clients")
                             if w.get("class")==CLASSES[name] and system.regular(w)),None)
            if existing:
                system.window_action(existing["address"],"focus")
                if name!="display":
                    return
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        system.spawn([sys.executable, "-B", str(HERE / (name + ".py")), *args])
    elif stem == "sounds":
        system.launch("sound")


def catalog(cards):
    entries = []
    available = {type(c).__name__:c for c in cards}
    for name,stem,module in APPLETS:
        live = (module or stem in EXISTING or stem == "sounds" or
                stem == "datetime" and "ClockCard" in available)
        kind = "Open this item to change its settings." if live else "This item is not installed."
        if stem == "update":
            kind = "Check for and install updates for Memphis 97."
        entries.append(model.Entry(name, "applet:"+stem, "panel:"+stem, True, kind=kind))
    for key,(name,stem) in WIDGETS.items():
        if key in available:
            card = available[key]
            state = {"closed":"Closed", "normal":"Open", "rolled":"Minimized", "large":"Maximized"}
            entries.append(model.Entry(name, "widget:"+key, "panel:"+stem, True,
                                       kind=state[card.state]+". Open this item to show or hide the panel."))
    entries.append(model.Entry("Bluetooth Devices","applet:bluetooth","panel:bluetooth",True,
                               kind="Add or remove Bluetooth devices and change adapter settings."))
    return model.Listing(model.PANEL,"Control Panel","panel:panel",entries)


def box(style, vertical=False, **kwargs):
    result = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                     **kwargs)
    result.add_css_class(style)
    return result


class PanelManager:
    def __init__(self, width, height):
        self.size = width, height
        self.cards = []
        self.window = None

    def add(self, card):
        card.panel_group = self
        self.cards.append(card)

    def change(self, selected, state):
        # Maximizing a panel temporarily covers only panels on its own side.
        for card in self.cards:
            if card is selected or card.right != selected.right:
                continue
            if card.state == "large":
                card.place("normal", *self.size)
            if state == "large":
                card.set_visible(False)
            elif card.state != "closed" and not card.get_visible():
                card.present()
        selected.place(state, *self.size)
        self.refresh()

    def change_all(self, state):
        for card in self.cards:
            card.place(state, *self.size)
        self.refresh()

    def refresh(self):
        if self.window:
            self.window.sync_items()

    def open(self):
        if self.window is None:
            css = Gtk.CssProvider()
            css.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_USER+1)
            self.window = PanelWindow(self)
        self.refresh()
        self.window.present()
        system.recall_applet("org.vapor98se.Panels")


class PanelWindow(Explorer):
    """Use the same native toolbar, address bar, view and menus as My Computer."""
    def __init__(self, manager):
        self.manager = manager
        self.cards = {type(c).__name__:c for c in manager.cards}
        super().__init__(None, model.PANEL)
        # Two rows of twelve applets leave the last row free for the widgets.
        self.set_default_size(*((1149,373) if manager.size[0]>=1260 else
                                (924,448) if manager.size[0]>=960 else (624,448)))
        self.set_hide_on_close(True)

    def client(self):
        return next((win for win in system.hypr("clients")
                     if win["pid"]==os.getpid() and win["class"]=="org.vapor98se.Panels"),None)

    def sync_items(self):
        self.folder = catalog(self.manager.cards)
        self.items = self.ordered()
        self.redraw()

    def ordered(self):
        entries = list(self.folder.items)
        if self.sort:
            apps = entries[:len(APPLETS)]
            apps.sort(key=lambda e:(getattr(e,self.sort), e.name), reverse=self.descending)
            entries[:len(APPLETS)] = apps
        return entries

    def reset_items(self):
        super().reset_items()
        if self.folder.location == model.PANEL:
            self.items = self.ordered()

    def load(self, path, position=None):
        if path == model.PANEL:
            self.ticket += 1
            self.loaded(self.ticket, position, catalog(self.manager.cards))
        elif path:
            system.explorer(path)

    def address_text(self):
        return "Control Panel"

    def status(self):
        if not self.selected and not self.message:
            return "", "", "My Computer"
        return super().status()

    def disabled(self):
        off = super().disabled() | {"copy","new_window","favorite","hidden"}
        if len(self.selected)!=1:
            off.add("properties")
        elif self.items[next(iter(self.selected))].kind=="This item is not installed.":
            off.update(("open","explore","properties"))
        return off

    def action(self, key):
        states = {"restore-all":"normal","roll-all":"rolled","close-all":"closed"}
        if isinstance(key,str) and key in states:
            self.manager.change_all(states[key])
        elif key in ("open","explore","properties"):
            if len(self.selected)!=1 or key in self.disabled():
                return
            item = self.items[next(iter(self.selected))]
            kind, stem = item.location.split(":",1)
            if kind == "widget":
                card = self.cards[stem]
                self.manager.change(card,"closed" if card.get_visible() and card.state=="normal" else "normal")
            elif stem=="datetime":
                self.manager.change(self.cards["ClockCard"],"large")
            elif stem=="bluetooth":
                applet(stem,"bluetooth")
            else:
                applet(stem, next(m for _,i,m in APPLETS if i==stem))
        elif key == "topics":
            self.show_info("Control Panel",["Double-click an item to open it.",
                "Desktop widgets and Bluetooth Devices are at the end.",
                "Use View to restore, minimize or close them all. "],"panel:panel")
        elif key == "about":
            self.show_info("Control Panel",["Vapor97 OS   Memphis Edition","Control Panel for Omarchy"],"panel:panel")
        elif key not in ("copy","new_window","favorite","hidden"):
            return super().action(key)
        self.redraw()

    def release(self, gesture, count, x, y):
        import display_settings as ds
        key = self.pressed
        if (isinstance(key,tuple) and key[0]=="item" and count==1 and gesture.get_current_button()==1
                and self.hit(x,y)==key and ds.load().single_click):
            self.pressed = None
            self.action("open")
        else:
            super().release(gesture,count,x,y)

    def closing(self,*args):
        super().closing(*args)
        self.check_id = False
        self.popup = self.dialog = self.pressed = None
        self.address.set_visible(False)
        self.set_visible(False)
        return True
