"""Offline applet checks. Optionally pass win98se-1-1.png for the pixel test."""
from io import BytesIO
from pathlib import Path
from shutil import copyfile
import sys
import tempfile
from unittest.mock import patch

import cairo
from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import display_background as bg
import display_controls as ui
import display_face as face


def rgb(surface):
    stream = BytesIO()
    surface.write_to_png(stream)
    stream.seek(0)
    with Image.open(stream) as image:
        return image.convert("RGB")


def check_sheet(reference):
    sheet = cairo.ImageSurface(cairo.FORMAT_RGB24, face.WIDTH, face.HEIGHT)
    cr = cairo.Context(sheet)
    face.draw(cr)
    cr.set_source_surface(bg.preview(bg.Options(), (5120, 1440)), 126, 77)
    cr.paint()
    ui.file_list(cr, bg.catalog(), 0, 0, True, None)
    ui.combo(cr, "Center", True, False, None)
    for key, (bounds, label, left) in ui.BUTTONS.items():
        ui.button(cr, bounds, label, default=key == "ok", disabled=key == "apply",
                  mnemonic=0 if key in ("browse", "pattern", "apply") else None, left=left)
    actual = rgb(sheet)
    assert actual.getpixel((126, 77)) == (0, 128, 128)
    if reference:
        with Image.open(reference) as ref:
            assert actual.size == ref.size, (actual.size, ref.size)
            diff = ImageChops.difference(actual, ref.convert("RGB"))
        errors = sum(px != (0, 0, 0) for px in
                     (diff.get_flattened_data() if hasattr(diff, "get_flattened_data") else diff.getdata()))
        assert not errors, f"{errors} mismatched pixels within {diff.getbbox()}"
        print(f"PASS all {actual.width * actual.height} reference pixels")


def check_images(home):
    sky = bg.HERE.parent / "theme/backgrounds/0-memphis-97.png"
    with Image.open(sky) as image:
        assert image.size == (5120,1440)
    with patch.object(bg, "THEME", sky.parent):
        choice, = (item for item in bg.catalog() if item.label == "Memphis 97 (Sky)")
        assert choice.key == str(sky) and choice.default == "Fill"
    # A narrow magenta stripe distinguishes crop from nonuniform scaling.
    source = cairo.ImageSurface(cairo.FORMAT_RGB24, 12, 6)
    cr = cairo.Context(source)
    ui.rect(cr, 0, 0, 12, 6, 0xffff00)
    ui.rect(cr, 0, 0, 2, 6, 0xff00ff)
    bg.CUSTOM.mkdir()
    path = bg.CUSTOM / "test stripe.png"
    source.write_to_png(str(path))
    key, stamp = str(path), path.stat().st_mtime_ns
    original = bg.picture(key, stamp)
    assert bg.picture(key, stamp) is original
    assert bg.picture(key, stamp + 1) is not original
    assert bg.browse_file(path) == path
    assert key in {item.key for item in bg.catalog()}
    teal, pink, yellow = (0, 128, 128), (255, 0, 255), (255, 255, 0)
    for mode, expected in {
        "Center": (teal, teal, teal, yellow),
        "Fit": (teal, pink, teal, yellow),
        "Fill": (yellow, yellow, yellow, yellow),
        "Stretch": (pink, pink, yellow, yellow),
        "Tile": (pink, pink, pink, yellow),
    }.items():
        out = cairo.ImageSurface(cairo.FORMAT_RGB24, 32, 32)
        bg.paint(cairo.Context(out), bg.Options(key, mode), (32, 32))
        image = rgb(out)
        assert tuple(image.getpixel(p) for p in ((0, 0), (0, 16), (12, 0), (16, 16))) == expected, mode
    for name in bg.tiles.PATTERNS:
        colors = rgb(bg.preview(bg.Options(pattern=name), (32, 32))).getcolors()
        assert len(colors) == (1 if name == "None" else 2), name
    for name in bg.tiles.WALLPAPERS:
        assert rgb(bg.picture(name, 0)).getcolors(1) is None, name

    doc = bg.CUSTOM / "test.htm"
    source.write_to_png(str(home / "outside.png"))
    unsafe = '<img src="https://example.invalid/a.png"><img src="../outside.png">'
    doc.write_text(unsafe)
    try:
        bg.browse_file(doc)
    except ValueError:
        pass
    else:
        raise AssertionError("Remote and parent-folder images must be ignored")
    doc.write_text(unsafe + '<body background="test%20stripe.png">')
    assert bg.browse_file(doc) == path
    return key


def check_apply(key, command):
    bg.CURRENT.mkdir()
    theme = bg.CURRENT / "theme.name"
    theme.write_text("vapor98\n")
    try:
        bg.apply(bg.Options(), (32, 32))
    except RuntimeError:
        pass
    else:
        raise AssertionError("A different theme accepted an SE wallpaper")
    assert not bg.STATE.exists()
    command.assert_not_called()
    theme.write_text("vapor98se\n")
    current = bg.CURRENT / "background"
    invalid = bg.CUSTOM / "broken.png"
    invalid.write_bytes(b"invalid image")
    try:
        bg.apply(bg.Options(str(invalid), "Fill"), (32, 32))
    except OSError:
        pass
    else:
        raise AssertionError("An invalid picture was accepted")
    command.assert_not_called()
    for selection in (bg.Options(key, "Fill"), bg.Options(key, "Fit"), bg.Options(pattern="Tweed")):
        bg.apply(selection, (32, 32))
        program, target = command.call_args.args
        assert program == "omarchy-theme-bg-set" and Path(target).is_file()
        assert Path(target) != current.resolve()
        assert (target == key) == (selection.mode == "Fill")
        current.unlink(missing_ok=True)
        current.symlink_to(target)
        assert bg.load_options(bg.catalog()) == selection

    # Exercise the real pixel renderer but keep the wallpaper handoff mocked.
    source = bg.CURRENT / "theme/backgrounds" / bg.PIXEL
    source.parent.mkdir(parents=True)
    copyfile(bg.HERE.parent / "theme/backgrounds" / bg.PIXEL, source)
    choice = bg.Options(str(source), "Fill")
    bg.apply(choice, (1280, 360))
    program, target = command.call_args.args
    assert program == "omarchy-theme-bg-set" and Path(target).parent == bg.STATE
    assert Path(target) != current.resolve()
    with Image.open(target) as image:
        assert image.size == (1280, 360)
        colors = image.getcolors(512)
        assert colors and len(colors) > 64
        levels = {round(i * 255 / 7) for i in range(8)}
        assert all(set(rgb) <= levels for count, rgb in colors)
    current.unlink()
    current.symlink_to(target)
    assert bg.load_options(bg.catalog()) == choice
    custom = bg.CUSTOM / bg.PIXEL
    copyfile(key, custom)
    bg.apply(bg.Options(str(custom), "Fill"), (1280, 360))
    assert command.call_args.args == ("omarchy-theme-bg-set", str(custom))
    print("PASS native pixel Fill, 512-color palette, selection recall and custom file handling")


def check(reference=None):
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        with patch.multiple(bg, HOME=home, CURRENT=home / "current", STATE=home / "state",
                            THEME=home / "theme", CUSTOM=home / "custom"), patch.object(bg, "command") as cmd:
            check_sheet(reference)
            key = check_images(home)
            check_apply(key, cmd)
    print("PASS display modes, source cache, patterns, HTML, theme guard and simulated apply")


if __name__ == "__main__":
    check(sys.argv[1] if len(sys.argv) > 1 else None)
