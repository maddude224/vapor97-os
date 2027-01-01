#!/usr/bin/env python3
"""Vaporwave 98 SE desktop for Omarchy 4. See ../LICENSE and ../NOTICE.md."""
import calendar
import collections
import datetime
import hashlib
import json
import math
import os
import select
import subprocess
import threading
import time
import sys
import urllib.parse
import urllib.request

# gtk4-layer-shell has to be loaded before libwayland-client, i.e. before GTK is imported: re-exec with LD_PRELOAD
_LS_LIB = "/usr/lib/libgtk4-layer-shell.so"
if os.path.exists(_LS_LIB) and _LS_LIB not in os.environ.get("LD_PRELOAD", ""):
    os.environ["LD_PRELOAD"] = (_LS_LIB + " " + os.environ.get("LD_PRELOAD", "")).strip()
    os.execv(sys.executable, [sys.executable, "-B", os.path.abspath(__file__), *sys.argv[1:]])

# small static widgets: never wake the discrete GPU for them
os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ.setdefault("GDK_BACKEND", "wayland")
# Scope the classic controls to this process.
os.environ["GTK_THEME"] = "Adwaita"

import cairo
import calendar_face
import cd_face
import gi
import psutil
import music

try:
    import numpy as np
except ImportError:  # the audio card is skipped
    np = None

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, GLibUnix, Gtk, Pango  # noqa: E402
from gi.repository import Gtk4LayerShell as LS  # noqa: E402
# gtk4-layer-shell only has to be preloaded into THIS process: every child (bash, git, nmcli, hyprctl...) inherited it and loaded GTK's
# libraries for nothing, which made each spawned command several times slower
os.environ.pop("LD_PRELOAD", None)

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")), "vapor98se-widgets")
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "vapor98se-widgets")
FONT = "Liberation Sans"

# Reference Control Panel colors, at 1:1 logical scale.
BG, CY, CYB, FG = "#c0c0c0", "#000080", "#005ba1", "#000000"
MID, DIM, RED, NAVY = "#404040", "#303030", "#a30000", "#000080"
MONTHS = list(calendar.month_name)[1:]


def rgba(h, a=1.0):
    h = h.lstrip("#")
    return int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a


def setc(cr, h, a=1.0):
    cr.set_source_rgba(*rgba(h, a))


def label(text="", css=None, xalign=0.0, ellipsize=False):
    lb = Gtk.Label(label=text, xalign=xalign)
    if css:
        for c in css.split():
            lb.add_css_class(c)
    if ellipsize:
        lb.set_ellipsize(Pango.EllipsizeMode.END)
    return lb


def draw_text(cr, text, x, y, size, color, bold=False, align="left", alpha=1.0):
    cr.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(round(size * 1.27))
    ext = cr.text_extents(text)
    if align == "center":
        x -= ext.width / 2 + ext.x_bearing
    elif align == "right":
        x -= ext.width + ext.x_bearing
    setc(cr, color, alpha)
    cr.move_to(x, y)
    cr.show_text(text)
    cr.new_path()  # show_text leaves a current point: the next arc would be joined to it by a line


# --------------------------------------------------------------------------------------------- shared data
class Stats:
    """CPU / RAM / disk numbers, refreshed every 2 s, with a short history for the graph."""
    N = 60

    def __init__(self):
        self.cpu = self.ram = self.ssd = 0.0
        self.ram_used = 0.0
        self.cpu_hist = collections.deque([0.0] * self.N, maxlen=self.N)
        self.ram_hist = collections.deque([0.0] * self.N, maxlen=self.N)
        psutil.cpu_percent(None)
        self.refresh()

    def refresh(self):
        self.cpu = psutil.cpu_percent(None)
        vm = psutil.virtual_memory()
        self.ram, self.ram_used = vm.percent, (vm.total - vm.available) / 2**30
        try:
            self.ssd = psutil.disk_usage("/").percent
        except OSError:
            pass
        self.cpu_hist.append(self.cpu)
        self.ram_hist.append(self.ram)


