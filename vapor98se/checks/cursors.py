"""Check the shipped native Xcursor theme without changing the active pointer."""

from ctypes import CDLL, c_char_p, c_int, c_void_p
from ctypes.util import find_library
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cursors"))
import memphis

THEME = ROOT / "cursors" / "Memphis97"
FRAMES = THEME / "cursors"
HOTSPOTS = (
    (0, 0), (5, 7), (0, 0), (16, 16), (15, 16), (15, 16), (4, 5), (15, 15),
    (15, 16), (16, 16), (16, 16), (16, 16), (15, 16), (15, 6), (4, 0),
)


class Cursors(unittest.TestCase):
    def test_native_images(self):
        self.assertIn("Name=Memphis97", (THEME / "index.theme").read_text())
        for role, hotspot in zip(memphis.ROLES, HOTSPOTS, strict=True):
            with self.subTest(role=role):
                data = (FRAMES / role).read_bytes()
                self.assertEqual(struct.unpack("<4s15I", data[:64]), (
                    b"Xcur", 16, 0x10000, 1, 0xfffd0002, 32, 28,
                    36, 0xfffd0002, 32, 1, 32, 32, *hotspot, 0,
                ))
                self.assertEqual(set(struct.unpack("<1024I", data[64:])),
                                 {0, 0xff000000, 0xffffffff})
                self.assertEqual(memphis._frame(role), data[64:])
                x, y, w, h = memphis.bounds(role)
                self.assertIn(hotspot[0], range(x, x + w))
                self.assertIn(hotspot[1], range(y, y + h))
        self.assertEqual(memphis.bounds("left_ptr"), (0, 0, 11, 19))
        self.assertEqual(memphis._frame("left_ptr")[:8], struct.pack("<II", 0xff000000, 0))

    def test_aliases(self):
        roles = {(FRAMES / name).read_bytes(): name for name in memphis.ROLES}
        self.assertEqual(len(roles), len(memphis.ROLES))
        for path in FRAMES.iterdir():
            self.assertFalse(path.is_symlink(), path)
            self.assertLessEqual(len("vapor98se/" + path.relative_to(ROOT).as_posix()), 100)
            self.assertIn(path.read_bytes(), roles, path)
        for role, aliases in {
            "left_ptr": "arrow default context-menu",
            "wait": "watch",
            "progress": "left_ptr_watch",
            "pointer": "hand1 hand2 pointing_hand",
            "move": "fleur dnd-move all-scroll",
            "text": "xterm ibeam",
            "not-allowed": "dnd-none no-drop forbidden",
            "nwse-resize": "nw-resize se-resize top_left_corner bottom_right_corner",
            "nesw-resize": "ne-resize sw-resize top_right_corner bottom_left_corner",
            "ns-resize": "n-resize s-resize row-resize top_side bottom_side",
            "ew-resize": "e-resize w-resize col-resize left_side right_side",
        }.items():
            for name in aliases.split():
                self.assertEqual(roles[(FRAMES / name).read_bytes()], role, name)

    def test_libxcursor(self):
        library = find_library("Xcursor")
        if not library:
            self.skipTest("libXcursor unavailable on this host")
        lib = CDLL(library)
        lib.XcursorFilenameLoadImage.argtypes = [c_char_p, c_int]
        lib.XcursorFilenameLoadImage.restype = c_void_p
        lib.XcursorImageDestroy.argtypes = [c_void_p]
        lib.XcursorImageDestroy.restype = None
        for role in memphis.ROLES:
            image = lib.XcursorFilenameLoadImage(bytes(FRAMES / role), 32)
            self.assertTrue(image, role)
            lib.XcursorImageDestroy(image)


if __name__ == "__main__":
    unittest.main()
