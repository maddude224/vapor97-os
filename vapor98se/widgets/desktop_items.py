"""Icon hit testing, group moves, arrangement, and the Windows 9x selection frame."""
from functools import lru_cache
import json
from pathlib import Path
import tempfile

import cairo
import display_controls as ui
import display_type as font
from desktop import SHORTCUTS, GRID

STATE = Path.home() / ".config/vapor98se/desktop.json"
HOME_LABEL = STATE.with_name("computer-name")


def name_computer(value):
    value = value.strip()
    if not value or len(value)>48 or not value.isprintable() or "/" in value:
        raise ValueError("Enter a name of up to 48 characters.")
    HOME_LABEL.parent.mkdir(parents=True,exist_ok=True)
    HOME_LABEL.write_text(value)
    SHORTCUTS["home"] = (value,)


def read_name():
    try:
        name = HOME_LABEL.read_text().strip()
        if 0 < len(name) <= 48 and name.isprintable():
            SHORTCUTS["home"] = (name,)
    except OSError:
        pass


def box(a, b):
    x, y = a
    u, v = b
    return min(x, u), min(y, v), abs(u-x)+1, abs(v-y)+1


def touches(a, b):
    x, y, w, h = a
    l, t, r, d = b
    return x < l+r and l < x+w and y < t+d and t < y+h


@lru_cache(maxsize=12)
def dots(ink, paper=None):
    tile = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2, 2)
    cr = cairo.Context(tile)
    if paper is not None:
        ui.rect(cr, 0, 0, 2, 2, paper)
    ui.rect(cr, 0, 0, 1, 1, ink)
    ui.rect(cr, 1, 1, 1, 1, ink)
    pattern = cairo.SurfacePattern(tile)
    pattern.set_extend(cairo.EXTEND_REPEAT)
    pattern.set_filter(cairo.FILTER_NEAREST)
    return pattern


def outline(cr, bounds):
    # Classic one-pixel focus rectangle. Leave every interior pixel untouched.
    x, y, w, h = bounds
    cr.save()
    cr.set_source(dots(0, 0xffffff))
    cr.rectangle(x, y, w, h)
    if w > 2 and h > 2:
        cr.rectangle(x+1, y+1, w-2, h-2)
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    cr.fill()
    cr.restore()


def label(key):
    return " ".join(SHORTCUTS[key]) if key in SHORTCUTS else Path(key).name


def lines(key, limit):
    if key in SHORTCUTS and key!="home":
        return SHORTCUTS[key]
    name = label(key)
    if key.endswith(".desktop"):
        name = name[:-8]
    if font.width(name) <= limit:
        return (name,)
    cut = 1
    while cut < len(name) and font.width(name[:cut+1]) <= limit:
        cut += 1
    split = name.rfind(" ",0,cut+1)
    if split>0:
        cut = split
    return name[:cut], ui.clipped(name[cut:].lstrip(), limit)


def tile(key, kind, size, prefs):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surface)
    if key in SHORTCUTS:
        path = Path(__file__).with_name("desktop-" + key + ".png")
        try:
            raw = cairo.ImageSurface.create_from_png(prefs.icon_overrides.get(key, str(path)))
        except (OSError, cairo.Error):
            raw = cairo.ImageSurface.create_from_png(str(path))
        cr.scale(size / raw.get_width(), size / raw.get_height())
        cr.set_source_surface(raw)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
    else:
        import explorer_icons
        explorer_icons.draw(cr, kind, 0, 0, size)
    if not prefs.high_color:
        data = surface.get_data()
        for i in range(0, len(data), 4):
            if data[i+3]:
                peak = 255 if max(data[i:i+3]) >= 196 else 128
                for j in range(i, i+3):
                    data[j] = peak if data[j] >= peak//2 else 0
        surface.mark_dirty()
    return surface


def write(value):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=STATE.parent, delete=False) as f:
        json.dump(value, f)
    Path(f.name).replace(STATE)


