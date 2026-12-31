"""Vapor98 SE integration with the running Omarchy shell and Hyprland."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import sys
import threading
import time


HOME = Path.home()
HERE = Path(__file__).resolve().parent
STATE = HOME / ".local/state/vapor98se"
ACTIVE = HOME / ".local/state/omarchy/current/theme.name"
BAR_OFF = HOME / ".local/state/omarchy/toggles/bar-off"
BAR_MARK = STATE / "bar.hidden-by-memphis"
DOCK_MARK = STATE / "dock.before-memphis"
SHELL = HOME / ".config/omarchy/shell.json"
os.environ.setdefault("OMARCHY_PATH", "/usr/share/omarchy")
os.environ["PATH"] = os.environ["OMARCHY_PATH"] + "/bin:" + os.environ.get("PATH", os.defpath)
SINK = "@DEFAULT_AUDIO_SINK@"


def query(*argv):
    return subprocess.check_output(argv, timeout=5, text=True, errors="replace").strip()


def hypr(name):
    return json.loads(query("hyprctl", "-j", name))


def enabled():
    return ACTIVE.is_file() and ACTIVE.read_text().strip() == "vapor98se"


def dock_visibility(value):
    # Merge just this preference into the current config, including intervening
    # user edits. An implicit default should stay implicit on theme exit.
    query("bash", "-c", """
        set -eu
        source omarchy-shell-config
        commit 'if $v == "implicit" then del(.dock.visibility)
                elif $v == "absent" then del(.dock.visibility) | if .dock=={} then del(.dock) else . end
                else .dock.visibility = $v end' --arg v "$1"
    """, "memphis", value)


def take_over():
    """Called only once the new layer has delivered its first frame."""
    if not enabled():
        return
    if not BAR_OFF.exists():
        BAR_MARK.touch(mode=0o600)
        query("omarchy-toggle-bar", "on")
    # The Omarchy dock also handles native minimize. Let it retract at the
    # edge rather than disabling its plugin or closing its applications.
    if shutil.which("omarchy-dock") and SHELL.is_file() and enabled():
        visibility = query("omarchy-dock", "visibility")
        if visibility in {"always", "first-app"}:
            config = json.loads(SHELL.read_text())
            original = config.get("dock",{}).get("visibility")
            DOCK_MARK.write_text(original or ("implicit" if "dock" in config else "absent"))
            dock_visibility("hidden")


def restore():
    """ExecStopPost also runs after a failed start and on compositor exit."""
    if BAR_MARK.is_file():
        if BAR_OFF.is_file():
            query("omarchy-toggle-bar", "off")
        BAR_MARK.unlink(missing_ok=True)
    if DOCK_MARK.is_file():
        old = DOCK_MARK.read_text().strip()
        if old in {"always", "first-app", "implicit", "absent"} and query("omarchy-dock", "visibility") == "hidden":
            dock_visibility(old)
        DOCK_MARK.unlink(missing_ok=True)


def watch(refresh):
    """Subscribe to the public Hyprland event stream. Never poll titles on idle."""
    path = Path(os.environ["XDG_RUNTIME_DIR"]) / "hypr" / os.environ["HYPRLAND_INSTANCE_SIGNATURE"] / ".socket2.sock"
    def run():
        while True:
            try:
                with socket.socket(socket.AF_UNIX) as sock:
                    sock.connect(str(path))
                    refresh()
                    with sock.makefile("rb") as packets:
                        for event in packets:
                            if event.startswith((b"activewindow", b"openwindow", b"closewindow",
                                                 b"movewindow", b"windowtitle", b"workspace",
                                                 b"focusedmon", b"changefloating", b"fullscreen",
                                                 b"configreload", b"pin", b"activegroup")):
                                refresh()
            except OSError:
                refresh()
            time.sleep(2)
    threading.Thread(target=run, daemon=True, name="window-events").start()


def regular(window):
    workspace = window["workspace"]
    return (window.get("mapped") and not window.get("hidden")
            and ((workspace.get("id") or 0) > 0 or workspace["name"] == "special:minimized")
            and re.fullmatch("0x[0-9a-fA-F]+", window["address"]))


def snapshot():
    clients = [w for w in hypr("clients") if regular(w)]
    active = hypr("activewindow").get("address")
    workspace = hypr("activeworkspace").get("id") or 0
    return clients, active, workspace


def volume():
    try:
        status = query("wpctl", "get-volume", SINK)
        return round(float(status.split()[1])*100), "[MUTED]" in status
    except (IndexError, ValueError, OSError, subprocess.SubprocessError):
        return None, True


def set_volume(value):
    if value == "mute":
        return query("wpctl", "set-mute", SINK, "toggle")
    return query("wpctl", "set-volume", "-l", "1.0", SINK, f"{max(0,min(100,int(value)))}%")


def focus_workspace(number):
    if int(number) > 0:
        query("hyprctl", "dispatch", f'hl.dsp.focus({{ workspace = "{int(number)}" }})')


def show_desktop(pair):
    # Use a vacant workspace, preserving tiled order, floating coordinates,
    # minimized clients and maximized states without re-parenting anything.
    current = hypr("activeworkspace")
    here = current.get("id") or 0
    if pair and here == pair[1]:
        focus_workspace(pair[0])
        return None
    if here < 1 or not current["windows"]:
        return None
    used = {w.get("id") for w in hypr("workspaces")}
    free = next(i for i in range(10, 10000) if i not in used)
    focus_workspace(free)
    return here, free


def window_action(address, action):
    if not re.fullmatch("0x[0-9a-fA-F]+", address):
        return
    win = next((w for w in hypr("clients") if w["address"] == address and regular(w)), None)
    if not win:
        return
    target = f'window = "address:{address}"'
    def dispatch(verb, extra=""):
        query("hyprctl", "dispatch", f"hl.dsp.{verb}({{ {extra}{target} }})")
    minimized = win["workspace"]["name"] == "special:minimized"
    if action == "close":
        dispatch("window.close")
        return
    if action == "minimize" and not minimized:
        if query("omarchy-dock", "visibility") != "off":
            query("omarchy-hyprland-window-minimize", address)
        else:
            dispatch("window.move", 'workspace = "special:minimized", follow = false, ')
        return
    if minimized:
        tags = win.get("tags", [])
        ws = next((int(t.rsplit("-",1)[1]) for t in tags if re.fullmatch("omarchy-minimized-from-[0-9]+",t)), None)
        ws = ws or max(1, hypr("activeworkspace").get("id") or 0)
        dispatch("window.move", f'workspace = "{ws}", follow = true, ')
    dispatch("focus")
    if win.get("floating"):
        dispatch("window.alter_zorder", 'mode = "top", ')
    if action == "maximize":
        dispatch("window.fullscreen", 'mode = "maximized", action = "toggle", ')


def spawn(argv):
    # A launched app needs its own lifetime, independent of the theme.
    if not argv or not shutil.which(argv[0]):
        raise ValueError("Cannot find the requested application.")
    env = os.environ.copy()
    for key in ("GTK_THEME", "GDK_BACKEND", "GSK_RENDERER", "GDK_SCALE", "LD_PRELOAD"):
        env.pop(key,None)
    # Some launchers call setsid and then exit before the child opens a window.
    subprocess.Popen(["systemd-run", "--user", "--quiet", "--collect", "--property=ExitType=cgroup", "--", *argv],
                     cwd=HOME, env=env, start_new_session=True)


def launch(action):
    if action.startswith("app:"):
        return spawn(["gtk-launch", action[4:]])
    if action in ("downloads", "pictures", "documents"):
        folder = Path(query("xdg-user-dir", "DOWNLOAD" if action=="downloads" else action.upper()))
        return spawn(["xdg-open", str(folder if folder.is_dir() else HOME)])
    if action == "mail":
        handler = query("xdg-mime", "query", "default", "x-scheme-handler/mailto")
        if handler:
            return spawn(["gtk-launch", handler])
        if shutil.which("omarchy-webapp-handler-hey"):
            return spawn(["omarchy-webapp-handler-hey"])
        return spawn(["xdg-open","mailto:"])
    if action == "panels":
        return query("systemctl","--user","kill","--kill-whom=main","--signal=USR1","vapor98se-widgets.service")
    commands = {
        "web": ["omarchy-launch-browser"], "notes": ["omarchy-launch-editor"],
        "home": ["omarchy-launch-files"], "terminal": ["foot"],
        "apps": ["omarchy-shell", "omarchy.dock", "apps"],
        "find": ["omarchy-menu","summon","root"],
        "help": ["omarchy-launch-manual"],
        "display": [sys.executable, "-B", str(HERE / "display.py")],
        "music": [sys.executable, "-B", str(HERE / "picker.py")],
        "network": ["omarchy-shell","shell","toggle","omarchy.network","{}"],
        "sound": ["omarchy-shell","shell","toggle","omarchy.audio","{}"],
        "logout": ["omarchy-menu", "summon", "system"],
        "power": ["omarchy-menu", "summon", "system"],
        "lock": ["omarchy-system-lock"],
    }
    spawn(commands[action])


def run_line(text):
    text = text.strip()
    shortcuts = {"cmd":"terminal", "cmd.exe":"terminal", "explorer":"home", "notepad":"notes",
                 "control":"panels", "desk.cpl":"display", "sndvol32":"sound"}
    if text.lower() in shortcuts:
        return launch(shortcuts[text.lower()])
    path = HOME / Path(text).expanduser()
    if text.startswith(("https://", "http://")):
        return spawn(["xdg-open", text])
    if text and len(text) < 256 and path.exists():
        return spawn(["xdg-open", str(path)])
    return spawn(shlex.split(text))


if __name__ == "__main__" and sys.argv[1:] == ["--restore"]:
    restore()
