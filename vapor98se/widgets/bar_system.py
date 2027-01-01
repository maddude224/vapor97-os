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
MUSIC_ID = "org.vapor98se.DellMusic"
KEYBOARD_ID = "org.vapor98se.Keyboard"
MOUSE_ID = "org.vapor98se.Mouse"
DISPLAY_ID = "org.vapor98se.Display"
MONITORS_ID = "org.vapor98se.Monitors"
UPDATE_ID = "org.vapor98se.Update"
SYSTEM_ID = "org.vapor98se.System"
BLUETOOTH_ID = "org.vapor98se.Bluetooth"
NETWORK_ID = "org.vapor98se.Network"
NETWORK_SETTINGS_ID = "org.vapor98se.NetworkSettings"
TASKBAR_ID = "org.vapor98se.TaskbarProperties"
NOTEPAD_ID = "org.vapor98se.Notepad"
OLD_MUSIC_ENTRIES = {"g91f-music.desktop", "vapor98-music.desktop"}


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


def watch(refresh, keyboard=None):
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
                            if keyboard and event.startswith((b"activelayout", b"configreload")):
                                keyboard(event.startswith(b"configreload"))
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


def notepad_owners(clients):
    """Notepad runs one process per document. Its modal dialogs share that task."""
    pads = [w for w in clients if w.get("class") == NOTEPAD_ID and w.get("pid")]
    documents = {w["pid"]: w["address"] for w in pads if w["title"].endswith(" - Notepad")}
    return {w["address"]: documents[w["pid"]] for w in pads
            if w["pid"] in documents and w["address"] != documents[w["pid"]]}


def snapshot():
    clients = [w for w in hypr("clients") if regular(w)]
    active = hypr("activewindow").get("address")
    workspace = hypr("activeworkspace").get("id") or 0
    owners = notepad_owners(clients)
    return [w for w in clients if w["address"] not in owners], owners.get(active, active), workspace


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


SLOT = re.compile(r"memphis-slot-([0-9]+)-([012])")


def tile_order(clients, workspace):
    """Center first, then left and right in the SE three-column layout."""
    tiles = [w for w in clients if w["workspace"].get("id") == workspace
             and regular(w) and not w.get("floating")]
    if not 1 <= len(tiles) <= 3 or any(w.get("fullscreen") for w in tiles):
        return []
    if not any(ws["id"] == workspace and ws.get("tiledLayout") == "master"
               for ws in hypr("workspaces")):
        return []
    return [w["address"] for w in sorted(tiles, key=lambda w: (-w["size"][0], w["at"][0]))]


def recall_music(new_window=False):
    recall_applet(MUSIC_ID, new_window)


def recall_applet(app_id, new_window=False):
    """Reactivating the single GTK instance must bring just its window here."""
    try:
        for win in hypr("clients"):
            if (win.get("class") == app_id and win.get("pid") == os.getpid()
                    and regular(win)):
                if new_window and win["workspace"].get("id") != hypr("activeworkspace").get("id"):
                    return
                window_action(win["address"], "focus")
                break
    except (OSError, ValueError, subprocess.SubprocessError):
        # Gtk.Window.present() can still handle activation outside Hyprland.
        pass


