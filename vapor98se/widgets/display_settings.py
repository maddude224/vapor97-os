"""Vapor98 SE desktop preferences, shared by the shell and Display Properties."""
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
import json
from pathlib import Path
import tempfile

PATH = Path.home() / ".config/vapor98se/display.json"
FONTS = ("MS Sans Serif", "Arial", "Courier New", "Tahoma", "Times New Roman", "Verdana")
PLACEMENTS = ("Top Left", "Top Center", "Top Right", "Left", "Center", "Right",
              "Bottom Left", "Bottom Center", "Bottom Right")
SIZES = (15, 25, 40, 60, 90)
MAX_WEB = 6
# Desktop, active caption, caption gradient, selection, menu.
SCHEMES = {
    "Windows Standard": (0x008080, 0x000080, 0x1084d0, 0x000080, 0xc0c0c0),
    "Desert": (0xa28d68, 0x886014, 0xb99860, 0x805a11, 0xe2d5b1),
    "Maple": (0x668066, 0x800000, 0xc06a55, 0x800000, 0xd7d1ba),
    "Rainy Day": (0x566a7a, 0x374f64, 0x8098ac, 0x374f64, 0xc5cbd1),
    "Rose": (0x806060, 0x800040, 0xc880a0, 0x800040, 0xe0c0c0),
    "Slate": (0x506070, 0x203040, 0x708090, 0x203040, 0xb0b8c0),
    "Spruce": (0x406058, 0x004040, 0x52827a, 0x004040, 0xb6c6c0),
    "Storm": (0x505060, 0x404060, 0x70709a, 0x404060, 0xc0c0d0),
    "Wheat": (0x808060, 0x707040, 0xb5b574, 0x606032, 0xd8d8c0),
}
# Size, primary colour, gradient colour, text colour, typeface.
ITEMS = {
    "3D Objects": (None, "menu", None, "menu_text", None),
    "Active Title Bar": ("caption_size", "caption", "caption_end", "caption_text", "caption"),
    "Desktop": (None, "desktop", None, None, None),
    "Icon": ("icon_size", None, None, "icon_color", "icon"),
    "Inactive Title Bar": ("caption_size", "inactive", "inactive_end", "inactive_text", "caption"),
    "Menu": ("menu_size", "menu", None, "menu_text", "menu"),
    "Message Box": (None, None, None, "message_text", "message"),
    "Scrollbar": ("scroll_size", "scroll", None, None, None),
    "Selected Items": ("menu_size", "selection", None, "selection_text", "menu"),
    "Window": (None, "window", None, "window_text", None),
}
STYLE = {name for fields in ITEMS.values() for name in fields[:4] if name and name != "desktop"} | {"fonts"}


@dataclass(frozen=True)
class Preferences:
    animate: bool = True
    large_icons: bool = False
    hide_icons: bool = False
    high_color: bool = True
    smooth: bool = False
    drag_full: bool = False
    icon_overrides: dict = field(default_factory=dict)
    web: bool = False
    web_items: tuple = ()
    single_click: bool = False
    scheme: str = "Windows Standard"
    custom: dict = field(default_factory=dict)
    selection: int = 0x000080
    selection_text: int = 0xffffff
    menu: int = 0xc0c0c0
    menu_text: int = 0
    menu_size: int = 18
    caption: int = 0x000080
    caption_end: int = 0x1084d0
    caption_text: int = 0xffffff
    inactive: int = 0x808080
    inactive_end: int = 0xb5b5b5
    inactive_text: int = 0xc0c0c0
    caption_size: int = 18
    message_text: int = 0
    scroll: int = 0xc0c0c0
    scroll_size: int = 16
    window: int = 0xffffff
    window_text: int = 0
    icon_size: int = 32
    icon_color: int = 0xffffff
    fonts: dict = field(default_factory=dict)

    def font(self, name):
        return self.fonts.get(name, ("MS Sans Serif", 8, name == "caption", False))

    @property
    def icon_font(self):
        return self.font("icon")[0]

    @property
    def icon_pt(self):
        return self.font("icon")[1]

    @property
    def icon_bold(self):
        return self.font("icon")[2]

    @property
    def icon_italic(self):
        return self.font("icon")[3]

    def style(self, desktop):
        return {name: getattr(self, name) for name in STYLE} | {"desktop": desktop}

    def select_scheme(self, name):
        if name in SCHEMES:
            desktop, start, end, selection, menu = SCHEMES[name]
            style = replace(Preferences(), caption=start, caption_end=end,
                            selection=selection, menu=menu).style(desktop)
        else:
            style = self.custom[name].copy()
        desktop = style.pop("desktop")
        return replace(self, scheme=name, **style), desktop


def stamp():
    try:
        return PATH.stat().st_mtime_ns
    except OSError:
        return None


@lru_cache(maxsize=1)
def _applied(path, modified):
    return load()


