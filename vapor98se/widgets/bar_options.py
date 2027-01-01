"""Per-user Memphis taskbar settings shared by the bar and Properties."""
from dataclasses import asdict, dataclass, replace
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

PATH = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config") / "vapor98se/taskbar.json"


@dataclass(frozen=True)
class Options:
    on_top: bool = True
    auto_hide: bool = False
    small: bool = False
    show_clock: bool = True
    quick_launch: bool = True


def stamp():
    try:
        info = PATH.stat()
        return info.st_ino, info.st_mtime_ns
    except OSError:
        return None


def load():
    try:
        raw = json.loads(PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return Options(**{k: raw[k] for k in asdict(Options()) if type(raw.get(k)) is bool})
    except (ValueError, OSError):
        pass
    return Options()


def update(**changes):
    """Only update the controls changed by this caller, keeping Quick Launch independent."""
    current = replace(load(), **changes)
    if not all(type(v) is bool for v in asdict(current).values()):
        raise ValueError("Expected checkbox values.")
    PATH.parent.mkdir(parents=True, exist_ok=True)
    if PATH.is_symlink():
        raise OSError("The taskbar settings file is a symbolic link.")
    with NamedTemporaryFile(mode="w", dir=PATH.parent, delete=False, encoding="utf-8") as f:
        tmp = Path(f.name)
        try:
            json.dump(asdict(current), f, indent=2)
            f.write("\n")
            f.close()
            tmp.replace(PATH)
        finally:
            tmp.unlink(missing_ok=True)
    return current
