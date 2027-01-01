"""Read-only locations for My Computer, ordinary Linux paths and the Recycle Bin."""
from dataclasses import dataclass
import os
from pathlib import Path
import posixpath
import re
import stat
from urllib.parse import quote, unquote, urlsplit

from gi.repository import Gio, GLib

HOME = str(Path.home())
COMPUTER = "computer:///"
TRASH = "trash:///"
PANEL = CONTROL_PANEL = "control:///"
_NAMES = {COMPUTER: "My Computer", TRASH: "Recycle Bin", PANEL: "Control Panel",
          HOME: "Home", "/": "File System (/)"}
_ALIASES = {name.casefold(): path for path, name in _NAMES.items()}
_ALIASES.update({"file system": "/", "trash": TRASH, "computer": COMPUTER})


@dataclass(frozen=True, slots=True)
class Entry:
    name: str
    location: str
    icon: str
    is_dir: bool
    size: int = 0
    mtime: float = 0
    hidden: bool = False
    kind: str = "File"
    original: str | None = None
    is_symlink: bool = False


@dataclass(frozen=True)
class Listing:
    location: str
    title: str
    icon: str
    items: list[Entry]

    @property
    def hidden_count(self):
        return sum(item.hidden for item in self.items)

    @property
    def total_size(self):
        return sum(item.size for item in self.items if not item.is_dir)


def _trash_uri(path):
    # Keep relative navigation inside the virtual bin. Never expand an
    # original path from trash metadata into an address to browse.
    path = posixpath.normpath("/" + path.lstrip("/")).lstrip("/")
    return TRASH + quote(path, errors="surrogateescape")


def resolve(text, current=HOME):
    """Resolve a typed address without loading it or executing shell syntax."""
    value = os.fspath(text)
    # Absolute paths also come from DirEntry and may end in spaces.
    if not value.startswith("/"):
        value = value.strip()
    if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    if not value or "\0" in value:
        raise ValueError("Enter a folder or file name.")
    if value == ".":
        return current
    if value == "..":
        return parent(current) or current
    if value.casefold() in _ALIASES:
        return _ALIASES[value.casefold()]
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value):
        uri = urlsplit(value)
        path = unquote(uri.path, errors="surrogateescape")
        if "\0" in path or uri.query or uri.fragment:
            raise ValueError("Invalid folder address.")
        if uri.scheme == "file" and uri.netloc.lower() in ("", "localhost") and path.startswith("/"):
            value = path
        elif not uri.netloc and uri.scheme == "trash":
            return _trash_uri(path)
        elif not uri.netloc and uri.scheme in ("computer", "control") and path in ("", "/"):
            return COMPUTER if uri.scheme == "computer" else PANEL
        else:
            raise ValueError("Use a local Linux path, a mounted folder or the Recycle Bin.")
    value = os.path.expanduser(value)
    if posixpath.isabs(value):
        return posixpath.normpath("/" + value.lstrip("/"))
    if current.startswith(TRASH):
        base = unquote(current[len(TRASH):], errors="surrogateescape")
        return _trash_uri(posixpath.join(base, value))
    return posixpath.normpath(posixpath.join(HOME if current == COMPUTER else current, value))


def parent(location):
    if location == COMPUTER:
        return None
    if location in (TRASH, PANEL, "/"):
        return COMPUTER
    if location.startswith(TRASH):
        return location.rsplit("/", 1)[0] if "/" in location[len(TRASH):] else TRASH
    return posixpath.dirname(location)


def display_name(location):
    if location.startswith(TRASH) and location != TRASH:
        return unquote(posixpath.basename(location))
    return _NAMES.get(location, posixpath.basename(location))


def _folder_icon(path):
    if path == HOME:
        return "home"
    if path == "/":
        return "drive"
    return "documents" if posixpath.basename(path) == "Documents" else "folder"