def window_action(address, action):
    if not re.fullmatch("0x[0-9a-fA-F]+", address):
        return
    clients = hypr("clients")
    win = next((w for w in clients if w["address"] == address and regular(w)), None)
    if not win:
        return
    if win.get("class") == NOTEPAD_ID:
        # Keep an open modal in front. Closing the task dismisses that dialog
        # first, so a pending save question cannot be bypassed.
        owners = notepad_owners([w for w in clients if regular(w)])
        dialog = min((w for w in clients if owners.get(w["address"]) == address),
                     key=lambda w: w.get("focusHistoryID", 0), default=None)
        if dialog:
            win, address = dialog, dialog["address"]
            if action != "close":
                action = "focus"
    target = f'window = "address:{address}"'
    def dispatch(verb, extra=""):
        query("hyprctl", "dispatch", f"hl.dsp.{verb}({{ {extra}{target} }})")
    minimized = win["workspace"]["name"] == "special:minimized"
    slot = next(filter(None, map(SLOT.fullmatch, win.get("tags", []))), None)
    if action == "close":
        dispatch("window.close")
        return
    if action == "minimize" and not minimized:
        # Keep the position on the client, so the title bar and taskbar
        # can restore one another's windows without persistent state files.
        if slot:
            dispatch("window.tag", f'tag = "-{slot[0]}", ')
        workspace = win["workspace"]["id"]
        order = tile_order(clients, workspace)
        if address in order:
            dispatch("window.tag", f'tag = "+memphis-slot-{workspace}-{order.index(address)}", ')
        if query("omarchy-dock", "visibility") != "off":
            query("omarchy-hyprland-window-minimize", address)
        else:
            dispatch("window.move", 'workspace = "special:minimized", follow = false, ')
        return
    if action == "focus" and win.get("class") in (MUSIC_ID, KEYBOARD_ID, MOUSE_ID, DISPLAY_ID, TASKBAR_ID,
            NETWORK_ID, NETWORK_SETTINGS_ID, SYSTEM_ID, BLUETOOTH_ID, MONITORS_ID, UPDATE_ID,
            "org.vapor98se.Panels",
            "org.vapor98se.Find", "org.vapor98se.Drives", "org.vapor98se.Passwords"):
        # Bring the existing floating applet here even when it was minimized.
        here = hypr("activeworkspace").get("id") or 0
        if here > 0 and here != win["workspace"].get("id"):
            dispatch("window.move", f'workspace = "{int(here)}", follow = false, ')
            minimized = False
    if minimized:
        tags = win.get("tags", [])
        ws = next((int(t.rsplit("-",1)[1]) for t in tags if re.fullmatch("omarchy-minimized-from-[0-9]+",t)), None)
        ws = int(slot[1]) if slot else ws or max(1, hypr("activeworkspace").get("id") or 0)
        dispatch("window.move", f'workspace = "{ws}", follow = true, ')
        if slot:
            dispatch("window.tag", f'tag = "-{slot[0]}", ')
            order = tile_order(hypr("clients"), ws)
            if address in order:
                # A returning client may have been appended as a helper.
                # Reinsert it without reversing the other two windows.
                i, dest = order.index(address), min(int(slot[2]), len(order)-1)
                while i != dest:
                    i += 1 if i < dest else -1
                    dispatch("window.swap", f'target = "address:{order[i]}", ')
    dispatch("focus")
    if win.get("floating"):
        dispatch("window.alter_zorder", 'mode = "top", ')
    if action == "restore" and not minimized and win.get("fullscreen"):
        mode = "maximized" if win["fullscreen"] == 1 else "fullscreen"
        dispatch("window.fullscreen", f'mode = "{mode}", action = "toggle", ')
    elif action == "maximize" and not win.get("fullscreen"):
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


def explorer(path="computer:///"):
    return spawn([sys.executable, "-B", str(HERE / "explorer.py"), str(path)])


def notepad(*files):
    return spawn([sys.executable, "-B", str(HERE / "notepad.py"), "--", *files])


