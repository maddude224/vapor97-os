#!/usr/bin/env python3
"""Windows 98 console frame around a normal interactive Bash PTY."""
import ctypes
import os
from pathlib import Path
import subprocess
import sys

import cairo
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Vte", "3.91")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, Vte

import bar_system as system
import prompt_face as face
import prompt_font

APP_ID = "org.vapor98se.Terminal"
HERE = Path(__file__).resolve().parent
EXTRAS = Path.home() / ".local/share/vapor98se-extras"
TASKBAR_FONT = "Memphis Taskbar Mono"
FONTS = {"caption": TASKBAR_FONT, "taskbar": TASKBAR_FONT,
         "linux": prompt_font.FAMILY, "classic": "W99 Terminal 7x12",
         "modern": "JetBrainsMono Nerd Font"}
EDGE = face.BORDER + face.INSET
PALETTE = ("141A24", "FF622C", "4BC97A", "EACE4E", "319ADA", "69A3F3", "00CBCD", "C0C0C0",
           "808080", "FF7844", "70E69B", "FFFF9F", "7BCAFF", "A3D7FF", "ABFFFF", "FFFFFF")
TOOLS = {"minimize":"Minimize", "close":"Close", "size":"Font size", "mark":"Mark text",
         "copy":"Copy (Ctrl+Shift+C)", "paste":"Paste (Ctrl+Shift+V)", "fullscreen":"Full screen (F11)",
         "font":"Font", "properties":"Properties", "new":"New Window",
         "icon":"Window menu (Alt+Space)"}
CSS = b"""
window.console, window.console:backdrop, window.console vte-terminal {
  background: #000000; border: none; padding: 0; margin: 0; box-shadow: none;
}
popover.dos > contents {
  border: 2px outset #c0c0c0; border-radius: 0; padding: 1px;
  background: #c0c0c0; color: black; box-shadow: 1px 1px black;
}
popover.dos button {
  background: #c0c0c0; color: black; font: 12px sans-serif;
  min-height: 18px; padding: 1px 8px; border: none; border-radius: 0;
  text-shadow: none; box-shadow: none;
}
popover.dos button:hover, popover.dos button:focus-visible { background: navy; color: white; }
"""


def register_font():
    # Per-process registration. Never change the desktop or user's default font.
    fc = ctypes.CDLL("libfontconfig.so.1")
    fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    for name in ("taskbar-regular.ttf", "taskbar-bold.ttf", "w99_terminal_7x12.ttf"):
        if not fc.FcConfigAppFontAddFile(None, os.fsencode(HERE / name)):
            raise RuntimeError(f"Could not load {name}")
    try:
        if not fc.FcConfigAppFontAddFile(None, os.fsencode(prompt_font.font_file())):
            raise ValueError("The console font could not be registered")
    except (OSError, ValueError, EOFError) as error:
        # A minimal system without kbd must still have a working terminal.
        print(f"Linux console font unavailable: {error}", file=sys.stderr)
        FONTS.pop("linux", None)


def color(rgb):
    c = Gdk.RGBA()
    c.parse("#" + rgb)
    return c


def apply_terminal_style(term, font_key="caption", size=14):
    """Shared by MS-DOS Prompt and the Memphis Update command log."""
    font = Pango.FontDescription()
    font.set_family(FONTS[font_key] + ",JetBrainsMono Nerd Font,monospace")
    font.set_weight(Pango.Weight.BOLD if font_key == "caption" else Pango.Weight.NORMAL)
    font.set_absolute_size(size*Pango.SCALE)
    term.set_font(font)
    term.set_colors(color("C0C0C0"), color("000000"), [color(c) for c in PALETTE])


def working_directory():
    if "--follow" in sys.argv:
        try:
            directory = Path(system.query("omarchy-cmd-terminal-cwd"))
            if directory.is_absolute() and directory.is_dir():
                return directory
        except (OSError, subprocess.SubprocessError):
            pass
    return Path.home()


