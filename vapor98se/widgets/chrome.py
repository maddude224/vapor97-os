"""Vapor98 SE title strip. All coordinates are unscaled GTK logical pixels."""
import os
import subprocess

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


def toggle_maximized(window, app_id):
    # Omarchy suppresses XDG maximize requests. Target just our own floating
    # client even if focus moves between the click and the dispatch.
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        target = {"org.vapor98se.Panels": "Panels", "org.vapor98se.DellMusic": "DellMusic"}[app_id]
        command = ('hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle", '
                   'window = "class:^org[.]vapor98se[.]' + target + '$" })')
        try:
            subprocess.Popen(["hyprctl", "dispatch", command], stdout=subprocess.DEVNULL)
            return
        except OSError:
            pass
    if window.is_maximized():
        window.unmaximize()
    else:
        window.maximize()


# Small proportional caption face. Each number is a column, least significant
# bit at the top. The cap height is nine, and descenders get two extra rows.
_FACE = {
    "A": (0x1FC, 0x1FE, 0x21, 0x21, 0x21, 0x1FE, 0x1FC),
    "B": (0x1FF, 0x1FF, 0x111, 0x111, 0x111, 0x1FF, 0xEE),
    "C": (0xFE, 0x1FF, 0x101, 0x101, 0x101, 0x183, 0x82),
    "D": (0x1FF, 0x1FF, 0x101, 0x101, 0x101, 0x1FF, 0xFE),
    "E": (0x1FF, 0x1FF, 0x111, 0x111, 0x111, 0x101),
    "F": (0x1FF, 0x1FF, 0x11, 0x11, 0x11, 0x01),
    "G": (0xFE, 0x1FF, 0x101, 0x101, 0x111, 0x1F3, 0xF2),
    "H": (0x1FF, 0x1FF, 0x10, 0x10, 0x10, 0x1FF, 0x1FF),
    "I": (0x1FF, 0x1FF),
    "J": (0xC0, 0x1C0, 0x100, 0x1FF, 0xFF),
    "K": (0x1FF, 0x1FF, 0x38, 0x6C, 0xC6, 0x183, 0x101),
    "L": (0x1FF, 0x1FF, 0x100, 0x100, 0x100, 0x100),
    "M": (0x1FF, 0x1FF, 0x06, 0x1C, 0x30, 0x1C, 0x06, 0x1FF, 0x1FF),
    "N": (0x1FF, 0x1FF, 0x0E, 0x3C, 0x70, 0x1FF, 0x1FF),
    "O": (0xFE, 0x1FF, 0x101, 0x101, 0x101, 0x1FF, 0xFE),
    "P": (0x1FF, 0x1FF, 0x11, 0x11, 0x11, 0x1F, 0x0E),
    "Q": (0xFE, 0x1FF, 0x101, 0x141, 0x1C1, 0x3FF, 0x2FE),
    "R": (0x1FF, 0x1FF, 0x11, 0x11, 0x11, 0x1FF, 0x1EE),
    "S": (0x8E, 0x19F, 0x111, 0x111, 0x111, 0x1F3, 0xE2),
    "T": (1, 1, 1, 0x1FF, 0x1FF, 1, 1, 1),
    "U": (0xFF, 0x1FF, 0x100, 0x100, 0x100, 0x1FF, 0xFF),
    "V": (7, 0x3F, 0xF8, 0x1C0, 0x1C0, 0xF8, 0x3F, 7),
    "W": (0x7F, 0x1FF, 0x1C0, 0x70, 0x38, 0x70, 0x1C0, 0x1FF, 0x7F),
    "X": (0x183, 0x1C7, 0x6C, 0x38, 0x6C, 0x1C7, 0x183),
    "Y": (3, 7, 0x0E, 0x1FC, 0x1FC, 0x0E, 7, 3),
    "Z": (0x181, 0x1C1, 0x161, 0x139, 0x10D, 0x107, 0x103),
    "a": (0xC0, 0x1E8, 0x128, 0x128, 0x1F8, 0x1F0),
    "b": (0x1FF, 0x1FF, 0x108, 0x108, 0x1F8, 0xF0),
    "c": (0xF0, 0x1F8, 0x108, 0x108, 0x198, 0x90),
    "d": (0xF0, 0x1F8, 0x108, 0x108, 0x1FF, 0x1FF),
    "e": (0xF0, 0x1F8, 0x128, 0x128, 0x1B8, 0xB0),
    "f": (8, 0x1FE, 0x1FF, 9),
    "g": (0xF0, 0x5F8, 0x508, 0x508, 0x7F8, 0x3F8),
    "h": (0x1FF, 0x1FF, 0x18, 8, 0x1F8, 0x1F0),
    "i": (0x1FA, 0x1FA),
    "j": (0x400, 0x7FA, 0x3FA),
    "k": (0x1FF, 0x1FF, 0x60, 0xF0, 0x198, 0x108),
    "l": (0x1FF, 0x1FF),
    "m": (0x1F8, 0x1F8, 8, 0x1F8, 0x1F0, 8, 0x1F8, 0x1F0),
    "n": (0x1F8, 0x1F8, 0x18, 8, 0x1F8, 0x1F0),
    "o": (0xF0, 0x1F8, 0x108, 0x108, 0x1F8, 0xF0),
    "p": (0x7F8, 0x7F8, 0x108, 0x108, 0x1F8, 0xF0),
    "q": (0xF0, 0x1F8, 0x108, 0x108, 0x7F8, 0x7F8),
    "r": (0x1F8, 0x1F8, 8),
    "s": (0x90, 0x1B8, 0x128, 0x128, 0x1E8, 0xC0),
    "t": (0xFE, 0x1FE, 0x108),
    "u": (0xF8, 0x1F8, 0x100, 0x180, 0x1F8, 0x1F8),
    "v": (0x38, 0xF8, 0x1C0, 0x1C0, 0xF8, 0x38),
    "w": (0x78, 0x1F8, 0x180, 0xE0, 0xE0, 0x180, 0x1F8, 0x78),
    "x": (0x108, 0x198, 0xF0, 0xF0, 0x198, 0x108),
    "y": (0x78, 0x5F8, 0x580, 0x780, 0x3F8, 0xF8),
    "z": (0x188, 0x1C8, 0x168, 0x138, 0x118),
    "0": (0xFE, 0x1FF, 0x101, 0x101, 0x1FF, 0xFE),
    "1": (4, 6, 0x1FF, 0x1FF),
    "2": (0x182, 0x1C3, 0x161, 0x131, 0x11F, 0x10E),
    "3": (0x82, 0x183, 0x111, 0x111, 0x1FF, 0xEE),
    "4": (0x70, 0x58, 0x4C, 0x46, 0x1FF, 0x1FF, 0x40),
    "5": (0x9F, 0x19F, 0x111, 0x111, 0x1F1, 0xE1),
    "6": (0xFE, 0x1FF, 0x111, 0x111, 0x1F3, 0xE2),
    "7": (1, 0x181, 0x1E1, 0x79, 0x1F, 7),
    "8": (0xEE, 0x1FF, 0x111, 0x111, 0x1FF, 0xEE),
    "9": (0x8E, 0x19F, 0x111, 0x111, 0x1FF, 0xFE),
    " ": (0, 0, 0), "-": (0x20,) * 4, "–": (0x20,) * 7, "—": (0x20,) * 9,
    ".": (0x180, 0x180), ":": (0x198, 0x198), "/": (0x180, 0xF0, 0x3C, 7),
    "&": (0xE0, 0x1EE, 0x11F, 0x131, 0x1EE, 0xC0, 0x1B0, 0x130),
}


