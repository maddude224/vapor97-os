"""Control Panel for the desktop surfaces in the current session."""
from gi.repository import Gdk, Gtk
import chrome


def icon(key, scale=1):
    art = Gtk.DrawingArea(content_width=16 * scale, content_height=16 * scale,
                          halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)

    def draw(_, cr, width, height):
        cr.save()
        cr.scale(scale, scale)
        chrome._icon(cr, key)
        cr.restore()

    art.set_draw_func(draw)
    return art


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
        self.states = {}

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
        if self.window is None:
            return
        visible = 0
        for card, label in self.states.items():
            visible += int(card.get_visible())
            label.set_text("Covered" if not card.get_visible() and card.state != "closed" else {
                "normal": "Open", "large": "Maximized", "rolled": "Minimized", "closed": "Closed"
            }[card.state])
        self.status.set_text(f"{visible} of {len(self.cards)} panels visible")

    def open(self):
        if self.window is None:
            self.build()
        self.refresh()
        self.window.present()

    def build(self):
        self.window = win = Gtk.Window(title="Control Panel", decorated=False,
                                       default_width=624, default_height=445)
        win.set_hide_on_close(True)
        win.add_css_class("control")
        frame = box("card", True, spacing=1)
        win.set_child(frame)

        def zoom():
            chrome.toggle_maximized(win, "org.vapor98se.Panels")

        title = chrome.caption("Control Panel", win.hide, zoom, win.close,
                               draggable=True, icon="panels")
        frame.append(title)
        keys = Gtk.EventControllerKey()

        def on_key(_, key, code, state):
            if key == Gdk.KEY_Escape:
                win.close()
                return True
            return False

        keys.connect("key-pressed", on_key)
        win.add_controller(keys)
        actions = box("raised-strip", spacing=3)
        for label, mode in (("Restore All", "normal"), ("Minimize All", "rolled"), ("Close All", "closed")):
            command = Gtk.Button(label=label)
            command.connect("clicked", lambda _, target=mode: self.change_all(target))
            actions.append(command)
        frame.append(actions)
        address = box("raised-strip", spacing=7)
        address.append(Gtk.Label(label="Address", margin_start=4))
        field = box("panel-inset", spacing=4, hexpand=True)
        field.append(icon("panels"))
        field.append(Gtk.Label(label="Control Panel"))
        address.append(field)
        frame.append(address)
        body = box("panel-inset", vexpand=True)
        frame.append(body)
        side = box("panel-sky", True, spacing=4, width_request=152)
        folder = icon("panels", 2)
        folder.set_halign(Gtk.Align.START)
        side.append(folder)
        header = Gtk.Label(label="Control\nPanel", xalign=0)
        header.add_css_class("panel-name")
        side.append(header)
        side.append(box("panel-rule", height_request=1, margin_bottom=14))
        for note in ("Click an icon to\nopen or hide its\ndesktop panel.",
                     "Use Restore All to\nreturn to the\noriginal layout."):
            label = Gtk.Label(label=note, xalign=0, margin_bottom=9)
            label.add_css_class("panel-info")
            side.append(label)
        body.append(side)
        grid = box("panel-grid", True, homogeneous=True, hexpand=True, vexpand=True)
        body.append(grid)
        for start in range(0, len(self.cards), 3):
            row = Gtk.Box(homogeneous=True)
            for card in self.cards[start:start + 3]:
                tile = Gtk.Button()
                tile.add_css_class("panel-tile")
                item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
                item.append(icon(card.icon, 2))
                name = "CD Player" if card.icon == "music" else card.title_text
                item.append(Gtk.Label(label=name))
                self.states[card] = state = Gtk.Label()
                state.add_css_class("state")
                item.append(state)
                tile.set_child(item)
                tile.connect("clicked", lambda _, c=card:
                             self.change(c, "closed" if c.get_visible() and c.state == "normal" else "normal"))
                row.append(tile)
            grid.append(row)
        if not self.cards:
            grid.append(Gtk.Label(label="Increase display size to show desktop panels."))
        status = Gtk.Box(spacing=2)
        counter = box("panel-status", hexpand=True)
        self.status = Gtk.Label()
        counter.append(self.status)
        status.append(counter)
        location = box("panel-status", spacing=5, width_request=172)
        location.append(icon("computer"))
        location.append(Gtk.Label(label="My Computer"))
        status.append(location)
        frame.append(status)
