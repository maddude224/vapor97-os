"""Theme the packaged lock view via Omarchy's per-user plugin mechanism."""
from hashlib import sha256
import fcntl
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

SOURCE = "omarchy.lock"
ID = "vapor97.lock"
STOCK = Path("/usr/share/omarchy/shell/plugins/lock")
CONFIG = Path.home() / ".config/omarchy"
DEST = CONFIG / "plugins" / ID
STATE = Path.home() / ".local/state/vapor98se"
STAMP = STATE / "lock.sha256"
# Only apply these layout edits to the reviewed view from Omarchy 4.6.3.
VIEW_SHA = "24b0833d34db9e6b21dc83460c31ddd011f7ac7ae2ddf8257d03e641bfb929bd"


def styled_view(view):
    if sha256(view.encode()).hexdigest() != VIEW_SHA:
        raise ValueError("Unrecognized Omarchy lock layout. Keeping the system view.")
    panel = Path(__file__).with_name("memphis-lock.qml.in").read_text()
    before = view[:view.index("    BorderSurface {")]
    before = "import Quickshell as QS\nimport Quickshell.Io as QIO\n" + before
    before = before.replace("onPositionChanged: root.wakeRequested()",
                            "onPositionChanged: mouse => { if (inputField.moved(mouse.x, mouse.y)) root.wakeRequested() }")
    animation = view[view.index("      transform: Translate"):view.index("        anchors.fill: parent", view.index("id: passwordInput"))]
    field = view[view.index("        verticalAlignment: TextInput"):view.index("        onTextChanged:")]
    # Leave the native TextInput, mask delay, submission and keyboard handlers in place.
    field = (field.replace("AlignHCenter", "AlignLeft")
             .replace(r'"\u25CF"', '"*"')
             .replace("Commons.Color.lock.text", '"black"')
             .replace("Commons.Color.lock.selection", '"navy"')
             .replace('selectedTextColor: "black"', 'selectedTextColor: "white"'))
    field = field[:field.index("        font.family:")] + '''        font.family: "Liberation Sans"
        font.pixelSize: 14
        font.letterSpacing: 1
        cursorVisible: activeFocus && root.showPasswordCursor
        cursorDelegate: Rectangle {
          width: 1
          color: "black"
          visible: passwordInput.cursorVisible
        }

'''
    handlers = view[view.index("        onTextChanged:"):view.index("      Text {")]
    status = view[view.index("      Text {"):view.index("      // Fingerprint hint")]
    status = (status.replace("root.placeholderText", '""')
              .replace("Commons.Color.lock.textError", '"maroon"')
              .replace("Commons.Color.lock.text", '"black"')
              .replace("Style.font.family", '"Liberation Sans"')
              .replace("root.fieldFontSize", "11"))
    hints = (view[view.index("      // Fingerprint hint"):]
             .replace("inputField.borderRight + 18", "96")
             .replace("        visible: root.fingerprintConfigured", "        anchors.verticalCenterOffset: 14\n        visible: root.fingerprintConfigured")
             .replace("Math.round(root.fieldFontSize * 1.1)", "18"))
    return (before + panel + "\n" + animation +
            "        x: 19; y: 57; width: 137; height: 17\n" +
            field + handlers + status + hints)


def run(*args):
    return subprocess.run(args, check=True, text=True, capture_output=True, timeout=8).stdout


def stage(folder):
    from lock_face import render
    view = styled_view((STOCK / "LockView.qml").read_text())
    shutil.copytree(STOCK, folder, symlinks=True)
    manifest = folder / "manifest.json"
    data = json.loads(manifest.read_text())
    if data["id"] != SOURCE or data["entryPoints"] != {"service": "Service.qml"}:
        raise ValueError("Unexpected Omarchy lock manifest.")
    data.update(id=ID, name="Windows Memphis Lock Computer")
    data["omarchy"]["clonedFrom"] = SOURCE
    data["omarchy"].pop("clonePaths", None)
    manifest.write_text(json.dumps(data, indent=2) + "\n")
    (folder / "LockView.qml").write_text(view)
    shutil.copyfile(Path(__file__).with_name("MemphisStarfield.qml"), folder / "MemphisStarfield.qml")
    render(folder)
    run("omarchy-plugin-validate", folder)
    run("/usr/lib/qt6/bin/qmlformat", folder / "LockView.qml")
    if (folder / "Service.qml").read_bytes() != (STOCK / "Service.qml").read_bytes():
        raise ValueError("The packaged lock service changed during setup.")


