"""Offline Notepad menu, editor preference and integration checks."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Gdk","4.0")
import bar_system
import bar_face
import start_face
import notepad_default as defaults
import notepad_window as window


def check_dialog_tasks():
    doc = dict(address="0x11", pid=1, title="Untitled - Notepad", mapped=True,
               workspace={"id":1,"name":"1"}, floating=True, **{"class":window.APP_ID})
    other = dict(doc, address="0x22", pid=2)
    about = dict(doc, address="0x33", title="About Notepad", focusHistoryID=0)
    find = dict(doc, address="0x44", title="Find", focusHistoryID=1)
    message = dict(doc, address="0x55", title="Notepad", focusHistoryID=0)
    for dialogs in ([about], [find,message]):
        clients = [doc, *dialogs, other]
        active = dialogs[-1]["address"]
        with patch.object(bar_system,"hypr",side_effect=[clients,{"address":active},{"id":1}]):
            assert bar_system.snapshot()==([doc,other],doc["address"],1)
        for action in ("focus","close","minimize"):
            with patch.object(bar_system,"hypr",return_value=clients), patch.object(bar_system,"query") as run:
                bar_system.window_action(doc["address"],action)
                assert run.called and all(f"address:{active}" in c.args[-1] for c in run.call_args_list)
                assert ("window.close" if action=="close" else "dsp.focus") in run.call_args_list[0].args[-1]
    assert bar_system.notepad_owners([doc,other])=={}


def check():
    check_dialog_tasks()
    assert bar_face.app_icon(window.APP_ID)=="notepad"
    accessories = start_face.main_menu()[4][2][0][2]
    assert ("program:notepad", "Notepad", "notes") in accessories
    for menu in ("file","edit","search","help"):
        assert all(row is None or row.action for row in window.menu_rows(menu))
    assert [r.action for r in window.menu_rows("search")]==["find","next"]
    assert window.PLAIN["F5"]=="time" and window.CTRL["s"]=="save"
    with patch.object(bar_system,"spawn") as launch:
        bar_system.run_line('notepad.exe "My notes.txt"')
        assert launch.call_args.args[0][-2:]==["--","My notes.txt"]
        bar_system.launch("notes")
        assert launch.call_args.args[0][-2].endswith("/notepad.py")
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        paths = {k:base/k for k in ("EDITOR","BACKUP","ENTRY","ICON","COMMAND")}
        paths["COMMAND"].touch(mode=0o755)
        with (patch.multiple(defaults,**paths), patch.object(defaults,"handler",return_value=defaults.OMARCHY),
              patch.object(defaults,"set_handler",side_effect=AssertionError("changed system MIME"))):
            defaults.activate()
            defaults.activate()
            assert defaults.EDITOR.read_text().strip()==str(defaults.COMMAND)
            defaults.restore()
            assert not defaults.EDITOR.exists() and not defaults.ENTRY.exists()
            defaults.EDITOR.write_text("plain\n")
            defaults.activate()
            defaults.restore()
            assert defaults.EDITOR.read_text()=="plain\n"
            defaults.activate()
            defaults.EDITOR.write_text("vim\n")
            defaults.restore()
            assert defaults.EDITOR.read_text()=="vim\n"
    print("PASS Notepad menus, Quick Launch, taskbar, Run and editor preference restoration")


if __name__=="__main__":
    check()
