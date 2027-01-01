"""Local files in the Memphis desktop layer. No shell or desktop entry execution."""
import ctypes
from io import BytesIO
from itertools import count
import os
from pathlib import Path
import shutil
import stat
import struct
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit
import wave

import bar_system

COMPUTER_LINK = b"[Desktop Entry]\nType=Link\nName=My Computer\nIcon=computer\nURL=computer:///\n"


def computer_link(path):
    if path.suffix != ".desktop":
        return False
    try:
        info = path.lstat()
        return (stat.S_ISREG(info.st_mode) and info.st_size == len(COMPUTER_LINK)
                and path.read_bytes() == COMPUTER_LINK)
    except OSError:
        return False


def _xdg_desktop():
    from gi.repository import GLib
    return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)


def folder():
    home = Path.home().resolve()
    root = Path(_xdg_desktop() or home / "Desktop").expanduser()
    if not root.is_absolute() or home.is_relative_to(root.resolve()):
        root = home / "Desktop"
    if home.is_relative_to(root.resolve()):
        raise ValueError("Choose a separate desktop folder in XDG User Directories.")
    return root


def entries():
    from explorer_model import _local_item
    try:
        with os.scandir(folder()) as items:
            return {item.path: "computer" if computer_link(Path(item.path)) else _local_item(item).icon for item in items
                    if not item.name.startswith(".") and item.name.isprintable()}
    except FileNotFoundError:
        return {}


def _item(key):
    path = Path(key)
    if path.parent != folder() or path.name.startswith("."):
        raise ValueError("Select a file or folder on the desktop.")
    return path


def open_item(key):
    from explorer_model import _file_type
    path = _item(key).resolve(strict=True)
    if computer_link(path):
        return bar_system.explorer()
    if path.is_dir():
        return bar_system.explorer(str(path))
    if not path.is_file():
        raise ValueError("Select a regular file or folder.")
    if _file_type(path.name)[0] in ("text", "terminal") or path.suffix.lower() == ".desktop":
        return bar_system.notepad(str(path))
    return bar_system.spawn(["xdg-open", str(path)])


def _move(source, dest):
    """Atomic no-replace rename, even if a conflicting file appears mid-operation."""
    if os.name == "nt":
        return source.rename(dest)
    renameat2 = ctypes.CDLL(None, use_errno=True).renameat2
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    # Linux AT_FDCWD, RENAME_NOREPLACE. Never fall back to overwriting rename().
    if renameat2(-100, os.fsencode(source), -100, os.fsencode(dest), 1):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(dest))
    return dest


def rename(key, new_name):
    path = _item(key)
    if (not new_name.strip() or new_name.startswith(".") or Path(new_name).name != new_name
            or not new_name.isprintable()):
        raise ValueError("Enter a visible file name without a path.")
    dest = path.with_name(new_name)
    return path if dest == path else _move(path, dest)


def _publish(source, dest):
    stem, suffix = (dest.stem, dest.suffix) if source.is_file() else (dest.name, "")
    for number in count(1):
        name = dest.name if number == 1 else f"{stem} ({number}){suffix}"
        try:
            return _move(source, dest.with_name(name))
        except FileExistsError:
            continue


def _template(kind):
    if kind=="computer":
        return COMPUTER_LINK
    if kind == "bitmap":
        # 1×1 white Windows bitmap with a four-byte padded RGB scanline.
        return struct.pack("<2sIHHIIIiHHIIiiII4s", b"BM", 58, 0, 0, 54, 40, 1, 1,
                           1, 24, 0, 4, 0, 0, 0, 0, b"\xff\xff\xff\0")
    if kind == "wave":
        output = BytesIO()
        with wave.open(output, "wb") as sound:
            sound.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
        return output.getvalue()
    return b"{\\rtf1\\ansi\\deff0\\par}\r\n" if kind == "richtext" else b""


def create(kind, target=""):
    names = {"computer":"Shortcut to My Computer.desktop","folder": "New Folder", "briefcase": "New Briefcase", "text": "New Text Document.txt",
             "richtext": "New Rich Text Document.rtf", "bitmap": "New Bitmap Image.bmp",
             "wave": "New Wave Sound.wav"}
    if kind == "shortcut":
        source = Path(target).expanduser()
        if not source.is_absolute() or not (source.is_file() or source.is_dir()):
            raise ValueError("Enter the full path to a local file or folder.")
        name = "Shortcut to " + (source.name or "File System")
    elif kind in names:
        name = names[kind]
    else:
        raise ValueError("Unknown file type.")
    root = folder()
    root.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix=".memphis-", dir=root) as temp:
        item = Path(temp) / "new"
        if kind == "shortcut":
            item.symlink_to(source, target_is_directory=source.is_dir())
        elif kind in ("folder", "briefcase"):
            item.mkdir()
        else:
            item.write_bytes(_template(kind))
        return _publish(item, root / name)


