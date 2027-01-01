"""Activate the Memphis editor using Omarchy's per-user preference, reversibly."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile

HOME = Path.home()
KIT = HOME / ".local/share/vapor98se-kit/widgets"
COMMAND = KIT / "notepad.py"
EDITOR = HOME / ".local/state/omarchy/defaults/editor"
STATE = HOME / ".local/state/vapor98se"
BACKUP = STATE / "notepad-default.json"
ENTRY = HOME / ".local/share/applications/org.vapor98se.Notepad.desktop"
ICON = STATE / "notepad.png"
OMARCHY = "omarchy-launch-editor.desktop"


def read(path):
    if path.is_symlink():
        raise ValueError(f"Keeping linked preference {path}")
    return path.read_text() if path.exists() else None


def write(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as tmp:
        tmp.write(text)
    os.replace(tmp.name,path)


def handler():
    return subprocess.check_output(["xdg-mime","query","default","text/plain"],text=True,timeout=5).strip()


def set_handler(name):
    subprocess.run(["xdg-mime","default",name,"text/plain"],check=True,timeout=10)


def activate():
    import bar_face
    if not os.access(COMMAND,os.X_OK):
        raise ValueError(f"Missing Notepad launcher {COMMAND}")
    previous = read(EDITOR)
    command = str(COMMAND).replace("\\","\\\\").replace('"','\\"').replace("%","%%")
    launcher = (f"[Desktop Entry]\nType=Application\nName=Notepad\nComment=Edit plain text\n"
                f'Exec="{command}" -- %F\nIcon={ICON}\nCategories=Utility;TextEditor;\n'
                "Terminal=false\nMimeType=text/plain;\n")
    if read(ENTRY) not in (None,launcher):
        raise ValueError(f"Keeping a custom launcher at {ENTRY}")
    if BACKUP.exists():
        # A later choice made in Omarchy Setup belongs to the user.
        return
    old = handler()
    bar_face._glyph("notepad").write_to_png(str(ICON))
    write(BACKUP,json.dumps(dict(editor=previous,mime=old,launcher=launcher)))
    write(ENTRY,launcher)
    write(EDITOR,str(COMMAND)+"\n")
    # Most installations already use this handler. It forwards file paths to
    # the same editor as Super+Shift+N and keeps the normal terminal fallback.
    if old != OMARCHY:
        set_handler(ENTRY.name)


def restore():
    if not BACKUP.is_file():
        return
    old = json.loads(BACKUP.read_text())
    if read(EDITOR)==str(COMMAND)+"\n":
        if old["editor"] is None:
            EDITOR.unlink()
        else:
            write(EDITOR,old["editor"])
    if handler()==ENTRY.name:
        set_handler(old["mime"] or OMARCHY)
    if read(ENTRY)==old["launcher"]:
        ENTRY.unlink()
    BACKUP.unlink()


if __name__=="__main__":
    if sys.argv[1:] not in (["on"],["off"]):
        sys.exit("Usage: notepad_default.py on|off")
    with (STATE / "notepad-switch.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if sys.argv[1]=="on":
            activate()
        else:
            restore()
