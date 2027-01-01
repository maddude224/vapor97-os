"""Personal shortcuts and recent documents in the Memphis Start menu."""
from datetime import datetime, timezone
from functools import cache
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import url2pathname
from xml.etree import ElementTree

import bar_system as system


SHORTCUTS = system.STATE / "start-programs.json"
CLEARED = system.STATE / "documents-cleared"
XBEL = Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share") / "recently-used.xbel"


def _save(path, data):
    # The taskbar and the property sheet run in different processes.
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise OSError("The Start menu settings file is a symbolic link.")
    stream = tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _valid_id(key):
    return (key and key.endswith(".desktop") and key.isprintable() and
            not key.startswith("-") and "/" not in key and key not in system.OLD_MUSIC_ENTRIES)


def _catalog():
    from gi.repository import Gio
    import bar_face

    result = {}
    for app in Gio.AppInfo.get_all():
        key, label = app.get_id(), app.get_display_name()
        if app.should_show() and _valid_id(key) and label:
            result[key] = (bar_face.app_icon(label), label)
    return result


def _shortcuts():
    try:
        data = json.loads(SHORTCUTS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {key: name.strip() for key, name in data.items()
            if _valid_id(key) and isinstance(name, str) and name.isprintable()
            and name.strip() and len(name) <= 128}


def menu_items():
    """Resolve the current .desktop IDs. Keep missing programs editable in Advanced."""
    links = _shortcuts()
    apps = _catalog() if links else {}
    return [(apps[key][0], label, "app:" + key) for key, label in links.items() if key in apps]


def _timestamp(value):
    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return (date if date.tzinfo else date.replace(tzinfo=timezone.utc)).timestamp()
    except (ValueError, OverflowError, OSError):
        return 0


def recent_items():
    """Up to 15 local documents. Never edit the user's shared GTK bookmarks."""
    try:
        tree = ElementTree.parse(XBEL)
    except (OSError, ElementTree.ParseError, LookupError, ValueError):
        return []
    try:
        cutoff = float(CLEARED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cutoff = 0
    stamps = {}
    for node in tree.iter("bookmark"):
        if node.find(".//{*}private") is not None:
            continue
        stamp = max(_timestamp(node.get(field, "")) for field in ("modified", "visited", "added"))
        if stamp <= cutoff:
            continue
        try:
            uri = urlsplit(node.get("href", ""))
            if uri.scheme != "file" or uri.netloc not in ("", "localhost") or uri.query or uri.fragment:
                continue
            path = Path(url2pathname(uri.path))
        except (OSError, ValueError):
            continue
        if path.is_absolute() and str(path).isprintable() and path.suffix.lower() != ".desktop":
            stamps[path] = max(stamps.get(path, 0), stamp)
    rows = []
    for path in sorted(stamps, key=stamps.get, reverse=True):
        try:
            if not path.is_file():
                continue
        except OSError:
            continue
        rows.append(("new", path.name, "recent:" + str(path)))
        if len(rows) == 15:
            break
    return rows


def has_recent():
    return bool(recent_items())


def _clear():
    _save(CLEARED, time.time())


@cache
def _gtk():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gtk
    style = Gtk.CssProvider()
    style.load_from_data(b"""
        window.start-programs, .start-programs * {
            margin: 0; padding: 0; border: none; border-radius: 0; box-shadow: none;
            min-height: 0; min-width: 0; outline: none; transition: none;
        }
        .start-programs button {background: transparent; opacity: 1;}
        .start-programs entry, .start-programs list, .start-programs viewport {
            background: white; color: black; caret-color: black;
            font: 12px "Liberation Sans", sans-serif;
        }
        .start-programs entry selection, .start-programs row:selected {
            background: #000080; color: white;
        }
        .start-programs scrollbar {background: #dfdfdf; min-width: 16px;}
        .start-programs scrollbar slider {
            background: silver; min-width: 14px; min-height: 14px;
            border: 1px solid; border-color: white black black white;
            box-shadow: inset 1px 1px #dfdfdf, inset -1px -1px gray;
        }
    """)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), style,
                                              Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    return Gtk, Gdk


class _Dialog:
    """Use native lists, text editing and focus with the same frame as Keyboard."""
    def __init__(self, parent, title, width, height, lines, icon):
        import cairo
        import bar_face
        import keyboard_face as ui
        Gtk, Gdk = _gtk()
        self.win = Gtk.Window(title=title, transient_for=parent, modal=True,
                              destroy_with_parent=True, decorated=False, resizable=False)
        self.win.add_css_class("start-programs")
        self.fixed = Gtk.Fixed()
        self.win.set_child(self.fixed)
        self.keys = {}
        self.fields = []
        area = self.put(Gtk.DrawingArea(), 0, 0, width, height)
        self.put(Gtk.WindowHandle(), 3, 3, width-25, 18)
        close = self.put(Gtk.Button(focusable=False), width-21, 5, 16, 14)
        close.set_tooltip_text("Close")
        close.connect("clicked", lambda *_: self.win.close())
        close.connect("state-flags-changed", lambda *_: area.queue_draw())

        def draw(_, cr, w, h):
            cr.set_antialias(cairo.ANTIALIAS_NONE)
            pressed = "dismiss" if close.get_state_flags() & Gtk.StateFlags.ACTIVE else None
            ui.frame(cr, (0, 0, w, h), title, pressed, self.win.is_active(), False)
            bar_face.icon(cr, icon, 16, 34, 32)
            for n, text in enumerate(lines):
                ui.font.draw(cr, ui.clipped(text, w-75), 59, 37+n*15)
            for bounds in self.fields:
                ui.bevel(cr, bounds, inset=True, fill=ui.WHITE)

        def key(_, value, code, mods):
            if value == Gdk.KEY_Escape:
                self.win.close()
                return True
            if mods & Gdk.ModifierType.ALT_MASK:
                value = Gdk.keyval_to_lower(value)
            elif value not in (Gdk.KEY_F2, Gdk.KEY_Delete, Gdk.KEY_Insert):
                return False
            target = self.keys.get(value)
            if target and target.get_sensitive():
                target.emit("clicked")
                return True
            return False

        area.set_draw_func(draw)
        self.win.connect("notify::is-active", lambda *_: area.queue_draw())
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", key)
        self.win.add_controller(keys)

    def put(self, widget, x, y, w, h):
        widget.set_size_request(w, h)
        self.fixed.put(widget, x, y)
        return widget

    def button(self, x, y, text, callback, default=False, key=None):
        import keyboard_face as ui
        Gtk, _ = _gtk()
        mnemonic = text.find("_")
        label = text.replace("_", "")
        button = self.put(Gtk.Button(), x, y, 75, 23)
        button.set_name(label.strip("< >.").lower().replace(" ", "-"))
        button.update_property([Gtk.AccessibleProperty.LABEL], [label])
        area = Gtk.DrawingArea()
        button.set_child(area)
        def draw(area, cr, w, h):
            button = area.get_parent()
            ui.button(cr, (0, 0, w, h), label, default=default, mnemonic=mnemonic,
                      down=bool(button.get_state_flags() & Gtk.StateFlags.ACTIVE),
                      focus=button.has_focus(), disabled=not button.get_sensitive())
        area.set_draw_func(draw)
        button.connect("state-flags-changed", lambda *_: area.queue_draw())
        button.connect("clicked", lambda *_: callback())
        if default:
            self.win.set_default_widget(button)
        if mnemonic >= 0:
            self.keys[ord(label[mnemonic].lower())] = button
        if key:
            self.keys[key] = button
        return button

    def entry(self, x, y, w, text=""):
        Gtk, _ = _gtk()
        self.fields.append((x, y, w, 22))
        field = Gtk.Entry(text=text, activates_default=True, max_length=128)
        return self.put(field, x+4, y+2, w-8, 18)

    def listing(self, x, y, w, h, empty):
        Gtk, _ = _gtk()
        self.fields.append((x, y, w, h))
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, overlay_scrolling=False)
        self.put(scroll, x+2, y+2, w-4, h-4)
        listing = Gtk.ListBox(activate_on_single_click=False)
        listing.set_placeholder(Gtk.Label(label=empty, margin_top=6))
        scroll.set_child(listing)
        return listing

    def save(self, fn):
        Gtk, _ = _gtk()
        try:
            fn()
            return True
        except OSError as exc:
            Gtk.AlertDialog(message="Could not save your Start menu changes.", detail=str(exc)).show(self.win)
            return False

    def show(self, focus):
        self.win.present()
        focus.grab_focus()
        return self.win