def _mounts():
    """Only already mounted local paths. Never mount, probe or unlock a disk."""
    seen = {"/", HOME}
    visible = {}
    for mount in Gio.VolumeMonitor.get().get_mounts():
        root = mount.get_root()
        path = root.get_path()
        if not root.is_native() or not path or path in seen or mount.is_shadowed():
            continue
        names = mount.get_icon().to_string() or ""
        icon = "cd" if "optical" in names else "floppy" if "floppy" in names else "drive"
        visible[path] = Entry(mount.get_name(), path, icon, True, kind="Mounted Volume")
    # GIO hides some /mnt and VirtualBox shares. Parse paths only, never
    # present the device source (which may include remote connection details).
    try:
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as rows:
            for row in rows:
                details, _, device = row.partition(" - ")
                fields = details.split()
                if len(fields) < 5 or not device:
                    continue
                path = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), fields[4])
                if path in seen or not path.startswith(("/mnt/", "/media/", "/run/media/")):
                    continue
                fs = device.split()[0]
                if fs in ("autofs", "tmpfs", "proc", "sysfs"):
                    continue
                seen.add(path)
                network = fs in ("cifs", "nfs", "nfs4", "fuse.sshfs", "smb3", "vboxsf", "9p")
                if network or path not in visible:
                    icon = "network" if network else "cd" if fs in ("iso9660", "udf") else "drive"
                    name = visible[path].name if path in visible else posixpath.basename(path)
                    visible[path] = Entry(name, path, icon, True, kind="Shared Folder" if network else "Mounted Volume")
    except OSError:
        pass
    yield from visible.values()


def places():
    """Return address choices on the GTK main thread (Gio.VolumeMonitor)."""
    return [Entry(_NAMES[COMPUTER], COMPUTER, "computer", True, kind="System Folder"),
            Entry(_NAMES[HOME], HOME, "home", True, kind="Home Folder"),
            Entry(_NAMES["/"], "/", "drive", True, kind="File System"),
            *_mounts(),
            Entry(_NAMES[PANEL], PANEL, "settings", False, kind="Control Panel"),
            Entry(_NAMES[TRASH], TRASH, "trash", True, kind="System Folder")]


def _computer_items(choices):
    if choices is None:
        choices = places()
        locations = {entry.location for entry in choices}
        common = [entry for entry in user_folders(("DOCUMENTS","DOWNLOAD"))
                  if entry.location not in locations]
        choices = choices[:-1] + common + choices[-1:]
    return [entry for entry in choices if entry.location != COMPUTER]


def user_folders(keys=("DESKTOP", "DOCUMENTS", "DOWNLOAD", "MUSIC", "PICTURES", "VIDEOS")):
    """Existing XDG folders for Go and Favorites, including localized names."""
    entries = {}
    for key in keys:
        path = GLib.get_user_special_dir(getattr(GLib.UserDirectory, "DIRECTORY_" + key))
        if path and path != HOME and os.path.isdir(path):
            icon = "documents" if key == "DOCUMENTS" else "folder"
            entries[path] = Entry(posixpath.basename(path), path, icon, True, kind="File Folder")
    return list(entries.values())


_TYPES = {}
for _icon, _kind, _extensions in (
    ("text", "Text Document", "txt log md rst ini inf conf cfg csv tsv toml yaml yml json xml css html py lua js c h rs"),
    ("pictures", "Image", "png jpg jpeg gif bmp webp tiff tif ico svg avif heic"),
    ("audio", "Audio", "wav flac mp3 ogg opus m4a aiff wma"),
    ("video", "Video", "mp4 mkv avi mov mpeg mpg webm"),
    ("archive", "Archive", "zip tar gz xz bz2 tgz 7z rar zst"),
    ("terminal", "Shell Script", "bash sh zsh fish"),
    ("documents", "Document", "pdf doc docx odt rtf xls xlsx ods ppt pptx"),
):
    _TYPES.update(dict.fromkeys(_extensions.split(), (_icon, _kind)))


def _file_type(name):
    if name in ("README", "LICENSE", "Makefile", ".bashrc", ".profile", ".gitignore"):
        return "text", "Text Document"
    return _TYPES.get(posixpath.splitext(name)[1][1:].lower(), ("file", "File"))