def digest(folder):
    result = sha256()
    for child in sorted(folder.rglob("*")):
        if child.is_symlink() or not child.is_file():
            raise ValueError("Unexpected entry in lock plugin.")
        result.update(child.name.encode() + b"\0" + sha256(child.read_bytes()).digest())
    return result.hexdigest()


def plugins():
    return {p["id"]: p for p in json.loads(run("omarchy-shell", "shell", "listPlugins"))}


def status():
    return json.loads(run("omarchy-shell", "lock", "status"))


def require_unlocked():
    info = status()
    flags = ("locked", "secure", "sessionLocked", "requested", "pending", "authenticating")
    if any(info.get(key) is not False for key in flags) or not info.get("passwordPam"):
        raise RuntimeError("Lock screen busy or unavailable. Try again after unlocking.")
    check_compositor()


def check_compositor():
    if subprocess.run(["omarchy-hyprland-session-locked"], timeout=4).returncode != 1:
        raise RuntimeError("Cannot confirm an unlocked desktop. Leaving the lock in place.")


def wait_for(test, message):
    for _ in range(32):
        try:
            if test():
                return
        except (ValueError, subprocess.CalledProcessError):
            pass
        time.sleep(.15)
    raise RuntimeError(message)


def ready(wanted):
    p = plugins()
    other = SOURCE if wanted == ID else ID
    return (p.get(wanted, {}).get("enabled") and not p.get(other, {}).get("enabled")
            and status().get("passwordPam"))


def restore():
    # The registry switches back to the source when a clone is disabled.
    check_compositor()
    run("omarchy-plugin-disable", ID)
    if not plugins()[SOURCE]["enabled"]:
        run("omarchy-plugin-enable", SOURCE)
    wait_for(lambda: ready(SOURCE), "Check the system lock plugin.")


def sync(action):
    if action != "on" and not STAMP.is_file():
        return
    if DEST.is_symlink() or (DEST.exists() and (
            not STAMP.is_file() or STAMP.read_text().strip() != digest(DEST))):
        raise ValueError("Keeping the existing or edited vapor97.lock folder.")
    p = plugins()
    if any(item.get("clonedFrom") == SOURCE and item["enabled"] and key != ID
           for key, item in p.items()):
        raise ValueError("Keeping your other lock theme.")
    active = p.get(ID, {}).get("enabled", False)
    if not active and not p[SOURCE]["enabled"]:
        raise ValueError("The stock Omarchy lock is not enabled.")
    if active and not STAMP.is_file():
        raise ValueError("An existing lock plugin uses this name.")
    require_unlocked()
    if action != "on":
        if active:
            restore()
        if action == "remove" and DEST.is_dir():
            archive()
            run("omarchy-shell", "shell", "rescanPlugins")
        return
    with tempfile.TemporaryDirectory(dir=CONFIG, prefix=".memphis-stage-") as tmp:
        candidate = Path(tmp) / ID
        try:
            stage(candidate)
        except (OSError, ValueError, ImportError, subprocess.SubprocessError):
            if active:
                require_unlocked()
                restore()
            raise
        signature = digest(candidate)
        if not DEST.exists() or signature != digest(DEST):
            require_unlocked()
            if active:
                restore()
            if DEST.exists():
                archive()
            DEST.parent.mkdir(exist_ok=True)
            candidate.rename(DEST)
            STAMP.write_text(signature + "\n")
            run("omarchy-shell", "shell", "rescanPlugins")
        elif active and ready(ID):
            return
        wait_for(lambda: plugins().get(ID, {}).get("clonedFrom") == SOURCE,
                 "Omarchy did not recognize the lock theme.")
        require_unlocked()
        try:
            run("omarchy-plugin-enable", ID)
            wait_for(lambda: ready(ID), "The new lock view did not start.")
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            if plugins().get(ID, {}).get("enabled"):
                restore()
            raise


def archive():
    backup = Path(tempfile.mkdtemp(dir=CONFIG, prefix=".memphis-backup-"))
    DEST.rename(backup / ID)


if __name__ == "__main__":
    if sys.argv[1:] not in (["on"], ["off"], ["remove"]):
        sys.exit("Usage: lock_skin.py on|off|remove")
    try:
        with (STATE / "lock-theme.lock").open("a") as mutex:
            fcntl.flock(mutex, fcntl.LOCK_EX)
            sync(sys.argv[1])
    except (OSError, RuntimeError, ValueError, KeyError, ImportError, subprocess.SubprocessError) as error:
        sys.exit(f"Memphis screen saver: {error}")
