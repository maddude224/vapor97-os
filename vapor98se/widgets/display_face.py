"""Display Properties frame in the reference's native 404 × 448 pixel grid."""
import cairo
from display_type import draw as _label

WIDTH, HEIGHT = 404, 448
TABS = ((9, 83), (83, 158), (158, 228), (228, 273), (273, 315), (315, 368))
_NAMES = ("Background", "Screen Saver", "Appearance", "Effects", "Web", "Settings")
_LABEL_X = (18, 88, 164, 235, 279, 322)
_BLACK, _SHADOW, _FACE, _LIGHT, _WHITE = 0, 0x808080, 0xC0C0C0, 0xDFDFDF, 0xFFFFFF

# Caption glyphs are bolder than the property sheet labels. Each column
# starts with bit 0 at the cap line, with two extra pixels for descenders.
_BOLD = {
    "D": (0x1FF, 0x1FF, 0x101, 0x101, 0x183, 0xFE, 0x7C),
    "P": (0x1FF, 0x1FF, 0x11, 0x11, 0x11, 0x1F, 0xE),
    "a": (0xC0, 0x1E8, 0x128, 0x128, 0x1F8, 0x1F0),
    "e": (0xF0, 0x1F8, 0x128, 0x128, 0x1B8, 0xB0),
    "i": (0x1F9, 0x1F9),
    "l": (0x1FF, 0x1FF),
    "o": (0xF0, 0x1F8, 0x108, 0x108, 0x1F8, 0xF0),
    "p": (0x7F8, 0x7F8, 0x108, 0x108, 0x1F8, 0xF0),
    "r": (0x1F8, 0x1F8, 8),
    "s": (0x90, 0x1B8, 0x168, 0x1D8, 0x90),
    "t": (0xFE, 0x1FE, 0x108),
    "y": (0x400, 0x478, 0x7F8, 0x380, 0xF8, 0x78),
    "?": (6, 7, 0x1B1, 0x1B9, 0xF, 6),
}


def _rect(cr, color, x, y, w=1, h=1):
    cr.set_source_rgb((color >> 16) / 255, (color >> 8 & 255) / 255, (color & 255) / 255)
    cr.rectangle(x, y, w, h)
    cr.fill()


def _bevel(cr, x, y, w, h, upper, lower):
    _rect(cr, upper, x, y, w - 1)
    _rect(cr, upper, x, y, 1, h - 1)
    _rect(cr, lower, x + w - 1, y, 1, h)
    _rect(cr, lower, x, y + h - 1, w)


def _bold(cr, word, x, y, color):
    for ch in word:
        if ch == "y":
            x -= 1  # Descender reaches under the previous glyph.
        for mask in _BOLD[ch]:
            for bit in range(mask.bit_length()):
                if mask & (1 << bit):
                    _rect(cr, color, x, y + bit)
            x += 1
        x += 2 if ch == "D" else 1


