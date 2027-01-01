"""Web view, icon field and details pane in Explorer's client rectangle."""
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import cairo
import gi
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GdkPixbuf

import display_controls as ui
import display_type as font
import explorer_icons as icons
import explorer_model as model

WHITE, BLACK, NAVY = ui.WHITE, ui.BLACK, ui.NAVY
VIEWS = {"large": "Large Icons", "small": "Small Icons", "list": "List", "details": "Details"}
COLUMNS = {"name": "Name", "size": "Size", "kind": "Type", "mtime": "Modified"}

# Column masks for the three fixed web-view heading words in the SE references.
# Folder names outside the built-in places are typeset dynamically below.
_HEADINGS = {
    "Control": ("0 fc0 3ff0 7ff8 fffc f03c 1e01e 1c00e 1c00e 1c00e 1c00e 1e01e e01c f03c 0 0 "
                "3f00 7f80 ffc0 1ffe0 1e1e0 1c0e0 1c0e0 1e1e0 1ffe0 ffc0 7f80 3f00 0 0 0 "
                "1ffe0 1ffe0 1ffe0 1ffe0 c0 c0 e0 1ffe0 1ffe0 1ffc0 1ff80 0 0 e0 e0 7ffc fffc "
                "1fffc 1fffc 1c0e0 1c0e0 1c0e0 1c0e0 0 0 1ffe0 1ffe0 1ffe0 1ffe0 c0 e0 e0 e0 0 "
                "3f00 7f80 ffc0 1ffe0 1e1e0 1c0e0 1c0e0 1e1e0 1ffe0 ffc0 7f80 3f00 0 0 0 1ffff 1ffff 1ffff 1ffff"),
    "Panel": ("0 0 1fffe 1fffe 1fffe 1fffe e0e e0e e0e f1e ffe 7fc 3fc 1f0 0 0 7800 fdc0 1fce0 "
              "1fee0 1cee0 1c6e0 c6e0 1ffe0 1ffe0 1ffc0 1ff80 0 0 0 0 1ffe0 1ffe0 1ffe0 1ffe0 c0 c0 e0 "
              "1ffe0 1ffe0 1ffc0 1ff80 0 0 0 3f00 7f80 ffc0 ffc0 1ede0 1cce0 1cce0 1cce0 1cfe0 1cfc0 1efc0 ef00 0 0 0 1ffff 1ffff 1ffff 1ffff"),
    "My": "0 0 1fffe 1fffe 1fffe 1fffe 7e 3f8 fe0 1f80 1f00 fc0 3f8 7e 1fffe 1fffe 1fffe 1fffe 0 0 20 1e0 7e0 183fe0 1effe0 1fff00 1ff800 ff800 3ff00 7fe0 1fe0 7e0 e0 20",
    "Computer": (
        "0 fc0 3ff0 7ff8 fffc f03c 1e01e 1c00e 1c00e 1c00e 1c00e 1e01e e01c f03c 0 0 "
        "3f00 7f80 ffc0 1ffe0 1e1e0 1c0e0 1c0e0 1e1e0 1ffe0 ffc0 7f80 3f00 0 0 "
        "1ffe0 1ffe0 1ffe0 1ffe0 c0 c0 e0 e0 1ffe0 1ffe0 1ffc0 1ff80 c0 c0 e0 e0 1ffe0 1ffe0 1ffc0 1ff80 0 0 0 "
        "1fffe0 1fffe0 1fffe0 1fffe0 c0c0 1c0e0 1c0e0 1e1e0 1ffe0 ffe0 7fc0 3f00 0 0 0 "
        "7fe0 ffe0 1ffe0 1ffe0 1c000 1c000 c000 1ffe0 1ffe0 1ffe0 1ffe0 0 0 "
        "e0 e0 7ffc fffc 1fffc 1fffc 1c0e0 1c0e0 1c0e0 1c0e0 0 "
        "3f00 7f80 ffc0 ffc0 1ede0 1cce0 1cce0 1cce0 1cfe0 1cfc0 1efc0 ef00 0 0 0 "
        "1ffe0 1ffe0 1ffe0 1ffe0 c0 e0 e0 e0"),
    "Recycle Bin": (
        "0 0 1fffe 1fffe 1fffe 1fffe 70e f0e 1f0e 7f8e fffe 1fbfe 1f1fc 1e0f8 18000 10000 0 "
        "3f00 7f80 ffc0 ffc0 1ede0 1cce0 1cce0 1cce0 1cfe0 1cfc0 1efc0 ef00 0 0 "
        "3f00 7f80 ffc0 1ffe0 1e1e0 1c0e0 1c0e0 1c0e0 1c0e0 e1c0 0 "
        "20 1e0 7e0 183fe0 1effe0 1fff00 1ff800 ff800 3ff00 7fe0 1fe0 7e0 e0 20 0 "
        "3f00 7f80 ffc0 1ffe0 1e1e0 1c0e0 1c0e0 1c0e0 1c0e0 e1c0 0 0 0 1ffff 1ffff 1ffff 1ffff 0 0 "
        "3f00 7f80 ffc0 ffc0 1ede0 1cce0 1cce0 1cce0 1cfe0 1cfc0 1efc0 ef00 0 0 0 0 0 0 0 0 0 0 "
        "1fffe 1fffe 1fffe 1fffe 1c38e 1c38e 1c38e 1c38e 1e7fe 1fffe fffc fe38 3c00 0 0 0 "
        "1ffe7 1ffe7 1ffe7 1ffe7 0 0 0 1ffe0 1ffe0 1ffe0 1ffe0 c0 c0 e0 1ffe0 1ffe0 1ffc0 1ff80"),
}


