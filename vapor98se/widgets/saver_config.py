"""Screen Saver preferences and user-session integration for Vapor98 SE."""
from dataclasses import asdict, dataclass
from pathlib import Path
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
HOME = Path.home()
STATE = HOME / ".local/state/vapor98se"
OMARCHY = HOME / ".local/state/omarchy"
CONFIG = HOME / ".config/vapor98se/saver.json"
OFF = OMARCHY / "toggles/screensaver-off"
CLAIM = STATE / "saver-owned-toggle"
UNIT = "vapor98se-saver.service"
SAVERS = ("(None)", "Starfield Simulation", "Omarchy")


@dataclass(frozen=True)
class Preferences:
    mode: int = 1
    wait: int = 2
    protect: bool = False
    speed: int = 5
    stars: int = 100
    power: int = 0

    def checked(self):
        for name, lo, hi in (("mode",0,2),("wait",1,99),("speed",0,10),("stars",10,200),("power",0,1440)):
            value = getattr(self, name)
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError("Invalid screen saver setting " + name)
        if type(self.protect) is not bool:
            raise ValueError("Invalid screen saver protection setting")
        return self


def load():
    if not CONFIG.exists():
        return Preferences(mode=0 if OFF.exists() and not CLAIM.exists() else 1)
    return Preferences(**json.loads(CONFIG.read_text())).checked()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        json.dump(data, out)
        out.write("\n")
    os.replace(out.name, path)


def run(*args, check=True):
    result = subprocess.run(args, capture_output=True, text=True, timeout=8, check=check)
    return result.stdout.strip()


def preview(options):
    env = dict(os.environ, QT_QUICK_BACKEND="software", V97_PREVIEW="1",
               V97_OPTIONS=json.dumps(asdict(options.checked())))
    return subprocess.Popen(["qs", "-p", str(HERE / "Saver.qml")], env=env)


def enable(options):
    # Omarchy's lock service, idle timers and Stay Awake state remain independent.
    run("systemctl", "--user", "stop", UNIT, check=False)
    if options is not None and (options.mode == 1 or options.power):
        run("systemd-run", "--user", "--collect", "--quiet", "--unit=" + UNIT,
            "--property=PartOf=graphical-session.target", "--property=Restart=on-failure",
            "--setenv=QT_QUICK_BACKEND=software",
            "--setenv=V97_OPTIONS=" + json.dumps(asdict(options.checked())),
            "qs", "-p", str(HERE / "Saver.qml"))
        time.sleep(.35)
        if run("systemctl", "--user", "is-active", UNIT, check=False) != "active":
            raise RuntimeError("Screen saver service failed to start.")
    # Only restore the Omarchy toggle when this theme set it.
    if options is not None and options.mode != 2:
        if not OFF.exists():
            run("omarchy-toggle", "screensaver-off", "on")
            CLAIM.touch()
    elif CLAIM.exists():
        if OFF.exists():
            run("omarchy-toggle", "screensaver-off", "off")
        CLAIM.unlink()


def sync(action, options=None):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "saver.lock").open("a") as mutex:
        fcntl.flock(mutex, fcntl.LOCK_EX)
        if action == "off":
            enable(None)
            return
        if (OMARCHY / "current/theme.name").read_text().strip() != "vapor98se":
            raise RuntimeError("Vapor98 SE is not the active theme.")
        previous = load()
        if options is None:
            options = previous
        options.checked()
        try:
            enable(options)
            if action == "apply":
                write(CONFIG, asdict(options))
        except Exception:
            enable(previous if action == "apply" else None)
            raise


def allowed():
    if (OMARCHY / "current/theme.name").read_text().strip() != "vapor98se":
        return False
    idle = json.loads(run("omarchy-shell", "idle", "status"))
    if not idle.get("enabled") or idle.get("stayAwake") or idle.get("appInhibitors"):
        return False
    import lock_skin
    lock_skin.require_unlocked()
    return True


def start():
    if not allowed():
        return
    options = load()
    if options.mode != 1:
        return
    if options.protect:
        # Only the secure Omarchy lock renders password-protected animations.
        request = Path(os.environ["XDG_RUNTIME_DIR"]) / "vapor97-saver.json"
        write(request, dict(asdict(options), issued=int(time.time())))
        run("omarchy-system-lock")
    else:
        print("show")


if __name__ == "__main__":
    action = sys.argv[1]
    if action in ("on","off"):
        sync(action)
    elif action == "start":
        start()
    elif action == "power" and allowed():
        run("hyprctl", "dispatch", 'hl.dsp.dpms({ action = "off" })')
        print("blank")