def _row(listing, key, icon, label):
    import bar_face
    import keyboard_face as ui
    Gtk, _ = _gtk()
    row = Gtk.ListBoxRow()
    row.desktop_id = key
    row.set_tooltip_text(label + "\n" + key)
    row.update_property([Gtk.AccessibleProperty.LABEL], [label])
    area = Gtk.DrawingArea(content_height=20)
    def draw(area, cr, w, h):
        row = area.get_parent()
        selected = row.is_selected()
        ui.rect(cr, 0, 0, w, h, ui.NAVY if selected else ui.WHITE)
        bar_face.icon(cr, icon, 3, 2, 16)
        color = ui.WHITE if selected else ui.BLACK
        ui.font.draw(cr, ui.clipped(label, w-26), 22, 5, color)
        if row.has_focus():
            ui.focus_rect(cr, (0, 0, w, h), color)
    area.set_draw_func(draw)
    row.set_child(area)
    row.connect("state-flags-changed", lambda *_: area.queue_draw())
    listing.append(row)
    return row


def _confirm(parent, title, lines, icon, action):
    dialog = _Dialog(parent, title, 366, 113, lines, icon)
    def accept():
        if dialog.save(action):
            dialog.win.close()
    dialog.button(105, 77, "_Yes", accept)
    no = dialog.button(186, 77, "_No", dialog.win.close, default=True)
    return dialog.show(no)


