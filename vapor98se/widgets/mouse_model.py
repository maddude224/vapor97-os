"""Mouse Properties state and the reversible Vapor98 SE input preferences."""
from dataclasses import asdict, dataclass
from functools import lru_cache
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile

import bar_system
from keyboard_model import _command, _query

CONFIG = Path.home() / ".config/vapor98se/mouse.lua"
BACKUP = bar_system.STATE / "mouse-click.before-memphis"
HEADER = "-- Mouse Properties: "
ERROR = (OSError, RuntimeError, ValueError, subprocess.SubprocessError)
DEFAULT_SCHEME = "Memphis97"
KEY = "double-click"
SPEED = (900, 800, 700, 600, 500, 400, 350, 300, 250, 200, 150)
STEPS = {"click": SPEED, "speed": tuple(n/10 for n in range(-10, 11)),
         "length": (2, 3, 4, 5, 6, 7)}


@dataclass(frozen=True)
class Settings:
    left: bool = False
    speed: float = 0.0
    click: int = 400
    trail: bool = False
    length: int = 7
    scheme: str = DEFAULT_SCHEME

    def validate(self):
        if not (type(self.left) is bool and type(self.trail) is bool
                and type(self.speed) in (int, float) and -1 <= self.speed <= 1
                and type(self.click) is int and 1 <= self.click <= 10000
                and type(self.length) is int and self.length in STEPS["length"]
                and isinstance(self.scheme, str) and self.scheme):
            raise ValueError("Invalid mouse settings.")
        return self


def position(settings, key):
    values = STEPS[key]
    return min(range(len(values)), key=lambda i: abs(values[i] - getattr(settings, key)))


def _write(path, text):
    if path.parent.is_symlink() or path.is_symlink():
        raise RuntimeError(f"Refusing to replace a symbolic link at {path}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        target = Path(stream.name)
        try:
            stream.write(text)
            stream.close()
            target.replace(path)
        finally:
            target.unlink(missing_ok=True)


@lru_cache(maxsize=1)
def _read(path, stamp):
    # Never execute user Lua. The header is the only data the UI consumes.
    with path.open(encoding="utf-8") as stream:
        header = stream.readline()
    if not header.startswith(HEADER):
        raise ValueError(f"Unrecognized mouse settings at {path}.")
    try:
        return Settings(**json.loads(header[len(HEADER):])).validate()
    except TypeError as exc:
        raise ValueError("Invalid mouse settings.") from exc


def _saved():
    if CONFIG.is_symlink() or CONFIG.parent.is_symlink():
        raise RuntimeError(f"Refusing to read linked settings at {CONFIG}.")
    try:
        stat = CONFIG.stat()
        return _read(CONFIG, (stat.st_ino, stat.st_mtime_ns))
    except FileNotFoundError:
        return None


def double_click_ms():
    """Use this for the desktop's manual multi-click recognition."""
    try:
        return (_saved() or Settings()).click
    except ERROR:
        return Settings.click


def _input():
    speed = _query("getoption", "input.sensitivity").get("float")
    left = _query("getoption", "input.left_handed").get("bool")
    if type(speed) not in (int, float) or type(left) is not bool:
        raise RuntimeError("Cannot read the mouse settings from Hyprland.")
    return left, speed


def _lua(left, speed):
    return ("hl.config({ input = { left_handed = " + ("true" if left else "false")
            + ", sensitivity = " + str(float(speed)) + " } })")


def _configure(left, speed):
    _command("eval", _lua(left, speed))
    actual_left, actual_speed = _input()
    if left != actual_left or not math.isclose(speed, actual_speed, abs_tol=1e-5):
        raise RuntimeError("Hyprland did not accept the mouse settings.")


def _gtk():
    from gi.repository import Gio
    schema = Gio.SettingsSchemaSource.get_default().lookup("org.gnome.desktop.peripherals.mouse", True)
    if not schema or not schema.has_key(KEY):
        raise RuntimeError("GTK mouse preferences are unavailable.")
    return Gio.Settings.new_full(schema, None, None)


def _set_click(mouse, value):
    if value is None:
        mouse.reset(KEY)
    elif not mouse.set_int(KEY, value):
        raise RuntimeError("Could not change the double-click speed.")
    mouse.sync()
    if value is None and mouse.get_user_value(KEY) is not None or (
            value is not None and mouse.get_int(KEY) != value):
        raise RuntimeError("GTK did not accept the double-click speed.")


def _previous():
    try:
        state = json.loads(BACKUP.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if not (isinstance(state, dict) and type(state.get("applied")) is int
            and "original" in state and type(state["original"]) in (int, type(None))):
        raise ValueError(f"Invalid mouse backup at {BACKUP}.")
    return state


def _set_backup(state):
    if state is None:
        BACKUP.unlink(missing_ok=True)
    else:
        _write(BACKUP, json.dumps(state))


def _activate(mouse, target):
    current = mouse.get_int(KEY)
    if target == current:
        return
    before = _previous()
    if before and before["applied"] == current:
        original = before["original"]
    else:
        original = current if mouse.get_user_value(KEY) is not None else None
    _set_backup({"original": original, "applied": target})
    _set_click(mouse, target)


def sync(enabled):
    """Restore the pre-theme GTK value, including an implicit schema default."""
    if enabled:
        settings = _saved()
        if settings and bar_system.enabled():
            _activate(_gtk(), settings.click)
    else:
        previous = _previous()
        if previous:
            mouse = _gtk()
            # Never overwrite changes made elsewhere after the theme's last write.
            if mouse.get_int(KEY) == previous["applied"]:
                _set_click(mouse, previous["original"])
            _set_backup(None)


def load():
    import cursor_sync
    saved = _saved() or Settings()
    left, speed = _input()
    return Settings(left, speed, _gtk().get_int(KEY), saved.trail, saved.length,
                    cursor_sync.selected()).validate()


def apply(settings):
    """Commit only after the running session accepts the settings."""
    import cursor_sync
    settings.validate()
    if not bar_system.enabled():
        raise RuntimeError("Switch to Vapor98 SE before applying mouse settings.")
    _saved()  # Refuse to overwrite an unrecognized Lua file.
    old_input = _input()
    new_input = settings.left, settings.speed
    old_scheme = cursor_sync.selected()
    mouse = _gtk()
    click = mouse.get_int(KEY)
    old_value = click if mouse.get_user_value(KEY) is not None else None
    backup = _previous()
    rollback = []
    try:
        if old_input != new_input:
            rollback.append((_configure, old_input))
            _configure(*new_input)
        if click != settings.click:
            rollback.extend(((_set_backup, (backup,)), (_set_click, (mouse, old_value))))
            _activate(mouse, settings.click)
        if settings.scheme != old_scheme:
            rollback.append((cursor_sync.apply, (old_scheme,)))
            cursor_sync.apply(settings.scheme)
        _write(CONFIG, HEADER + json.dumps(asdict(settings)) + "\n" + _lua(*new_input) + "\n")
    except Exception as exc:
        errors = []
        for restore, args in reversed(rollback):
            try:
                restore(*args)
            except Exception as error:
                errors.append(str(error))
        if errors:
            raise RuntimeError(f"{exc}\nRestoring mouse settings failed: {' '.join(errors)}") from exc
        raise


if __name__ == "__main__":
    if sys.argv[1:] not in (["on"], ["off"]):
        raise SystemExit("usage: mouse_model.py on|off")
    sync(sys.argv[1] == "on")