def size_text(n):
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:g} {unit}" if unit == "bytes" else f"{n:.2f} {unit}"
        n /= 1024


def date_text(n):
    try:
        return datetime.fromtimestamp(n).strftime("%m/%d/%y %H:%M") if n else ""
    except (ValueError, OSError, OverflowError):
        return ""


def clean(text):
    # Linux names can contain newlines or undecodable bytes. Keep the original path for I/O.
    return "".join(c if c.isprintable() else "?" for c in text)


def lines(name, width):
    name = clean(name)
    if font.width(name) <= width:
        return [name]
    i = 1
    while i < len(name) and font.width(name[:i+1]) <= width:
        i += 1
    split = max(name.rfind(sep,0,i) for sep in (" ", "-", "_", "."))
    i = split+1 if split >= 2 else i
    if i > 1 and name[i-1]==".":
        i -= 1
    return [name[:i].rstrip(), ui.clipped(name[i:].lstrip(), width)]


@lru_cache(maxsize=1)
def clouds():
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(
        str(Path(__file__).with_name("clouds.jpg")), 288, 162, False)


def clip(cr, box):
    cr.save()
    cr.rectangle(*box)
    cr.clip()


def heading(cr, name, width, y):
    cr.save()
    cr.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    options = cairo.FontOptions()
    options.set_antialias(cairo.ANTIALIAS_NONE)
    cr.set_font_options(options)
    cr.set_font_size(22)
    cr.set_source_rgb(0, 0, 0)
    rows = {"My Computer":["My","Computer"], "Control Panel":["Control","Panel"],
            "File System (/)":["File System","(/)"]}.get(name,[name])
    for row in rows:
        if row in _HEADINGS:
            for i,mask in enumerate(_HEADINGS[row].split()):
                bits = int(mask,16)
                for j in range(bits.bit_length()):
                    if bits & (1<<j):
                        cr.rectangle(15+i,y+j,1,1)
            cr.fill()
            y += 25
            continue
        extent = cr.text_extents(row).width
        cr.save()
        cr.translate(15, y+17)
        if extent > width-22:
            cr.scale(max(.80,(width-22)/extent), 1)
            while len(row)>1 and cr.text_extents(row).width > (width-22)/.8:
                row = row[:-2]+"…"
        cr.move_to(0, 0)
        cr.show_text(row)
        cr.restore()
        y += 25
    cr.restore()
    return y+1


