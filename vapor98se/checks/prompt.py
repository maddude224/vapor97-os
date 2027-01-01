"""Offline checks for the console. Optionally pass b8a3b69adb032e33.png."""
from pathlib import Path
from io import BytesIO
import gzip
import sys

import cairo
from PIL import Image, ImageDraw, ImageFont

WIDGETS = Path(__file__).resolve().parents[1] / "widgets"
sys.path.insert(0, str(WIDGETS))
import prompt_face as face
import prompt_font


def paint(width=572, height=358, **state):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    cr = cairo.Context(surface)
    face.draw_frame(cr, width, height)
    face.draw(cr, width, **state)
    surface.flush()
    data, stride = surface.get_data(), surface.get_stride()

    def pixel(x, y):
        offset = y*stride + x*4
        return int.from_bytes(data[offset:offset+4], sys.byteorder)
    return pixel


def check_layout():
    assert (face.HEIGHT, face.BORDER, face.INSET) == (50, 4, 2)
    expected = {"icon", "title", "minimize", "maximize", "close", "size",
                "mark", "copy", "paste", "fullscreen", "properties", "new", "font"}
    for width in (100, 205, 211, 242, 292, 293, 572, 1120, 2880, 5120):
        cells = face.layout(width)
        if width >= 211:
            assert set(cells) == expected
        for key, (x, y, w, h) in cells.items():
            assert 4 <= x < x+w <= width-4 and 4 <= y < y+h <= face.HEIGHT
            for px in (x, x+w//2, x+w-1):
                for py in (y, y+h//2, y+h-1):
                    assert face.hit(width, px, py) == key, (width, key, px, py)
        assert face.hit(width, 0, 0) is None
        assert face.hit(width, width//2, face.HEIGHT) is None
    print("PASS toolbar bounds and hit targets on compact and ultrawide windows")


def check_states():
    active, idle = paint(), paint(active=False)
    # The first caption row is clear of lettering, icons and window buttons.
    for width in (572, 1114, 2868, 5108):
        pixel = paint(width, height=80)
        row = [pixel(x, 4) for x in range(face.BORDER, width-face.BORDER)]
        assert row[:18] == [0xff000080]*18
        assert row[-54:] == [0xff1084d0]*54
        assert 0xff000080 < row[len(row)//2] < 0xff1084d0
        assert all(a <= b for a,b in zip(row,row[1:]))
    assert all(idle(x, 4) == 0xff808080 for x in range(4,568))
    print("PASS Memphis caption gradient across compact, helper, center and maximized widths")
    assert active(25, 8) == 0xffffffff and idle(25, 8) == 0xffc0c0c0
    # The console is opaque even during resize before VTE paints.
    assert active(5, 52) == active(6, 51) == 0xff000000
    assert active(6, 52) == active(565, 351) == 0xff000000
    assert active(566, 351) == active(565, 352) == 0xffc0c0c0
    for key, (x, y, w, h) in face.layout(572).items():
        if key in ("icon", "title"):
            continue
        up = paint(can_copy=True)
        down = paint(can_copy=True, pressed=key)
        assert any(up(i, j) != down(i, j) for i in range(x, x+w)
                   for j in range(y, y+h)), key
    x, y, *_ = face.layout(572)["maximize"]
    assert paint(maximized=True)(x+3, y+2) != active(x+3, y+2)
    assert paint(pressed="copy")(131, 31) == active(131, 31)
    assert paint(marked=True)(104, 27) == paint(pressed="new")(235, 27) == 0xff000000
    print("PASS caption focus, VTE opening, pressed, disabled and toggled controls")


def check_console():
    source = prompt_font.SOURCE
    data = prompt_font.build(source)
    assert prompt_font.checksum(data) == 0xb1b0afba
    with gzip.open(source, "rb") as stream:
        raw = stream.read()
    for scale in (1, 2, 3):
        font = ImageFont.truetype(BytesIO(data), 16*scale)
        assert font.getmetrics() == (12*scale, 4*scale)
        assert font.getlength("0"*80) == 640*scale
        for code in range(32, 127):
            image = Image.new("L", (8*scale, 16*scale))
            ImageDraw.Draw(image).text((0,0), chr(code), fill=255, font=font)
            expected = bytes(255 if raw[32+code*16+y//scale] & (128 >> (x//scale)) else 0
                             for y in range(16*scale) for x in range(8*scale))
            assert image.tobytes() == expected, (chr(code), scale)
    print("PASS kbd 8x16 virtual-console pixels for printable ASCII at 1x, 2x and 3x")


def check_font():
    import display_type
    for style in ("regular", "bold"):
        ui = ImageFont.truetype(str(WIDGETS / f"taskbar-{style}.ttf"), 14)
        assert ui.getname() == ("Memphis Taskbar Mono",style.title())
        assert ui.getmetrics() == (11, 3)
        assert all(ui.getlength(chr(code)) == 8 for code in range(32, 127))
        for char in display_type._COLUMNS:
            if char in "W@—":  # The wide glyphs are condensed for the 8px cell.
                continue
            cols = display_type._COLUMNS[char]
            dots = {(i, y) for i, mask in enumerate(cols) for y in range(11) if mask & 1 << y}
            if char == "y":
                dots.add((-1,10))
            if style == "bold" and char != "-":
                dots |= {(x+1, y) for x,y in dots}
            tile = Image.new("L", (8, 14))
            ImageDraw.Draw(tile).text((0,0), char, fill=255, font=ui)
            first = min((x for x,y in dots), default=0)
            left = (8-max((x for x,y in dots), default=-1)-first-1)//2
            assert {(x-left,y-2) for y in range(14) for x in range(8)
                    if tile.getpixel((x,y))} == dots, (style, char)
    print("PASS native regular and bold taskbar letters in fixed 8 x 14 cells")
    # Compare the actual console caption's ink against the default typeface.
    # Spacing changes only to keep columns aligned in the terminal.
    bold = ImageFont.truetype(str(WIDGETS / "taskbar-bold.ttf"), 14)
    for char, (_, columns) in zip(face.TITLE.replace(" ", ""), face._CAPTION, strict=True):
        tile = Image.new("L", (8,14))
        ImageDraw.Draw(tile).text((0,0), char, fill=255, font=bold)
        left = (8-len(columns))//2
        assert set(tile.tobytes()) == {0,255}
        assert tuple(sum(1<<y for y in range(11) if tile.getpixel((left+x,y+2)))
                     for x in range(len(columns))) == columns, char
    print("PASS title bar lettering and bold terminal glyphs match pixel for pixel")
    font = ImageFont.truetype(str(WIDGETS / "w99_terminal_7x12.ttf"), 12)
    assert font.getmetrics() == (9, 3)
    assert all(font.getlength(chr(code)) == 7 for code in range(32, 127))
    assert font.getlength("0"*80) == 560
    assert set(font.getmask("bash /home/user $ ls -al")) == {0, 255}
    print("PASS W99 Terminal 7x12 monospaced advances and solid bitmap strokes")
    return font


def check_default():
    import prompt
    if not prompt.Gdk.Display.get_default():
        print("SKIP live VTE font metrics (no display)")
        return
    prompt.register_font()
    window = prompt.Console(None, "/tmp")
    try:
        assert window.font_key == "caption"
        for level in (0,1,2,3):
            window.action("scale"+str(level))
            scale = level or 1
            term = window.term
            desc = term.get_font()
            assert desc.get_family().split(",")[0] == "Memphis Taskbar Mono"
            assert desc.get_weight() == prompt.Pango.Weight.BOLD
            assert (term.get_char_width(),term.get_char_height()) == (8*scale,14*scale)
        for option in ("taskbar","linux","classic","modern"):
            window.action(option)
            assert window.font_key == option
            assert window.term.get_font().get_weight() == prompt.Pango.Weight.NORMAL
    finally:
        window.destroy()
    print("PASS default caption face, integer zoom, and alternate fonts")


def check_reference(path, font):
    with Image.open(path) as image:
        assert image.size == (1609, 1288)
        ref = image.convert("RGB")
    actual = paint(pressed="new")
    # The host has resampled the guest at just under 2x. Sample the center
    # of each cell, anchoring the title buttons separately to the right edge.
    palette = (0, 0x808080, 0xc0c0c0, 0xffffff, 0x000080, 0x808000,
               0xffff00, 0x800000, 0x800080)
    for key, (x, y, w, h) in face.layout(572).items():
        if key in ("icon", "title", "new"):
            # New Window is momentary. The original checked button had a
            # stippled background for the now retired transparency option.
            continue
        for i in range(x, x+w):
            u = round(1097.75 + 1.99*(i-516) if y == 6 else 69.99 + 1.993*i)
            for j in range(y, y+h):
                r, g, b = ref.getpixel((u, round(195.5 + 1.996*j)))
                expected = min(palette, key=lambda p: (r-(p >> 16))**2 +
                               (g-(p >> 8 & 255))**2 + (b-(p & 255))**2)
                assert actual(i, j) == 0xff000000 | expected, (key, i, j)
    for i in range(90):
        for j in range(11):
            ink = ref.getpixel((round(119.75 + 1.995*i), 211 + 2*j))[0] > 122
            assert (actual(25+i, 8+j) == 0xffffffff) == ink, (i, j)
    print("PASS reference title lettering, three caption buttons and seven toolbar controls")

    for row, text in ((0, "Libraries [.lib]:"), (1, "Definition"),
                      (2, "Microsoft (R) Windows Resource Compiler Version 4.00")):
        mask = font.getmask(text)
        w, h = mask.size
        assert w == len(text)*7 and 9 <= h <= 12
        for i in range(w):
            for j in range(h):
                sample = (round(81.99 + 1.993*i), round(301.4 + 1.995*(row*12+j)))
                assert (ref.getpixel(sample)[0] > 95) == bool(mask[j*w+i]), (text[i//7], i, j)
    print("PASS W99 glyphs against three lines of the supplied console")


if __name__ == "__main__":
    check_layout()
    check_states()
    check_console()
    terminal_font = check_font()
    check_default()
    if len(sys.argv) > 1 and sys.argv[1] != "-":
        check_reference(sys.argv[1], terminal_font)
