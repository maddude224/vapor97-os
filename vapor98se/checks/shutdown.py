"""Offline shutdown tests. All session and machine operations are mocked."""
from pathlib import Path
import os
import sys
import subprocess
from unittest.mock import patch, Mock

import cairo
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import bar_power as power
import shutdown_face as ui
import start_face


def check_dialog():
    assert start_face.main_menu()[-1][2]=="power"
    assert ui.SIZE==(322,192)
    canvas = cairo.ImageSurface(cairo.FORMAT_ARGB32,*ui.SIZE)
    def paint(d):
        d.draw(cairo.Context(canvas))
        return bytes(canvas.get_data())
    shots = []
    for i,(mode,label,m,y) in enumerate(ui.CHOICES):
        d = ui.Dialog()
        assert d.release(80,165) is None  # release from opening the menu
        d.press(65,y+5)
        assert d.release(65,y+5) is None and d.index==i
        shots.append(paint(d))
        d.press(70,165)
        assert d.release(20,5) is None and not d.busy
        d.press(70,165)
        assert d.release(70,165)==mode
        assert d.key("Return") is None and d.busy
        d = ui.Dialog()
        assert d.key(label[m].lower()) is None and d.index==i
        assert d.key("Return")==mode
    assert len(set(shots))==4
    for point in ((305,10),(166,166)):
        d = ui.Dialog()
        d.press(*point)
        assert d.release(*point)=="cancel"
    d = ui.Dialog()
    d.key("Up")
    assert d.index==3 and d.key("F1") is None
    assert d.message and paint(d)!=shots[3]
    assert d.key("Escape") is None and not d.message and d.index==3
    assert d.key("Escape")=="cancel"
    d.key("Tab")
    d.key("Tab")
    assert d.key("Return")=="cancel"
    print("PASS 322 x 192 dialog, all choices, mnemonics, help, cancellation and single confirmation")


def check_power():
    with patch.object(power,"_run") as run:
        for key,method in (("standby","Suspend"),("restart","Reboot"),("shutdown","PowerOff")):
            assert power.perform(key)==""
            assert run.call_args.args[-3:]==(method,"b","false")
        run.reset_mock()
        assert power.perform("logout")==""
        assert [c.args for c in run.call_args_list]==[("uwsm","check","is-active"),("uwsm","stop")]
        run.reset_mock()
        assert power.perform("invalid")
        run.assert_not_called()
        run.side_effect = subprocess.CalledProcessError(1,["busctl"],stderr="Inhibited")
        assert power.perform("restart")=="Inhibited"
    print("PASS logind command selection and failures with no machine actions")


def check_console():
    session = dict(User=str(os.getuid()),Active="yes",Type="wayland",Seat="seat0",VTNr="1")
    with (patch.dict(os.environ,XDG_SESSION_ID="1"),patch.object(power,"_status",return_value=session),
          patch.object(power,"VT") as vt,patch.object(power,"_run") as run,
          patch.object(power,"_free_vt",return_value=3),patch.object(power,"_switch") as switch,
          patch.object(power,"_getty",return_value=True)):
        vt.read_text.return_value = "tty1"
        def change(number):
            vt.read_text.return_value = f"tty{number}"
        switch.side_effect = change
        assert power.perform("console")==""
        assert vt.read_text()=="tty3"
        assert [c.args for c in run.call_args_list]==[("uwsm","check","is-active"),("uwsm","stop")]
        run.reset_mock()
        assert power.perform("console")
        run.assert_not_called()
        change(1)
        with patch.object(power.time,"monotonic",side_effect=[0,5]):
            assert power.perform("console")
            assert vt.read_text()=="tty1"
            run.assert_called_once_with("uwsm","check","is-active")
        run.side_effect = [None,subprocess.CalledProcessError(1,["uwsm"])]
        assert power.perform("console")
        assert vt.read_text()=="tty1"
    with (patch.object(power,"_run",side_effect=['[{"tty":"tty3"}]',"inactive"]),
          patch.object(Path,"is_char_device",return_value=True)):
        assert power._free_vt(1)==4
    print("PASS console verification, busy TTY avoidance and return after failed logout")


if __name__=="__main__":
    with patch.object(subprocess,"run",side_effect=AssertionError("Real command in offline check")):
        check_dialog()
        check_power()
        check_console()