# --------------------------------------------------------------------------------------------- card window
class Card(Gtk.Window):
    """A borderless layer-shell window: `tag` header line + `self.body` box."""

    def __init__(self, app, tag, w, h, x, y, right=False, keyboard=False, monitor=None):
        super().__init__()
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_default_size(w, h)
        self.add_css_class("gw")
        LS.init_for_window(self)
        LS.set_namespace(self, "vapor98se-widgets")
        # BOTTOM, not BACKGROUND: layers of one level stack by creation order, so a wallpaper daemon (awww) that
        # starts after us covers every card on BACKGROUND (only the to-do, on BOTTOM, stayed visible). BOTTOM is
        # always above the wallpaper and below all windows. The to-do entry also needs keyboard focus, which
        # compositors only hand to layers above BACKGROUND.
        LS.set_layer(self, LS.Layer.BOTTOM)
        LS.set_anchor(self, LS.Edge.TOP, True)
        LS.set_anchor(self, LS.Edge.RIGHT if right else LS.Edge.LEFT, True)
        LS.set_margin(self, LS.Edge.TOP, y)
        LS.set_margin(self, LS.Edge.RIGHT if right else LS.Edge.LEFT, x)
        LS.set_keyboard_mode(self, LS.KeyboardMode.ON_DEMAND if keyboard else LS.KeyboardMode.NONE)
        if monitor is not None:
            LS.set_monitor(self, monitor)

        from chrome import caption
        self.normal_width, self.normal_height = w, h
        self.origin = x, y
        self.right = right
        self.title_text = tag
        self.state = "normal"
        self.panel_group = None
        self.icon = {
            "MediaCard": "music", "NetCard": "network", "ClockCard": "clock",
            "CalendarCard": "calendar", "GraphCard": "graph", "AudioCard": "audio",
            "TodoCard": "tasks", "RingsCard": "computer", "DiskCard": "disk",
        }[type(self).__name__]
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        card.add_css_class("card")
        self.head = caption(tag, self.roll, self.enlarge, self.dismiss, icon=self.icon)
        card.append(self.head)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.body.add_css_class("body")
        self.body.set_vexpand(True)
        card.append(self.body)
        self.set_child(card)

    def roll(self):
        self.panel_group.change(self, "normal" if self.state == "rolled" else "rolled")

    def enlarge(self):
        self.panel_group.change(self, "normal" if self.state == "large" else "large")

    def dismiss(self):
        self.panel_group.change(self, "closed")

    def place(self, state, width, height):
        # Occupy at most the matching side stack on a 32:9 display.
        self.state = state
        big = state == "large"
        small = state == "rolled"
        self.body.set_visible(not small)
        self.head.set_maximized(big)
        self.head.set_minimized(small)
        x, y = self.origin
        if big:
            y = 36
            width = max(self.normal_width, min(910, int(width * .21875) - x - 30))
            height = max(self.normal_height, height - 130)
        else:
            width, height = self.normal_width, (26 if small else self.normal_height)
        if self.icon == "music":
            side = max(self.COVER, min(width - 44, height - 260)) if big else self.COVER
            self.cover.set_size_request(side, side)
            if big:
                height = min(height,side+256)
        LS.set_margin(self, LS.Edge.TOP, y)
        self.set_default_size(width, height)
        if state == "closed":
            self.set_visible(False)
        elif not self.get_visible():
            self.present()

    def area(self, draw, w=-1, h=-1):
        da = Gtk.DrawingArea()
        da.set_content_width(max(w, 0))
        da.set_content_height(max(h, 0))
        da.set_draw_func(draw)
        return da


# --------------------------------------------------------------------------------------------- clock
class ClockCard(Card):
    def __init__(self, app, **kw):
        super().__init__(app, "Date and Time", **kw)
        from clock_face import WorldClock
        self.world = WorldClock()
        self.chart = self.area(self.world.draw)
        self.chart.set_vexpand(True)
        self.chart.set_visible(False)
        self.body.append(self.chart)
        self.time = label("", "lcd", 0.5)
        self.time.set_vexpand(True)
        self.date = label("", "clock-date", 0.5)
        self.body.append(self.time)
        self.body.append(self.date)
        self.update()

    def place(self, state, width, height):
        big = state == "large" and np is not None
        self.chart.set_visible(big)
        self.time.set_visible(not big)
        self.date.set_visible(not big)
        if not big:
            self.world.key = self.world.chart = None
        super().place(state, width, height)
        self.update()

    def update(self):
        if self.chart.get_visible():
            self.chart.queue_draw()
            return
        now = datetime.datetime.now()
        self.time.set_text(now.strftime("%H:%M:%S"))
        self.date.set_text(now.strftime("%A, %d %B %Y"))


# --------------------------------------------------------------------------------------------- calendar
class CalendarCard(Card):
    def __init__(self, app, **kw):
        super().__init__(app, "Calendar", **kw)
        today = datetime.date.today()
        self.year, self.month, self.today = today.year, today.month, today
        self.nav_pressed = None
        self.nav = self.area(self.draw_nav,h=23)
        nav_click = Gtk.GestureClick(button=1)
        nav_click.connect("pressed",self.nav_press)
        nav_click.connect("released",self.nav_release)
        self.nav.add_controller(nav_click)
        self.body.append(self.nav)
        self.grid = self.area(self.draw_month)
        self.grid.set_vexpand(True)
        self.body.append(self.grid)
        self.hover = None
        self.overview = self.area(self.draw_year)
        self.overview.set_vexpand(True)
        self.overview.set_visible(False)
        self.overview.set_tooltip_text("Click a month to open it.")
        motion = Gtk.EventControllerMotion()
        motion.connect("motion",self.point_month)
        motion.connect("leave",lambda *_: self.point_month(None,-1,-1))
        self.overview.add_controller(motion)
        click = Gtk.GestureClick(button=1)
        click.connect("released",self.open_month)
        self.overview.add_controller(click)
        self.body.append(self.overview)
        self.build()

    def place(self, state, width, height):
        yearly = state == "large"
        self.hover = None
        self.grid.set_visible(not yearly)
        self.overview.set_visible(yearly)
        super().place(state,width,height)
        self.build()

    def draw_year(self, area, cr, width, height):
        calendar_face.draw(cr,width,height,self.year,self.today,self.hover)

    def month_at(self,x,y):
        return calendar_face.month_at(self.overview.get_width(),self.overview.get_height(),x,y)

    def point_month(self, controller, x, y):
        month = self.month_at(x,y)
        if self.hover != month:
            self.hover = month
            self.overview.set_cursor_from_name("pointer" if month else "default")
            self.overview.queue_draw()

    def open_month(self, gesture, count, x, y):
        month = self.month_at(x,y)
        if month and self.state=="large":
            self.month = month
            self.panel_group.change(self,"normal")

    def go_today(self, button):
        self.today = datetime.date.today()
        self.year,self.month = self.today.year,self.today.month
        self.build()

    def shift(self, d):
        self.year,self.month = calendar_face.shift(self.year,self.month,d,self.state=="large")
        self.build()

    def draw_month(self, area, cr, width, height):
        calendar_face.month_sheet(cr,(0,0,width,height),self.year,self.month,self.today)

    def draw_nav(self, area, cr, width, height):
        calendar_face.navigation(cr,width,self.year,self.month,self.state=="large",self.nav_pressed)

    def nav_hit(self, x, y):
        return next((d for d,b in calendar_face.nav_boxes(self.nav.get_width()).items()
                     if calendar_face.contains(b,x,y)),None)

    def nav_press(self, gesture, count, x, y):
        self.nav_pressed = self.nav_hit(x,y)
        self.nav.queue_draw()

    def nav_release(self, gesture, count, x, y):
        d,self.nav_pressed = self.nav_pressed,None
        self.nav.queue_draw()
        if d is not None and self.nav_hit(x,y)==d:
            if d:
                self.shift(d)
            else:
                self.go_today(None)

    def build(self):
        self.nav.queue_draw()
        self.grid.queue_draw()
        self.overview.queue_draw()

    def update(self):
        t = datetime.date.today()
        if t != self.today:  # midnight passed
            if (self.year,self.month)==(self.today.year,self.today.month):
                self.year,self.month = t.year,t.month
            elif self.state=="large" and self.year==self.today.year:
                self.year = t.year
            self.today = t
            self.build()


