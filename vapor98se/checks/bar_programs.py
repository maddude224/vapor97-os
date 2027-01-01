"""Exercise the Start Menu Programs actions in temporary state. Add --gtk on a desktop."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as XML

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import bar_programs as programs


APPS = {"editor.desktop": ("notes", "Text Editor"), "web.desktop": ("web", "Browser")}


def shortcuts():
    assert not programs.menu_items()
    programs._save(programs.SHORTCUTS, {
        "web.desktop": "My Browser", "missing.desktop": "No longer installed",
        "editor.desktop": "My Editor", "-opt.desktop": "Invalid", "other.desktop": "",
        "bad/path.desktop": "Invalid", "invalid.desktop": None})
    assert list(programs._shortcuts()) == ["web.desktop", "missing.desktop", "editor.desktop"]
    assert programs.menu_items() == [("web", "My Browser", "app:web.desktop"),
                                     ("notes", "My Editor", "app:editor.desktop")]
    programs.SHORTCUTS.write_text("{", encoding="utf-8")
    assert not programs.menu_items()
    programs.SHORTCUTS.unlink()


def documents(root):
    xbel = XML.Element("xbel")
    def mark(uri, n=55):
        return XML.SubElement(xbel, "bookmark", href=uri,
                              modified=f"2022-01-01T00:00:{n:02d}.123456Z")
    for n in range(18):
        item = root / f"Note #{n}.txt"
        item.write_text("keep", encoding="utf-8")
        mark(item.as_uri(), n)
    mark(item.as_uri(), 0)
    mark(root.as_uri())
    mark((root / "absent").as_uri())
    mark("file://other.host/" + item.name)
    mark("https://example.invalid/document")
    mark("file:///invalid%00path")
    mark("file://[invalid")
    private = root / "private"
    private.touch()
    XML.SubElement(mark(private.as_uri()), "{http://www.freedesktop.org/standards/desktop-bookmarks}private")
    XML.ElementTree(xbel).write(programs.XBEL)
    original = programs.XBEL.read_bytes()
    assert programs.has_recent()
    rows = programs.recent_items()
    assert len(rows) == 15 and rows[0] == ("new", item.name, "recent:" + str(item))
    assert rows[-1][1] == "Note #3.txt"
    with patch.object(programs.time, "time", return_value=1640995260):
        programs._clear()
    assert not programs.has_recent()
    assert programs.XBEL.read_bytes() == original and item.read_text(encoding="utf-8") == "keep"
    xbel[17].set("visited", "2022-01-01T01:01:00.000001+01:00")
    XML.ElementTree(xbel).write(programs.XBEL)
    assert programs.recent_items() == rows[:1]
    programs.XBEL.write_text("<xbel", encoding="utf-8")
    assert not programs.has_recent()
    XML.ElementTree(xbel).write(programs.XBEL)


def dialogs():
    Gtk, _ = programs._gtk()
    parent = Gtk.Window()
    parent.present()
    def children(win, kind):
        return [child for child in win.get_child() if isinstance(child, kind)]
    def selected_dialog(win):
        return next(w for w in Gtk.Window.get_toplevels() if w.get_transient_for() == win and w.get_visible())
    def click(win, name):
        buttons = {b.get_name(): b for b in children(win, Gtk.Button)}
        assert name in buttons, (win.get_title(), name, list(buttons))
        assert buttons[name].get_sensitive(), (win.get_title(), name)
        buttons[name].emit("clicked")

    add = programs.invoke(parent, "add")
    entry, = children(add, Gtk.Entry)
    entry.set_text("editor")
    click(add, "next")
    naming = selected_dialog(add)
    name, = children(naming, Gtk.Entry)
    assert name.get_text() == "Text Editor"
    name.set_text("Notes")
    click(naming, "finish")
    assert programs.menu_items() == [("notes", "Notes", "app:editor.desktop")]
    editor = programs.invoke(parent, "advanced")
    click(editor, "add")
    add = selected_dialog(editor)
    click(add, "next")
    click(selected_dialog(add), "finish")
    click(editor, "move-up")
    assert programs.menu_items()[0][1] == "Browser"
    click(editor, "rename")
    naming = selected_dialog(editor)
    name, = children(naming, Gtk.Entry)
    name.set_text("Web")
    click(naming, "ok")
    assert programs.menu_items()[0][1] == "Web"
    editor.close()
    remove = programs.invoke(parent, "remove")
    for choice, count in (("no", 2), ("yes", 1)):
        click(remove, "remove")
        click(selected_dialog(remove), choice)
        assert len(programs.menu_items()) == count
    remove.close()
    for choice, expected in (("no", True), ("yes", False)):
        click(programs.invoke(parent, "clear"), choice)
        assert programs.has_recent() is expected
    parent.destroy()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, patch.object(programs, "_catalog", return_value=APPS):
        folder = Path(tmp)
        programs.SHORTCUTS = folder / "state" / "start-programs.json"
        programs.CLEARED = folder / "state" / "documents-cleared"
        programs.XBEL = folder / "recently-used.xbel"
        shortcuts()
        documents(folder)
        if "--gtk" in sys.argv:
            dialogs()
    print("PASS Memphis shortcuts, private history, 15 documents, Clear and reopening" +
          (", GTK dialogs" if "--gtk" in sys.argv else ""))
