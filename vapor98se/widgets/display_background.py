"""Local wallpaper catalog, preview surfaces and Omarchy's background handoff."""
from dataclasses import asdict, dataclass
from functools import lru_cache
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import unquote, urlsplit

import cairo
import display_patterns as tiles

HERE = Path(__file__).resolve().parent
HOME = Path.home()
CURRENT = HOME / ".local/state/omarchy/current"
STATE = HOME / ".local/state/vapor98se/display"
THEME = HOME / ".config/omarchy/themes/vapor98se/backgrounds"
CUSTOM = HOME / ".config/omarchy/backgrounds/vapor98se"
IMAGES = {".bmp", ".png", ".jpg", ".jpeg", ".gif", ".webp"}
VIDEOS = {".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi"}
HTML = {".htm", ".html"}
MODES = ("Center", "Tile", "Stretch", "Fit", "Fill")
EFFECTS = ("None", "Blue tint", "Dim", "Scan lines")
TEAL = 0x008080
PIXEL = "0-memphis-pixel.png"
NAMES = {PIXEL: "Memphis Beta (Pixel)", "0-memphis.png": "Memphis Beta",
         "0-memphis-97.png": "Memphis 97 (Sky)",
         "0-skyline.png": "Skyline", "1-orbit.png": "Orbit",
         "2-skyline-amiga.png": "Skyline (Amiga)", "3-orbit-amiga.png": "Orbit (Amiga)"}


@dataclass(frozen=True)
class Choice:
    key: str
    label: str

    @property
    def movie(self):
        return Path(self.key).suffix.lower() in VIDEOS

    @property
    def default(self):
        if self.key == "none":
            return "Center"
        return "Tile" if self.key in tiles.WALLPAPERS and self.key != "1stboot" else "Fill"


@dataclass(frozen=True)
class Options:
    key: str = "none"
    mode: str = "Center"
    pattern: str = "None"
    color: int = TEAL
    effect: str = "None"


def command(*args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, timeout=15, **kwargs).stdout


def monitor():
    outputs = json.loads(command("hyprctl", "-j", "monitors"))
    info = max(outputs, key=lambda m: m["width"] / m["scale"])
    w, h = info["width"], info["height"]
    if info.get("transform", 0) % 2:
        w,h = h,w
    return (w,h), info


def user_file(path):
    return Choice(str(path.absolute()), path.stem)


def catalog():
    items = [Choice("none", "(None)")]
    items.extend(Choice(n,n) for n in tiles.WALLPAPERS[:5])
    items.append(Choice(str(HERE / "clouds.jpg"), "Clouds"))
    items.extend(Choice(n,n) for n in tiles.WALLPAPERS[5:])
    found = set()
    for folder in (CURRENT / "theme/backgrounds", THEME, CUSTOM):
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
            if path.suffix.lower() not in IMAGES | VIDEOS or not path.is_file():
                continue
            # Prefer the active Omarchy copy when the same theme file occurs twice.
            if folder == THEME and path.name in found:
                continue
            label = NAMES.get(path.name, path.stem) if folder != CUSTOM else path.stem
            items.append(Choice(str(path), label if path.name not in found else label + " (User)"))
            found.add(path.name)
    return items


def load_options(items):
    current = (CURRENT / "background").resolve()
    try:
        saved = json.loads((STATE / "settings.json").read_text())
        prev = Options(**saved["selection"])
        if (saved["file"] == str(current) and current.is_file() and
                prev.mode in MODES and prev.pattern in tiles.PATTERNS and prev.effect in EFFECTS
                and isinstance(prev.color, int)):
            if any(item.key == prev.key for item in items):
                return prev
            if Path(prev.key).is_absolute() and Path(prev.key).is_file():
                items.append(user_file(Path(prev.key)))
                return prev
    except (OSError, KeyError, TypeError, ValueError):
        pass
    for item in items:
        if item.key.startswith("/") and Path(item.key).resolve() == current:
            return Options(item.key, item.default)
    if current.is_file() and current.suffix.lower() in IMAGES | VIDEOS:
        items.append(user_file(current))
        return Options(str(current), "Fill")
    return Options()


class LocalImage(HTMLParser):
    """Accept a document's local background or first local image, never run HTML."""
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        if tag in ("body", "img"):
            ref = dict(attrs).get("background" if tag == "body" else "src")
            if ref:
                self.paths.append(ref)


def browse_file(path):
    path = path.resolve(strict=True)
    if path.suffix.lower() in HTML:
        parser = LocalImage()
        with path.open("r", encoding="utf-8", errors="replace") as stream:
            parser.feed(stream.read(1_000_000))
        for src in parser.paths:
            url = urlsplit(src)
            if url.scheme or url.netloc:
                continue
            image = (path.parent / unquote(url.path)).resolve()
            if image.is_relative_to(path.parent) and image.suffix.lower() in IMAGES and image.is_file():
                return image
        raise ValueError("This document has no local picture in its folder.")
    if not path.is_file() or path.suffix.lower() not in IMAGES | VIDEOS:
        raise ValueError("Please select a supported picture or movie.")
    return path


