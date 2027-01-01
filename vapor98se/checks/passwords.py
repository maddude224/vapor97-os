"""All lock, password and idle commands are mocked. Never alter a live session."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import passwords as p


class Passwords(unittest.TestCase):
    def setUp(self):
        self.spawn = self.enterContext(patch.object(p.bar_system, "spawn"))
        self.query = self.enterContext(patch.object(p.bar_system, "query", side_effect=self.fake))
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.config = Path(folder) / "shell.json"
        self.enterContext(patch.object(p.bar_system, "SHELL", self.config))
        self.data = {"idle": {"lock": 305, "screensaver": 150}, "dock": {"visibility": "hidden"}}
        self.config.write_text(json.dumps(self.data))
        self.writes = []
        self.w = object.__new__(p.Passwords)
        self.w.win = Mock()
        self.w.tab, self.w.focused = 1, "minutes"
        self.w.entry, self.w.note = None, ()
        self.w.load()

    def fake(self, *args):
        data = json.loads(self.config.read_text())
        if args == ("omarchy-shell", "idle", "status"):
            return json.dumps(dict(data["idle"], enabled=True, stayAwake=True))
        cmd, flag, script, name, old, new = args
        self.assertEqual((cmd, flag, name), ("bash", "-c", "memphis"))
        self.assertIn(".idle.lock = $delay", script)
        self.assertNotIn("screensaver", script)
        self.assertEqual(data["idle"]["lock"], int(old))
        self.writes.append(int(new))
        data["idle"]["lock"] = int(new)
        self.config.write_text(json.dumps(data))
        return ""

    def test_unmodified(self):
        self.assertEqual(self.w.parts, {"minutes": 5, "seconds": 5})
        self.assertTrue(self.w.disabled("apply"))
        self.w.action("ok")
        self.w.win.close.assert_called_once()
        self.assertEqual(self.writes, [])
        self.spawn.assert_not_called()

    def test_cancel(self):
        self.w.action("minutes.Up")
        self.w.action("seconds.Down")
        self.assertEqual(self.w.delay(), 364)
        self.w.action("cancel")
        self.assertEqual(self.writes, [])
        self.w.win.close.assert_called_once()

    def test_apply(self):
        self.w.edit("1")
        self.w.edit("2")
        self.assertFalse(self.w.disabled("apply"))
        self.w.action("apply")
        self.w.win.close.assert_not_called()
        self.assertTrue(self.w.disabled("apply"))
        self.w.action("ok")
        self.assertEqual(self.writes, [725])
        self.data["idle"]["lock"] = 725
        self.assertEqual(json.loads(self.config.read_text()), self.data)

    def test_old_timer_changed(self):
        self.w.action("minutes.Up")
        self.data["idle"]["lock"] = 60
        self.config.write_text(json.dumps(self.data))
        self.w.action("ok")
        self.assertTrue(self.w.note)
        self.w.win.close.assert_not_called()
        self.assertEqual(self.writes, [])

    def test_no_disable(self):
        for invalid in (False, -1, 0, 1.5, p.LIMIT + 1, "60"):
            with self.assertRaises(ValueError):
                p.save(305, invalid)
        self.w.edit("0")
        self.w.action("seconds")
        self.w.edit("0")
        self.w.action("apply")
        self.assertTrue(self.w.note)
        self.assertEqual(self.writes, [])

    def test_delegates(self):
        self.w.edit("6")
        self.w.action("lock")
        self.spawn.assert_called_once_with(["omarchy-system-lock"])
        self.spawn.reset_mock()
        self.w.action("tab0")
        self.w.action("change")
        self.spawn.assert_called_once_with(["xdg-terminal-exec", "-e", "/usr/bin/passwd"])
        self.assertEqual(self.writes, [])

    def test_unavailable(self):
        self.query.side_effect = OSError
        self.w.load()
        self.assertTrue(self.w.disabled("apply"))
        self.assertTrue(self.w.disabled("minutes.Up"))
        self.assertFalse(self.w.disabled("lock"))
        self.w.action("ok")
        self.assertEqual(self.writes, [])


if __name__ == "__main__":
    unittest.main()
