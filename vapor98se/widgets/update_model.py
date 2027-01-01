"""Read-only Omarchy Update queries. Interactive commands are returned as argv only."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile

CHANNELS = ("stable", "rc", "edge", "dev")
PACKAGED = "/usr/share/omarchy"
ROOT = os.environ.get("OMARCHY_PATH", "").rstrip("/") or PACKAGED
CLI = PACKAGED + "/bin/omarchy"
CHECKUPDATES = "/usr/bin/checkupdates"
PACMAN_LOG = Path("/var/log/pacman.log")
REBOOT = Path.home() / ".local/state/omarchy/reboot-required"
HISTORY_LIMIT = 150
_PACKAGE = r"[A-Za-z0-9_+@][A-Za-z0-9@._+-]*"
_VERSION = r"[A-Za-z0-9._+@:~-]+"
_TRANSACTION = re.compile(
    rf"\[(\d{{4}}-\d{{2}}-\d{{2}})[T ]\d{{2}}:\d{{2}}[0-9:+-]*\] "
    rf"\[ALPM\] (?:installed|upgraded|downgraded) ({_PACKAGE}) "
    rf"\((?:{_VERSION} -> )?({_VERSION})\)"
)
_UPDATE = re.compile(rf"({_PACKAGE})\s+({_VERSION})\s+->\s+({_VERSION})(\s+\[ignored\])?")
_DEV = re.compile(r"omarchy-dev-checkout [1-9][0-9]* new commits? on [A-Za-z0-9._/@+-]+")
_COLORS = re.compile(r"\033\[[0-9;]*m")


@dataclass(frozen=True)
class Status:
    version: str
    channel: str
    history: list[tuple[str, str, str]]
    reboot: bool


def command(target=None):
    """For a separate user-confirmed interactive terminal. Never used by check()."""
    if target is None:
        return [CLI, "update"]
    if type(target) is not str or target not in CHANNELS:
        raise ValueError("Choose a valid Omarchy channel.")
    return [CLI, "channel", "set", target]


def _query(*argv, timeout=4, db=None):
    path = PACKAGED + "/bin:/usr/bin"
    if ROOT != PACKAGED:
        path = ROOT + "/bin:" + path
    env = dict(os.environ, PATH=path, OMARCHY_PATH=ROOT,
               LC_ALL="C", NO_COLOR="1", GIT_TERMINAL_PROMPT="0")
    if db is not None:
        env["CHECKUPDATES_DB"] = str(db)
    name = argv[0].rsplit("/", 1)[-1]
    try:
        with subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, encoding="utf-8",
                              errors="replace", start_new_session=True) as process:
            try:
                output, error = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                # Do not leave a helper's pacman or git child using the temporary DB.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                raise RuntimeError(f"{name} timed out. Try again later.") from exc
            if error and argv[0].endswith("-update-available"):
                # A dev fetch can fail alongside a successful package query.
                # Do not expose remote URLs or authentication messages.
                if re.search(r"\b(error|fatal|failed):", error, re.IGNORECASE):
                    raise RuntimeError("Could not check the Omarchy development channel.")
            return process.returncode, _COLORS.sub("", output).strip()
    except OSError as exc:
        raise RuntimeError(f"Could not run {name}.") from exc


def _local(tool):
    try:
        code, value = _query(CLI + "-" + tool)
    except RuntimeError:
        return "unknown"
    return value if code == 0 and value and value.isprintable() and len(value) <= 128 else "unknown"


def _channel():
    channel = _local("channel-current").lower()
    return channel if channel in CHANNELS else "unknown"


def _history():
    # A long-lived system can have years of ALPM logs. Read only the recent tail.
    try:
        with PACMAN_LOG.open("rb") as log:
            offset = max(0, log.seek(0, os.SEEK_END) - 2*1024*1024)
            log.seek(offset)
            if offset:
                log.readline()
            lines = log.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []
    history = []
    for line in reversed(lines):
        match = _TRANSACTION.fullmatch(line)
        if match:
            history.append(match.groups())
            if len(history) == HISTORY_LIMIT:
                break
    return history


def status():
    return Status(_local("version"), _channel(), _history(), REBOOT.is_file())


def _packages(output):
    result = []
    for line in output.splitlines():
        match = _UPDATE.fullmatch(line.strip())
        if match:
            name, old, new, ignored = match.groups()
            result.append(f"{name} {old} -> {new}" + (" [ignored]" if ignored else ""))
    return result


def _development(db):
    code, value = _query(CLI + "-update-available", timeout=25, db=db)
    if code == 1 and value.lower().rstrip(".") == "omarchy is up to date":
        return []
    if code == 0 and value:
        items = [line for line in value.splitlines() if _DEV.fullmatch(line)] + _packages(value)
        if items:
            return items
    raise RuntimeError("Could not check the Omarchy development channel.")


def check():
    """Query repository packages in an isolated checkupdates DB, never the live DB."""
    channel = _channel()
    if channel == "unknown":
        raise RuntimeError("Could not determine the Omarchy update channel.")
    try:
        with tempfile.TemporaryDirectory(prefix="vapor97-update-") as temp:
            db = Path(temp) / "db"
            # Ordinary releases are themselves packages. Calling both tools
            # would retrieve the same repository databases twice.
            pending = _development(db) if channel == "dev" or ROOT != PACKAGED else []
            code, value = _query(CHECKUPDATES, "--nocolor", timeout=60, db=db)
    except OSError as exc:
        raise RuntimeError("Could not prepare the temporary update database.") from exc
    if code == 2:
        return pending
    packages = _packages(value)
    if code != 0 or not packages:
        raise RuntimeError("Could not check for package updates. Check your connection and try again.")
    packages.sort(key=lambda line: not line.startswith("omarchy "))
    return list(dict.fromkeys(pending + packages))