def _local_item(item):
    link = item.is_symlink()
    hidden = item.name.startswith(".")
    try:
        info = item.stat()
    except OSError:
        return Entry(item.name, item.path, "file", False, hidden=hidden, is_symlink=link,
                     kind="Broken Link" if link else "Unavailable")
    folder = stat.S_ISDIR(info.st_mode)
    if folder:
        icon, kind = _folder_icon(item.path), "File Folder"
    elif stat.S_ISREG(info.st_mode):
        icon, kind = _file_type(item.name)
        if icon == "file" and info.st_mode & 0o111:
            icon, kind = "executable", "Executable"
    else:
        icon, kind = "file", "Special File"
    if link:
        kind = "Link to Folder" if folder else "Symbolic Link"
    return Entry(item.name, item.path, icon, folder, 0 if folder else info.st_size,
                 info.st_mtime, hidden, kind, is_symlink=link)


def _gio_trash(location):
    folder = Gio.File.new_for_uri(location)
    attrs = ("standard::name,standard::display-name,standard::type,standard::size,"
             "standard::is-symlink,time::modified,trash::orig-path")
    files = folder.enumerate_children(attrs, Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, None)
    try:
        while (info := files.next_file(None)) is not None:
            name = info.get_display_name() or info.get_name()
            uri = files.get_child(info).get_uri()
            is_dir = info.get_file_type() == Gio.FileType.DIRECTORY
            icon, kind = ("folder", "File Folder") if is_dir else _file_type(name)
            origin = (info.get_attribute_byte_string("trash::orig-path")
                      if info.has_attribute("trash::orig-path") else None)
            modified = info.get_attribute_uint64("time::modified")
            yield Entry(name, uri, icon, is_dir, 0 if is_dir else info.get_size(),
                        modified, False, kind, os.fsdecode(origin) if origin else None,
                        info.get_is_symlink())
    finally:
        files.close(None)


def _home_trash(location):
    """Read the home Trash directly on minimal installations without GVFS."""
    trash = Path(GLib.get_user_data_dir()) / "Trash"
    folder = trash / "files"
    if location == TRASH and not folder.exists():
        return
    for part in unquote(location[len(TRASH):], errors="surrogateescape").split("/"):
        folder /= part
        if folder.is_symlink():
            raise ValueError("Links in the Recycle Bin cannot be followed.")
    with os.scandir(folder) as files:
        for item in files:
            origin = None
            if location == TRASH:
                meta = trash / "info" / (item.name + ".trashinfo")
                try:
                    if not meta.is_symlink() and meta.is_file():
                        with meta.open(encoding="utf-8", errors="replace") as src:
                            for row in src.read(8192).splitlines():
                                if row.startswith("Path="):
                                    origin = unquote(row[5:])
                                    break
                except OSError:
                    pass
            try:
                info = item.stat(follow_symlinks=False)
            except FileNotFoundError:
                continue  # moved by another file manager while enumerating
            is_dir = stat.S_ISDIR(info.st_mode)
            name = posixpath.basename(origin) if origin else item.name
            uri = location.rstrip("/") + "/" if location != TRASH else TRASH
            icon, kind = ("folder", "File Folder") if is_dir else _file_type(name)
            yield Entry(name, uri + quote(item.name, errors="surrogateescape"), icon, is_dir,
                        0 if is_dir else info.st_size, info.st_mtime, False, kind, origin,
                        item.is_symlink())


def scan(location, places=None):
    """Return a complete snapshot or raise, leaving navigation history to the UI."""
    path = resolve(location)
    if path == COMPUTER:
        items = _computer_items(places)
        icon = "computer"
    elif path.startswith(TRASH):
        try:
            available = Gio.Vfs.get_default().get_supported_uri_schemes()
            items = list(_gio_trash(path) if "trash" in available else _home_trash(path))
        except GLib.Error as exc:
            if not exc.matches(Gio.io_error_quark(), Gio.IOErrorEnum.NOT_SUPPORTED):
                raise OSError(exc.message) from exc
            items = list(_home_trash(path))
        icon = "trash" if path == TRASH else "folder"
    elif path == PANEL:
        raise ValueError("Open Control Panel from My Computer.")
    else:
        with os.scandir(path) as files:
            items = [_local_item(item) for item in files]
        icon = _folder_icon(path)
    return Listing(path, display_name(path), icon, items)