def _caption(cr, pressed, active=True):
    from display_settings import custom_caption
    # Two-pixel bands are aligned to the window, with a one-pixel band
    # at each end. The final button strip is a solid blue.
    for i in range(1, 183):
        r, g, b = (i * step // 128 for step in (11, 91, 55))
        _rect(cr, (r << 16) | (g << 8) | (128 + b), max(3, i * 2), 3,
              1 if i in (1, 182) else 2, 18)
    _rect(cr, 0x1084D0, 365, 3, 36, 18)
    if not active:
        _rect(cr, _SHADOW, 3,3,398,18)
    _bold(cr, "Display", 6, 7, _WHITE if active else _FACE)
    _bold(cr, "Properties", 51, 7, _WHITE if active else _FACE)
    custom_caption(cr, (3, 3, 398, 18), "Display Properties", active)

    for x, name in ((365, "help"), (383, "close")):
        down = int(pressed == name)
        _rect(cr, _FACE, x, 5, 16, 14)
        if down:
            _bevel(cr, x, 5, 16, 14, _BLACK, _WHITE)
            _bevel(cr, x + 1, 6, 14, 12, _SHADOW, _LIGHT)
        else:
            _bevel(cr, x, 5, 16, 14, _WHITE, _BLACK)
            _bevel(cr, x + 1, 6, 14, 12, _LIGHT, _SHADOW)
        if name == "help":
            _bold(cr, "?", x + 5 + down, 7 + down, _BLACK)
        else:
            for i in range(7):
                _rect(cr, _BLACK, x + 4 + i + down, 8 + i + down, 2)
                _rect(cr, _BLACK, x + 10 - i + down, 8 + i + down, 2)


def _tabs(cr, selected):
    _bevel(cr, 9, 49, 386, 360, _WHITE, _BLACK)
    _bevel(cr, 10, 50, 384, 358, _LIGHT, _SHADOW)
    # The active tab overlaps its neighbors by two pixels and opens
    # directly onto the page, covering the top bevel.
    spans = ((11, 81), (81, 158), *TABS[2:])
    for i in [k for k in range(len(spans)) if k != selected] + [selected]:
        left, right = spans[i]
        active = i == selected
        top = 29 if active else 31
        if active:
            left -= 2
            right += 2
            _rect(cr, _FACE, left + 2, top + 2, right - left - 4, 49 - top)
        w = right - left
        _rect(cr, _WHITE, left + 2, top, w - 4)
        _rect(cr, _WHITE, left + 1, top + 1)
        _rect(cr, _WHITE, left, top + 2, 1, 47 - top + active)
        _rect(cr, _LIGHT, left + 2, top + 1, w - 4)
        _rect(cr, _LIGHT, left + 1, top + 2, 1, 47 - top + active)
        _rect(cr, _BLACK, right - 2, top + 1)
        _rect(cr, _BLACK, right - 1, top + 2, 1, 47 - top + active)
        _rect(cr, _SHADOW, right - 2, top + 2, 1, 47 - top + active)
        if active:
            _rect(cr, _FACE, left + 2, 49, w - 4)
            _rect(cr, _FACE, left + 2, 50, w - 2)
        _label(cr, _NAMES[i], _LABEL_X[i], top + 5)


def monitor(cr):
    """CRT enclosure. The preview surface occupies (126, 77, 152, 112)."""
    # Alternating light and shade pixels around the two-pixel outer rim.
    _rect(cr, _FACE, 112, 62, 180, 142)
    _rect(cr, _WHITE, 111, 60, 182, 2)
    _rect(cr, _WHITE, 110, 61, 2, 144)
    _rect(cr, _WHITE, 112, 62, 1, 2)
    _rect(cr, _SHADOW, 293, 61, 1, 144)
    _rect(cr, _SHADOW, 292, 62, 1, 143)
    _rect(cr, _SHADOW, 112, 204, 181)
    _rect(cr, _SHADOW, 111, 205, 182)
    _rect(cr, _SHADOW, 111, 206)
    _rect(cr, _BLACK, 112, 206, 181)
    _rect(cr, _BLACK, 293, 205)
    for x in range(113, 292):
        _rect(cr, _WHITE, x, 63 - x % 2)
    for x in range(115, 290):
        _rect(cr, _SHADOW, x, 202 + x % 2)
    for y in range(64, 204):
        _rect(cr, _WHITE, 113 - y % 2, y)
        _rect(cr, _SHADOW, 291 - (y % 2 if y < 203 else 0), y)
    _bevel(cr, 124, 75, 156, 116, _SHADOW, _WHITE)
    _bevel(cr, 125, 76, 154, 114, _BLACK, _SHADOW)
    _rect(cr, 0x008080, 126, 77, 152, 112)

    # Angled lower lip, recessed switch and green power light.
    _rect(cr, _SHADOW, 158, 207, 1, 2)
    _rect(cr, _SHADOW, 161, 207, 84, 2)
    _rect(cr, _BLACK, 245, 207, 1, 4)
    _rect(cr, _WHITE, 159, 209, 2, 2)
    for step in range(3):
        _rect(cr, _WHITE, 160 + step, 211 + step, 2)
    for step in range(6):
        _rect(cr, _SHADOW, 243 - step, 209 + step, min(2 + step, 3))
        _rect(cr, _BLACK, 245 - max(0, step - 1), 209 + step)
    _rect(cr, _SHADOW, 163, 213, 77, 2)
    _rect(cr, _BLACK, 165, 215, 76)
    _rect(cr, _BLACK, 214, 208, 4, 4)
    _rect(cr, _WHITE, 215, 209, 3, 3)
    _rect(cr, 0x00FF00, 215, 209, 2, 2)
    _rect(cr, _FACE, 221, 208, 11)
    _rect(cr, _WHITE, 221, 209, 1, 3)
    _rect(cr, _SHADOW, 222, 211, 10)
    _rect(cr, _SHADOW, 231, 209, 1, 2)

    # Pedestal and bottom foot.
    _rect(cr, _SHADOW, 166, 216, 1, 7)
    _rect(cr, _SHADOW, 169, 216, 68, 2)
    _rect(cr, _WHITE, 167, 218, 2, 5)
    _rect(cr, _SHADOW, 235, 218, 2, 5)
    _rect(cr, _BLACK, 237, 216, 1, 7)
    _rect(cr, _SHADOW, 147, 223, 109)
    _rect(cr, _SHADOW, 146, 224, 1, 4)
    _rect(cr, _SHADOW, 256, 224, 1, 4)
    _rect(cr, _SHADOW, 147, 228, 109)
    _rect(cr, _WHITE, 147, 224, 109)
    _rect(cr, _WHITE, 147, 225, 1, 3)


def draw(cr, tab=0, pressed=None, active=True):
    """Paint the shell and, for Background, the static controls."""
    cr.save()
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    _rect(cr, _FACE, 0, 0, WIDTH, HEIGHT)
    _bevel(cr, 0, 0, WIDTH, HEIGHT, _LIGHT, _BLACK)
    _bevel(cr, 1, 1, WIDTH - 2, HEIGHT - 2, _WHITE, _SHADOW)
    _caption(cr, pressed, active)
    _tabs(cr, tab)
    if tab == 0:
        monitor(cr)
        _bevel(cr, 24, 249, 357, 145, _SHADOW, _WHITE)
        _bevel(cr, 25, 250, 355, 143, _WHITE, _SHADOW)
        _rect(cr, _FACE, 31, 249, 52, 2)
        _label(cr, "Wallpaper", 33, 245)
        _label(cr, "Select an HTML Document or a picture:", 34, 268, mnemonic=0)
        _label(cr, "Display:", 295, 347, mnemonic=0)
    cr.restore()
