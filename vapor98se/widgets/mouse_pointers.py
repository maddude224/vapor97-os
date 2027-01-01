"""Reassign native Memphis cursor shapes, keeping the original theme intact."""
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import struct
import sys
from uuid import uuid4

ASSETS = Path(__file__).resolve().parents[1] / "cursors"
sys.path.insert(0, str(ASSETS))
import memphis

ROLES = memphis.ROLES
LABELS = ("Normal Select", "Help Select", "Working In Background", "Busy",
          "Precision Select", "Text Select", "Handwriting", "Unavailable",
          "Vertical Resize", "Horizontal Resize", "Diagonal Resize 1",
          "Diagonal Resize 2", "Move", "Alternate Select", "Link Select")
ICONS = Path.home() / ".local/share/icons"
CLASSIC = "Memphis97"
SYSTEM = "default"
META = "vapor97-pointers.json"


@dataclass(frozen=True)
class Scheme:
    name: str
    roles: tuple = ROLES


def _custom(key):
    return re.fullmatch(r"Memphis97-[0-9a-f]{32}", key) is not None


def _valid(scheme):
    return (isinstance(scheme.name, str) and 1 <= len(scheme.name) <= 32
            and scheme.name.isprintable() and len(scheme.roles) == len(ROLES)
            and all(role in ROLES for role in scheme.roles))


def catalog():
    result = {CLASSIC: Scheme("(None)"), SYSTEM: Scheme("System Default")}
    for folder in sorted(ICONS.glob("Memphis97-*")):
        if folder.is_symlink() or not _custom(folder.name):
            continue
        try:
            data = json.loads((folder / META).read_text(encoding="utf-8"))
            scheme = Scheme(data["name"], tuple(data["roles"]))
            if _valid(scheme):
                result[folder.name] = scheme
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return result


def arrow(key):
    role = catalog().get(key,Scheme("")).roles[0]
    # Single-frame 32px Xcursor assets store the two hotspot fields at 52.
    frame = (ASSETS / CLASSIC / "cursors" / role).read_bytes()
    return role,struct.unpack_from("<II",frame,52)


def _files(scheme):
    yield META, json.dumps(vars(scheme)).encode()
    yield "index.theme", f"[Icon Theme]\nName={scheme.name}\nInherits={CLASSIC}\n".encode()
    base = ASSETS / CLASSIC / "cursors"
    # X11, Wayland and GTK use several aliases for each shape. Copy them
    # all so that even clients ignoring Inherits see the complete scheme.
    shapes = {(base / role).read_bytes(): (base / target).read_bytes()
              for role, target in zip(ROLES, scheme.roles)}
    for file in base.iterdir():
        frame = shapes.get(file.read_bytes())
        if frame:
            yield "cursors/" + file.name, frame


def save(label, roles):
    scheme = Scheme(label.strip(), tuple(roles))
    if not _valid(scheme):
        raise ValueError("Enter a name of 1 to 32 characters.")
    if any(s.name.casefold() == scheme.name.casefold() for s in catalog().values()):
        raise ValueError("A scheme with that name already exists.")
    ICONS.mkdir(parents=True, exist_ok=True)
    key = CLASSIC + "-" + uuid4().hex
    with TemporaryDirectory(dir=ICONS) as temp:
        dest = Path(temp) / key
        (dest / "cursors").mkdir(parents=True)
        for path, data in _files(scheme):
            (dest / path).write_bytes(data)
        dest.rename(ICONS / key)
    return key


def remove(key):
    # Delete only our own unmodified files, never third-party cursor data.
    if not _custom(key) or key not in (items := catalog()):
        raise ValueError("This cursor scheme cannot be removed.")
    directory = ICONS / key
    files = dict(_files(items[key]))
    actual = {path.relative_to(directory).as_posix() for path in directory.rglob("*")}
    if actual != set(files) | {"cursors"} or any((directory / path).is_symlink() for path in actual):
        raise ValueError("The cursor folder contains other files. It was left untouched.")
    if any((directory / path).read_bytes() != data for path, data in files.items()):
        raise ValueError("The cursor scheme was modified elsewhere. It was left untouched.")
    for path in files:
        (directory / path).unlink()
    (directory / "cursors").rmdir()
    directory.rmdir()
