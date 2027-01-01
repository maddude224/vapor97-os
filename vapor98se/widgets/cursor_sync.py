"""Switch the SE pointer for Hyprland, GTK and the optional VBox guest pointer."""
import ast
import ctypes as ct
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

HOME = Path.home()
ICONS = HOME / ".local/share/icons"
SOURCE = Path(__file__).resolve().parents[1] / "cursors/Memphis97"
CHOICE = HOME / ".config/vapor98se/pointer"
PREVIOUS = HOME / ".local/state/vapor98se/pointer.previous"
SCHEMA = "org.gnome.desktop.interface"
SCHEME = re.compile(r"(?:default|Memphis97(?:-[A-Za-z0-9]+)?)")


def selected():
    try:
        name = CHOICE.read_text().strip()
        if SCHEME.fullmatch(name):
            return name
    except OSError:
        pass
    return "Memphis97"


def command(*args):
    return subprocess.check_output(args, text=True, timeout=4).strip()


def current():
    return (ast.literal_eval(command("gsettings", "get", SCHEMA, "cursor-theme")),
            int(command("gsettings", "get", SCHEMA, "cursor-size")))


def cursor_image(theme, size, role="left_ptr"):
    """Read the same Xcursor frame as a native Xcursor client, including fallback."""
    class Image(ct.Structure):
        _fields_ = [(k, ct.c_uint32) for k in ("version", "size", "width", "height",
                                                "xhot", "yhot", "delay")] + [("pixels", ct.c_void_p)]
    lib = ct.CDLL("libXcursor.so.1")
    lib.XcursorLibraryLoadImage.argtypes = (ct.c_char_p, ct.c_char_p, ct.c_int)
    lib.XcursorLibraryLoadImage.restype = ct.POINTER(Image)
    ref = lib.XcursorLibraryLoadImage(role.encode(), theme.encode(), size)
    if not ref:
        raise ValueError("Cannot find cursor for " + theme)
    try:
        frame = ref.contents
        w, h = frame.width, frame.height
        if not (0 <= frame.xhot < w <= 60 and 0 <= frame.yhot < h <= 60):
            raise ValueError("Unsupported virtual pointer dimensions")
        return w, h, frame.xhot, frame.yhot, ct.string_at(frame.pixels, w*h*4)
    finally:
        lib.XcursorImageDestroy(ref)


def shape(w, h, hx, hy, pixels):
    # VMMDevReqMousePointer. Padded 1-bit AND plane, followed by little-endian BGRA.
    stride = (w + 7)//8
    plane = (stride*h + 3) & ~3
    size = 44 + plane + 4*w*h
    buf = bytearray(size)
    struct.pack_into("<IIIi7I", buf, 0, size, 0x10001, 3, -1, 0, 0, 7, hx, hy, w, h)
    for y in range(h):
        for x in range(w):
            if pixels[(y*w+x)*4+3] < 240:
                buf[44 + stride*y + x//8] |= 128 >> (x%8)
    buf[44+plane:] = pixels
    return buf


def guest_pointer(theme, size):
    """Keep the single accelerated pointer on VMs with our integration helper."""
    import fcntl
    if not Path("/dev/vboxuser").exists() or subprocess.call(
            ["systemctl", "--user", "is-active", "--quiet", "v97-pointer.service"]) != 0:
        return False
    buf = shape(*cursor_image(theme, size))
    with open("/dev/vboxuser", "r+b", buffering=0) as dev:
        fcntl.ioctl(dev, 0xc0005602 | len(buf) << 16, buf)
    status, = struct.unpack_from("<i", buf, 12)
    if status:
        raise OSError(f"Guest pointer update failed ({status})")
    return True


def switch(theme, size):
    result = command("hyprctl", "setcursor", theme, str(size))
    if result.lower() != "ok":
        raise ValueError(result)
    command("gsettings", "set", SCHEMA, "cursor-theme", repr(theme))
    command("gsettings", "set", SCHEMA, "cursor-size", str(size))
    try:
        guest_pointer(theme, size)
    except (OSError, ValueError) as e:
        # Missing Guest Additions must never disable the compositor cursor.
        print(e, file=sys.stderr)


def register():
    ICONS.mkdir(parents=True, exist_ok=True)
    link = ICONS / "Memphis97"
    if not link.is_symlink() or link.resolve() != SOURCE:
        link.symlink_to(SOURCE, target_is_directory=True)


def apply(name="Memphis97"):
    if not SCHEME.fullmatch(name):
        raise ValueError("Invalid cursor scheme")
    register()
    if name != "default" and not (ICONS / name / "cursors/left_ptr").is_file():
        raise ValueError("Missing pointer scheme " + name)
    if not PREVIOUS.exists():
        PREVIOUS.parent.mkdir(parents=True, exist_ok=True)
        PREVIOUS.write_text(json.dumps(current()))
    original = json.loads(PREVIOUS.read_text())
    switch(*(original if name == "default" else (name, 32)))
    CHOICE.parent.mkdir(parents=True, exist_ok=True)
    CHOICE.write_text(name + "\n")


def restore(remove=False):
    if PREVIOUS.exists():
        if SCHEME.fullmatch(current()[0]):
            switch(*json.loads(PREVIOUS.read_text()))
        PREVIOUS.unlink()
    link = ICONS / "Memphis97"
    if remove and link.is_symlink() and link.resolve() == SOURCE:
        link.unlink()


if __name__ == "__main__":
    action, = sys.argv[1:]
    if action == "on":
        apply(selected())
    elif action in ("off", "remove"):
        restore(action == "remove")
    else:
        raise SystemExit("Expected on, off or remove")