def side_content(cr, width, folder, selection, count, targets):
    Gdk.cairo_set_source_pixbuf(cr, clouds(), 0, 0)
    cr.paint()
    wash = cairo.LinearGradient(0,0,83,83)
    wash.add_color_stop_rgba(0,.36,.72,.94,.68)
    wash.add_color_stop_rgba(.48,.64,.85,1,.56)
    wash.add_color_stop_rgba(.81,.93,.97,1,.92)
    wash.add_color_stop_rgba(.98,1,1,1,1)
    cr.set_source(wash)
    cr.paint()
    icons.draw(cr, folder.icon, 15, 15)
    y = heading(cr, clean(folder.title), width, 56)
    stripe = cairo.LinearGradient(0, 0, width, 0)
    for pos, color in enumerate((0xFF0000, 0xFFD400, 0x11FF00, 0x00FFFF, 0x0066FF)):
        stripe.add_color_stop_rgb(pos/4, (color>>16)/255, (color>>8&255)/255, (color&255)/255)
    cr.set_source(stripe)
    cr.rectangle(0, y, width, 1)
    cr.fill()
    y += 25

    def paragraph(text, link=None):
        nonlocal y
        x = 15
        for word in text.split(" "):
            command = None
            if word.startswith("@"):
                word = word[1:]
                command = link
            word = ui.clipped(clean(word), width-22)
            w = font.width(word)
            if x > 15 and x+w > width-12:
                x = 15
                y += 13
            font.draw(cr, word, x, y, 0x0000ff if command else 0)
            if command:
                ui.rect(cr, x, y+10, w+1, 1, 0x0000ff)
                targets.append(((x, y-1, w+3, 13), command))
            x += w+4
        y += 26
    def caption(text, length, link=""):
        nonlocal y
        # The web pane used wider text than the native menu face.
        bold = len(link)
        string = text+link
        extra = length-font.width(string)-bold
        start = len(text)
        for i,c in enumerate(string):
            x = 15+font.width(string[:i+1])-font.width(c)+round(i*extra/max(1,len(string)-1))
            if i>=start:
                x += i-start
                font.draw(cr,c,x+1,y,0x0000ff)
                if i==start:
                    targets.append(((x,y-1,15+length-x,13),"readonly"))
                    ui.rect(cr,x,y+10,15+length-x,1,0x0000ff)
            font.draw(cr,c,x,y,0x0000ff if i>=start else 0)
        y += 13

    if folder.location == model.PANEL:
        if selection:
            paragraph(selection.name)
            paragraph(selection.kind)
        elif count:
            paragraph(f"{count} items selected.")
        return y
    if count > 1:
        paragraph(f"{count} items selected.")
    elif selection:
        paragraph(selection.name)
        paragraph(selection.kind)
        if not selection.is_dir:
            paragraph(size_text(selection.size))
        if selection.mtime:
            paragraph("Modified " + date_text(selection.mtime))
        if selection.original:
            paragraph("Original location")
            paragraph(selection.original)
        paragraph("@Properties", "properties")
    elif folder.location == model.TRASH:
        caption("This folder contains files",137)
        caption("and folders that you",114)
        caption("have deleted from your",135)
        caption("computer.",57)
        y += 13
        caption("To permanently remove",137)
        caption("all items and reclaim",118)
        caption("disk space, click ",138,"Empty")
        caption("",77,"Recycle Bin.")
        y += 13
        caption("To move all items back",132)
        caption("to their original",86)
        caption("locations, click ",137,"Restore")
        caption("",20,"All.")
        y += 16
    else:
        caption("Select an item to",96)
        caption("view its description.",112)
    return y


def scrollbar(cr, x, y, height, offset, maximum, name, targets):
    """Return the ratio of content motion to thumb travel."""
    track = height-32
    length = max(10, round(track*height/(height+maximum)))
    travel = max(1, track-length)
    top = y+16+round(travel*offset/maximum)
    ui.rect(cr, x, y, 16, height, WHITE)
    cr.save()
    for row in range(0, height, 2):
        for col in range(0, 16, 2):
            cr.rectangle(x+col, y+row, 1, 1)
            cr.rectangle(x+col+1, y+row+1, 1, 1)
    cr.set_source_rgb(.75, .75, .75)
    cr.fill()
    cr.restore()
    ui.arrow(cr, x, y, True)
    ui.arrow(cr, x, y+height-16)
    box = x, top, 16, length
    ui.bevel(cr, box, scroll=True)
    for area, op in ((box, "drag"), ((x,y,16,16), "up"), ((x,y+height-16,16,16), "down"),
                     ((x,y+16,16,top-y-16), "prev"), ((x,top+length,16,y+height-16-top-length), "next")):
        targets.append((area, (name, op)))
    return maximum/travel


