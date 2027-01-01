"""Read the keyboard indicator on a taskbar worker, away from GTK."""
from dataclasses import dataclass
import subprocess

import keyboard_model as kb


@dataclass(frozen=True)
class Status:
    settings: kb.Settings | None = None
    stamp: tuple | None = None
    items: tuple = ()
    index: int = 0

    @property
    def badge(self):
        return self.items[self.index][0] if self.items else ""

    @property
    def tooltip(self):
        return self.items[self.index][1] if self.items else ""


def choices(layouts):
    names = [kb.language(layout) for layout in layouts]
    items = []
    for i, (name, layout) in enumerate(zip(names, layouts)):
        if names.count(name) > 1:
            name += " - " + kb.label(layout)
        items.append((kb.badge(layout), name, f"layout:{i}"))
    return tuple(items)


def _stamp():
    try:
        info = kb.CONFIG.stat()
    except FileNotFoundError:
        return None
    return info.st_ino, info.st_mtime_ns


def read(previous, reload=False, target=None):
    """Only reload the full settings on a config change or compositor reload."""
    try:
        stamp = _stamp()
        settings = previous.settings
        if reload or settings is None or stamp != previous.stamp:
            settings = kb.load()
        if target is not None:
            # A queued click still means the chosen layout after a reorder.
            if not settings.indicator or target not in settings.layouts:
                raise RuntimeError("The installed keyboard languages have changed. Choose a language again.")
            index = settings.layouts.index(target)
            kb.switch(settings, index)
        elif not settings.indicator:
            return Status(settings, stamp)
        else:
            index = kb.active(settings) if len(settings.layouts) > 1 else 0
        return Status(settings, stamp, choices(settings.layouts), index)
    except (OSError, ValueError, RuntimeError) as exc:
        if target is not None:
            subprocess.Popen(["notify-send", "--", "Keyboard", str(exc)])
        raise
