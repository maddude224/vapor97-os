"""The desktop layer and responsive placements, in logical screen pixels."""
import os
from pathlib import Path
import signal
import subprocess
import sys


def launch(key):
    # Keep applications independent of the lifetime and GTK theme of this panel.
    home = Path.home()
    commands = {
        "home": ["xdg-open", str(home)],
        "trash": ["gio", "open", "trash:///"],
        "music": [sys.executable, "-B", str(Path(__file__).with_name("picker.py"))],
        "pictures": [sys.executable, "-B", str(Path(__file__).with_name("display.py"))],
        "terminal": ["foot"],
    }
    env = os.environ.copy()
    for name in ("GTK_THEME", "GSK_RENDERER", "GDK_BACKEND", "OPENBLAS_NUM_THREADS"):
        env.pop(name, None)
    # systemd-run puts each launch in its own cgroup. A theme switch must
    # never close a terminal or file manager opened from the desktop.
    subprocess.Popen(["systemd-run", "--user", "--quiet", "--collect", "--",
                      *commands[key]], env=env, start_new_session=True)


def arrangement(width, height, audio=True):
    """name, margin, top, width, height, anchor-right. No reserved work area."""
    if width < 950 or height < 668:
        return []
    large = width >= 3000 and height >= 1240
    roomy = width >= 1550
    margin = 28 if large else 14
    top = 36 if large else 16
    gap = 16 if large else 12
    plan = []
    icon = 96 if large else 64
    if roomy:
        for i, name in enumerate(("trash", "home", "music", "pictures", "terminal", "panels")):
            plan.append((name, margin, top + i * (icon + (65 if large else 32)), 122, icon + 30, False))
    left = margin + (138 if roomy else 0)
    y = top
    def place(name, w, h, right=False):
        nonlocal y
        if y + h > height - 78:
            return
        plan.append((name, margin if right else left, y, w, h, right))
        y += h + gap

    place("MediaCard", 332, 544)
    if audio and height >= 930:
        place("AudioCard", 332, 152)
    place("ClockCard", 332, 135)
    place("CalendarCard", 332, 275)
    y = top
    place("NetCard", 478 if large else 354, 235 if large else 180, True)
    place("DiskCard", 346, 158 if large else 138, True)
    place("RingsCard", 346, 176, True)
    if height >= 1020:
        place("GraphCard", 346, 164, True)
    place("TodoCard", 346, 256 if large else 196, True)
    return plan


def shortcut(w, monitor, key, x, y, width, height, manager):
    import icons
    names = {"home": "My Files", "trash": "Recycle Bin", "music": "My Music",
             "pictures": "Wallpapers", "terminal": "Terminal", "panels": "Control Panel"}
    wdg = w.Gtk.Window()
    wdg.set_decorated(False)
    wdg.set_resizable(False)
    wdg.set_default_size(width, height)
    wdg.add_css_class("shortcut")
    ls = w.LS
    ls.init_for_window(wdg)
    ls.set_namespace(wdg, "vapor98se-icons")
    ls.set_layer(wdg, ls.Layer.BOTTOM)
    ls.set_monitor(wdg, monitor)
    for edge, offset in ((ls.Edge.LEFT, x), (ls.Edge.TOP, y)):
        ls.set_anchor(wdg, edge, True)
        ls.set_margin(wdg, edge, offset)
    ls.set_keyboard_mode(wdg, ls.KeyboardMode.NONE)
    box = w.Gtk.Box(orientation=w.Gtk.Orientation.VERTICAL, spacing=3)
    art = w.Gtk.DrawingArea()
    art.set_content_height(height - 30)
    art.set_draw_func(icons.draw, key)
    box.append(art)
    text = w.label(names[key], "icon-label", .5)
    text.set_halign(w.Gtk.Align.CENTER)
    box.append(text)
    wdg.set_child(box)
    box.set_cursor_from_name("pointer")
    w.clickable(box, manager.open if key == "panels" else lambda: launch(key))
    return wdg


def run(w):
    if not w.LS.is_supported():
        sys.exit("GTK layer shell is not available")
    w.GLib.set_prgname("org.vapor98se.Panels")
    w.Gtk.init()
    display = w.Gdk.Display.get_default()
    css = w.Gtk.CssProvider()
    css.load_from_path(os.path.join(w.HERE, "style.css"))
    w.Gtk.StyleContext.add_provider_for_display(display, css, w.Gtk.STYLE_PROVIDER_PRIORITY_USER)
    monitors = display.get_monitors()
    if monitors.get_n_items() < 1:
        sys.exit("Waiting for display")
    monitor = max(monitors, key=lambda m: m.get_geometry().width)
    screen = monitor.get_geometry()
    stats = w.Stats()
    from panels import PanelManager
    manager = PanelManager(screen.width, screen.height)
    cards = []
    for name, x, y, width, height, right in arrangement(screen.width, screen.height, w.np is not None):
        if name.endswith("Card"):
            opts = {"stats": stats} if name in ("GraphCard", "RingsCard") else {}
            c = getattr(w, name)(None, x=x, y=y, w=width, h=height, right=right, monitor=monitor, **opts)
            manager.add(c)
        else:
            c = shortcut(w, monitor, name, x, y, width, height, manager)
        cards.append(c)
        c.present()
    # SIGUSR1 opens the panel manager even on small displays without an icon rail.
    def show_manager():
        manager.open()
        return True
    w.GLibUnix.signal_add(w.GLib.PRIORITY_DEFAULT, signal.SIGUSR1, show_manager)
    loop = w.GLib.MainLoop()
    reflow = False
    def refresh():
        nonlocal reflow
        # Omarchy may finish changing the monitor mode after loading the theme.
        # Rebuild the surfaces when the widest output changes or resizes.
        if monitors.get_n_items():
            largest = max(monitors, key=lambda m: m.get_geometry().width)
            rect = largest.get_geometry()
            if largest != monitor or (rect.width, rect.height) != (screen.width, screen.height):
                reflow = True
                loop.quit()
                return False
        stats.refresh()
        for card in cards:
            if isinstance(card, (w.NetCard, w.RingsCard, w.GraphCard, w.DiskCard)):
                card.update()
        return True
    def clock():
        for card in cards:
            if isinstance(card, (w.ClockCard, w.MediaCard, w.CalendarCard)):
                card.update()
        return True
    w.GLib.timeout_add_seconds(1, clock)
    w.GLib.timeout_add_seconds(2, refresh)
    for sig in (signal.SIGINT, signal.SIGTERM):
        w.GLibUnix.signal_add(w.GLib.PRIORITY_DEFAULT, sig, lambda: (loop.quit(), False)[1])
    loop.run()
    for card in cards:
        getattr(card, "shutdown", lambda: None)()
    if reflow:
        os.execv(sys.executable, [sys.executable, "-B", os.path.join(w.HERE, "widgets.py")])
