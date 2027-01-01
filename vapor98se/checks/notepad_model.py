"""Run with python3 -B checks/notepad_model.py. All files are temporary."""
import codecs
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
from notepad_model import ConflictError, Document


class DocumentTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.file = self.folder / "sample text.txt"

    def test_first_save_and_reload(self):
        doc = Document()
        self.assertIsNone(doc.path)
        doc.save(self.file, "Привет!\nこんにちは")
        self.assertEqual(self.file.read_bytes(), "Привет!\nこんにちは".encode())
        self.assertEqual(Document.load(self.file), doc)
        doc.save(self.file, "")
        self.assertEqual(self.file.read_bytes(), b"")
        self.assertEqual(Document.load(self.file).text, "")

    def test_new_named_file(self):
        doc = Document(path=self.file)
        doc.save(self.file, "created")
        self.assertEqual(self.file.read_bytes(), b"created")
        with self.assertRaises(ConflictError):
            Document(path=self.file).save(self.file, "collision")

    def test_round_trips(self):
        for codec, marker in (("utf-8", b""), ("utf-8", codecs.BOM_UTF8),
                              ("utf-16-le", codecs.BOM_UTF16_LE),
                              ("utf-16-be", codecs.BOM_UTF16_BE), ("cp1252", b"")):
            for newline in ("\r\n", "\n", "\r"):
                with self.subTest(codec=codec, marker=marker, newline=newline):
                    raw = marker + ("€ café" + newline + "last").encode(codec)
                    self.file.write_bytes(raw)
                    doc = Document.load(self.file)
                    self.assertEqual(doc.text, "€ café\nlast")
                    self.assertEqual(doc.newline, newline)
                    doc.save(self.file, doc.text + "\nOK")
                    self.assertEqual(self.file.read_bytes(), raw + (newline + "OK").encode(codec))

    def test_encoding_failure_preserves_file_and_state(self):
        self.file.write_bytes(b"\x80")
        doc = Document.load(self.file)
        with self.assertRaises(UnicodeEncodeError):
            doc.save(self.file, "漢字")
        self.assertEqual(doc.text, "€")
        self.assertEqual(self.file.read_bytes(), b"\x80")
        doc.encoding = "utf-8"
        doc.save(self.file, "漢字")
        self.assertEqual(Document.load(self.file).text, "漢字")

    def test_non_text_and_missing(self):
        with self.assertRaises(OSError):
            Document.load(self.folder)
        with self.assertRaises(FileNotFoundError):
            Document.load(self.file)
        for data in (b"\x00", b"\x89PNG\r\n\x1a\n", b"\x81", b"\xff\xfe\x00", b"\xef\xbb\xbf\xff"):
            self.file.write_bytes(data)
            with self.assertRaises(ValueError):
                Document.load(self.file)
        with self.assertRaises(ValueError):
            Document().save(self.file, "bad\0file", overwrite=True)
        self.assertEqual(self.file.read_bytes(), data)

    def test_external_changes_and_save_as(self):
        self.file.write_bytes(b"v1")
        doc = Document.load(self.file)
        other = self.folder / "other.txt"
        other.write_bytes(b"v2")
        with self.assertRaises(ConflictError):
            doc.save(other, "edit")
        self.assertEqual(doc.path, self.file)
        os.replace(other, self.file)
        with self.assertRaises(ConflictError):
            doc.save(self.file, "edit")
        self.assertEqual(self.file.read_bytes(), b"v2")
        doc.save(self.file, "edit", overwrite=True)
        self.file.unlink()
        with self.assertRaises(ConflictError):
            doc.save(self.file, "second edit")
        doc.save(other, "second edit")
        self.assertEqual(doc.path, other)
        self.assertEqual(other.read_bytes(), b"second edit")

    def test_failed_write_and_races(self):
        self.file.write_bytes(b"original")
        doc = Document.load(self.file)
        with patch("os.replace", side_effect=OSError("disk error")), self.assertRaises(OSError):
            doc.save(self.file, "unsaved")
        self.assertEqual(self.file.read_bytes(), b"original")
        with patch("os.fsync", side_effect=lambda fd: self.file.write_bytes(b"external change")):
            with self.assertRaises(ConflictError):
                doc.save(self.file, "unsaved")
        self.assertEqual(self.file.read_bytes(), b"external change")
        self.assertEqual(doc.text, "original")
        self.assertEqual(list(self.folder.iterdir()), [self.file])

    def test_hard_links(self):
        self.file.write_bytes(b"linked")
        os.link(self.file, self.folder / "link.txt")
        with self.assertRaises(OSError):
            Document.load(self.file).save(self.file, "edited", overwrite=True)
        self.assertEqual(self.file.read_bytes(), b"linked")
        self.assertEqual(self.file.stat().st_nlink, 2)

    def test_symlink(self):
        self.file.write_bytes(b"source")
        link = self.folder / "symbolic.txt"
        try:
            link.symlink_to(self.file)
        except OSError as exc:
            self.skipTest(str(exc))
        doc = Document.load(link)
        doc.save(link, "edit")
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.file.read_bytes(), b"edit")
        self.file.unlink()
        with self.assertRaises(OSError):
            doc.save(link, "text", overwrite=True)
        self.assertTrue(link.is_symlink())

    def test_permissions(self):
        self.file.write_bytes(b"source")
        doc = Document.load(self.file)
        if os.name == "posix":
            self.file.chmod(0o640)
            doc.save(self.file, "new", overwrite=True)
            self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o640)
        self.file.chmod(stat.S_IREAD)
        try:
            with self.assertRaises(PermissionError):
                doc.save(self.file, "blocked", overwrite=True)
        finally:
            self.file.chmod(stat.S_IWRITE | stat.S_IREAD)


if __name__ == "__main__":
    main(verbosity=2)
