"""Daily read-only package checks and the shared Memphis Update tray state."""
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
import fcntl
import json
import sys
import time

import update_model as model

STATE = Path.home()/".local/state/vapor98se"
CACHE = STATE/"update-check.json"
LOCAL = Path("/var/lib/pacman/local")
DB_LOCK = LOCAL.parent/"db.lck"
DAY = 24*60*60
RETRY = 60*60


def installed():
    try:
        return LOCAL.stat().st_mtime_ns
    except OSError:
        return 0


def stamp():
    try:
        info = CACHE.stat()
        return info.st_ino, info.st_mtime_ns
    except OSError:
        return None


@dataclass(frozen=True)
class Report:
    checked: int = 0
    failed: int = 0
    database: int = 0
    channel: str = ""
    rows: tuple = ()
    notify: bool = False

    def due(self, now, db):
        if self.failed and 0 <= now-self.failed < RETRY:
            return False
        return not self.checked or not 0 <= now-self.checked < DAY or db != self.database

    def current(self):
        return self.checked and self.database == installed()

    def success(self, rows, channel, db, now):
        # Clearing some packages does not warrant another balloon. A newer
        # version of the same package does, even if the count stays the same.
        changed = channel != self.channel or bool(set(rows).difference(self.rows))
        return Report(now, 0, db, channel, tuple(rows), bool(rows) and (self.notify or changed))


def load():
    try:
        if CACHE.stat().st_size > 4*1024*1024:
            return Report()
        data = json.loads(CACHE.read_text(encoding="utf-8"))
        if (isinstance(data, dict) and data.get("channel") in ("", *model.CHANNELS)
                and all(type(data.get(k)) is int and 0 <= data[k] < 2**63
                        for k in ("checked", "failed", "database"))
                and data["checked"] < 253402300800 and type(data.get("notify")) is bool
                and isinstance(data.get("rows"), list)
                and all(isinstance(row, str) and row.isprintable() and 0 < len(row) < 2048
                        for row in data["rows"])):
            return Report(**{**data, "rows": tuple(data["rows"])})
    except (ValueError, OSError, TypeError):
        pass
    return Report()


def save(report):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=STATE, delete=False, encoding="utf-8") as out:
        tmp = Path(out.name)
        try:
            json.dump(asdict(report), out)
            out.close()
            tmp.replace(CACHE)
        finally:
            tmp.unlink(missing_ok=True)


def acknowledge(report):
    """Acknowledge just the displayed result, never a newer scan."""
    if not report.notify:
        return
    with (STATE/"update-state.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if load() == report:
            save(replace(report, notify=False))


def scan(manual=False):
    """Serialize applet and scheduled checks, keeping all installs user-initiated."""
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE/"update-scan.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if manual:
                raise RuntimeError("Another check is running. Try again in a moment.")
            return
        db = installed()
        if not manual and not load().due(int(time.time()), db):
            return
        try:
            if DB_LOCK.exists():
                raise RuntimeError("The package manager is busy. Please try again later.")
            channel = model._channel()
            rows = model.check()
            if db != installed() or DB_LOCK.exists() or channel != model._channel():
                raise RuntimeError("The installed packages changed during the check. Try again.")
        except (OSError, RuntimeError, ValueError):
            with (STATE/"update-state.lock").open("a") as state:
                fcntl.flock(state, fcntl.LOCK_EX)
                save(replace(load(), failed=int(time.time())))
            raise
        with (STATE/"update-state.lock").open("a") as state:
            fcntl.flock(state, fcntl.LOCK_EX)
            save(load().success(rows, channel, db, int(time.time())))
        return rows


if __name__ == "__main__":
    try:
        scan()
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Memphis Update: {error}", file=sys.stderr)
        sys.exit(1)
