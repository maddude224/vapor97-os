"""Offline tests for the automatic Memphis update checker."""
from pathlib import Path
import sys
import tempfile
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"widgets"))
import update_watch as watch


class Daily(TestCase):
    def setUp(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.multiple(watch, STATE=path, CACHE=path/"report.json",
                                        LOCAL=path, DB_LOCK=path/"db.lck"))
        self.time = self.enterContext(patch.object(watch.time, "time", return_value=1800000000))
        self.db = self.enterContext(patch.object(watch, "installed", return_value=44))
        self.enterContext(patch.object(watch.model, "_channel", return_value="stable"))
        self.enterContext(patch.object(watch.model, "command", side_effect=AssertionError))
        self.enterContext(patch.object(watch.model.subprocess, "Popen", side_effect=AssertionError))
        self.check = self.enterContext(patch.object(watch.model, "check", return_value=[
            "omarchy 4.6.2 -> 4.6.3", "pkg 1 -> 2"]))

    def test_catch_up_and_no_repeat(self):
        self.assertTrue(watch.load().due(self.time(), 44))
        watch.scan()
        report = watch.load()
        self.assertTrue(report.notify)
        self.assertEqual(len(report.rows), 2)
        self.assertEqual(watch.CACHE.stat().st_mode & 0o777, 0o600)
        watch.acknowledge(report)
        self.time.return_value += watch.DAY-1
        watch.scan()
        self.assertEqual(self.check.call_count, 1)
        self.time.return_value += 1
        self.check.return_value.reverse()
        watch.scan()
        self.assertEqual(self.check.call_count, 2)
        self.assertFalse(watch.load().notify)
        self.time.return_value += watch.DAY*4
        watch.scan()
        self.assertEqual(self.check.call_count, 3)
        self.assertFalse(watch.load().notify)

    def test_versions_and_stale_ack(self):
        watch.scan()
        first = watch.load()
        watch.acknowledge(first)
        self.check.return_value[1] = "pkg 1 -> 3"
        watch.scan(manual=True)
        watch.acknowledge(first)
        changed = watch.load()
        self.assertTrue(changed.notify)
        watch.acknowledge(changed)
        self.check.return_value.pop()
        watch.scan(manual=True)
        self.assertFalse(watch.load().notify)
        self.check.return_value.clear()
        self.db.return_value += 1
        self.assertFalse(watch.load().current())
        watch.scan()
        self.assertFalse(watch.load().rows)
        self.assertFalse(watch.load().notify)

    def test_failure_preserves_results(self):
        watch.scan()
        original = watch.load()
        self.check.side_effect = RuntimeError("offline")
        self.time.return_value += watch.DAY
        with self.assertRaises(RuntimeError):
            watch.scan()
        self.assertEqual(watch.load().rows, original.rows)
        self.assertEqual(watch.load().checked, original.checked)
        self.time.return_value += watch.RETRY-1
        watch.scan()
        self.assertEqual(self.check.call_count, 2)
        self.check.side_effect = None
        self.time.return_value += 1
        watch.scan()
        self.assertFalse(watch.load().failed)
        self.assertEqual(self.check.call_count, 3)

    def test_lock_and_bad_cache(self):
        watch.CACHE.write_text("not-json")
        self.assertEqual(watch.load(), watch.Report())
        watch.DB_LOCK.touch()
        with self.assertRaisesRegex(RuntimeError, "busy"):
            watch.scan(manual=True)
        self.check.assert_not_called()
        watch.DB_LOCK.unlink()
        with (watch.STATE/"update-scan.lock").open("a") as f:
            watch.fcntl.flock(f, watch.fcntl.LOCK_EX)
            with self.assertRaisesRegex(RuntimeError, "Another check"):
                watch.scan(manual=True)
            watch.scan()
            self.check.assert_not_called()


if __name__ == "__main__":
    main()
