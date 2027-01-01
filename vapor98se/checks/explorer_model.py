"""Run with python -B checks/explorer_model.py on Linux. No files are changed."""
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
from unittest.mock import Mock, mock_open, patch

WIDGETS = Path(__file__).resolve().parents[1] / "widgets"
sys.path.insert(0, str(WIDGETS))
import explorer_model as model
from explorer_model import COMPUTER, HOME, PANEL, TRASH, parent, resolve, scan


def check_addresses():
    assert resolve("My Computer") == COMPUTER == resolve("computer:///")
    assert resolve("Recycle Bin") == TRASH == resolve("trash:///")
    assert resolve("Control Panel") == PANEL
    assert resolve("~") == HOME and resolve("~/Music") == HOME + "/Music"
    assert resolve("File System (/)") == "/"
    assert resolve("foo", COMPUTER) == HOME + "/foo"
    assert resolve("..", "/") == COMPUTER and parent(COMPUTER) is None
    assert resolve("../Music", "/home/person/Downloads") == "/home/person/Music"
    assert resolve('"/tmp/a b"') == "/tmp/a b"
    assert resolve("/tmp/space ") == "/tmp/space "
    assert resolve("file:///tmp/A%20B%23") == "/tmp/A B#"
    assert resolve("file://localhost/etc/passwd") == "/etc/passwd"
    assert resolve("$(touch never)", "/tmp") == "/tmp/$(touch never)"
    child = resolve("a b/", TRASH)
    assert child == "trash:///a%20b"
    assert parent(resolve("nested", child)) == child
    assert parent(child) == TRASH and parent(TRASH) == COMPUTER
    assert resolve("trash:///folder/../../etc") == TRASH + "etc"
    for value in ("", " ", "\0", "file://other/home", "file:///a%00b",
                  "https://example.invalid", "trash://other", "computer:///x"):
        try:
            resolve(value)
        except ValueError:
            continue
        raise AssertionError(value)


def check_computer():
    rows = ("41 1 0:1 / /mnt/Music\\040Share rw - cifs //host/path rw\n"
            "42 1 0:2 / /mnt/Auto rw - autofs systemd rw\n")
    volume = Mock()
    volume.get_mounts.return_value = []
    with patch.object(model, "Gio", VolumeMonitor=Mock(get=lambda: volume)), \
            patch("builtins.open", mock_open(read_data=rows)):
        choices = model.places()
    listing = scan(COMPUTER, places=choices)
    by_path = {e.location: e for e in listing.items}
    assert listing.title == "My Computer" and listing.icon == "computer"
    assert set(by_path) == {HOME, "/", TRASH, PANEL, "/mnt/Music Share"}
    assert by_path["/"].name == "File System (/)"
    assert by_path["/mnt/Music Share"].icon == "network"
    assert by_path[TRASH].is_dir and not by_path[PANEL].is_dir


def check_local():
    folder = str(WIDGETS)
    listing = scan(folder)
    script = next(e for e in listing.items if e.name == "desktop.py")
    assert resolve(script.name, folder) == script.location
    assert not script.is_dir and script.size > 0
    assert script.mtime == (WIDGETS / script.name).stat().st_mtime
    assert script.icon == "text" and listing.total_size >= script.size
    assert parent(script.location) == folder
    for location, error in ((script.location, NotADirectoryError),
                            (script.location + ".missing-check", FileNotFoundError)):
        try:
            scan(location)
        except error:
            continue
        raise AssertionError(location)
    item = Mock(path="/tmp/.hidden-link")
    item.name = ".hidden-link"
    item.is_symlink.return_value = True
    item.stat.return_value = SimpleNamespace(st_mode=stat.S_IFDIR, st_mtime=42)
    link = model._local_item(item)
    assert link.hidden and link.is_dir and link.is_symlink
    item.stat.side_effect = FileNotFoundError()
    broken = model._local_item(item)
    assert broken.kind == "Broken Link" and not broken.is_dir


def check_trash():
    # Exercise GIO without touching the user's trash or requiring GVFS.
    info, files, gio = Mock(), Mock(), Mock()
    gio.File.new_for_uri.return_value.enumerate_children.return_value = files
    gio.Vfs.get_default.return_value.get_supported_uri_schemes.return_value = ["trash"]
    files.next_file.side_effect = [info, None]
    files.get_child.return_value.get_uri.return_value = TRASH + "note.2.txt"
    info.get_display_name.return_value = "note.txt"
    info.get_file_type.return_value = gio.FileType.REGULAR
    info.get_attribute_byte_string.return_value = b"/home/user/note.txt"
    info.get_attribute_uint64.return_value = 123
    info.get_size.return_value = 14
    info.get_is_symlink.return_value = False
    with patch.object(model, "Gio", gio):
        listing = scan(TRASH)
    files.close.assert_called_once_with(None)
    entry, = listing.items
    assert entry.original == "/home/user/note.txt"
    assert entry.location == TRASH + "note.2.txt"
    assert entry.icon == "text" and not entry.is_dir
    assert listing.title == "Recycle Bin" and listing.total_size == 14


if __name__ == "__main__":
    check_addresses()
    check_computer()
    check_local()
    check_trash()
    print("PASS Explorer addresses, virtual locations, mounted shares, local files and trash")
