"""Exercise display pages without a live compositor, home directory or installed theme."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import cairo
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import display_background as bg
import display_pages as pages
import display_modes as modes
import display_settings as ds

INFO = dict(name="Virtual-1",width=5120,height=1440,refreshRate=60.,scale=1,
            availableModes=["5120x1440@60.00Hz","1920x1080@59.94Hz","1920x1080@60.00Hz"])


def check_pages(root):
    sheet = pages.DisplayPages()
    sheet.info = INFO
    sheet.options = bg.Options()
    sheet.init_pages()
    sheet.preview_image = sheet.pressed = None
    sheet.repaint = lambda: None
    assert sheet.prefs==ds.Preferences() and not sheet.page_dirty
    canvas = cairo.ImageSurface(cairo.FORMAT_RGB24,404,448)
    cr = cairo.Context(canvas)
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    for tab,focus in pages.FIRST.items():
        sheet.tab,sheet.focused = tab,focus
        pages.face.draw(cr,tab)
        sheet.draw_page(cr)
        assert focus in sheet.page_order()
        sheet.page_action("help")
        sheet.dialog.draw(cr)
        sheet.dialog.key("Escape")
        assert sheet.dialog.result is False
    sheet.tab = 2
    assert sheet.page_hit(173,103)==("sample","Active Title Bar")
    sheet.page_pick("item","Icon")
    sheet.page_action(("spin",1))
    sheet.page_action("bold")
    assert sheet.prefs.icon_size==33 and sheet.prefs.icon_bold
    sheet.page_action("save_as")
    for key in ("A","B","C","Return"):
        sheet.dialog.key(key)
    sheet.dialog.complete()
    assert "ABC" in sheet.prefs.custom
    sheet.tab = 3
    sheet.page_action(sheet.page_hit(41,280))
    assert sheet.prefs.large_icons and sheet.page_dirty
    tile = root/"tile.png"
    Image.new("P",(16,16)).save(tile)
    sheet.change_icon("home",tile)
    assert sheet.prefs.icon_overrides["home"]==str(tile)
    sheet.tab = 4
    assert not sheet.enabled("new")
    sheet.page_action("web")
    assert sheet.enabled("new")
    page = root/"example.html"
    page.write_text('<img src="https://example.invalid/a.jpg"><img src="tile.png">')
    sheet.new_web(page)
    assert len(sheet.prefs.web_items)==1
    sheet.page_action("properties")
    sheet.dialog.draw(cr)
    sheet.dialog.key("Down")
    sheet.dialog.key("Return")
    sheet.dialog.complete()
    assert sheet.prefs.web_items[0][2]==5
    sheet.draw_page(cr)
    sheet.page_action(sheet.page_hit(39,260))
    assert not sheet.prefs.web_items[0][1]
    assert not ds.PATH.exists()
    ds.update(**vars(sheet.prefs))
    assert ds.stamp() and ds.load()==sheet.prefs
    assert ds.update(web=False).custom["ABC"]==sheet.prefs.custom["ABC"]
    sheet.page_action("reset")
    assert not sheet.prefs.web_items and page.is_file() and tile.is_file()
    sheet.tab = 5
    sheet.select_area(0)
    assert sheet.output_mode==(1920,1080,60.)
    sheet.page_action("advanced")
    sheet.dialog.draw(cr)
    sheet.dialog.key("Up")
    sheet.dialog.key("Return")
    sheet.dialog.complete()
    assert sheet.output_mode==(1920,1080,59.94)


def check_trial():
    old = modes.current(INFO)
    new = (1920,1080,60.)
    expected = modes.command(INFO,new)
    for choice in ("","undo\n","keep\n"):
        stream = StringIO(choice)
        actual = dict(INFO,width=1920,height=1080)
        with patch.object(modes,"output",side_effect=[INFO,actual]), patch.object(modes,"change") as change, \
             patch.object(modes.time,"sleep"), patch.object(modes.select,"select",return_value=([stream] if choice else [],[],[])), \
             patch.object(sys,"stdin",stream), redirect_stdout(StringIO()):
            modes.trial("Virtual-1",old,new)
        assert change.call_args_list[0].args==(expected,)
        if choice=="keep\n":
            assert change.call_count==1 and expected in modes.CONFIG.read_text()
        else:
            assert not modes.CONFIG.exists() and change.call_args.args==(modes.command(INFO,old),)
    try:
        modes.command(INFO,(4000,1080,60.))
    except ValueError:
        pass
    else:
        raise AssertionError("Unadvertised mode accepted")


def check():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        with patch.object(ds,"PATH",root/"display.json"),patch.object(modes,"CONFIG",root/"monitor.lua"):
            check_pages(root)
            check_trial()
    print("PASS display pages, local HTML, icon and scheme preferences, simulated monitor keep/revert")


if __name__=="__main__":
    check()