def _copy_file(source, dest, dir_fd=None):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(source, flags, dir_fd=dir_fd), "rb") as reader:
        mode = os.fstat(reader.fileno()).st_mode
        if not stat.S_ISREG(mode):
            raise ValueError("Only regular files can be copied.")
        with dest.open("xb") as writer:
            if hasattr(os, "fchmod"):
                # Never widen permissions or create executable launchers.
                os.fchmod(writer.fileno(), mode & os.fstat(writer.fileno()).st_mode & 0o666)
            shutil.copyfileobj(reader, writer)


def _copy_tree(source, dest, root):
    if root.resolve().is_relative_to(source.resolve()):
        raise ValueError("A folder cannot be pasted inside itself.")

    def fail(error):
        raise error

    # Pin each parent directory while opening its files. Never dereference a
    # nested link or traverse another mounted filesystem during a folder copy.
    if hasattr(os, "fwalk"):
        walk = os.fwalk(source, onerror=fail, follow_symlinks=False)
    else:
        walk = ((*row, None) for row in os.walk(source, onerror=fail))
    for directory, dirs, files, fd in walk:
        here = Path(directory)
        out = dest / here.relative_to(source)
        out.mkdir(mode=0o700)
        for name in dirs:
            child = here / name
            if child.is_symlink() or child.is_mount():
                raise ValueError(f"Cannot copy a nested link or mount: {name}")
        for name in files:
            child = here / name
            if not stat.S_ISREG(child.lstat().st_mode):
                raise ValueError(f"Cannot copy a link or special file: {name}")
            _copy_file(child if fd is None else name, out / name, fd)


def paste(paths, shortcut=False):
    results = []
    root = folder()
    for path in dict.fromkeys(map(Path, paths)):
        if not path.is_absolute():
            raise ValueError("Paste requires absolute paths.")
        if shortcut:
            results.append(create("shortcut", path))
            continue
        mode = path.lstat().st_mode
        root.mkdir(exist_ok=True, parents=True)
        with TemporaryDirectory(prefix=".memphis-", dir=root) as temp:
            staged = Path(temp) / "copy"
            if stat.S_ISREG(mode):
                _copy_file(path, staged)
            elif stat.S_ISDIR(mode) and not path.is_mount():
                _copy_tree(path, staged, root)
            else:
                raise ValueError("Only ordinary files and folders can be pasted.")
            name = "Copy of " + path.name if path.name.startswith(".") else path.name
            results.append(_publish(staged, root / name))
    return results


def _clipboard_paths(text, plain=False):
    paths = {}
    for row in text.splitlines():
        if row.startswith("file:"):
            uri = urlsplit(row)
            if uri.netloc.lower() not in ("", "localhost") or uri.query or uri.fragment:
                continue
            value = unquote(uri.path, errors="strict")
        elif plain and row.startswith("/"):
            value = row  # Explorer's Copy command exports one absolute path per line.
        else:
            continue
        if value.startswith("/") and not value.startswith("//") and "\0" not in value:
            paths[Path(value)] = None
    return list(paths)


def clipboard_files(clipboard, callback):
    """Read file references asynchronously. A cut clipboard is always copied."""
    from gi.repository import Gdk, GLib, GObject
    formats = clipboard.get_formats()
    mime = ["text/uri-list", "x-special/gnome-copied-files", "text/plain;charset=utf-8", "text/plain"]
    errors = (GLib.Error, ValueError, TypeError, AttributeError)

    def received(clipboard, result):
        try:
            stream, kind = clipboard.read_finish(result)
        except errors:
            return callback([])
        data = bytearray()

        def chunk(stream, result):
            try:
                block = stream.read_bytes_finish(result).get_data()
                if block and len(data) + len(block) <= 1024 * 1024:
                    data.extend(block)
                    return stream.read_bytes_async(16384, 0, None, chunk)
                items = [] if block else _clipboard_paths(data.decode(), kind.startswith("text/plain"))
            except errors:
                items = []
            stream.close_async(0, None, None)
            callback(items)

        stream.read_bytes_async(16384, 0, None, chunk)

    def files_ready(clipboard, result):
        try:
            value = clipboard.read_value_finish(result)
            if isinstance(value, GObject.Value):
                value = value.get_value()
            files = value.get_files()
            items = _clipboard_paths("\n".join(file.get_uri() for file in files))
        except errors:
            items = []
        callback(items)

    def text_ready(clipboard, result):
        try:
            text = clipboard.read_text_finish(result)
            items = _clipboard_paths(text, plain=True) if text and len(text) <= 1024 * 1024 else []
        except errors:
            items = []
        callback(items)

    if any(formats.contain_mime_type(item) for item in mime[:2]):
        clipboard.read_async(mime[:2], 0, None, received)
    elif formats.contain_gtype(Gdk.FileList.__gtype__):
        clipboard.read_value_async(Gdk.FileList.__gtype__, 0, None, files_ready)
    elif any(formats.contain_mime_type(item) for item in mime[2:]):
        clipboard.read_async(mime[2:], 0, None, received)
    elif formats.contain_gtype(GObject.TYPE_STRING):
        clipboard.read_text_async(None, text_ready)
    else:
        def empty():
            callback([])
            return False
        GLib.idle_add(empty)