def _name(parent, key, icon, name, changed, adding=False):
    title = "Select a Title for the Program" if adding else "Rename Shortcut"
    dialog = _Dialog(parent, title, 378, 148,
                     ["Type a name for the shortcut in Start Menu\\Programs.", key], icon)
    entry = dialog.entry(15, 73, 348, name)
    def finish():
        links = _shortcuts()
        links[key] = entry.get_text().strip()
        if dialog.save(lambda: _save(SHORTCUTS, links)):
            dialog.win.close()
            changed(key)
    if adding:
        dialog.button(126, 112, "< _Back", dialog.win.close)
    done = dialog.button(207, 112, "_Finish" if adding else "OK", finish, default=True)
    dialog.button(288, 112, "Cancel", parent.close if adding else dialog.win.close)
    def validate(*_):
        text = entry.get_text().strip()
        done.set_sensitive(bool(text) and text.isprintable())
    entry.connect("changed", validate)
    validate()
    win = dialog.show(entry)
    entry.select_region(0, -1)
    return win


def _add(parent, changed=None):
    dialog = _Dialog(parent, "Create Shortcut", 390, 335, [
        "Choose a program to add to your Programs menu.",
        "Type part of its name to narrow the list."], "programs")
    entry = dialog.entry(15, 75, 360)
    listing = dialog.listing(15, 104, 360, 184, "No matching programs.")
    def added(key):
        dialog.win.close()
        if changed:
            changed(key)
    def choose():
        row = listing.get_selected_row()
        if row:
            key = row.desktop_id
            _name(dialog.win, key, *apps[key], added, adding=True)
    advance = dialog.button(219, 299, "_Next >", choose, default=True)
    dialog.button(300, 299, "Cancel", dialog.win.close)
    listing.connect("row-selected", lambda _, row: advance.set_sensitive(row is not None))
    listing.connect("row-activated", lambda *_: choose())
    apps = _catalog()
    pinned = _shortcuts()
    rows = [_row(listing, key, *apps[key])
            for key in sorted(apps, key=lambda k: apps[k][1].casefold()) if key not in pinned]
    def filter_rows(*_):
        query = entry.get_text().strip().casefold()
        for row in rows:
            row.set_visible(query in apps[row.desktop_id][1].casefold())
        first = next((row for row in rows if row.get_visible()), None)
        listing.select_row(first)
        advance.set_sensitive(first is not None)
    entry.connect("changed", filter_rows)
    filter_rows()
    return dialog.show(entry)