@lru_cache(maxsize=4)
def picture(key, modified):
    if key in tiles.WALLPAPERS:
        return tiles.tile(key)
    path = Path(key)
    if path.suffix.lower() in VIDEOS:
        frame = command("ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file",
                        "-i", str(path), "-an", "-frames:v", "1", "-vf", "scale=480:-1",
                        "-f", "image2pipe", "-vcodec", "png", "-")
        return cairo.ImageSurface.create_from_png(BytesIO(frame))
    from PIL import Image, ImageOps
    with Image.open(path) as original:
        if original.width * original.height > 50000000:
            raise ValueError("This picture is too large to preview.")
        image = ImageOps.exif_transpose(original).convert("RGBA")
        pixels = bytearray(image.convert("RGBa").tobytes("raw", "BGRa"))
        return cairo.ImageSurface.create_for_data(pixels, cairo.FORMAT_ARGB32,
                                                  image.width, image.height, image.width*4)


def paint(cr, options, size, preview=False):
    """Render the selected display mode in physical output coordinates."""
    w,h = size
    tiles.draw_pattern(cr, options.pattern, w,h, options.color)
    if options.key != "none":
        stamp = Path(options.key).stat().st_mtime_ns if options.key.startswith("/") else 0
        source = picture(options.key, stamp)
        sw,sh = source.get_width(), source.get_height()
        sx,sy = w/sw, h/sh
        mode = options.mode
        if mode == "Fill":
            sx = sy = max(sx,sy)
        elif mode == "Fit":
            sx = sy = min(sx,sy)
        elif mode in ("Tile", "Center"):
            sx = sy = 1
        cr.save()
        if mode != "Tile":
            cr.translate(round((w-sw*sx)/2), round((h-sh*sy)/2))
        cr.scale(sx,sy)
        cr.set_source_surface(source, 0,0)
        if mode == "Tile":
            cr.get_source().set_extend(cairo.EXTEND_REPEAT)
            cr.paint()
        else:
            cr.get_source().set_extend(cairo.EXTEND_PAD)
            cr.get_source().set_filter(cairo.FILTER_BEST if preview else cairo.FILTER_GOOD)
            cr.rectangle(0,0,sw,sh)
            cr.fill()
        cr.restore()
    if options.effect == "Scan lines":
        cr.set_source_rgba(0,0,0,.28)
        for y in range(1,h,3):
            cr.rectangle(0,y,w,1)
        cr.fill()
    elif options.effect != "None":
        cr.set_source_rgba(*((0,.16,.64,.28) if options.effect=="Blue tint" else (0,0,0,.38)))
        cr.paint()


def preview(options, size):
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, 152,112)
    cr = cairo.Context(surface)
    if options.key == "none":
        paint(cr,options,(152,112),True)
    else:
        w,h = size
        scale = min(152/w,112/h)
        cr.set_source_rgb(.035,.04,.055)
        cr.paint()
        cr.translate(round((152-w*scale)/2),round((112-h*scale)/2))
        cr.scale(scale,scale)
        cr.rectangle(0,0,w,h)
        cr.clip()
        paint(cr,options,size,True)
    return surface


def assert_theme():
    if (CURRENT / "theme.name").read_text().strip() != "vapor98se":
        raise RuntimeError("Switch back to Vapor98 SE before changing its background.")


def apply(options, size):
    assert_theme()
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    plain_fill = options.key.startswith("/") and options.mode=="Fill" and options.effect=="None"
    native_pixel = plain_fill and Path(options.key) in (CURRENT / "theme/backgrounds" / PIXEL, THEME / PIXEL)
    if plain_fill and not native_pixel:
        path = browse_file(Path(options.key))
        # A renamed or corrupt file must not become Omarchy's active background.
        if path.suffix.lower() in IMAGES:
            picture(str(path), path.stat().st_mtime_ns)
    else:
        if Path(options.key).suffix.lower() in VIDEOS:
            raise ValueError("Movies use Fill with no effects.")
        # Rotate two private files. The compositor may still be reading the previous one.
        files = (STATE / "desktop-a.png", STATE / "desktop-b.png")
        path = files[1] if (CURRENT / "background").resolve()==files[0] else files[0]
        with tempfile.TemporaryDirectory(dir=STATE) as staging:
            rendered = Path(staging) / "wallpaper.png"
            if native_pixel:
                # Apply the dot pattern after scaling, on the physical output grid.
                renderer = ["bash", str(HERE / "display-pixel.sh"), options.key,
                            str(size[0]), str(size[1]), str(rendered)]
                subprocess.run(renderer, check=True, timeout=60)
            else:
                surface = cairo.ImageSurface(cairo.FORMAT_RGB24, *size)
                paint(cairo.Context(surface), options, size)
                surface.write_to_png(str(rendered))
            rendered.replace(path)
    assert_theme()
    command("omarchy-theme-bg-set", str(path))
    values = {"file": str(path), "selection": asdict(options)}
    with tempfile.NamedTemporaryFile(dir=STATE, mode="w", delete=False) as tmp:
        json.dump(values, tmp)
    Path(tmp.name).replace(STATE / "settings.json")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["--memphis-pixel"]:
        raise SystemExit("Usage: display_background.py --memphis-pixel")
    source = CURRENT / "theme/backgrounds" / PIXEL
    apply(Options(str(source), "Fill"), monitor()[0])
