"""Power actions for the Memphis confirmation dialog. No persistent login changes."""
import json
import os
from pathlib import Path
import subprocess
import time

LOGIN = "org.freedesktop.login1"
OBJECT = "/org/freedesktop/login1"
VT = Path("/sys/class/tty/tty0/active")
ACTIONS = {"standby":"Suspend", "shutdown":"PowerOff", "restart":"Reboot"}


def _run(*args):
    return subprocess.run(args, check=True, text=True, capture_output=True,
                          timeout=10).stdout.strip()


def _call(path,interface,method,signature,value):
    _run("busctl","--system","--allow-interactive-authorization=no","call",
         LOGIN,path,LOGIN+"."+interface,method,signature,str(value))


def _switch(number):
    _call(OBJECT+"/seat/seat0","Seat","SwitchTo","u",number)


def _status(*args):
    return dict(row.split("=",1) for row in _run(*args).splitlines() if "=" in row)


def _getty(number):
    """Return True only for a real agetty login prompt on the requested VT."""
    unit = f"getty@tty{number}.service"
    info = _status("systemctl","show",unit,"-p","MainPID,ActiveState,TTYPath")
    pid = info.get("MainPID","")
    if info.get("ActiveState")!="active" or info.get("TTYPath")!=f"/dev/tty{number}":
        return False
    if not pid.isdigit() or pid=="0":
        return False
    try:
        return Path("/proc",pid,"comm").read_text().strip()=="agetty"
    except OSError:
        return False


def _free_vt(origin):
    sessions = json.loads(_run("loginctl","list-sessions","--json=short"))
    busy = {item.get("tty") for item in sessions}
    for n in (3,4,5,6,2):
        if n!=origin and f"tty{n}" not in busy and Path(f"/dev/tty{n}").is_char_device():
            state = _run("systemctl","show",f"getty@tty{n}.service","-p","ActiveState","--value")
            if state=="inactive" or _getty(n):
                return n
    raise RuntimeError("No unused text console is available.")


def _console():
    """Activate a spare local VT before ending just this user's UWSM session."""
    session = os.environ.get("XDG_SESSION_ID","")
    if not session.isalnum():
        raise RuntimeError("The local desktop session could not be identified.")
    info = _status("loginctl","show-session",session,"-p","User","-p","Active",
                   "-p","Type","-p","Seat","-p","VTNr")
    origin = int(info.get("VTNr") or 0)
    if (info.get("User")!=str(os.getuid()) or info.get("Active")!="yes" or
            info.get("Type")!="wayland" or info.get("Seat")!="seat0" or
            origin<1 or VT.read_text().strip()!=f"tty{origin}"):
        raise RuntimeError("Switch to the active local Hyprland desktop first.")
    _run("uwsm","check","is-active")
    target = _free_vt(origin)
    _switch(target)
    try:
        # logind starts the on-demand getty asynchronously. Never leave a user
        # looking at an uninitialized console with their compositor gone.
        deadline = time.monotonic()+4
        while time.monotonic()<deadline:
            if VT.read_text().strip()==f"tty{target}" and _getty(target):
                break
            time.sleep(.1)
        else:
            raise RuntimeError("The text console did not start. The desktop was kept open.")
        if VT.read_text().strip()!=f"tty{target}":
            raise RuntimeError("Console switch cancelled.")
        _run("uwsm","stop")
    except Exception:
        if VT.read_text().strip()==f"tty{target}":
            _switch(origin)
        raise


def perform(choice):
    """Return an error for the dialog, or an empty string after confirmation."""
    try:
        if choice=="console":
            _console()
        elif choice=="logout":
            _run("uwsm","check","is-active")
            _run("uwsm","stop")
        elif choice in ACTIONS:
            # logind honors system inhibitors and Omarchy's normal suspend hooks.
            _call(OBJECT,"Manager",ACTIONS[choice],"b","false")
        else:
            raise RuntimeError("Unknown power option.")
    except subprocess.CalledProcessError as exc:
        return (exc.stderr or "").strip() or f"{exc.cmd[0]} declined the request."
    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:
        return str(exc)
    return ""