class Banner:
    """Draw the SE Fastfetch logo only over its actual visible placeholder rows."""
    def __init__(self, term, overlay):
        self.term = term
        self.image = cairo.ImageSurface.create_from_png(str(EXTRAS / "banner.png"))
        self.paper = Gtk.DrawingArea(can_target=False, hexpand=True, vexpand=True)
        self.paper.set_draw_func(self.paint)
        overlay.add_overlay(self.paper)
        term.connect("contents-changed", self.refresh)
        term.get_vadjustment().connect("value-changed", self.refresh)
        term.connect("char-size-changed", self.refresh)

    def refresh(self, *_):
        self.paper.queue_draw()

    def paint(self, area, cr, width, height):
        term = self.term
        # Avoid reading the rest of a long scrollback or searching user text.
        first = int(term.get_vadjustment().get_value())
        if first > 64 or term.get_column_count() < 38:
            return
        cw, ch = term.get_char_width(), term.get_char_height()
        for y in range(min(term.get_row_count(), 65-first)):
            line, _ = term.get_text_range_format(Vte.Format.TEXT, first+y, 0, first+y, 38)
            if not line or not line.startswith("\u2800") or line[37:38] != "\u2800":
                continue
            n = line.find("\u2800", 1)-2
            if not 0 <= n < 16 or line[:38] != "\u2800" + " "*(n+1) + "\u2800" + " "*(34-n) + "\u2800":
                continue
            cr.save()
            cr.rectangle(0, y*ch, 38*cw, ch)
            cr.clip()
            cr.translate(0, (y-n)*ch)
            cr.scale(38*cw/self.image.get_width(), 16*ch/self.image.get_height())
            cr.set_source_surface(self.image)
            cr.get_source().set_extend(cairo.EXTEND_PAD)
            cr.paint()
            cr.restore()