def _color(cr, color):
    cr.set_source_rgb((color >> 16) / 255, ((color >> 8) & 255) / 255, (color & 255) / 255)


def _rect(cr, color, x, y, width, height):
    _color(cr, color)
    cr.rectangle(x, y, width, height)
    cr.fill()


def _background(cr, width, height):
    # Measured in the Control Panel reference. The two-pixel gradient uses
    # integer colour steps between an 18px icon strip and a 54px button strip.
    span = max(1, width - 72)
    denominator = 128 if span < 1024 else 65536
    increments = [c * 2 * denominator // span for c in (16, 132, 80)]
    _rect(cr, 0x000080, 0, 0, 18, height)
    for i in range((span + 1) // 2):
        r, g, b = (i * step // denominator for step in increments)
        _rect(cr, (r << 16) | (g << 8) | (128 + b), 18 + i * 2, 0, 2, height)
    _rect(cr, 0x1084D0, width - 54, 0, 54, height)


def _text(cr, text, available):
    _color(cr, 0xFFFFFF)
    cr.save()
    cr.rectangle(21, 0, available, 18)
    cr.clip()
    if any(ch not in _FACE for ch in text):
        # Keep user-supplied labels outside the bitmap repertoire legible.
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        cr.move_to(21, 13)
        cr.show_text(text)
    else:
        x = 21
        for char in text:
            for column in _FACE[char]:
                for bit in range(column.bit_length()):
                    if column & (1 << bit):
                        cr.rectangle(x, 4 + bit, 1, 1)
                x += 1
            x += 1
        cr.fill()
    cr.restore()


def _icon(cr, name):
    # 16-colour pixel drawings on a 16-pixel grid.
    black, shadow, face, white = 0x000000, 0x808080, 0xC0C0C0, 0xFFFFFF
    blue, cyan, green, red = 0x0000FF, 0x00FFFF, 0x00FF00, 0xFF0000
    def box(col, x, y, w, h):
        _rect(cr, col, x, y, w, h)

    if name == "panels":
        # Sampled from the supplied Control Panel caption. Transparent at navy.
        colors = dict(zip("KWgyBbcwRsfntkoh", (
            0x808000, 0xF0F0F0, 0xFFFFCF, 0xFFFF9F, 0xCFCF60, black, shadow,
            0xFFCF9F, face, white, 0xA0A0A0, 0x707070, 0xE0E0E0, 0x6030FF, red, 0x800000)))
        for y, row in enumerate((
            "..KKKKK.........",
            ".KWggyyK........",
            "KBBBBBBBKKKKKK..",
            "KgggggggggggyBb.",
            "KgyyyyyyBccbwBb.",
            "KgyRBccbRsfbyBb.",
            "KgyncRstbRfbwBb.",
            "KgybBbRcbbbByBb.",
            "KgyyyykbwohywBb.",
            "KgyyywkbyohwwBb.",
            "KgwywywywywwwBb.",
            "KBBBBBBBBBBBBBb.",
            ".bbbbbbbbbbbbbb.",
        ), 1):
            for x, ch in enumerate(row):
                if ch != ".":
                    box(colors[ch], x, y, 1, 1)
    elif name in ("music", "audio", "clock"):
        for size, offset in ((7, 4), (11, 2), (13, 1), (15, 0)):
            box(black, offset + 1, 4 - offset + 1, size, 7 + 2 * offset)
            box(white, offset, 4 - offset, size, 7 + 2 * offset)
        if name == "clock":
            box(black, 7, 3, 1, 5)
            box(black, 7, 7, 4, 1)
            box(red, 6, 6, 2, 2)
        else:
            for col, x, y, w, h in ((0xFFFF00, 1, 4, 4, 2), (cyan, 9, 10, 5, 2),
                                     (face, 5, 6, 5, 3), (black, 6, 7, 3, 1),
                                     (blue, 10, 2, 2, 9), (blue, 11, 3, 3, 2),
                                     (blue, 13, 4, 2, 3), (blue, 7, 10, 5, 3),
                                     (blue, 8, 9, 3, 5)):
                box(col, x, y, w, h)
    elif name in ("calendar", "tasks", "disk"):
        box(black, 1, 1, 14, 15)
        box(white, 1, 1, 13, 14)
        box(face, 2, 2, 12, 13)
        if name == "disk":
            box(blue, 2, 2, 12, 13)
            box(face, 4, 1, 8, 6)
            box(black, 8, 2, 2, 4)
            box(white, 4, 9, 8, 6)
            box(red, 4, 9, 8, 1)
        else:
            box(red if name == "calendar" else blue, 2, 2, 11, 3)
            box(white, 2, 5, 11, 9)
            for y in range(6, 14, 3):
                if name == "tasks":
                    box(0x008000, 3, y, 2, 2)
                    box(black, 6, y, 6, 1)
                else:
                    for x in range(3, 13, 3):
                        box(blue if x == 3 else black, x, y, 1, 2)
    else:
        box(black, 1, 1, 15, 11)
        box(white, 1, 1, 14, 10)
        box(face, 2, 2, 13, 9)
        box(shadow, 3, 3, 10, 7)
        box(black, 4, 4, 9, 6)
        if name in ("graph", "network"):
            for x, y in enumerate((9, 8, 9, 8, 6, 5, 8, 7, 8)):
                box(green, 4+x, y, 1, 10-y)
        else:
            box(0x008080, 4, 4, 9, 6)
            box(cyan, 5, 5, 6, 1)
            box(white, 5, 6, 3, 2)
        box(shadow, 5, 11, 6, 2)
        box(black, 1, 13, 15, 3)
        box(white, 1, 12, 14, 1)
        box(face, 1, 13, 14, 2)
        box(black, 9, 13, 4, 1)
        box(green, 3, 13, 1, 1)


def _draw_key(cr, action, down):
    # Control Panel uses a black outer corner and an inset grey shadow.
    black, white, face = 0x000000, 0xFFFFFF, 0xC0C0C0
    if down:
        colors = (white, black, 0xDFDFDF, 0x808080)
    else:
        colors = (black, white, 0x808080, 0xDFDFDF)
    for color, bounds in zip(colors, ((0, 0, 16, 14), (0, 0, 15, 13),
                                     (1, 1, 14, 12), (1, 1, 13, 11))):
        _rect(cr, color, *bounds)
    _rect(cr, face, 2, 2, 12, 10)
    if down:
        cr.translate(1, 1)
    if action == "Minimize":
        _rect(cr, black, 4, 9, 6, 2)
    elif action == "Maximize":
        _rect(cr, black, 3, 2, 9, 9)
        _rect(cr, face, 4, 4, 7, 6)
    elif action == "Restore":
        for x, y in ((5, 2), (3, 5)):
            _rect(cr, black, x, y, 7, 6)
            _rect(cr, face, x+1, y+2, 5, 3)
    else:
        for i in range(7):
            _rect(cr, black, 4+i, 3+i, 2, 1)
            _rect(cr, black, 10-i, 3+i, 2, 1)


_key_style = None


def _key(action, callback):
    global _key_style
    button = Gtk.Button()
    if _key_style is None:
        _key_style = Gtk.CssProvider()
        _key_style.load_from_data(b"""
            button.se-caption-key {
                padding: 0; margin: 0; border: none; border-radius: 0;
                min-width: 16px; min-height: 14px; outline: none;
                background: none; box-shadow: none; transition: none;
            }
        """)
        Gtk.StyleContext.add_provider_for_display(
            button.get_display(), _key_style, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    button.add_css_class("se-caption-key")
    button.set_tooltip_text(action)
    button.set_focus_on_click(False)
    button.set_valign(Gtk.Align.CENTER)
    area = Gtk.DrawingArea(content_width=16, content_height=14)

    def draw(_area, cr, width, height):
        cr.save()
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        down = bool(button.get_state_flags() & Gtk.StateFlags.ACTIVE)
        _draw_key(cr, button.get_tooltip_text(), down)
        cr.restore()

    area.set_draw_func(draw)
    button.set_child(area)
    button.connect("state-flags-changed", lambda *_: area.queue_draw())
    button.connect("clicked", lambda *_: callback())
    return button


class Caption(Gtk.Overlay):
    def __init__(self, title, on_minimize, on_maximize, on_close, *, draggable=False, icon="computer"):
        super().__init__()
        self.set_valign(Gtk.Align.START)
        self.set_hexpand(True)
        self._icon = icon
        self._title = title
        self._strip = Gtk.DrawingArea(content_width=100, content_height=18)
        self._strip.set_draw_func(self._draw)
        if draggable:
            handle = Gtk.WindowHandle()
            handle.set_child(self._strip)
            self.set_child(handle)
            # Hyprland reports even small floating windows as maximized to
            # GTK. Follow actual geometry, also after compositor shortcuts.
            self._strip.connect("resize", self._resize)
        else:
            self.set_child(self._strip)
            double_click = Gtk.GestureClick(button=1)
            double_click.connect("pressed", lambda _g, n, _x, _y: on_maximize() if n == 2 else None)
            self._strip.add_controller(double_click)
        group = Gtk.Box(halign=Gtk.Align.END, valign=Gtk.Align.CENTER, margin_end=2)
        self._min = _key("Minimize", on_minimize)
        self._max = _key("Maximize", on_maximize)
        close = _key("Close", on_close)
        close.set_margin_start(2)
        for button in (self._min, self._max, close):
            group.append(button)
        self.add_overlay(group)

    def _resize(self, strip, width, height):
        win = self.get_root()
        if not isinstance(win, Gtk.Window) or not win.get_surface():
            return
        monitor = win.get_display().get_monitor_at_surface(win.get_surface())
        if monitor:
            area = monitor.get_geometry()
            self.set_maximized(width >= area.width - 96 and win.get_height() >= area.height - 110)

    def _draw(self, area, cr, width, height):
        cr.save()
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        _background(cr, width, height)
        _text(cr, self._title, width - 75)
        cr.translate(2, 1)
        _icon(cr, self._icon)
        cr.restore()

    def set_title(self, text):
        self._title = text
        self._strip.queue_draw()

    def set_maximized(self, active):
        self._max.set_tooltip_text("Restore" if active else "Maximize")
        self._max.get_child().queue_draw()

    def set_minimized(self, active):
        self._min.set_tooltip_text("Restore" if active else "Minimize")
        self._min.get_child().queue_draw()


def caption(title, on_minimize, on_maximize, on_close, *, draggable=False, icon="computer"):
    """Build an 18px caption with three live controls accepting zero-argument callbacks."""
    return Caption(title, on_minimize, on_maximize, on_close, draggable=draggable, icon=icon)
