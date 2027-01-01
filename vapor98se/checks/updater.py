"""Exercise the Memphis update properties, never the system updater or sudo."""
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch
import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import updater as app
import update_askpass as auth
from gi.repository import GLib, Gdk


class Offline:
    def status(self):
        rows = [("2026-12-28", "omarchy", "4.6.3-1")] + [
            ("2026-12-26", "package-" + str(i), "1.2.0-1") for i in range(55)]
        return app.model.Status("4.6.3-1", "stable", rows, False)

    def check(self):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def main():
    app.prompt.register_font()
    requests = []
    def harmless(target):
        requests.append(target)
        return ["/usr/bin/printf", "Test completed.\n"], []

    # Inspect the full launch arguments without running them.
    with patch.object(app.os, "access", return_value=True):
        for target in (None, *app.model.CHANNELS):
            args, env = app.interactive_command(target)
            assert args[:2] == ["/usr/bin/script", "-qefc"]
            assert "/usr/bin/sudo -A /usr/bin/true &&" in args[2]
            assert " ".join(app.model.command(target)) + ";" in args[2]
            assert " -y" not in args[2] and "OMARCHY_UPDATE_UNATTENDED=0" in args[2]
    backend = Offline()
    w = app.Updater(None, backend, harmless)
    w.is_active = lambda: True

    def draw(name=None):
        width, height = app.face.CONSOLE if w.term else app.face.SIZE
        image = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
        app.face.paint(w, cairo.Context(image), width, height)
        if name and "--screens" in sys.argv:
            image.write_to_png("Update"+name+".png")
        return {key: box for box, key in w.targets}

    def wait():
        deadline = time.monotonic()+8
        while w.reading or w.checking or w.running:
            if not GLib.MainContext.default().iteration(False):
                time.sleep(.005)
            assert time.monotonic() < deadline, w.result

    def key(name):
        w.key(None, Gdk.keyval_from_name(name), 0, 0)

    def click(key):
        x, y, width, height = draw()[key]
        x, y = x+width//2, y+height//2
        assert w.hit(x, y) == key, (key, w.hit(x, y))
        w.press(None, 1, x, y)
        w.release(None, 1, x, y)

    wait()
    assert w.ready and w.choice == "stable"
    draw("Home")
    click("help")
    draw("Help")
    key("Escape")
    backend.answer = RuntimeError("Repository unavailable.")
    click("check")
    assert "update" not in draw("Busy")
    wait()
    assert w.pending is None and w.error
    backend.answer = []
    click("check")
    wait()
    assert w.pending == [] and not w.error
    backend.answer = [f"system-{i} 2.4 -> 2.5" for i in range(20)]
    click("check")
    wait()
    assert ("scroll", "drag") in draw("Packages")
    click(("scroll", "next"))
    assert w.first == 5
    click("update")
    assert w.dialog == "update" and w.focused == "cancel"
    key("Return")
    assert not requests and not w.dialog
    click(("tab", 1))
    assert "apply" not in draw("Channels")
    for channel in ("rc", "dev", "edge"):
        click("radio-"+channel)
        click("apply")
        assert w.dialog == "switch"
        draw("Warning")
        key("Escape")
        assert not requests and w.info.channel == "stable"
    click(("tab", 2))
    click("filter")
    draw("Filter")
    click(("item", 1))
    assert w.filter == 1 and ("scroll", "next") not in draw()
    click("filter")
    key("Up")
    key("Return")
    assert w.filter == 0
    draw("History")
    key("Page_Down")
    assert w.first == 13
    click("refresh")
    wait()
    click(("tab", 1))
    click("apply")
    click("confirm")
    assert w.running and w.closing()
    assert w.term.get_font().get_family().split(",")[0] == app.prompt.TASKBAR_FONT
    assert w.term.get_font().get_weight().value_nick == "bold"
    assert (w.term.get_char_width(), w.term.get_char_height()) == (8, 14)
    wait()
    assert requests == ["edge"] and "finished" in w.result
    click("done")
    wait()
    assert w.choice == "stable" and not w.term
    click("update")
    click("confirm")
    wait()
    assert requests == ["edge", None] and "finished" in w.result
    click("done")
    wait()
    w.close()
    w.destroy()
    print("PASS update tabs, check failure, progress, history filter, staged channels, confirmation and test PTY")

    # Cancel a masked dialog using a private, unused pipe. No sudo process.
    read, write = os.pipe()
    p = auth.Prompt(None, write)
    assert not p.field.get_show_peek_icon()
    if "--screens" in sys.argv:
        img = cairo.ImageSurface(cairo.FORMAT_RGB24, *auth.SIZE)
        auth.paint(cairo.Context(img))
        img.write_to_png("UpdateAuth.png")
    p.respond("cancel")
    os.close(write)
    assert not os.read(read, 1)
    os.close(read)
    p.destroy()
    print("PASS password prompt cancel sends nothing")


if __name__ == "__main__":
    main()
