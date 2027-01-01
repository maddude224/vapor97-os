"""Desktop file operations in an isolated temporary home directory."""
from io import BytesIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import desktop_files as desktop


class Desktop(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.xdg = self.enterContext(patch.object(desktop, "_xdg_desktop", return_value=str(self.home)))
        self.root = self.home / "Desktop"

    def test_xdg(self):
        self.assertEqual(desktop.folder(), self.root)
        self.xdg.return_value = str(self.home / "Bureau")
        self.assertEqual(desktop.folder(), self.home / "Bureau")
        self.xdg.return_value = None
        self.assertEqual(desktop.folder(), self.root)
        self.assertFalse(self.root.exists())

    def test_create(self):
        for kind in ("folder", "briefcase"):
            self.assertTrue(desktop.create(kind).is_dir())
        self.assertEqual(desktop.create("text").read_bytes(), b"")
        self.assertTrue(desktop.create("richtext").read_bytes().startswith(b"{\\rtf1"))
        bmp = desktop.create("bitmap").read_bytes()
        self.assertEqual((bmp[:2], len(bmp)), (b"BM", 58))
        with wave.open(BytesIO(desktop.create("wave").read_bytes())) as file:
            self.assertEqual((file.getnchannels(), file.getnframes()), (1, 0))
        with self.assertRaises(ValueError):
            desktop.create("shortcut", "https://example.com")

    def test_collision_and_rename(self):
        one, two = desktop.create("text"), desktop.create("text")
        one.write_text("original")
        self.assertNotEqual(one, two)
        self.assertEqual(two.suffix, ".txt")
        with self.assertRaises(FileExistsError):
            desktop.rename(two, one.name)
        self.assertEqual(one.read_text(), "original")
        for name in ("..", "../outside", ".secret", "", "a/b", "evil\nname"):
            with self.assertRaises(ValueError):
                desktop.rename(one, name)
        with self.assertRaises(ValueError):
            desktop.rename(self.home / "outside", "outside")
        new = desktop.rename(str(one), "memo.txt")
        self.assertEqual(new.read_text(), "original")
        self.assertFalse(one.exists())

    def test_copy(self):
        original = self.home / "Memo.txt"
        original.write_bytes(b"sample")
        sub = self.home / "Work" / "Personal"
        sub.mkdir(parents=True)
        (sub / "note").write_text("nested")
        first, tree = desktop.paste([original, sub.parent])
        self.assertEqual(first.read_bytes(), original.read_bytes())
        self.assertEqual((tree / "Personal/note").read_text(), "nested")
        [duplicate] = desktop.paste([original, original])
        self.assertNotEqual(first, duplicate)
        self.assertEqual(duplicate.read_bytes(), original.read_bytes())
        with self.assertRaises(ValueError):
            desktop.paste([self.home])
        self.assertFalse(list(self.root.glob(".memphis-*")))

    @unittest.skipIf(os.name == "nt", "Linux symlink and FIFO semantics")
    def test_special(self):
        child = self.home / "nested"
        child.mkdir()
        regular = child / "regular"
        regular.touch()
        [shortcut] = desktop.paste([regular], shortcut=True)
        self.assertTrue(shortcut.is_symlink())
        self.assertTrue(shortcut.samefile(regular))
        os.mkfifo(child / "pipe")
        with self.assertRaises(ValueError):
            desktop.paste([child])
        with self.assertRaises(ValueError):
            desktop.paste([shortcut])
        child2 = self.home / "nested2"
        child2.mkdir()
        (child2 / "link").symlink_to(self.home)
        with self.assertRaises(ValueError):
            desktop.paste([child2])
        self.assertEqual(list(self.root.iterdir()), [shortcut])

    def test_icons_and_launch(self):
        model = SimpleNamespace(_local_item=lambda entry: SimpleNamespace(
            icon="folder" if entry.is_dir() else "text"),
            _file_type=lambda name: ("text" if name.endswith(".txt") else "audio", ""))
        with patch.dict(sys.modules, explorer_model=model), patch.object(desktop, "bar_system") as system:
            self.assertEqual(desktop.entries(), {})
            folder, text = desktop.create("folder"), desktop.create("text")
            (self.root / ".hidden").touch()
            self.assertEqual(desktop.entries(), {str(folder): "folder", str(text): "text"})
            audio = desktop.create("wave")
            for path in (folder, text, audio):
                desktop.open_item(str(path))
            system.explorer.assert_called_once_with(str(folder))
            system.notepad.assert_called_once_with(str(text))
            system.spawn.assert_called_once_with(["xdg-open", str(audio)])

    def test_uri_clipboard(self):
        data = (b"cut\r\nfile:///tmp/report%20today.txt\r\nfile://localhost/tmp/two\n"
                b"file://remote/share\nhttps://example.com\nfile:///tmp/invalid%00\n")
        stream = Mock()
        stream.read_bytes_finish.side_effect = [Mock(get_data=lambda part=part: part)
                                                for part in (data[:23], data[23:], b"")]
        stream.read_bytes_async.side_effect = lambda size, priority, cancel, cb: cb(stream, None)
        clip = Mock()
        clip.read_async.side_effect = lambda mime, priority, cancel, cb: cb(clip, None)
        clip.read_finish.return_value = stream, "x-special/gnome-copied-files"
        callback = Mock()
        repo = SimpleNamespace(Gdk=Mock(), GLib=Mock(Error=Exception), GObject=Mock())
        with patch.dict(sys.modules, {"gi.repository": repo}):
            desktop.clipboard_files(clip, callback)
        callback.assert_called_once_with([Path("/tmp/report today.txt"), Path("/tmp/two")])
        self.assertEqual(desktop._clipboard_paths("/tmp/work\n/tmp/other", plain=True),
                         [Path("/tmp/work"), Path("/tmp/other")])


if __name__ == "__main__":
    unittest.main()