class Console(Gtk.ApplicationWindow):
    def __init__(self, app, cwd):
        super().__init__(application=app, title=face.TITLE, decorated=False)
        self.add_css_class("console")
        self.cwd, self.pid = cwd, None
        self.pressed = self.menu = self.update_id = None
        self.marked = self.large = False
        self.font_key = "caption"
        self.scale_choice = 0
        monitors = self.get_display().get_monitors()
        self.auto = 2 if any(m.get_geometry().height >= 1200 for m in monitors) else 1
        self.set_default_size(80*8 + 2*EDGE, 28*14 + face.HEIGHT+face.INSET+EDGE)

        root = Gtk.Overlay()
        self.set_child(root)
        frame = Gtk.DrawingArea()
        frame.set_draw_func(lambda a, cr, w, h: face.draw_frame(cr, w, h))
        frame.connect("resize", self.schedule_state)
        root.set_child(frame)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.add_overlay(box)
        root.set_measure_overlay(box, True)
        self.head = Gtk.DrawingArea(content_height=face.HEIGHT, content_width=254)
        self.head.set_draw_func(self.header)
        self.head.set_has_tooltip(True)
        self.head.connect("query-tooltip", self.tip)
        box.append(self.head)
        body = Gtk.Overlay(hexpand=True, vexpand=True)
        body.set_margin_top(face.INSET)
        body.set_margin_bottom(EDGE)
        body.set_margin_start(EDGE)
        body.set_margin_end(EDGE)
        box.append(body)
        term = self.term = Vte.Terminal()
        body.set_child(term)
        term.set_scrollback_lines(10000)
        term.set_scroll_on_keystroke(True)
        term.set_scroll_on_output(False)
        term.set_allow_hyperlink(True)
        term.set_cursor_shape(Vte.CursorShape.UNDERLINE)
        term.set_cursor_blink_mode(Vte.CursorBlinkMode.ON)
        term.set_color_cursor(color("C0C0C0"))
        term.set_color_highlight(color("000080"))
        term.set_color_highlight_foreground(color("FFFFFF"))
        term.connect("selection-changed", lambda *_: self.head.queue_draw())
        term.connect("child-exited", self.exited)
        term.connect("map", self.mapped)
        self.apply_style()
        if (EXTRAS / "banner.png").is_file():
            self.banner = Banner(term, body)

        click = Gtk.GestureClick(button=0)
        click.connect("pressed", self.press)
        click.connect("released", self.release)
        click.connect("stopped", self.cancel_press)
        self.head.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.connect("notify::is-active", self.schedule_state)
        self.connect("close-request", self.closing)
        term.grab_focus()

    def mapped(self, *_):
        if self.pid is not None:
            return
        self.pid = -1
        GLib.idle_add(self.spawn)

    def spawn(self):
        # VTE sets TERM and provides a real controlling tty. Use the theme's
        # existing Bash initialization, including .bashrc and Starship.
        rc = HERE.parent / "extras/start.bash"
        cmd = ["/usr/bin/bash", "--rcfile", str(rc), "-i"]
        self.term.spawn_async(Vte.PtyFlags.DEFAULT, str(self.cwd), cmd,
                              ["VAPOR98SE_BANNER=native"], GLib.SpawnFlags.DEFAULT,
                              None, None, -1, None, self.started, None)

    def started(self, term, pid, error, *_):
        if error:
            term.feed(f"Could not start Bash in {self.cwd}: {error}\r\n".encode())
        self.pid = pid

    def exited(self, *_):
        self.pid = None
        self.destroy()

    def closing(self, *_):
        if self.menu:
            self.menu.popdown()
        if not self.pid or self.pid < 0:
            return False
        try:
            pty = self.term.get_pty()
            if not pty or os.tcgetpgrp(pty.get_fd()) in (0, self.pid):
                return False
        except OSError:
            return False
        def answer(dialog, result):
            try:
                if dialog.choose_finish(result) == 1:
                    self.destroy()
            except GLib.Error:
                pass
        dialog = Gtk.AlertDialog(message="A command is still running.",
                                 detail="Closing MS-DOS Prompt will interrupt it.",
                                 buttons=["Cancel", "Close"], default_button=0, cancel_button=0)
        dialog.choose(self, None, answer)
        return True

    def sizes(self):
        if self.font_key == "caption":
            return ("Auto", "8 x 14", "16 x 28", "24 x 42")
        if self.font_key == "linux":
            return ("Auto", "8 x 16", "16 x 32", "24 x 48")
        if self.font_key == "classic":
            return ("Auto", "7 x 12", "14 x 24", "21 x 36")
        return ("Auto", "14 px", "16 px", "18 px", "20 px", "22 px", "24 px")

    def apply_style(self):
        if self.font_key == "caption":
            # The 9-pixel caption capitals live in an 8 x 14 terminal cell.
            # Only integer multiples preserve the original bitmap edges.
            size = 14*(self.scale_choice or 1)
        elif self.font_key == "linux":
            size = 16*(self.scale_choice or 1)
        elif self.font_key == "classic":
            size = 12*(self.scale_choice or self.auto)
        else:
            size = 14 + 2*max(0, self.scale_choice-1)
        apply_terminal_style(self.term, self.font_key, size)
        self.head.queue_draw()

    def header(self, area, cr, width, height):
        label = self.sizes()[self.scale_choice]
        face.draw(cr, width, self.is_active(), self.large, self.pressed, label,
                  self.term.get_has_selection(), self.marked)

    def tip(self, area, x, y, keyboard, tooltip):
        key = face.hit(area.get_width(), x, y)
        if key == "maximize":
            tooltip.set_text("Restore" if self.large else "Maximize")
        elif key in TOOLS:
            tooltip.set_text(TOOLS[key])
        else:
            return False
        return True

    def client(self):
        # A process hosts exactly one window. Never dispatch on the whole
        # class, which would target the wrong shell after a focus change.
        return next((w for w in system.hypr("clients")
                     if w["pid"] == os.getpid() and w["class"] == APP_ID), None)

    def schedule_state(self, *_):
        self.head.queue_draw()
        if not self.update_id:
            self.update_id = GLib.timeout_add(80, self.window_state)

    def window_state(self):
        self.update_id = None
        try:
            self.large = bool((self.client() or {}).get("fullscreen"))
        except (OSError, ValueError, subprocess.SubprocessError):
            self.large = self.is_maximized() or self.is_fullscreen()
        self.head.queue_draw()

    def window_action(self, op):
        win = self.client()
        if not win:
            return
        if op == "fullscreen":
            system.query("hyprctl", "dispatch",
                         'hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle", '
                         'window = "address:' + win["address"] + '" })')
        else:
            if op == "maximize" and win.get("fullscreen"):
                op = "restore"
            system.window_action(win["address"], op)
        self.schedule_state()

    def press(self, gesture, count, x, y):
        key = face.hit(self.head.get_width(), x, y)
        if gesture.get_current_button() == 3 and key in ("icon","title"):
            self.popup("icon")
        elif gesture.get_current_button() == 1:
            if key == "title":
                if count == 2:
                    self.action("maximize")
                else:
                    self.get_surface().begin_move(gesture.get_current_event_device(), 1,
                                                  x, y, gesture.get_current_event_time())
            else:
                self.pressed = key
                self.head.queue_draw()

    def cancel_press(self, *_):
        self.pressed = None
        self.head.queue_draw()

    def release(self, gesture, count, x, y):
        key = self.pressed
        self.cancel_press()
        if key and key == face.hit(self.head.get_width(), x, y):
            self.action(key)

    def popup(self, kind):
        if self.menu:
            self.menu.popdown()
        options = {
            "size": [(label, f"scale{i}") for i, label in enumerate(self.sizes())],
            "font": [(label, key) for key, label in (
                ("caption", "Title Bar (Bold)"), ("taskbar", "Taskbar (Regular)"),
                ("linux", "Linux Console 8 x 16"),
                ("classic", "Terminal 7 x 12"), ("modern", "JetBrains Mono")) if key in FONTS],
            "properties": [("Font size", "size"), ("Font", "font"),
                           ("New Window", "new"),
                           ("Full screen    F11", "fullscreen")],
            "icon": [("Restore" if self.large else "Maximize", "maximize"), ("Minimize", "minimize"),
                     ("Properties", "properties"), ("Close    Alt+F4", "close")],
        }
        menu = self.menu = Gtk.Popover(autohide=True, has_arrow=False)
        menu.add_css_class("dos")
        menu.set_parent(self.head)
        point = Gdk.Rectangle()
        point.x, point.y, point.width, point.height = face.layout(self.head.get_width())[kind]
        menu.set_pointing_to(point)
        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        def chosen(button, command):
            menu.popdown()
            self.action(command)
        def closed(pop):
            if pop is self.menu:
                self.menu = None
                self.term.grab_focus()
            GLib.idle_add(pop.unparent)
        selected = None
        for label, cmd in options[kind]:
            current = cmd == self.font_key or cmd == f"scale{self.scale_choice}"
            if kind in ("size", "font"):
                label = ("✓  " if current else "     ") + label
            button = Gtk.Button(label=label)
            if current:
                selected = button
            button.get_child().set_xalign(0)
            button.connect("clicked", chosen, cmd)
            rows.append(button)
        menu.set_child(rows)
        menu.connect("closed", closed)
        menu.popup()
        if selected:
            selected.grab_focus()

    def action(self, key):
        if key in ("icon", "size", "properties", "font"):
            self.popup(key)
            return
        if key in ("maximize", "minimize", "fullscreen"):
            self.window_action(key)
        elif key == "close":
            self.close()
            return
        elif key == "mark":
            self.marked = not self.marked
            # Freeze keyboard input while selecting so typed keys don't
            # reach a program in the background. Escape cancels mark mode.
            self.term.set_input_enabled(not self.marked)
            self.head.queue_draw()
        elif key == "copy":
            if self.term.get_has_selection():
                self.term.copy_clipboard_format(Vte.Format.TEXT)
            if self.marked:
                self.action("mark")
        elif key == "paste":
            if self.marked:
                self.action("mark")
            self.term.paste_clipboard()
        elif key == "new":
            system.spawn([sys.executable, "-B", str(HERE / "prompt.py"), "--follow"])
        elif key.startswith("scale"):
            self.scale_choice = int(key[-1])
            self.apply_style()
        elif key in FONTS:
            self.font_key, self.scale_choice = key, 0
            self.apply_style()
        self.term.grab_focus()

    def key(self, controller, key, code, state):
        if self.menu:
            return False
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
        alt = bool(state & Gdk.ModifierType.ALT_MASK)
        lower = Gdk.keyval_to_lower(key)
        if key == Gdk.KEY_F11 and not (ctrl or shift or alt):
            self.action("fullscreen")
        elif key == Gdk.KEY_space and alt and not (ctrl or shift):
            self.action("icon")
        elif key == Gdk.KEY_F4 and alt and not (ctrl or shift):
            self.action("close")
        elif key == Gdk.KEY_Escape and self.marked:
            self.action("mark")
        elif key == Gdk.KEY_Return and self.marked:
            self.action("copy")
        elif ctrl and shift and lower in (Gdk.KEY_c, Gdk.KEY_v):
            self.action("copy" if lower == Gdk.KEY_c else "paste")
        elif key == Gdk.KEY_Insert and (ctrl or shift):
            self.action("copy" if ctrl else "paste")
        elif ctrl and lower in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_minus, Gdk.KEY_0):
            delta = -1 if lower == Gdk.KEY_minus else 1
            initial = self.auto if self.font_key == "classic" else 1
            scale = max(1, min(len(self.sizes())-1, (self.scale_choice or initial) + delta))
            self.action("scale" + str(0 if lower == Gdk.KEY_0 else scale))
        elif key == Gdk.KEY_Return and shift and not ctrl and not self.marked:
            self.term.feed_child(b"\x1b[13;4u" if alt else b"\x1b[13;2u")
        else:
            return False
        return True


def activate(app, cwd):
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                             Gtk.STYLE_PROVIDER_PRIORITY_USER)
    window = Console(app, cwd)
    window.present()


if __name__ == "__main__":
    register_font()
    app = Gtk.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.connect("activate", activate, working_directory())
    sys.exit(app.run([sys.argv[0]]))