class View:
    def __init__(self):
        self.mode, self.web = "large", True
        self.targets = []
        self.scroll = {"side": 0, "files": 0}
        self.limits = self.scroll.copy()
        self.ratios = self.scroll.copy()
        self.sidebar = self.field = (0,0,0,0)
        self.cols, self.rows, self.step = 1, 1, 75

    def scroll_by(self, pane, amount):
        self.scroll[pane] = min(self.limits[pane], max(0, self.scroll[pane]+round(amount)))

    def reveal(self, index):
        top = index//self.cols*self.step
        y = self.scroll["files"]
        if top < y:
            self.scroll_by("files", top-y)
        elif top+self.step > y+self.field[3]:
            self.scroll_by("files", top+self.step-y-self.field[3])

    def hit(self, x, y):
        return next((action for area, action in self.targets if ui.contains(area, x, y)), None)

    def side(self, cr, bounds, folder, selection, count):
        x, y, w, h = bounds
        if not self.web or w < 386:
            self.sidebar = (0,0,0,0)
            return 0
        width = max(146, min(194, round(w*.273)-1))
        if folder.location == model.PANEL:
            width = 168
        if folder.location == model.TRASH:
            width = max(width, 169)
        # Record once so an independent scrollbar can be added without moving the text.
        recording = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, (0,0,width,900))
        ctx = cairo.Context(recording)
        ctx.set_antialias(cairo.ANTIALIAS_NONE)
        links = []
        bottom = side_content(ctx, width, folder, selection, count, links)
        self.limits["side"] = max(0, bottom-h)
        self.scroll_by("side", 0)
        offset = self.scroll["side"]
        clip(cr, (x,y,width,h))
        cr.set_source_surface(recording, x, y-offset)
        cr.paint()
        cr.restore()
        for (l,t,a,b), key in links:
            if 0 <= t-offset < h:
                self.targets.append(((x+l,y+t-offset,a,b), key))
        if self.limits["side"]:
            self.ratios["side"] = scrollbar(cr, x+width, y, h, offset, self.limits["side"], "side", self.targets)
            width += 16
        self.sidebar = x, y, width, h
        return width

    def draw(self, cr, bounds, folder, items, selected, cursor, focus=True):
        self.targets = []
        x,y,w,h = bounds
        ui.rect(cr, *bounds, WHITE)
        selection = items[next(iter(selected))] if len(selected)==1 else None
        left = self.side(cr, bounds, folder, selection, len(selected))
        x += left
        w -= left
        large = self.mode == "large"
        details = self.mode == "details"
        inset = 16 if large and left else 2
        step = self.step = 75 if large else 19
        head = 20 if details else 0
        cell = 75 if large else 142 if self.mode == "small" else 195
        panel = folder.location == model.PANEL
        def capacity(available):
            self.cols = 1 if details else max(1, (available-2*inset)//cell)
            self.rows = max(1, (h-head)//step)
            return max(0, ((len(items)+self.cols-1)//self.cols)*step - (h-head))
        if capacity(w):
            w -= 16
        self.limits["files"] = capacity(w)
        self.scroll_by("files", 0)
        offset = self.scroll["files"]
        if self.limits["files"]:
            self.ratios["files"] = scrollbar(cr, x+w, y+head, h-head, offset, self.limits["files"], "files", self.targets)
        clip(cr, (x,y,w,h))
        if details:
            columns = []
            start = x
            for name, proportion in zip(COLUMNS, (.38, .16, .21, .25)):
                length = round(w*proportion) if name!="mtime" else x+w-start
                box = (start,y,length,head)
                columns.append((start,length))
                self.targets.append((box, ("sort", name)))
                ui.bevel(cr, box, scroll=True)
                font.draw(cr, ui.clipped(COLUMNS[name], length-10), start+5, y+5)
                start += length
            y += head
            h -= head
            cr.rectangle(x,y,w,h)
            cr.clip()
        self.field = x,y,w,h
        start = (offset//step)*self.cols
        end = min(len(items), start+(self.rows+2)*self.cols)
        for i in range(start, end):
            item = items[i]
            row, col = divmod(i,self.cols)
            xx, yy = x+inset+col*cell, y+row*step-offset
            on = i in selected
            fg = WHITE if on else BLACK
            if large:
                center = xx+37
                icons.draw(cr, item.icon, center-16, yy+2)
                words = lines(item.name, 69)
                if panel and item.name == "ODBC Data Sources (32bit)":
                    words = ["ODBC Data","Sources (32bit)"]
                tw = max(map(font.width, words))+4
                box = center-tw//2, yy+38, tw, 15+13*(len(words)-1)
                if on:
                    ui.rect(cr, *box, NAVY)
                for j, word in enumerate(words):
                    font.draw(cr, word, center-font.width(word)//2, yy+(40 if panel else 41)+j*13, fg)
                area = xx, yy, cell, 56+13*(len(words)-1)
            else:
                icons.draw(cr, item.icon, xx, yy+1, 16)
                word = ui.clipped(clean(item.name), (columns[0][1] if details else min(w,cell))-26)
                box = xx+18, yy+1, font.width(word)+5, 16
                if on:
                    ui.rect(cr, *box, NAVY)
                font.draw(cr, word, xx+20, yy+4, fg)
                area = xx, yy, w if details else cell, step
                if details:
                    data = ("" if item.is_dir else size_text(item.size), item.kind, date_text(item.mtime))
                    for (start,length), value in zip(columns[1:], data):
                        font.draw(cr, ui.clipped(value, length-9), start+4, yy+4)
            if cursor == i and focus:
                ui.focus_rect(cr, box, 0xffff7f if on else BLACK)
            self.targets.append((area, ("item",i)))
        cr.restore()