def custom_caption(cr, bounds, title, active, left=3, buttons=36):
    """Override a property sheet's original measured caption only for edited schemes."""
    p = _applied(PATH, stamp())
    start, end, ink = ((p.caption, p.caption_end, p.caption_text) if active else
                       (p.inactive, p.inactive_end, p.inactive_text))
    original = (0x000080, 0x1084d0, 0xffffff) if active else (0x808080, 0xc0c0c0, 0xc0c0c0)
    if ((start, end, ink) == original and p.font("caption") == ("MS Sans Serif", 8, True, False)
            and p.caption_size == 18):
        return False
    import cairo
    from display_preview import _sample
    x, y, width, height = bounds
    cr.save()
    cr.rectangle(x, y, width, height)
    cr.clip()
    gradient = cairo.LinearGradient(x, 0, x+max(1, width-buttons), 0)
    for index, rgb in enumerate((start, end)):
        gradient.add_color_stop_rgb(index, *((rgb >> bit & 255)/255 for bit in (16,8,0)))
    cr.set_source(gradient)
    cr.paint()
    _sample(cr, p, "caption", title, x+left, y+(height-10)//2, width-buttons-left-2, ink)
    cr.restore()
    return True


def _validate(raw):
    if not isinstance(raw, dict):
        raise ValueError("Invalid display settings")
    result = {}
    for key, default in asdict(Preferences()).items():
        value = raw.get(key, default)
        if type(default) is bool and type(value) is bool:
            result[key] = value
        elif type(default) is int and type(value) is int:
            low, high = (0, 0xffffff)
            if key.endswith("_size"):
                low, high = (16, 48) if key == "icon_size" else (12, 24)
            if low <= value <= high:
                result[key] = value
    result["fonts"] = {
        k: tuple(v) for k, v in raw.get("fonts", {}).items()
        if k in ("icon", "menu", "caption", "message") and isinstance(v, (list, tuple))
        and len(v) == 4 and v[0] in FONTS and type(v[1]) is int and 6 <= v[1] <= 18
        and type(v[2]) is type(v[3]) is bool
    }
    result["icon_overrides"] = {
        k: v for k, v in raw.get("icon_overrides", {}).items()
        if isinstance(v, str) and Path(v).is_absolute() and Path(v).suffix.lower() == ".png"
    }
    result["web_items"] = tuple(
        tuple(item) for item in raw.get("web_items", ())[:MAX_WEB]
        if isinstance(item, (tuple, list)) and len(item) == 4 and isinstance(item[0], str)
        and Path(item[0]).is_absolute() and type(item[1]) is bool and type(item[2]) is int
        and 0 <= item[2] < len(PLACEMENTS) and item[3] in SIZES
    )
    custom = {}
    for name, style in raw.get("custom", {}).items():
        if (isinstance(name, str) and 0 < len(name) <= 30 and name not in SCHEMES
                and isinstance(style, dict) and style.keys() == STYLE | {"desktop"}
                and type(style["desktop"]) is int and 0 <= style["desktop"] <= 0xffffff):
            data = _validate(style)
            custom[name] = data.style(style["desktop"])
    name = raw.get("scheme", "Windows Standard")
    result["custom"] = custom
    result["scheme"] = name if name in SCHEMES or name in custom else ""
    return Preferences(**result)


def load():
    try:
        return _validate(json.loads(PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        return Preferences()


def update(**changes):
    """Merge changed fields, preserving changes from the desktop context menu."""
    value = _validate(asdict(replace(load(), **changes)))
    PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=PATH.parent, mode="w", delete=False, encoding="utf-8") as f:
        json.dump(asdict(value), f)
    Path(f.name).replace(PATH)
    return value


@lru_cache(maxsize=MAX_WEB)
def _web_image(path, stamp, width, height):
    from PIL import Image, ImageOps
    import cairo
    with Image.open(path) as source:
        if source.width * source.height > 50_000_000:
            raise ValueError("Image too large.")
        source.thumbnail((width, height))
        image = ImageOps.exif_transpose(source).convert("RGBA").convert("RGBa")
        pixels = bytearray(image.tobytes("raw", "BGRa"))
        return cairo.ImageSurface.create_for_data(pixels, cairo.FORMAT_ARGB32,
                                                  image.width, image.height, image.width * 4)


def paint_web(cr, width, height, prefs):
    """Paint local Active Desktop pictures. Never render scripts or remote content."""
    if not prefs.web:
        return
    from display_background import browse_file, IMAGES
    for source, checked, position, percent in prefs.web_items:
        if not checked:
            continue
        try:
            path = browse_file(Path(source))
            if path.suffix.lower() not in IMAGES:
                continue
            tile = _web_image(path, path.stat().st_mtime_ns,
                              max(1, width * percent // 100), max(1, height * percent // 100))
        except (OSError, ValueError, RuntimeError, OverflowError):
            continue
        w, h = tile.get_width(), tile.get_height()
        row, col = divmod(position, 3)
        cr.save()
        cr.set_source_surface(tile, (width - w) * col // 2, (height - h) * row // 2)
        cr.paint()
        cr.restore()
