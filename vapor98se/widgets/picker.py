#!/usr/bin/env python3
"""A Win98-style music library. All commands go to the separate local player."""
import os
from pathlib import Path
import sys

os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ.setdefault("GTK_THEME", "Adwaita")

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from chrome import caption, toggle_maximized
import icons
from music import control, current, read_library

APP_ID = "org.vapor98se.DellMusic"
ASSETS = Path(__file__).resolve().parent
IDLE_ART = str(ASSETS / "idle.png")
ART_SIZE = 154
COLUMNS = (("track", "Track", 55), ("title", "Title", 0), ("artist", "Artist", 151),
           ("album", "Album", 150), ("duration", "Time", 56))
CSS = """
window { background: #c0c0c0; color: black; }
.frame98 {
    background: #c0c0c0;
    border: 1px solid;
    border-color: #dfdfdf #000 #000 #dfdfdf;
    box-shadow: inset 1px 1px white, inset -1px -1px #808080;
    padding: 3px;
}
.client, .client * {
    font-family: "MS Sans Serif", Tahoma, "Liberation Sans", Arial, sans-serif;
    font-size: 12px;
    border-radius: 0;
    text-shadow: none;
    -gtk-icon-shadow: none;
    transition: none;
}
.client { padding-top: 2px; }
.strip {
    background: #c0c0c0;
    color: black;
    border-top: 1px solid white;
    border-left: 1px solid white;
    border-right: 1px solid #808080;
    border-bottom: 1px solid #808080;
    padding: 1px 2px;
}
.grip, .divider {
    border-left: 1px solid white;
    border-right: 1px solid #808080;
    min-width: 1px;
    margin: 1px 3px 1px 0;
}
.divider {
    min-width: 0;
    border-left-color: #808080;
    border-right-color: white;
    margin: 2px 4px;
}
.client menubar { padding: 0; color: black; background: #c0c0c0; box-shadow: none; }
.client menubar > item { padding: 1px 7px; min-height: 15px; border: 1px solid transparent; }
.client menubar > item:hover { border-color: white #808080 #808080 white; }
.client menubar > item:active { border-color: #808080 white white #808080; }
.client button, .client scale slider, .client scrollbar slider, .client popover > contents {
    background: #c0c0c0;
    color: black;
    border: 1px solid;
    border-color: white #000 #000 white;
    box-shadow: inset 1px 1px #dfdfdf, inset -1px -1px #808080;
}
.client button { padding: 2px 7px; min-height: 15px; min-width: 12px; }
.client button:active, .client button:checked, .client scale slider:active {
    border-color: #000 white white #000;
    box-shadow: inset 1px 1px #808080, inset -1px -1px #dfdfdf;
}
.client button:focus-visible { outline: 1px dotted black; outline-offset: -4px; }
.client button:disabled { color: #808080; text-shadow: 1px 1px white; }
.client button:disabled drawingarea { opacity: 0.4; }
.client button.tool {
    min-width: 55px;
    padding: 1px 3px;
    border-color: transparent;
    box-shadow: none;
}
.client button.tool:hover { border-color: white #808080 #808080 white; }
.client button.tool:active {
    border-color: #808080 white white #808080;
    padding: 2px 2px 0 4px;
}
.client button.tool:disabled { border-color: transparent; }
.client .recess, .client searchentry, .client scale trough {
    border: 1px solid;
    border-color: #808080 white white #808080;
    box-shadow: inset 1px 1px black, inset -1px -1px #dfdfdf;
    background: white;
    color: black;
    padding: 1px;
}
.client searchentry { min-height: 17px; padding: 1px 4px; }
.client searchentry text { background: white; color: black; }
.client searchentry placeholder { color: #666; }
.client selection { background: #000080; color: white; }
.client dropdown button { padding: 1px 4px; min-height: 17px; }
.client dropdown arrow { color: black; }
.client dropdown popover listview { background: white; color: black; }
.client dropdown popover row:selected, .client dropdown popover row:hover,
.client popover modelbutton:hover { background: #000080; color: white; }
.client popover modelbutton { min-height: 20px; padding: 1px 7px; }
.client .body98 { margin-top: 2px; background: white; }
.client .side { background: white; padding: 0 0 8px; }
.client .sky {
    background-color: white;
    background-image: linear-gradient(to right, rgba(255,255,255,0.0), white 96%),
                      linear-gradient(to bottom, rgba(255,255,255,0.0) 12%, white 100%), url("@CLOUDS@");
    background-size: 100% 100%, 100% 100%, 215px 121px;
    background-position: left top;
    background-repeat: no-repeat;
    background-origin: border-box;
    padding: 11px 14px 5px;
}
.client .headline { font-size: 22px; font-weight: bold; color: black; }
.client .rainbow {
    min-height: 1px;
    background: linear-gradient(to right, #ff4040 12%, #ffd900 26%, #3adb07 50%, #00ffff 65%, #0066ff 84%, white 96%);
}
.client .info { padding: 11px 14px 3px; }
.client .name { color: black; font-size: 14px; font-weight: bold; }
.client .artist { color: #000080; }
.client .album { color: #333; }
.client .status { color: #000080; font-weight: bold; margin-top: 5px; }
.client .elapsed, .client .duration { color: black; font-variant-numeric: tabular-nums; }
.client .sleeve { background: white; color: #000080; }
.client scale { padding: 6px 8px; }
.client scale trough { background: #c0c0c0; padding: 0; min-height: 4px; }
.client scale highlight { background: #000080; min-height: 3px; }
.client scale slider { min-width: 10px; min-height: 16px; margin: -7px -6px; }
.client .headings { background: #c0c0c0; }
.client .headings button { padding: 2px 5px; min-height: 16px; }
.client .tracks { color: black; background: white; }
.client .tracks > row { padding: 0; margin: 0; color: black; min-height: 23px; border: none; }
.client .tracks > row:hover { background: #eef6ff; color: #000080; }
.client .tracks > row:selected { background: #000080; color: white; }
.client .tracks > row:focus-visible { outline: 1px dotted white; outline-offset: -1px; }
.client .cell { padding: 2px 6px; }
.client .playing { color: #000080; font-weight: bold; }
.client .tracks > row:selected .playing { color: white; }
.client .empty { color: black; padding: 10px; }
.client scrollbar, .client scrollbar trough { background: #dfdfdf; }
.client scrollbar slider { min-width: 13px; min-height: 28px; margin: 0; }
.client .foot { margin-top: 2px; }
.client .panel {
    padding: 2px 5px;
    min-height: 15px;
    border: 1px solid;
    border-color: #808080 white white #808080;
    color: black;
}
.client .error { color: #800000; }
tooltip { background: #ffffe1; color: black; border: 1px solid black; }
tooltip label { color: black; }
""".replace("@CLOUDS@", (ASSETS / "clouds.jpg").as_uri()).encode()