# --------------------------------------------------------------------------------------------- media
class IconButton(Gtk.DrawingArea):
    """Flat square button whose glyph is drawn with cairo (no dependency on icon fonts)."""

    def __init__(self, kind, on_click, size=(54, 38)):
        super().__init__()
        self.kind, self.hover, self.active = kind, False, True
        self.down = False
        self.set_content_width(size[0])
        self.set_content_height(size[1])
        self.set_draw_func(self._draw)
        click = Gtk.GestureClick()
        click.connect("pressed", lambda *_: self._press(True))
        click.connect("released", lambda *_: (self._press(False), self.active and self.hover and on_click()))
        click.connect("cancel", lambda *_: self._press(False))
        self.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", lambda *_: self._hover(True))
        motion.connect("leave", lambda *_: self._hover(False))
        self.add_controller(motion)
        self.set_cursor(Gdk.Cursor.new_from_name("pointer"))

    def _press(self, status):
        self.down = self.active and status
        self.queue_draw()

    def _hover(self, v):
        self.hover = v
        self.queue_draw()

    def _draw(self, area, cr, w, h):
        cr.set_line_width(1)
        setc(cr, BG)
        cr.paint()
        for inset, top, bottom in ((0.5, "#ffffff", "#000000"), (1.5, "#dfdfdf", "#808080")):
            if self.down:
                top, bottom = bottom, top
            setc(cr, top)
            cr.move_to(inset, h-inset)
            cr.line_to(inset, inset)
            cr.line_to(w-inset, inset)
            cr.stroke()
            setc(cr, bottom)
            cr.move_to(inset, h-inset)
            cr.line_to(w-inset, h-inset)
            cr.line_to(w-inset, inset)
            cr.stroke()
        setc(cr, CY if self.hover else FG, 1 if self.active else .35)
        if self.down:
            cr.translate(1, 1)
        cx, cy, s = w / 2, h / 2, 6.0
        k = self.kind
        if k == "play":
            cr.move_to(cx - s * 0.7, cy - s)
            cr.line_to(cx + s * 0.9, cy)
            cr.line_to(cx - s * 0.7, cy + s)
            cr.close_path()
            cr.fill()
        elif k == "pause":
            cr.rectangle(cx - s * 0.8, cy - s, s * 0.6, s * 2)
            cr.rectangle(cx + s * 0.2, cy - s, s * 0.6, s * 2)
            cr.fill()
        else:
            d = -1 if k == "prev" else 1
            for off in (-s * 0.55, s * 0.55):
                x0 = cx + off * 0.8
                cr.move_to(x0 - d * s * 0.5, cy - s * 0.85)
                cr.line_to(x0 + d * s * 0.5, cy)
                cr.line_to(x0 - d * s * 0.5, cy + s * 0.85)
                cr.close_path()
                cr.fill()
            bx = cx + d * (s * 1.35)
            cr.rectangle(bx - 0.75 if d > 0 else bx - 0.75, cy - s * 0.85, 1.5, s * 1.7)
            cr.fill()


def fmt_time(sec):
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"


