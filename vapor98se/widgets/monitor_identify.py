#!/usr/bin/env python3
"""Brief, click-through Windows Memphis monitor numbers, one per active output."""
import json
import os
import sys

import display_type as font


WIDTH, HEIGHT = 192, 160
DURATION_MS = 2500

# Bold 8 × 9 figures. The narrow 1 has a centered stem and a wide foot.
DIGITS = (
    (0x3c, 0x7e, 0xc3, 0xc3, 0xc3, 0xc3, 0xc3, 0x7e, 0x3c),
    (0x0c, 0x1c, 0x3c, 0x0c, 0x0c, 0x0c, 0x0c, 0x0c, 0x7e),
    (0x7e, 0xc3, 0xc3, 0x03, 0x0e, 0x38, 0x60, 0xc0, 0xff),
    (0x7e, 0xc3, 0x03, 0x06, 0x3c, 0x06, 0x03, 0xc3, 0x7e),
    (0x06, 0x0e, 0x1e, 0x36, 0x66, 0xc6, 0xff, 0x06, 0x06),
    (0xff, 0xc0, 0xc0, 0xfc, 0x06, 0x03, 0x03, 0xc6, 0x7c),
    (0x3e, 0x60, 0xc0, 0xfc, 0xc6, 0xc3, 0xc3, 0x66, 0x3c),
    (0xff, 0x03, 0x06, 0x0c, 0x18, 0x30, 0x30, 0x30, 0x30),
    (0x3c, 0x66, 0x66, 0x66, 0x3c, 0xc3, 0xc3, 0xc3, 0x7e),
    (0x3c, 0x66, 0xc3, 0xc3, 0x63, 0x3f, 0x03, 0x06, 0x7c),
)


def labels(names, connectors):
    """Match the applet's 1-based numbering even if GDK enumerates differently."""
    by_name = {name: i for i, name in enumerate(names, 1)}
    # Reserve exact matches before assigning an anonymous Wayland output.
    known = set(connectors)
    remaining = iter((i, name) for name, i in by_name.items() if name not in known)
    for connector in connectors:
        if connector in by_name:
            yield by_name[connector], connector
        elif not connector:
            yield next(remaining, None)
        else:
            yield None


def draw(area, cr, width, height, label):
    number, name = label
    cr.set_source_rgb(0, 0, 0)
    cr.paint()
    digits = str(number)
    cells = 9 * len(digits) - 1
    step = max(1, min((width - 20) // cells, (height - 48) // 9))
    left = (width - cells * step) // 2
    top = (height - 24 - 9 * step) // 2
    cr.set_source_rgb(1, 1, 1)
    for digit in digits:
        for row, mask in enumerate(DIGITS[int(digit)]):
            for col in range(8):
                if mask & (0x80 >> col):
                    cr.rectangle(left + col * step, top + row * step, step, step)
        left += 9 * step
    cr.fill()
    if font.width(name) > width - 16:
        while name and font.width(name + "...") > width - 16:
            name = name[:-1]
        name += "..."
    font.draw(cr, name, (width - font.width(name)) // 2, height - 25, 0xffffff)


def main(names):
    # gtk4-layer-shell must load before GTK opens libwayland-client.
    lib = "/usr/lib/libgtk4-layer-shell.so"
    preload = os.environ.get("LD_PRELOAD", "")
    if lib not in preload and os.path.exists(lib):
        os.environ["LD_PRELOAD"] = (lib + " " + preload).strip()
        os.execv(sys.executable, [sys.executable, "-B", *sys.argv])
    os.environ["GTK_THEME"] = "Adwaita"
    os.environ.setdefault("GSK_RENDERER", "cairo")
    import cairo
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk, Gdk, GLib, Gtk4LayerShell as LS
    os.environ.pop("LD_PRELOAD", None)

    GLib.set_prgname("org.vapor98se.Identify")
    Gtk.init()
    display = Gdk.Display.get_default()
    if not display or not LS.is_supported():
        sys.exit("Identify requires a running layer-shell compositor.")
    css = Gtk.CssProvider()
    css.load_from_data(b"window.identify { background: black; border: none; "
                       b"border-radius: 0; box-shadow: none; padding: 0; margin: 0; }")
    Gtk.StyleContext.add_provider_for_display(display, css, Gtk.STYLE_PROVIDER_PRIORITY_USER)

    def pass_through(window):
        window.get_surface().set_input_region(cairo.Region())

    monitors = list(display.get_monitors())
    connectors = [monitor.get_connector() for monitor in monitors]
    windows = []
    for monitor, label in zip(monitors, labels(names, connectors)):
        if not label:
            continue
        window = Gtk.Window(decorated=False, resizable=False, focusable=False)
        window.add_css_class("identify")
        window.set_default_size(WIDTH, HEIGHT)
        window.set_can_target(False)
        LS.init_for_window(window)
        LS.set_namespace(window, "memphis-identify")
        LS.set_monitor(window, monitor)
        LS.set_layer(window, LS.Layer.OVERLAY)
        # No anchors centers the badge on this output, ignoring reserved bars.
        LS.set_exclusive_zone(window, -1)
        LS.set_keyboard_mode(window, LS.KeyboardMode.NONE)
        area = Gtk.DrawingArea(content_width=WIDTH, content_height=HEIGHT)
        area.set_draw_func(draw, label)
        window.set_child(area)
        window.connect("realize", pass_through)
        window.connect("map", pass_through)
        window.set_visible(True)
        windows.append(window)
    if windows:
        loop = GLib.MainLoop()
        GLib.timeout_add(DURATION_MS, loop.quit)
        loop.run()
        for window in windows:
            window.destroy()


if __name__ == "__main__":
    try:
        names = json.loads(sys.argv[1])
        if (not isinstance(names, list) or not all(isinstance(n, str) and n for n in names)
                or len(names) != len(set(names))):
            raise ValueError
    except (IndexError, ValueError):
        sys.exit('Usage: monitor_identify.py \'["Virtual-1","DP-1"]\'')
    if names:
        main(names)