class Board:
    """Persistent icon positions in work-area coordinates. Never scale saved locations."""
    def __init__(self, width, height, reserved, prefs, items):
        self.width, self.height, self.reserved = width, height, reserved
        self.prefs, self.items = prefs, items
        self.size = 48 if prefs.large_icons else prefs.icon_size
        self.line = max(13, round(prefs.icon_pt * 1.4) + 2)
        self.dx = max(GRID, self.size + 12, round(GRID*prefs.icon_pt/9))
        self.dy = max(GRID, self.size + 10 + 2*self.line)
        self.positions, self.auto, self.order = {}, False, ""
        try:
            data = json.loads(STATE.read_text())
            self.auto = data.get("auto") is True
            self.order = data.get("order", "")
            stored = data.get("positions", {})
            step = data.get("step", [GRID, GRID])
            if (not isinstance(step, list) or len(step) != 2 or
                    not all(type(s) is int and s > 0 for s in step)):
                step = [GRID, GRID]
            for key in items:
                pair = stored.get(key)
                if isinstance(pair, list) and len(pair) == 2 and all(type(v) is int for v in pair):
                    x, y = pair
                    # Only reflow icons that were on the grid. Freehand placements
                    # stay at their exact coordinates when changing icon size.
                    if x % step[0] == 0 and (y-2) % step[1] == 0:
                        x, y = x//step[0]*self.dx, (y-2)//step[1]*self.dy+2
                    self.positions[key] = x, y
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self.undo = None
        self.layout()
        self.icons = {k: tile(k, t, self.size, prefs) for k, t in items.items() if k in self.positions}

    def save(self):
        write(dict(auto=self.auto, order=self.order, step=[self.dx,self.dy], positions=self.positions))

    def snapshot(self):
        self.undo = self.positions.copy(), self.auto, self.order

    def restore(self):
        if self.undo:
            self.positions, self.auto, self.order = self.undo
            self.undo = None
            self.save()

    def bounds(self, pos):
        return *pos, self.dx, self.size + 6 + 2*self.line

    def valid(self, pos):
        x, y, w, h = self.bounds(pos)
        return (x >= 0 and y >= 0 and x+w <= self.width and y+h <= self.height
                and not any(touches((x, y, w, h), r) for r in self.reserved))

    def sort(self, key):
        title = label(key).casefold()
        if self.order == "type":
            return self.items[key], title
        if self.order in ("size", "date"):
            try:
                st = Path(key).lstat() if key not in SHORTCUTS else None
                return (0 if not st else st.st_size if self.order == "size" else -st.st_mtime), title
            except OSError:
                return 0, title
        return title

    def layout(self, mode=""):
        old, self.positions = self.positions, {}
        keys = list(self.items)
        grid = [(x, y) for x in range(0, self.width-self.dx+1, self.dx)
                for y in range(2, self.height-self.bounds((0, 0))[3]+1, self.dy)
                if self.valid((x, y))]
        if self.auto or mode == "sort":
            if self.order:
                keys.sort(key=self.sort)
            elif old:
                keys.sort(key=lambda k: old.get(k, (self.width, self.height)))
            self.positions = dict(zip(keys, grid))
            return
        if mode == "line":
            for key, (x, y) in old.items():
                if key in keys and grid:
                    best = min(grid, key=lambda p: (p[0]-x)**2+(p[1]-y)**2)
                    self.positions[key] = best
                    grid.remove(best)
        else:
            for k, p in old.items():
                if k in keys and self.valid(p) and not self.conflict(p):
                    self.positions[k] = p
        available = (pos for pos in grid if not self.conflict(pos))
        for key in keys:
            if key not in self.positions:
                p = next(available, None)
                if p is None:
                    break
                self.positions[key] = p

    def conflict(self, pos, excluded=()):
        return any(k not in excluded and touches(self.bounds(pos), self.bounds(p))
                   for k, p in self.positions.items())

    def move(self, selected, delta):
        if self.auto or not selected:
            return False
        dx, dy = delta
        targets = {k: (self.positions[k][0]+dx, self.positions[k][1]+dy) for k in selected}
        if any(not self.valid(p) or self.conflict(p, selected) for p in targets.values()):
            return False
        self.snapshot()
        self.positions.update(targets)
        self.save()
        return True

    def hits(self, bounds):
        found = set()
        for k, (x, y) in self.positions.items():
            caption = lines(k, self.dx-4)
            width = min(self.dx, max(map(font.width, caption))*self.prefs.icon_pt//8 + 6)
            if touches(bounds, (x+(self.dx-self.size)//2, y, self.size, self.size)) or touches(
                    bounds, (x+(self.dx-width)//2, y+self.size+3, width, len(caption)*self.line+2)):
                found.add(k)
        return found

    def draw(self, cr, key, selected, focus, ghost=False):
        p = self.prefs
        x, y = self.positions[key]
        ix = x+(self.dx-self.size)//2
        art = self.icons[key]
        cr.set_source_surface(art, ix, y)
        if ghost:
            cr.mask(dots(0))
            return
        cr.paint()
        if selected:
            cr.set_source(dots(p.selection))
            cr.mask_surface(art, ix, y)
        for i, line in enumerate(lines(key, self.dx-4)):
            baseline = y + self.size + 6 + self.line*i
            cr.save()
            cr.rectangle(x, baseline-3, self.dx, self.line+3)
            cr.clip()
            bitmap = p.font("icon") == ("MS Sans Serif", 8, False, False) and not p.smooth
            if bitmap:
                width = font.width(line)
                draw = lambda x0, y0, color: font.draw(cr, line, x0, y0, color)
            else:
                cr.select_font_face("Sans" if p.icon_font == "MS Sans Serif" else p.icon_font,
                                    int(p.icon_italic), int(p.icon_bold))
                cr.set_font_size(p.icon_pt*4/3)
                options = cr.get_font_options()
                options.set_antialias(cairo.ANTIALIAS_GRAY if p.smooth else cairo.ANTIALIAS_NONE)
                cr.set_font_options(options)
                width = round(cr.text_extents(line).x_advance)
                def draw(x0, y0, color):
                    cr.set_source_rgb((color >> 16)/255, ((color >> 8)&255)/255, (color&255)/255)
                    cr.move_to(x0, y0+self.line-4)
                    cr.show_text(line)
            left = x+(self.dx-width)//2
            if selected:
                bounds = left-2, baseline-2, width+4, self.line+1
                ui.rect(cr, *bounds, p.selection)
                if focus:
                    ui.focus_rect(cr, bounds, p.selection_text)
            else:
                draw(left+1, baseline+1, 0)
            draw(left, baseline, p.selection_text if selected else p.icon_color)
            cr.restore()