class MediaCard(Card):
    COVER = 288

    def __init__(self, app, **kw):
        super().__init__(app, "CD Player - Dell Music", **kw)
        self.cover = Gtk.Picture()
        self.cover.set_content_fit(Gtk.ContentFit.COVER)
        self.cover.set_can_shrink(True)
        self.cover.set_size_request(self.COVER, self.COVER)
        self.cover.add_css_class("cover")
        frame = Gtk.Box()
        frame.add_css_class("cover-frame")
        frame.set_halign(Gtk.Align.CENTER)
        frame.set_valign(Gtk.Align.CENTER)
        frame.append(self.cover)
        ov = frame
        self.body.append(ov)
        ov.set_cursor_from_name("pointer")
        ov.set_tooltip_text("Browse Dell Music")
        clickable(ov, self.cover_click)
        self.artist = cd_face.Line(caption="Artist:")
        self.album = cd_face.Line(caption="Album:")
        self.title = cd_face.Line(caption="Track:")
        self.body.append(self.artist)
        self.body.append(self.album)
        self.body.append(self.title)
        self.frac, self.playing = 0.0, False
        self.prog = self.area(self._draw_prog, -1, 10)
        self.prog.set_margin_top(4)
        seek = Gtk.GestureClick()
        seek.connect("released", self.seek)
        self.prog.add_controller(seek)
        self.body.append(self.prog)
        times = Gtk.Box()
        self.t_pos,self.t_len = cd_face.Line("0:00"),cd_face.Line("0:00",align=1)
        times.append(self.t_pos)
        times.append(self.t_len)
        self.body.append(times)
        ctl = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        ctl.set_margin_top(4)
        self.b_prev = IconButton("prev", lambda: self.pc("previous"))
        self.b_play = IconButton("play", lambda: self.pc("play-pause"), size=(72, 38))
        self.b_next = IconButton("next", lambda: self.pc("next"))
        for b in (self.b_prev, self.b_play, self.b_next):
            ctl.append(b)
        self.body.append(ctl)
        for b, tip in zip((self.b_prev, self.b_play, self.b_next),
                          ("Previous track", "Play or pause", "Next track")):
            b.set_tooltip_text(tip)
        browse = cd_face.library_button()
        browse.connect("clicked", lambda *_: self.cover_click())
        self.body.append(browse)
        self.art_key = None
        self.source = "dell"
        self.busy = False
        self.update()

    def cover_click(self):
        from desktop import launch
        launch("music")

    def seek(self, _gesture, _count, x, _y):
        if self.source == "dell":
            music.control("seek", x * 100 / max(1, self.prog.get_width()))

    def pc(self, cmd):
        if self.source == "dell":
            if not music.control(cmd):
                self.title.set_text("Reconnecting to player...")
                subprocess.Popen(["systemctl", "--user", "start", "vapor98se-music.service"])
        else:
            subprocess.Popen([os.path.join(HERE, "vapor98se-media"), cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        GLib.timeout_add(400, lambda: (self.update(), False)[1])

    def _draw_prog(self, area, cr, w, h):
        y = h / 2
        setc(cr, CY, 0.2)
        cr.set_line_width(2)
        cr.move_to(0, y)
        cr.line_to(w, y)
        cr.stroke()
        setc(cr, CY)
        cr.move_to(0, y)
        cr.line_to(w * self.frac, y)
        cr.stroke()
        setc(cr, CYB)
        cr.rectangle(min(max(w * self.frac - 2, 0), w - 4), 1, 4, h - 2)
        cr.fill()

    def query(self):
        fmt = "\t".join(["{{status}}", "{{artist}}", "{{title}}", "{{mpris:artUrl}}", "{{mpris:length}}",
                         "{{position}}", "{{album}}"])
        try:
            out = subprocess.run([os.path.join(HERE, "vapor98se-media"), "metadata", "--format", fmt], capture_output=True, text=True,
                                 timeout=1.5).stdout.rstrip("\n")
        except (OSError, subprocess.TimeoutExpired):
            return None
        parts = out.split("\t")
        return parts if len(parts) == 7 else None

    def update(self):
        if self.busy:
            return
        self.busy = True
        def work():
            state, other = {}, None
            try:
                state = music.current()
                if state.get("status") not in ("Playing", "Paused"):
                    other = self.query()
            finally:
                GLib.idle_add(self.render_media, state, other)
        threading.Thread(target=work, daemon=True).start()

    def render_media(self, state, other):
        self.busy = False
        self.source = "external" if other and other[0] == "Playing" else "dell"
        self.prog.set_cursor_from_name("pointer" if self.source == "dell" else "default")
        if self.source == "external":
            p = other
        elif state.get("path"):
            cover = state.get("art")
            p = (state["status"], state.get("artist"), state["title"], "file://" + cover if cover else "",
                 (state.get("duration") or 0) * 1e6, (state.get("position") or 0) * 1e6, state.get("album"))
        else:
            p = None
        live = bool(p)
        for b in (self.b_prev, self.b_play, self.b_next):
            b.active = live
            b.queue_draw()
        if not live:
            self.artist.set_text("Dell Music")
            self.album.set_text("")
            self.title.set_text(state.get("error") or ("Reading library..." if state.get("scanning") else "Click the cover to browse"))
            self.frac, self.playing = 0.0, False
            if self.art_key != "idle":
                self.set_cover(os.path.join(HERE, "idle.png"))
                self.art_key = "idle"
            self.t_pos.set_text("0:00")
            self.t_len.set_text("0:00")
            self.b_play.kind = "play"
            self.prog.queue_draw()
            self.b_play.queue_draw()
            return
        status, artist, title, art, length, pos, album = p
        self.artist.set_text(artist)
        self.album.set_text(album)
        error = state.get("error") if self.source=="dell" else ""
        self.title.set_text(error or title or "-")
        self.playing = status == "Playing"
        self.b_play.kind = "pause" if self.playing else "play"
        self.b_play.queue_draw()
        try:
            ln, ps = float(length or 0) / 1e6, float(pos or 0) / 1e6
        except ValueError:
            ln = ps = 0.0
        self.frac = min(1.0, ps / ln) if ln > 0 else 0.0
        self.t_pos.set_text(fmt_time(ps))
        self.t_len.set_text(fmt_time(ln))
        self.prog.queue_draw()
        if art != self.art_key:
            self.art_key = art
            self.set_cover(os.path.join(HERE, "idle.png"))
            self.load_art(art)
        return False

    def load_art(self, url):
        if not url:
            self.set_cover(os.path.join(HERE, "idle.png"))
            return
        if url.startswith("file://"):
            self.set_cover(urllib.parse.unquote(url[7:]))
            return
        if not url.startswith("https://"):
            return
        path = os.path.join(CACHE_DIR, "art", hashlib.sha1(url.encode()).hexdigest())
        if os.path.exists(path):
            self.set_cover(path)
            return

        def work():
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                req = urllib.request.Request(url, headers={"User-Agent": "vapor98se-widgets"})
                with urllib.request.urlopen(req, timeout=8) as r, open(path + ".tmp", "wb") as f:
                    f.write(r.read(8 * 1024 * 1024))
                os.replace(path + ".tmp", path)
                GLib.idle_add(lambda: (self.art_key == url and self.set_cover(path), False)[1])
            except (OSError, ValueError):
                pass

        threading.Thread(target=work, daemon=True).start()

    def set_cover(self, path):
        try:
            self.cover.set_paintable(Gdk.Texture.new_from_filename(path))
        except GLib.Error:
            self.cover.set_paintable(Gdk.Texture.new_from_filename(os.path.join(HERE, "idle.png")))


# System load and history
class RingsCard(Card):
    def __init__(self, app, stats, **kw):
        super().__init__(app, "System Resources", **kw)
        self.stats = stats
        self.da = self.area(self._draw)
        self.da.set_hexpand(True)
        self.da.set_vexpand(True)
        self.body.append(self.da)

    def update(self):
        self.da.queue_draw()

    def _draw(self, area, cr, w, h):
        s = self.stats
        items = (("CPU", s.cpu), ("RAM", s.ram), ("DISK", s.ssd))
        cell = w / 3
        r = min(cell / 2 - 10, (h - 22) / 2)
        a0, sweep = math.pi / 2, math.tau
        for i, (name, v) in enumerate(items):
            cx, cy = cell * i + cell / 2, r + 5
            cr.set_line_width(5)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            setc(cr, CY, 0.16)
            cr.arc(cx, cy, r, a0, a0 + sweep)
            cr.stroke()
            setc(cr, RED if v >= 85 else CY)
            cr.arc(cx, cy, r, a0, a0 + sweep * min(v, 100) / 100)
            cr.stroke()
            draw_text(cr, f"{v:.0f}%", cx, cy + 4.5, 11, FG, bold=True, align="center")
            draw_text(cr, name, cx, h - 3, 9, DIM, bold=True, align="center")


class GraphCard(Card):
    def __init__(self, app, stats, **kw):
        super().__init__(app, "Performance History", **kw)
        self.stats = stats
        head = Gtk.Box(spacing=12)
        self.l_cpu, self.l_ram = label("CPU 0%", "g-cpu"), label("RAM 0%", "g-ram")
        self.l_used = label("", "g-used", 1.0)
        self.l_used.set_hexpand(True)
        for x in (self.l_cpu, self.l_ram, self.l_used):
            head.append(x)
        self.body.append(head)
        self.da = self.area(self._draw)
        self.da.set_vexpand(True)
        self.body.append(self.da)

    def update(self):
        s = self.stats
        self.l_cpu.set_text(f"CPU {s.cpu:.0f}%")
        self.l_ram.set_text(f"RAM {s.ram:.0f}%")
        self.l_used.set_text(f"{s.ram_used:.1f} GB")
        self.da.queue_draw()

    def _draw(self, area, cr, w, h):
        setc(cr, CY, 0.12)  # grid
        cr.set_line_width(1)
        cr.set_dash([2, 3])
        for f in (0.25, 0.5, 0.75):
            y = round(h * f) + 0.5
            cr.move_to(0, y)
            cr.line_to(w, y)
        cr.stroke()
        cr.set_dash([])

        def pts(hist):
            n = len(hist)
            return [(i * w / (n - 1), h - 1 - (h - 3) * min(v, 100) / 100) for i, v in enumerate(hist)]

        ram = pts(self.stats.ram_hist)
        setc(cr, FG, 0.75)
        cr.set_line_width(1)
        cr.set_dash([4, 3])
        cr.move_to(*ram[0])
        for p in ram[1:]:
            cr.line_to(*p)
        cr.stroke()
        cr.set_dash([])
        cpu = pts(self.stats.cpu_hist)
        cr.move_to(cpu[0][0], h)
        for p in cpu:
            cr.line_to(*p)
        cr.line_to(cpu[-1][0], h)
        cr.close_path()
        setc(cr, CY, 0.2)
        cr.fill()
        cr.set_line_width(1.5)
        setc(cr, CYB)
        cr.move_to(*cpu[0])
        for p in cpu[1:]:
            cr.line_to(*p)
        cr.stroke()


# --------------------------------------------------------------------------------------------- audio spectrum
class Spectrum(threading.Thread):
    """Records the default sink's monitor with `parec` and turns it into BANDS log-spaced levels (0..1).

    No cava needed: mono s16le -> Hann-windowed FFT (numpy). Follows default-sink changes (headphones on/off).
    Only reads what is already playing; when nothing plays the stream is just silence and the card goes idle."""
    RATE, N, BANDS = 44100, 2048, 32
    HOP = 1024  # samples per read = 23 ms

    def __init__(self):
        super().__init__(daemon=True)
        self.bands = np.zeros(self.BANDS)
        self.db = -90.0
        self.sink = ""
        self.last_sound = 0.0  # monotonic time of the last audible frame
        self._quit = False
        edges = np.geomspace(45, 15000, self.BANDS + 1) * self.N / self.RATE
        self._lo = np.maximum(np.floor(edges[:-1]).astype(int), 1)
        self._hi = np.maximum(np.ceil(edges[1:]).astype(int), self._lo + 1)
        self._win = np.hanning(self.N)
        self._tilt = np.linspace(0, 12, self.BANDS)  # music falls ~3 dB/octave: lift the top so it is not always flat

    @staticmethod
    def default_sink():
        try:
            return subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True, timeout=3).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""

    def stop(self):
        self._quit = True

    def run(self):
        while not self._quit:
            sink = self.default_sink()
            if not sink:
                time.sleep(3)
                continue
            self.sink = sink
            try:
                proc = subprocess.Popen(
                    ["parec", "-d", sink + ".monitor", "--format=s16le", f"--rate={self.RATE}", "--channels=1",
                     "--latency-msec=25"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            except OSError:
                time.sleep(5)
                continue
            try:
                self._pump(proc)
            finally:
                proc.kill()
                proc.wait()

    def _pump(self, proc):
        fd = proc.stdout.fileno()
        buf = np.zeros(self.N)
        pending = b""
        next_check = time.monotonic() + 4
        while not self._quit and proc.poll() is None:
            if time.monotonic() > next_check:
                if self.default_sink() != self.sink:
                    return
                next_check = time.monotonic() + 4
            if not select.select([fd], [], [], 1.0)[0]:
                continue
            chunk = os.read(fd, 8192)
            if not chunk:
                return
            pending += chunk
            need = self.HOP * 2
            while len(pending) >= need:
                x = np.frombuffer(pending[:need], dtype="<i2").astype(np.float64) / 32768.0
                pending = pending[need:]
                buf = np.concatenate((buf[self.HOP:], x))
                self._analyse(buf, x)

    def _analyse(self, buf, x):
        rms = float(np.sqrt(np.mean(x * x)))
        self.db = 20 * math.log10(rms + 1e-9)
        if self.db > -70:
            self.last_sound = time.monotonic()
        mag = np.abs(np.fft.rfft(buf * self._win)) / (self.N / 4)
        db = 20 * np.log10(np.array([mag[lo:hi].max() for lo, hi in zip(self._lo, self._hi)]) + 1e-9)
        self.bands = np.clip((db + self._tilt + 72) / 62, 0, 1)


class AudioCard(Card):
    """LED-style spectrum analyser with peak caps. Animates at 30 fps only while sound plays."""
    SEG, SGAP = 3, 1  # LED segment height / gap, px

    def __init__(self, app, **kw):
        super().__init__(app, "Spectrum Analyzer", **kw)
        n = Spectrum.BANDS
        self.spec = None
        self.level = [0.0] * n
        self.peak = [0.0] * n
        self.peak_hold = [0] * n
        self.fast = None  # GLib source id of the 30 fps timer while animating
        head = Gtk.Box(spacing=12)
        self.l_src = label("Idle", "au-src")
        self.l_src.set_hexpand(True)
        self.l_db = label("", "au-db", 1.0)
        head.append(self.l_src)
        head.append(self.l_db)
        self.body.append(head)
        self.da = self.area(self._draw)
        self.da.set_vexpand(True)
        self.body.append(self.da)
        self.spec = Spectrum()
        self.spec.start()
        GLib.timeout_add(250, self._watch)

    @staticmethod
    def _name(sink):
        s = sink.lower()
        if "bluez" in s:
            return "BLUETOOTH"
        if "hdmi" in s or "displayport" in s:
            return "HDMI"
        if "usb" in s:
            return "USB.AUDIO"
        return "SPEAKERS" if s else "No output"

    def _active(self):
        return self.spec is not None and time.monotonic() - self.spec.last_sound < 2.5

    def _watch(self):
        """Cheap 4 Hz check: start the fast timer when sound appears, refresh the labels."""
        active = self._active()
        if self.spec is not None:
            self.l_src.set_text(self._name(self.spec.sink) if active else "Standby")
            self.l_db.set_text(f"{self.spec.db:+.0f} dB" if active else "")
        if (active or any(v > 0.01 for v in self.level) or any(v > 0.01 for v in self.peak)) and self.fast is None:
            self.fast = GLib.timeout_add(45, self._frame)
        return True

    def _target(self):
        if self.spec is None or not self._active():
            return [0.0] * Spectrum.BANDS
        return [float(v) for v in self.spec.bands]

    def _frame(self):
        target = self._target()
        moving = False
        for i, tv in enumerate(target):
            lv = self.level[i]
            lv = lv + (tv - lv) * 0.6 if tv > lv else max(tv, lv - 0.045)  # fast attack, slow fall
            self.level[i] = lv
            if lv >= self.peak[i]:
                self.peak[i], self.peak_hold[i] = lv, 12
            elif self.peak_hold[i] > 0:
                self.peak_hold[i] -= 1
            else:
                self.peak[i] = max(0.0, self.peak[i] - 0.02)
            moving = moving or lv > 0.01 or self.peak[i] > 0.01
        self.da.queue_draw()
        if not moving and not self._active():
            self.fast = None
            return False
        return True

    def _draw(self, area, cr, w, h):
        n = Spectrum.BANDS
        gap = 1.5
        bw = (w - gap * (n - 1)) / n
        pitch = self.SEG + self.SGAP
        rows = max(int(h // pitch), 1)
        y0 = h - rows * pitch + self.SGAP  # snap the bottom to the segment grid
        cr.set_line_width(1)
        CY, CYB, RED, FG = "#00c0c0", "#58ccff", "#fff980", "#ffffff"
        setc(cr, "#000000")
        cr.paint()
        for row in range(rows):
            setc(cr, CY, 0.055)
            cr.rectangle(0, row * pitch, w, self.SEG)
            cr.fill()
        for i in range(n):
            setc(cr, CY, 0.22)
            cr.rectangle(i * (bw + gap), h - self.SEG, bw, self.SEG)
        cr.fill()
        lit = {CY: [], CYB: [], RED: [], FG: []}
        for i in range(n):
            x = i * (bw + gap)
            k = int(self.level[i] * rows)
            for r in range(k):
                frac = (r + 1) / rows
                col = RED if frac > 0.86 else (CYB if frac > 0.55 else CY)
                lit[col].append((x, h - (r + 1) * pitch + self.SGAP))
            pk = int(self.peak[i] * rows)
            if pk > k:
                lit[FG].append((x, h - pk * pitch + self.SGAP))
        for col, alpha in ((CY, 0.55), (CYB, 0.85), (RED, 0.95), (FG, 0.9)):
            for x, y in lit[col]:
                cr.rectangle(x, y, bw, self.SEG)
            setc(cr, col, alpha)
            cr.fill()

    def shutdown(self):
        if self.spec is not None:
            self.spec.stop()


# Network
def human_rate(bps):
    for unit, div in (("GB/s", 2**30), ("MB/s", 2**20), ("KB/s", 2**10)):
        if bps >= div:
            v = bps / div
            return f"{v:.1f} {unit}" if v < 100 else f"{v:.0f} {unit}"
    return f"{bps:.0f} B/s"


class NetCard(Card):
    """Throughput (psutil deltas every 2 s), plus SSID / signal / IP looked up off the main thread every 10 s."""
    SKIP = ("lo", "docker", "veth", "br-", "virbr", "vboxnet")

    def __init__(self, app, **kw):
        super().__init__(app, "Network Speed", **kw)
        self.down = collections.deque([0.0] * Stats.N, maxlen=Stats.N)
        self.up = collections.deque([0.0] * Stats.N, maxlen=Stats.N)
        self.last = None  # (monotonic, rx, tx)
        self.info, self.info_at, self.looking = "NO LINK", 0.0, False
        row = Gtk.Box(spacing=8)
        self.l_down = label("↓ 0 B/s", "n-down")
        self.l_up = label("↑ 0 B/s", "n-up", 1.0)
        self.l_down.set_hexpand(True)
        row.append(self.l_down)
        row.append(self.l_up)
        self.l_meta = label("", "n-meta", ellipsize=True)
        self.da = self.area(self._draw)
        self.da.set_vexpand(True)
        self.body.append(self.da)
        self.body.append(row)
        self.body.append(self.l_meta)
        self.update()

    def _totals(self):
        rx = tx = 0
        for name, c in psutil.net_io_counters(pernic=True).items():
            if not name.startswith(self.SKIP):
                rx, tx = rx + c.bytes_recv, tx + c.bytes_sent
        return rx, tx

    def _lookup(self):
        """SSID + signal from NetworkManager, else the busiest interface's IPv4 address."""
        def work():
            info = "NO LINK"
            try:
                out = subprocess.run(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi", "list", "--rescan", "no"],
                                     capture_output=True, text=True, timeout=4).stdout
                wifi = next((ln.split(":") for ln in out.splitlines() if ln.startswith("yes:")), None)
                ip = ""
                stats = psutil.net_if_stats()
                for name, addrs in psutil.net_if_addrs().items():
                    if name.startswith(self.SKIP) or not stats.get(name, None) or not stats[name].isup:
                        continue
                    v4 = next((a.address for a in addrs if a.family.name == "AF_INET"), "")
                    if v4 and (not ip or name.startswith(("wl", "en", "tun", "wg"))):
                        ip = v4
                parts = []
                if wifi and len(wifi) >= 3:
                    parts += [wifi[-2].upper() or "WIFI", f"{wifi[-1]}%"]
                if ip:
                    parts.append(ip)
                if parts:
                    info = " · ".join(parts)
            except (OSError, subprocess.SubprocessError, ValueError):
                pass

            def done():
                self.info, self.looking = info, False
                self.l_meta.set_text(info)
                return False

            GLib.idle_add(done)

        self.looking = True
        threading.Thread(target=work, daemon=True).start()

    def update(self):
        now = GLib.get_monotonic_time() / 1e6
        rx, tx = self._totals()
        if self.last:
            dt = max(now - self.last[0], 0.1)
            self.down.append(max(rx - self.last[1], 0) / dt)
            self.up.append(max(tx - self.last[2], 0) / dt)
        self.last = (now, rx, tx)
        self.l_down.set_text("↓ " + human_rate(self.down[-1]))
        self.l_up.set_text("↑ " + human_rate(self.up[-1]))
        if not self.looking and now - self.info_at > 10:
            self.info_at = now
            self._lookup()
        self.da.queue_draw()

    def _draw(self, area, cr, w, h):
        peak = max(max(self.down), max(self.up), 1024)
        cr.set_line_width(1)
        for row in range(5):
            y = int((h-1) * row / 4) + .5
            setc(cr, "#808080", 0.65)
            cr.move_to(0, y)
            cr.line_to(w, y)
            cr.stroke()
        for values, color in ((self.up, "#008000"), (self.down, CY)):
            setc(cr, color)
            cr.set_line_width(1.25)
            for i, value in enumerate(values):
                x, y = i * w / (len(values)-1), h-1-(h-3)*value/peak
                (cr.line_to if i else cr.move_to)(x, y)
            cr.stroke()


# Storage
def draw_meter(cr, x, y, w, h, frac, hot=False):
    """A thin segmented bar, like the battery one."""
    n, gap = max(int(w // 9), 4), 2
    sw = (w - gap * (n - 1)) / n
    for i in range(n):
        if (i + 0.5) / n <= frac:
            setc(cr, RED if hot else CY)
        else:
            setc(cr, CY, 0.16)
        cr.rectangle(x + i * (sw + gap), y, sw, h)
        cr.fill()


class DiskCard(Card):
    """Real filesystems (one row per device, btrfs subvolumes folded) with a fill bar, plus read / write speed."""
    FS = ("ext4", "btrfs", "xfs", "f2fs", "ntfs", "ntfs3", "exfat", "vfat", "zfs", "bcachefs")

    def __init__(self, app, **kw):
        super().__init__(app, "Disk Usage", **kw)
        self.rows, self.last = [], None
        row = Gtk.Box(spacing=8)
        self.l_read = label("R 0 B/s", "n-down")
        self.l_read.set_hexpand(True)
        self.l_write = label("W 0 B/s", "n-up", 1.0)
        row.append(self.l_read)
        row.append(self.l_write)
        self.body.append(row)
        self.da = self.area(self._draw)
        self.da.set_vexpand(True)
        self.body.append(self.da)
        self.update()

    def update(self):
        rows, seen = [], set()
        for p in psutil.disk_partitions(all=False):
            if p.fstype not in self.FS or p.device in seen or p.mountpoint.startswith(("/boot", "/efi", "/snap", "/var/lib")):
                continue
            seen.add(p.device)
            try:
                u = psutil.disk_usage(p.mountpoint)
            except OSError:
                continue
            if u.total >= 2**30:
                rows.append((p.mountpoint, u.percent, u.free / 2**30))
        self.rows = sorted(rows, key=lambda r: (r[0] != "/", r[0]))[:4]
        io, now = psutil.disk_io_counters(), time.monotonic()
        if io and self.last:
            dt = max(now - self.last[0], 0.1)
            self.l_read.set_text("R " + human_rate((io.read_bytes - self.last[1]) / dt))
            self.l_write.set_text("W " + human_rate((io.write_bytes - self.last[2]) / dt))
        if io:
            self.last = (now, io.read_bytes, io.write_bytes)
        self.da.queue_draw()

    def _draw(self, area, cr, w, h):
        if not self.rows:
            return
        step = h / len(self.rows)
        for i, (mnt, pct, free) in enumerate(self.rows):
            y = i * step
            name = mnt if len(mnt) <= 14 else "…" + mnt[-13:]
            draw_text(cr, name.upper(), 0, y + 10, 9, FG, bold=True)
            draw_text(cr, f"{pct:.0f}%   {free:.0f} GiB free", w, y + 10, 9, DIM, bold=True, align="right")
            draw_meter(cr, 0, y + 15, w, 9, pct / 100, hot=pct >= 90)


class TodoCard(Card):
    def __init__(self, app, **kw):
        super().__init__(app, "Tasks", keyboard=True, **kw)
        self.path = os.path.join(STATE_DIR, "todo.json")
        self.items = []
        try:
            with open(self.path) as f:
                self.items = [{"t": str(i["t"]), "d": bool(i["d"])} for i in json.load(f)]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self.count = label("", "t-count")
        self.body.append(self.count)
        self.body.add_css_class("tasks")
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_vexpand(True)
        sc.set_child(self.rows)
        self.body.append(sc)
        self.entry = Gtk.Entry(placeholder_text="+ add an item")
        self.entry.add_css_class("t-entry")
        self.entry.connect("activate", self.add)
        self.body.append(self.entry)
        self.render()

    def save(self):
        try:
            os.makedirs(STATE_DIR, exist_ok=True)
            with open(self.path + ".tmp", "w") as f:
                json.dump(self.items, f, ensure_ascii=False, indent=1)
            os.replace(self.path + ".tmp", self.path)
        except OSError:
            pass

    def add(self, entry):
        t = entry.get_text().strip()
        if t:
            self.items.append({"t": t, "d": False})
            entry.set_text("")
            self.save()
            self.render()

    def toggle(self, i):
        self.items[i]["d"] = not self.items[i]["d"]
        self.save()
        self.render()

    def remove(self, i):
        del self.items[i]
        self.save()
        self.render()

    def render(self):
        child = self.rows.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.rows.remove(child)
            child = nxt
        done = sum(1 for i in self.items if i["d"])
        self.count.set_text(f"{done} of {len(self.items)} complete" if self.items else "No tasks")
        for idx, it in enumerate(self.items):
            row = Gtk.Box(spacing=8)
            row.add_css_class("t-row")
            box = Gtk.DrawingArea()
            box.set_content_width(14)
            box.set_content_height(14)
            box.set_valign(Gtk.Align.CENTER)
            box.set_draw_func(self._draw_box, it["d"])
            box.set_cursor(Gdk.Cursor.new_from_name("pointer"))
            g = Gtk.GestureClick()
            g.connect("released", lambda *_, idx=idx: self.toggle(idx))
            box.add_controller(g)
            text = label(it["t"], "t-text t-done" if it["d"] else "t-text", ellipsize=True)
            text.set_hexpand(True)
            x = label("×", "t-x", 0.5)
            x.set_cursor(Gdk.Cursor.new_from_name("pointer"))
            g2 = Gtk.GestureClick()
            g2.connect("released", lambda *_, idx=idx: self.remove(idx))
            x.add_controller(g2)
            for wdg in (box, text, x):
                row.append(wdg)
            self.rows.append(row)

    @staticmethod
    def _draw_box(area, cr, w, h, done):
        setc(cr, CY, 0.9)
        cr.set_line_width(1)
        cr.rectangle(0.5, 0.5, w - 1, h - 1)
        cr.stroke()
        if done:
            setc(cr, CY)
            cr.rectangle(3, 3, w - 6, h - 6)
            cr.fill()


def clickable(card, fn):
    # These are single-click launchers. A second release in the same
    # double-click must not start a second activation.
    g = Gtk.GestureClick(button=1)
    g.connect("released", lambda _, count, x, y: fn() if count == 1 else None)
    card.add_controller(g)


if __name__ == "__main__":
    from desktop import run
    run(sys.modules[__name__])