def _manage(parent, advanced):
    _, Gdk = _gtk()
    title = "Exploring - Programs" if advanced else "Remove Shortcuts/Folders"
    dialog = _Dialog(parent, title, 400, 310, [
        "Start Menu\\Programs",
        "Arrange your shortcuts." if advanced else "Select a shortcut and click Remove."], "folder")
    listing = dialog.listing(15, 76, 280, 184, "You have no personal shortcuts.")
    apps = _catalog()
    links = {}

    def refresh(key=None):
        links.clear()
        links.update(_shortcuts())
        while row := listing.get_row_at_index(0):
            listing.remove(row)
        for desktop, name in links.items():
            icon = apps[desktop][0] if desktop in apps else "app"
            _row(listing, desktop, icon, name)
        index = list(links).index(key) if key in links else 0
        row = listing.get_row_at_index(index)
        if row:
            listing.select_row(row)
            row.grab_focus()
        select(listing, row)

    def select(_, row):
        remove.set_sensitive(bool(row))
        if advanced:
            rename.set_sensitive(bool(row))
            up.set_sensitive(bool(row) and row.get_index() > 0)
            down.set_sensitive(bool(row) and row.get_index() < len(links)-1)

    def move(delta):
        row = listing.get_selected_row()
        items = list(links.items())
        index = row.get_index()
        items.insert(index+delta, items.pop(index))
        if dialog.save(lambda: _save(SHORTCUTS, dict(items))):
            refresh(row.desktop_id)

    def change():
        row = listing.get_selected_row()
        if not row:
            return
        key = row.desktop_id
        icon = apps[key][0] if key in apps else "app"
        _name(dialog.win, key, icon, links[key], refresh)

    def delete():
        row = listing.get_selected_row()
        if not row:
            return
        key = row.desktop_id
        def confirm():
            _save(SHORTCUTS, {k: v for k, v in links.items() if k != key})
            refresh()
        _confirm(dialog.win, "Confirm Shortcut Removal", [
            f'Remove "{links[key]}" from the Programs menu?',
            "The program will remain installed."], "programs", confirm)

    remove = dialog.button(310, 105 if advanced else 76, "_Remove", delete, key=Gdk.KEY_Delete)
    if advanced:
        dialog.button(310, 76, "_Add...", lambda: _add(dialog.win, refresh), key=Gdk.KEY_Insert)
        rename = dialog.button(310, 134, "Re_name...", change, key=Gdk.KEY_F2)
        up = dialog.button(310, 181, "Move _Up", lambda: move(-1))
        down = dialog.button(310, 210, "Move _Down", lambda: move(1))
    close = dialog.button(310, 274, "_Close", dialog.win.close, default=True)
    listing.connect("row-selected", select)
    listing.connect("row-activated", lambda *_: change() if advanced else delete())
    refresh()
    return dialog.show(listing.get_selected_row() or close)


def invoke(parent_window, verb):
    if verb == "clear":
        return _confirm(parent_window, "Clear Documents Menu", [
            "Clear the recent documents in the Memphis Start menu?",
            "Your files and other applications' history will be kept."], "documents", _clear)
    if verb == "add":
        return _add(parent_window)
    if verb in ("remove", "advanced"):
        return _manage(parent_window, verb == "advanced")
    raise ValueError(verb)
