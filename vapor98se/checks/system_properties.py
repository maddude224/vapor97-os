"""Exercise property pages and Control Panel without changing the desktop."""
from dataclasses import replace
from pathlib import Path
import sys
from unittest.mock import patch
import cairo

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import system_properties as ui
import panels
import explorer_face
import explorer_icons


def check_panel():
    group = panels.PanelManager(5120,1440)
    for name in panels.WIDGETS:
        group.add(type(name,(),{"state":"normal","get_visible":lambda self:True})())
    panel = panels.PanelWindow(group)
    assert len(panel.items)==34 and panel.items[-1].name=="Bluetooth Devices"
    assert panel.items[0].name=="Accessibility Options" and panel.items[22].name=="Users"
    assert panel.items[23].name=="Memphis Update" and panel.items[23].icon=="panel:update"
    assert panel.items[23].kind=="Check for and install updates for Memphis 97."
    boundary = len(panels.APPLETS)
    assert boundary == 24
    for i,item in enumerate(panel.items):
        assert item.location.startswith("widget:" if boundary<=i<len(panel.items)-1 else "applet:")
        for small in (False,True):
            assert explorer_icons.panel_icon(item.icon[6:],small).get_width()==(16 if small else 32)
    for width,cols in ((624,5),(849,8),(924,9),(1074,11),(1149,12)):
        height = 373 if cols==12 else 448
        cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24,width,height))
        bounds = explorer_face.layout(width,height)["body"]
        panel.view.draw(cr,bounds,panel.folder,panel.items,set(),0,True)
        view = panel.view
        assert view.cols==cols,(cols,view.cols)
        assert view.step==75
        if cols>=9:
            assert view.limits["files"]==0
            for index in range(len(panel.items)):
                row,col = divmod(index,cols)
                assert view.hit(227+75*col,138+75*row)==("item",index)
    panel.sort,panel.descending = "name", True
    assert panel.ordered()[boundary:]==panel.items[boundary:]
    panel.sort,panel.descending = None, False
    with patch.object(panels,"applet") as launch, patch.object(group,"change") as change:
        for i,(_,stem,module) in enumerate(panels.APPLETS):
            panel.selected={i}
            launch.reset_mock()
            panel.action("open")
            if module or stem in (*panels.EXISTING,"sounds"):
                launch.assert_called_once_with(stem,module)
            elif stem=="datetime":
                change.assert_called_once_with(panel.cards["ClockCard"],"large")
            else:
                launch.assert_not_called()
        for i,card in enumerate(group.cards):
            panel.selected={i+boundary}
            panel.action("open")
            change.assert_called_with(card,"closed")
        panel.selected={len(panel.items)-1}
        panel.action("open")
        launch.assert_called_with("bluetooth","bluetooth")
    panel.destroy()
    with patch.object(panels.system, "hypr", return_value=[]), patch.object(panels.system, "spawn") as launch:
        panels.applet("update", "updater")
        launch.assert_called_once_with([sys.executable, "-B", str(panels.HERE / "updater.py")])
    existing = {"class":panels.system.KEYBOARD_ID,"workspace":{"id":7,"name":"7"},
                "address":"0x123","mapped":True,"hidden":False}
    with patch.object(panels.system,"hypr",return_value=[existing]), \
            patch.object(panels.system,"window_action") as bring, patch.object(panels.system,"spawn") as spawn:
        panels.applet("keyboard","keyboard")
        bring.assert_called_once_with("0x123","focus")
        bring.reset_mock()
        existing["class"] = panels.system.UPDATE_ID
        panels.applet("update", "updater")
        bring.assert_called_once_with("0x123","focus")
        spawn.assert_not_called()
    print("PASS continuous grid, original sizes, applet launches and widgets sorted last")


def check_system():
    device = ui.model.Device("Test disk","Disk drives","USB bus 1","usb","/sys/test","Online",
                             (("Serial","1"),),(("Driver","usb"),),(("IRQ","17"),))
    data = replace(ui.model.load(),devices=(device,)*22,profile="balanced",
                   profiles=("balanced","power-saver"),profile_details={"balanced":(),"power-saver":()})
    w = ui.SystemProperties(None,data)
    cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24,404,448))
    def draw():
        w.paint(w.area,cr)
    draw()
    assert w.disabled("apply")
    w.switch(1)
    for mode in (0,1):
        w.set_mode(mode)
        draw()
        assert w.hit(54,121)==("expand",1)
        w.press(None,1,54,121)
        draw()
        w.select(23)
        assert w.top>0
        w.action("properties")
        for page in (0,1,2):
            w.page=page
            draw()
            assert w.detail_lines()
        w.action("dismiss")
    w.action("report")
    draw()
    w.move(9)
    assert w.offset>0
    w.action("dismiss")
    w.switch(2)
    draw()
    with patch.object(ui.model,"set_profile") as change,patch.object(ui.model,"load",return_value=data):
        w.press(None,1,65,171)
        assert not w.disabled("apply")
        w.action("profile-info")
        draw()
        w.action("dismiss")
        change.assert_not_called()
        w.action("apply")
        change.assert_called_once_with("power-saver")
    w.switch(3)
    draw()
    for action in ("storage","graphics","swap","help"):
        w.action(action)
        draw()
        assert w.dialog
        w.action("dismiss-ok")
    w.destroy()
    print("PASS four tabs, device grouping, scrolling, details, profile staging and performance")


if __name__=="__main__":
    check_system()
    check_panel()