def draw_tool(_area, cr, width, height, name):
    """Small indexed-color toolbar graphics in a fixed 22-pixel grid."""
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    cr.translate((width - 22) // 2, (height - 22) // 2)

    def color(rgb):
        cr.set_source_rgb((rgb >> 16) / 255, ((rgb >> 8) & 255) / 255, (rgb & 255) / 255)

    def rect(x, y, w, h, rgb):
        color(rgb)
        cr.rectangle(x, y, w, h)
        cr.fill()

    def triangle(x, direction, fill):
        for j in range(15):
            size = 1 + min(j, 14-j) * 3 // 2
            left = x if direction > 0 else x-size+1
            rect(left, 4+j, size, 1, 0)
            if 1 < j < 13:
                rect(left+1, 4+j, size-2, 1, 0xFFFFFF if j == 2 else fill)

    if name in ("Previous", "Next", "Play"):
        triangle(17 if name == "Previous" else 5 if name == "Next" else 6,
                 -1 if name == "Previous" else 1, 0x00BC42 if name == "Play" else 0x1084D0)
        if name != "Play":
            x = 4 if name == "Previous" else 16
            rect(x, 4, 3, 15, 0)
            rect(x+1, 5, 1, 13, 0x33C3FF)
    elif name in ("Pause", "Stop"):
        for x in ((4, 12) if name == "Pause" else (4,)):
            w = 6 if name == "Pause" else 14
            rect(x, 4, w, 14, 0)
            rect(x+1, 5, w-2, 12, 0x000080 if name == "Pause" else 0xAD0000)
            rect(x+1, 5, w-3, 11, 0x1084D0 if name == "Pause" else 0xFF3030)
            rect(x+1, 5, w-3, 1, 0xFFFFFF)
    elif name == "Find":
        for i in range(7):
            rect(11+i, 11+i, 4, 4, 0)
            rect(12+i, 12+i, 2, 2, 0x868686)
        for r, rgb in ((7, 0), (6, 0x808080), (5, 0xFFFFFF), (4, 0x5CE4FF)):
            color(rgb)
            cr.arc(8, 8, r, 0, 6.284)
            cr.fill()
        rect(5, 6, 2, 3, 0xFFFFFF)
        rect(7, 5, 2, 1, 0xFFFFFF)
    elif name == "Shuffle":
        for sign, rgb in ((-1, 0x169300), (1, 0x0000D0)):
            for i in range(14):
                rect(i+2, 10 + sign * max(-5, min(i-6, 5)), 3, 2, rgb)
            for i in range(5):
                rect(16+i, 6+sign*5+i, 1, 9-2*i, rgb)
    elif name == "Rescan":
        rect(4, 1, 14, 19, 0)
        rect(5, 2, 12, 17, 0xFFFFFF)
        rect(16, 2, 1, 17, 0x808080)
        for j in (5, 10, 15):
            rect(7, j, 8, 1, 0xC0C0C0)
        for x, y, s, rgb in ((2, 6, 1, 0x008000), (19, 14, -1, 0x0000B8)):
            rect(x if s > 0 else x-10, y, 11, 2, rgb)
            for i in range(4):
                rect(x+s*(10+i), y-3+i, 1, 8-2*i, rgb)
    elif name == "Locate":
        for i in range(3):
            rect(4, 4+i*5, 14, 4, 0x808080)
            rect(5, 5+i*5, 12, 2, 0x000080 if i == 1 else 0xFFFFFF)
        for i in range(5):
            rect(1+i, 6+i, 1, 9-2*i, 0xED1F00)


def toolbar_button(parent, text, action, tip):
    button = Gtk.Button(tooltip_text=tip)
    button.add_css_class("tool")
    column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    glyph = Gtk.DrawingArea(content_width=22, content_height=22)
    name = Gtk.Label(label=text)
    column.append(glyph)
    column.append(name)
    button.set_child(column)
    button.connect("clicked", lambda *_: action())
    parent.append(button)

    def update(value):
        if name.get_text() != value:
            name.set_text(value)
        glyph.set_draw_func(draw_tool, value)
        glyph.queue_draw()

    button.set_tool = update
    update(text)
    return button

def label(text="", style="", expand=False):
    item = Gtk.Label(label=text, xalign=0, hexpand=expand)
    if style:
        item.add_css_class(style)
    if expand:
        item.set_ellipsize(Pango.EllipsizeMode.END)
    return item


def mmss(seconds):
    minutes, sec = divmod(max(0, int(seconds or 0)), 60)
    return f"{minutes}:{sec:02d}"


def title(song):
    return song.get("title") or os.path.basename(song.get("path", ""))


def details(song):
    return "   /   ".join(v for v in (song.get("artist"), song.get("album")) if v)


def matching(songs, query, scope):
    terms = query.casefold().split()
    if not terms:
        return list(songs)
    result = []
    for path, song in songs.items():
        text = (f"{title(song)} {details(song)}" if not scope else
                title(song) if scope == "title" else song.get(scope) or "")
        folded = text.casefold()
        if all(term in folded for term in terms):
            result.append(path)
    return result


class Picker(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Dell Music", decorated=False,
                         default_width=932, default_height=596)
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(self.get_display(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.songs, self.visible = {}, {}
        self.state, self.revision, self.art = {}, object(), None
        self.order, self.descending = None, False
        self.pending_seek = None
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.add_css_class("frame98")
        self.set_child(root)
        self.header = caption("Dell Music", self.minimize, self.toggle_size, self.close,
                              draggable=True, icon="music")
        root.append(self.header)
        client = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, vexpand=True)
        client.add_css_class("client")
        root.append(client)

        def strip(spacing=0):
            bar = Gtk.Box(spacing=spacing)
            bar.add_css_class("strip")
            grip = Gtk.Box()
            grip.add_css_class("grip")
            bar.append(grip)
            client.append(bar)
            return bar

        menu = strip()
        menu.append(self.make_menus())
        toolbar = strip()
        def divider():
            edge = Gtk.Box()
            edge.add_css_class("divider")
            toolbar.append(edge)

        self.prev = toolbar_button(toolbar, "Previous", lambda: self.send("previous"), "Previous track")
        self.play = toolbar_button(toolbar, "Play", self.toggle, "Play or pause   Ctrl+Space")
        self.stop = toolbar_button(toolbar, "Stop", lambda: self.send("stop"), "Stop playback")
        self.next = toolbar_button(toolbar, "Next", lambda: self.send("next"), "Next track")
        self.shuffle = toolbar_button(toolbar, "Shuffle", lambda: self.send("shuffle"), "Shuffle the library")
        divider()
        toolbar_button(toolbar, "Find", self.find, "Find a track   Ctrl+F")
        self.locate = toolbar_button(toolbar, "Locate", self.locate_track, "Find the current track in the list")
        self.scan = toolbar_button(toolbar, "Rescan", lambda: self.send("rescan"), "Refresh the music index   F5")

        address = strip(4)
        self.search = Gtk.SearchEntry(hexpand=True, placeholder_text="Track, artist or album")
        self.scope = Gtk.DropDown.new_from_strings(["All fields", "Artist", "Album", "Track"])
        address.append(label("Find"))
        address.append(self.search)
        address.append(label("in"))
        address.append(self.scope)

        body = Gtk.Box(vexpand=True)
        body.add_css_class("recess")
        body.add_css_class("body98")
        client.append(body)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, width_request=193, hexpand=False)
        side.add_css_class("side")
        body.append(side)
        sky = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        sky.add_css_class("sky")
        logo = Gtk.DrawingArea(content_width=32, content_height=32, halign=Gtk.Align.START)
        logo.set_draw_func(icons.draw, "music")
        sky.append(logo)
        sky.append(label("Now Playing", "headline"))
        side.append(sky)
        rule = Gtk.Box()
        rule.add_css_class("rainbow")
        side.append(rule)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info.add_css_class("info")
        side.append(info)
        cover_frame = Gtk.Overlay(halign=Gtk.Align.START)
        cover_frame.add_css_class("recess")
        cover_frame.set_child(Gtk.DrawingArea(content_width=ART_SIZE, content_height=ART_SIZE))
        self.cover = Gtk.Picture(can_shrink=True, content_fit=Gtk.ContentFit.CONTAIN)
        self.cover.add_css_class("sleeve")
        cover_frame.add_overlay(self.cover)
        info.append(cover_frame)
        self.song, self.artist = label("", "name", True), label("", "artist", True)
        self.album, self.status = label("", "album", True), label("", "status", True)
        for item in (self.song, self.artist, self.album, self.status):
            item.set_max_width_chars(12)
            info.append(item)
        self.seek = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 0.1)
        self.seek.set_draw_value(False)
        self.seek.set_hexpand(True)
        self.seek.set_tooltip_text("Seek within the current track")
        self.seek.connect("change-value", self.seek_changed)
        info.append(self.seek)
        times = Gtk.Box()
        self.elapsed, self.duration = label("", "elapsed"), label("", "duration")
        self.duration.set_hexpand(True)
        self.duration.set_xalign(1)
        times.append(self.elapsed)
        times.append(self.duration)
        info.append(times)

        library = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, vexpand=True, hexpand=True)
        body.append(library)
        headings = Gtk.Box()
        headings.add_css_class("headings")
        self.headings = {}
        for field, text, width in COLUMNS:
            b = Gtk.Button(hexpand=not width)
            if width:
                b.set_size_request(width, -1)
            cell = label(text)
            cell.set_ellipsize(Pango.EllipsizeMode.END)
            cell.set_max_width_chars(2)
            b.set_child(cell)
            b.set_tooltip_text("Sort by " + text.lower())
            b.connect("clicked", lambda _, key=field: self.sort(key))
            self.headings[field] = cell
            headings.append(b)
        # Leave the same space as the vertical scroll bar.
        headings.append(Gtk.Box(width_request=16))
        library.append(headings)
        self.model = Gtk.StringList.new([])
        self.selection = Gtk.SingleSelection.new(self.model)
        self.selection.set_autoselect(False)
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self.setup_row)
        factory.connect("bind", self.bind_row)
        factory.connect("unbind", lambda _, item: self.visible.pop(item, None))
        self.list = Gtk.ListView(model=self.selection, factory=factory, single_click_activate=True)
        self.list.connect("activate", lambda _, i: self.send("play", self.model.get_string(i)))
        self.scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                        vscrollbar_policy=Gtk.PolicyType.ALWAYS, overlay_scrolling=False)
        self.scroll.set_child(self.list)
        self.list.add_css_class("tracks")
        library.append(self.scroll)
        self.empty = label("", "empty")
        self.empty.set_vexpand(True)
        self.empty.set_halign(Gtk.Align.CENTER)
        self.empty.set_wrap(True)
        library.append(self.empty)
        footer = Gtk.Box(spacing=2)
        footer.add_css_class("foot")
        client.append(footer)
        self.message = label("", "panel", True)
        self.count = label("", "panel")
        footer.append(self.message)
        footer.append(self.count)
        footer.append(label("Dell Music", "panel"))
        self.search.connect("search-changed", self.filter)
        self.search.connect("activate", lambda *_: self.first())
        self.scope.connect("notify::selected", self.filter)
        self.search.set_key_capture_widget(self)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.tick()
        self.timer = GLib.timeout_add_seconds(1, self.tick)
        self.connect("close-request", self.cleanup)

    def make_menus(self):
        menu = Gio.Menu()
        groups = [
            ("_File", [("_Rescan library", lambda: self.scan.activate()),
                       ("_Minimize", self.minimize), ("_Close", self.close)]),
            ("_Edit", [("_Find…", self.find), ("_Clear search", lambda: self.search.set_text("")),
                       ("C_opy track title", self.copy_title)]),
            ("_View", [("_Locate current track", self.locate_track),
                       ("_Library order", lambda: self.sort(None))]),
            ("_Play", [("Play or _pause", self.toggle), ("_Stop", lambda: self.stop.activate()),
                       ("P_revious", lambda: self.prev.activate()), ("_Next", lambda: self.next.activate()),
                       ("S_huffle", lambda: self.shuffle.activate())]),
            ("_Help", [("_Keyboard shortcuts", self.shortcuts)]),
        ]
        for index, (name, items) in enumerate(groups):
            submenu = Gio.Menu()
            for subindex, (text, action) in enumerate(items):
                key = f"menu-{index}-{subindex}"
                entry = Gio.SimpleAction.new(key, None)
                entry.connect("activate", lambda _a, _p, fn=action: fn())
                self.add_action(entry)
                submenu.append(text, "win." + key)
            menu.append_submenu(name, submenu)
        return Gtk.PopoverMenuBar.new_from_model(menu)

    def find(self):
        self.search.grab_focus()
        self.search.select_region(0, -1)

    def shortcuts(self):
        dialog = Gtk.AlertDialog(message="Dell Music keyboard shortcuts")
        dialog.set_detail("Ctrl+F    Find a track\nEnter    Play the first match\nCtrl+Space    Play or pause\n"
                          "F5    Rescan library\nEsc    Clear the search or close the window")
        dialog.show(self)

    def copy_title(self):
        item = self.selection.get_selected_item()
        song = self.songs.get(item.get_string(), {}) if item else self.state
        if title(song):
            self.get_clipboard().set(title(song))

    def locate_track(self):
        path = self.state.get("path")
        if path not in self.songs:
            return
        self.search.set_text("")
        self.filter()
        index = next(i for i in range(self.model.get_n_items()) if self.model.get_string(i) == path)
        self.selection.set_selected(index)
        self.list.scroll_to(index, Gtk.ListScrollFlags.FOCUS, None)

    def minimize(self):
        # Hyprland has no conventional minimized window shelf. Keep the window
        # registered with Gtk.Application so opening My Music restores its query.
        self.set_visible(False)
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None

    def reopen(self):
        if self.timer is None:
            self.tick()
            self.timer = GLib.timeout_add_seconds(1, self.tick)
        self.present()
        self.search.grab_focus()

    def cleanup(self, *_):
        if self.timer is not None:
            GLib.source_remove(self.timer)
        if self.pending_seek is not None:
            GLib.source_remove(self.pending_seek)
        return False

    def toggle_size(self):
        toggle_maximized(self, APP_ID)

    def seek_changed(self, _scale, _scroll, value):
        # Only send the final position during a rapid drag.
        if self.pending_seek is not None:
            GLib.source_remove(self.pending_seek)
        path = self.state.get("path")
        percent = min(100, max(0, value))
        self.elapsed.set_text(mmss(percent * (self.state.get("duration") or 0) / 100))
        self.pending_seek = GLib.timeout_add(120, self.finish_seek, path, percent)
        return False

    def finish_seek(self, path, percent):
        self.pending_seek = None
        if path and self.state.get("path") == path:
            self.send("seek", percent)
        return False

    def key(self, _ctl, key, _code, mods):
        if key == Gdk.KEY_F5:
            self.scan.activate()
            return True
        if key == Gdk.KEY_Escape:
            if self.search.get_text():
                self.search.set_text("")
            else:
                self.close()
            return True
        if key == Gdk.KEY_space and mods & Gdk.ModifierType.CONTROL_MASK:
            self.toggle()
            return True
        if key == Gdk.KEY_f and mods & Gdk.ModifierType.CONTROL_MASK:
            self.find()
            return True
        return False

    def setup_row(self, _factory, item):
        row = Gtk.Box()
        row.cells = {}
        for key, _, width in COLUMNS:
            cell = label("", "cell", not width)
            cell.set_ellipsize(Pango.EllipsizeMode.END)
            cell.set_max_width_chars(2)
            if width:
                cell.set_size_request(width, -1)
            row.append(cell)
            row.cells[key] = cell
        row.set_cursor_from_name("pointer")
        item.set_child(row)

    def bind_row(self, _factory, item):
        row = item.get_child()
        song = self.songs[item.get_item().get_string()]
        self.visible[item] = (row, song)
        row.cells["title"].set_text(title(song))
        row.cells["artist"].set_text(song.get("artist") or "")
        row.cells["album"].set_text(song.get("album") or "")
        row.cells["duration"].set_text(mmss(song["duration"]) if song["duration"] else "—")
        row.set_tooltip_text(f"{title(song)}\n{details(song)}")
        self.mark(row, song)

    def mark(self, row, song):
        number = row.cells["track"]
        if song["path"] == self.state.get("path") and self.state.get("status") in ("Playing", "Paused"):
            number.set_text("▶" if self.state.get("status") == "Playing" else "Ⅱ")
            row.add_css_class("playing")
        else:
            row.remove_css_class("playing")
            number.set_text(f'{song["track"]:02d}' if song.get("track") else "–")

    def sort(self, field):
        self.descending = bool(field and field == self.order and not self.descending)
        self.order = field
        for key, text, _ in COLUMNS:
            suffix = (" ▼" if self.descending else " ▲") if key == field else ""
            self.headings[key].set_text(text + suffix)
        self.filter()

    def filter(self, *_):
        field = ("", "artist", "album", "title")[self.scope.get_selected()]
        paths = matching(self.songs, self.search.get_text(), field)
        if self.order:
            def sort_key(path):
                song = self.songs[path]
                if self.order in ("track", "duration"):
                    return song.get(self.order) or 0
                return (title(song) if self.order == "title" else song.get(self.order) or "").casefold()
            paths.sort(key=sort_key, reverse=self.descending)
        self.model.splice(0, self.model.get_n_items(), paths)
        self.count.set_text(f"{len(paths):,} of {len(self.songs):,} tracks")
        live = self.state.get("status") in ("Playing", "Paused")
        self.play.set_sensitive(live or bool(paths))
        self.scroll.set_visible(bool(paths))
        self.empty.set_visible(not paths)
        self.empty.set_text("No matches. Try another search." if self.songs else
                            "Scanning the Music share…" if self.state.get("scanning") else
                            "No tracks indexed. Check the Dell connection and press Rescan.")
        self.scroll.get_vadjustment().set_value(0)

    def send(self, *args):
        try:
            if not control(*args):
                self.message.set_text("Dell Music is reconnecting. Please try again.")
        except (OSError, ValueError) as exc:
            self.message.set_text(str(exc))

    def first(self):
        # Enter may arrive before the delayed search-changed signal.
        self.filter()
        if self.model.get_n_items():
            self.send("play", self.model.get_string(0))

    def toggle(self):
        if self.state.get("status") in ("Playing", "Paused"):
            self.send("play-pause")
        elif not self.search.get_text() and self.state.get("path") in self.songs:
            self.send("play", self.state["path"])
        else:
            self.first()

    def tick(self):
        old = self.state
        try:
            self.state = state = current() or {}
            if state.get("revision") != self.revision:
                self.songs = {s["path"]: s for s in read_library()}
                self.revision = state.get("revision")
                self.filter()
            elif not self.songs and old.get("scanning") != state.get("scanning"):
                self.filter()
        except (OSError, ValueError) as exc:
            self.message.set_text(str(exc))
            return True
        song = self.songs.get(state.get("path"), state)
        status = state.get("status", "Stopped")
        live = status in ("Playing", "Paused")
        playing = status == "Playing"
        length = state.get("duration") or 0
        position = state.get("position") or 0
        track = song.get("track")
        badge = status if live else "Stopped"
        self.status.set_text(f"{badge}    Track {track:02d}" if track else badge)
        for widget, text in ((self.song, title(song) or "Choose a track"),
                             (self.artist, song.get("artist") or ""), (self.album, song.get("album") or "")):
            widget.set_text(text)
            widget.set_tooltip_text(text or None)
        self.duration.set_text(mmss(length))
        self.seek.set_sensitive(live and length > 0)
        if self.pending_seek is None:
            self.elapsed.set_text(mmss(position))
            self.seek.set_value(position * 100 / length if length else 0)
        if status != old.get("status"):
            self.play.set_tool("Pause" if playing else "Play")
        self.locate.set_sensitive(state.get("path") in self.songs)
        self.play.set_tooltip_text("Pause   Ctrl+Space" if playing else "Play   Ctrl+Space")
        self.play.set_sensitive(live or bool(self.model.get_n_items()))
        self.prev.set_sensitive(bool(self.songs))
        self.stop.set_sensitive(live)
        self.next.set_sensitive(bool(self.songs))
        self.shuffle.set_sensitive(bool(self.songs))
        self.scan.set_sensitive(not state.get("scanning"))
        error = state.get("error")
        self.message.set_text(error or ("Refreshing the Music library…" if state.get("scanning")
                              else "Click a track to play    •    Ctrl+F to find    •    Enter plays the first match"))
        self.message.set_tooltip_text(error or None)
        self.message.set_css_classes(["panel", "error"] if error else ["panel"])
        if state.get("path") != old.get("path") or status != old.get("status"):
            for row, track in self.visible.values():
                self.mark(row, track)
        art = state.get("art") or IDLE_ART
        if art != self.art:
            for source in (art, IDLE_ART):
                try:
                    self.cover.set_paintable(Gdk.Texture.new_from_filename(source))
                    break
                except GLib.Error:
                    continue
            else:
                self.cover.set_paintable(None)
            self.art = art
        return True


def activate(app):
    window = next((w for w in app.get_windows() if isinstance(w, Picker)), None)
    (window or Picker(app)).reopen()


if __name__ == "__main__":
    GLib.set_prgname(APP_ID)
    application = Gtk.Application(application_id=APP_ID)
    application.connect("activate", activate)
    sys.exit(application.run(sys.argv))
