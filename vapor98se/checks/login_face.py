"""Compare static login artwork against GUIdebook without opening a session."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tomllib

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import login_face as ui


def read_panel(folder, state):
    surface = cairo.ImageSurface.create_from_png(str(folder / f"login-{state}.png"))
    assert (surface.get_width(), surface.get_height()) == ui.SIZE == (459, 142)
    assert surface.get_stride() == ui.SIZE[0]*4
    data = bytes(surface.get_data())
    channels = (2, 1, 0) if sys.byteorder=="little" else (1, 2, 3)
    return list(zip(*(data[channel::4] for channel in channels)))


def area(bounds):
    x, y, w, h = bounds
    return {row*ui.SIZE[0]+col for row in range(y, y+h) for col in range(x, x+w)}


def check():
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        ui.render(folder)
        original = read_panel(folder, "normal")
        for name in ("ok", "cancel", "close", "help"):
            pressed = read_panel(folder, name)
            changed = {i for i, pair in enumerate(zip(original, pressed)) if pair[0]!=pair[1]}
            assert changed and changed <= area(getattr(ui, name.upper()))

        # Ignore only the extra Memphis word, revised prompt and editable interiors
        # in the original screenshot, cropped to the window at (90, 89).
        masked = original.copy()
        for box in (ui.USER, ui.PASSWORD):
            x, y, w, h = box
            inside = area((x+2, y+2, w-4, h-4))
            assert all(original[i]==(255, 255, 255) for i in inside)
            for i in inside:
                masked[i] = (0, 0, 0)
        for box in ((130, 5, 72, 15), (90, 31, 270, 16)):
            for i in area(box):
                masked[i] = (0, 0, 0)
        rgb = bytes(component for pixel in masked for component in pixel)
        assert sha256(rgb).hexdigest()=="941985614d749781073386045b476f8379217cd777e0ba9f2df7c1f0b821b43b"
        print("PASS Windows Memphis login frame, key, labels, empty fields and four button states")


def check_install():
    import login_skin
    config = tomllib.loads(Path("/etc/greetd/config.toml").read_text())
    assert "initial_session" not in config
    assert config["general"]["service"] == "omarchy-login"
    assert config["default_session"]["user"] == "greeter"
    assert config["default_session"]["command"].startswith(str(login_skin.UI.parent / "greeter") + " ")
    lua = (login_skin.UI.parent / "greeter.lua").read_text()
    launcher = lua.split("quickshell --path ", 1)[1].split(" ", 1)[0]
    target = Path(launcher).parent
    assert target.parent == Path("/usr/local/share/vapor97-login")
    assert (target / "Password.qml").read_bytes() == (login_skin.UI / "Password.qml").read_bytes()
    assert "quickshell --path /usr/share/omarchy/default/splash/ui/greeter.qml" in lua
    with TemporaryDirectory() as temp:
        fresh = Path(temp) / "ui"
        login_skin.build(fresh)
        for item in fresh.iterdir():
            installed = target / item.name
            assert installed.stat().st_uid == 0 and not installed.stat().st_mode & 0o022
            assert item.read_bytes() == installed.read_bytes(), item.name
    print("PASS boot and logout configuration, installed theme, original password model and fallback")


if __name__ == "__main__":
    check()
    if sys.argv[1:] == ["--installed"]:
        check_install()
