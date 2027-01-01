"""The desktop layer and responsive placements, in logical screen pixels."""
import os
from pathlib import Path
import signal
import subprocess
import sys


ICON_SIZE = 32
GRID = 75
SHORTCUTS = {
    "trash": ("Recycle Bin",),
    "home": ("My Computer",),
    "music": ("My Music",),
    "pictures": ("Wallpapers",),
    "terminal": ("MS-DOS", "Prompt"),
    "panels": ("Control Panel",),
}


def launch(key):
    # Keep applications independent of the lifetime and GTK theme of this panel.
    if key == "music":
        from bar_system import launch as start
        return start("music")
    home = Path.home()
    commands = {
        "home": [sys.executable, "-B", str(Path(__file__).with_name("explorer.py"))],
        "trash": [sys.executable, "-B", str(Path(__file__).with_name("explorer.py")), "trash:///"],
        "pictures": [sys.executable, "-B", str(Path(__file__).with_name("display.py"))],
        "terminal": [sys.executable, "-B", str(Path(__file__).with_name("prompt.py"))],
    }
    env = os.environ.copy()
    for name in ("GTK_THEME", "GSK_RENDERER", "GDK_BACKEND", "OPENBLAS_NUM_THREADS"):
        env.pop(name, None)
    # systemd-run puts each launch in its own cgroup. A theme switch must
    # never close a terminal or file manager opened from the desktop.
    subprocess.Popen(["systemd-run", "--user", "--quiet", "--collect", "--",
                      *commands[key]], cwd=home, env=env, start_new_session=True)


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
    if roomy:
        for i, (name, lines) in enumerate(SHORTCUTS.items()):
            plan.append((name, 0, 2 + i * GRID, GRID, 38 + 13 * len(lines), False))
    left = margin + (GRID if roomy else 0)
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


def paint_shortcut(cr, width, tile, lines, hover):
    """Place the archive PNG at integer coordinates, one source pixel per logical pixel."""
    import display_type as font
    from display_controls import NAVY, WHITE, focus_rect, rect
    cr.set_source_surface(tile, (width - ICON_SIZE) // 2, 0)
    cr.paint()
    for i, line in enumerate(lines):
        length = font.width(line)
        x, y = (width - length) // 2, 38 + 13 * i
        if hover:
            label_box = x-2, y-2, length+4, 14
            rect(cr, *label_box, NAVY)
            focus_rect(cr, label_box, WHITE)
        else:
            font.draw(cr, line, x+1, y+1, 0)
        font.draw(cr, line, x, y, WHITE)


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
    from desktop_surface import Desktop
    cards = []
    plan = arrangement(screen.width, screen.height, w.np is not None)
    desktop = Desktop(w, monitor, manager, plan)
    for name, x, y, width, height, right in plan:
        if name.endswith("Card"):
            opts = {"stats": stats} if name in ("GraphCard", "RingsCard") else {}
            c = getattr(w, name)(None, x=x, y=y, w=width, h=height, right=right, monitor=monitor, **opts)
            manager.add(c)
        else:
            continue  # Shortcuts share the desktop surface and one selection.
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