def launch(action):
    if action.startswith("recent:"):
        path = Path(action[7:])
        if not path.is_absolute() or not path.exists():
            raise ValueError("The document is no longer available.")
        return explorer(str(path)) if path.is_dir() else spawn(["xdg-open", str(path)])
    if action in ("home", "trash"):
        return explorer("trash:///" if action == "trash" else "computer:///")
    if action == "notes":
        return notepad()
    if action.startswith("app:"):
        return spawn(["gtk-launch", action[4:]])
    if action in ("downloads", "pictures", "documents"):
        folder = Path(query("xdg-user-dir", "DOWNLOAD" if action=="downloads" else action.upper()))
        return explorer(folder if folder.is_absolute() and folder.is_dir() else HOME)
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
        "update": [sys.executable, "-B", str(HERE / "updater.py")],
        "update-check": [sys.executable, "-B", str(HERE / "updater.py"), "--check"],
        "web": ["omarchy-launch-browser"],
        "terminal": [sys.executable, "-B", str(HERE / "prompt.py")],
        "apps": ["omarchy-shell", "omarchy.dock", "apps"],
        "find": [sys.executable,"-B",str(HERE / "system_find.py")],
        "system-properties": [sys.executable,"-B",str(HERE / "system_properties.py")],
        "bluetooth": [sys.executable,"-B",str(HERE / "bluetooth.py")],
        "bluetooth-add": [sys.executable,"-B",str(HERE / "bluetooth.py"),"--add"],
        "bluetooth-adapter": [sys.executable,"-B",str(HERE / "bluetooth.py"),"--adapter"],
        "bluetooth-on": [sys.executable,"-B",str(HERE / "bluetooth.py"),"--on"],
        "bluetooth-off": [sys.executable,"-B",str(HERE / "bluetooth.py"),"--off"],
        "passwords": [sys.executable,"-B",str(HERE / "passwords.py")],
        "map-drive": [sys.executable,"-B",str(HERE / "system_drives.py"),"map"],
        "disconnect-drive": [sys.executable,"-B",str(HERE / "system_drives.py"),"disconnect"],
        "help": ["omarchy-launch-manual"],
        "display": [sys.executable, "-B", str(HERE / "display.py")],
        "display-settings": [sys.executable, "-B", str(HERE / "display.py"), "--settings"],
        "monitors": [sys.executable, "-B", str(HERE / "monitors.py")],
        "monitors-identify": [sys.executable, "-B", str(HERE / "monitors.py"), "--identify"],
        "mouse": [sys.executable, "-B", str(HERE / "mouse.py")],
        "keyboard-language": [sys.executable, "-B", str(HERE / "keyboard.py"), "--language"],
        "taskbar-properties": [sys.executable, "-B", str(HERE / "taskbar_properties.py")],
        "music": [sys.executable, "-B", str(HERE / "picker.py")],
        "network": [sys.executable, "-B", str(HERE / "network_settings.py")],
        "network-status": [sys.executable, "-B", str(HERE / "network_status.py")],
        "sound": ["omarchy-shell","shell","toggle","omarchy.audio","{}"],
        "lock": ["omarchy-system-lock"],
    }
    spawn(commands[action])


def run_line(text):
    text = text.strip()
    shortcuts = {"cmd":"terminal", "cmd.exe":"terminal", "explorer":"home", "notepad":"notes",
                 "wupdmgr":"update", "wupdmgr.exe":"update", "windows update":"update",
                 "memphis update":"update", "omarchy update":"update", "omarchy-update":"update",
                 "control":"panels", "desk.cpl":"display", "netcpl.cpl":"network",
                 "monitors":"monitors", "monitors.cpl":"monitors",
                 "main.cpl":"mouse", "control mouse":"mouse",
                 "sysdm.cpl":"system-properties", "control system":"system-properties",
                 "password.cpl":"passwords", "control passwords":"passwords",
                 "bthprops.cpl":"bluetooth", "control bluetooth":"bluetooth", "bluetooth":"bluetooth",
                 "ncpa.cpl":"network", "sndvol32":"sound",
                 "explorer.exe":"home", "trash:///":"trash", "recycle bin":"trash"}
    if text.lower() in shortcuts:
        return launch(shortcuts[text.lower()])
    path = HOME / Path(text).expanduser()
    if text.startswith(("https://", "http://")):
        return spawn(["xdg-open", text])
    if text and len(text) < 256 and path.exists():
        if path.is_dir():
            return explorer(path)
        return spawn(["xdg-open", str(path)])
    args = shlex.split(text)
    if args and args[0].lower() in ("notepad", "notepad.exe"):
        return notepad(*args[1:])
    return spawn(args)


if __name__ == "__main__" and sys.argv[1:] == ["--restore"]:
    restore()
