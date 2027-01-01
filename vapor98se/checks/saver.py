"""Test drawing and settings with no effects on the running session."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import tempfile
import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import display
import display_face
import saver_config as config
import saver_face as face
from saver_page import Setup, Power, SaverPage


def check():
    p = config.Preferences().checked()
    setup = Setup(p)
    setup.press(236,204)
    setup.release(236,204)
    assert setup.speed == 10
    setup.key("Tab")
    for key in "201":
        setup.key(key)
    setup.key("Return")
    assert setup.result is None and setup.help
    setup.key("Return")
    for key in "120":
        setup.key(key)
    setup.key("Return")
    assert setup.result == (10,120)
    window = SimpleNamespace(saver=p,pressed=None,focused="choice",wait_entry="2",field=face.Field())
    for mode in (0,1,2):
        window.saver = replace(p,mode=mode)
        img = cairo.ImageSurface(cairo.FORMAT_RGB24,404,448)
        cr = cairo.Context(img)
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        display_face.draw(cr,1)
        display_face.monitor(cr)
        face.draw(cr,window)
        assert face.enabled("preview",window.saver) == (mode!=0)
        assert face.enabled("setup",window.saver) == (mode==1)
        assert face.enabled("power",window.saver)
    assert len(window.field.stars)==100
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        screen = SaverPage()
        screen.saver = p
        screen.focused = "wait"
        screen.wait_at,screen.wait_entry = 0,"2"
        screen.saver_key("9",False)
        screen.saver_key("9",False)
        assert screen.saver.wait==99
        screen.wait_step(-100)
        assert screen.saver.wait==1
        screen.saver_action("protect")
        assert screen.saver.protect
        screen.saver_action("setup")
        screen.dialog.action("back")
        screen.repaint = lambda: None
        screen.finish_dialog()
        assert screen.dialog is None and screen.saver.stars==100
        with patch("saver_power.PATH",home/"schemes.json"):
            power = Power(0)
            power.draw(cr)
            power.key("Escape")
            assert power.result is False
        theme = home/"current/theme.name"
        theme.parent.mkdir()
        theme.write_text("vapor98se")
        with patch.multiple(config, STATE=home, OMARCHY=home, CONFIG=home/"saver.json",
                            OFF=home/"off", CLAIM=home/"claim"), patch.object(config,"run") as run:
            run.return_value="active"
            config.sync("apply",screen.saver)
            assert config.load()==screen.saver and config.CLAIM.exists()
            config.OFF.touch()
            config.sync("off")
            assert not config.CLAIM.exists()
            assert all("idle.lock" not in str(c) for c in run.call_args_list)
            with patch.object(config,"allowed",return_value=False):
                run.reset_mock()
                config.start()
                run.assert_not_called()
            with patch.object(config,"allowed",return_value=True), patch.dict("os.environ",XDG_RUNTIME_DIR=tmp):
                config.start()
                run.assert_called_once_with("omarchy-system-lock")
                assert (home/"vapor97-saver.json").is_file()
            with patch.object(config.subprocess,"Popen") as launch:
                config.preview(screen.saver)
                assert launch.call_args.kwargs["env"]["V97_PREVIEW"]=="1"
    print("PASS saver controls, speed, density, wait, preview isolation, mock lock and theme restore")


if __name__ == "__main__":
    check()
