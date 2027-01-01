"""Original-size file icons and the five buttons on the 98 SE Open toolbar."""
from functools import lru_cache
from pathlib import Path
import cairo

import display_controls as ui
from keyboard_face import sprite


# 16×16 masks and native colors measured on GUIdebook's 98 SE Open dialog.
INK = dict(k=ui.BLACK, w=ui.WHITE, g=ui.GRAY, l=ui.LIGHT, r=0x800000,
           o=0x808000, R=0xff0000, y=0xffff00, t=0x008080, n=ui.NAVY,
           c=0x00ffff, b=0x0000ff)
TOOLS = {
    "up": (
        "................", "..kkkkk.........", ".ky.y.yk........", "kkkkkkkkkkkkkk..",
        "k.y.y.y.y.y.y.k.", "ky.y.k.y.y.y.yk.", "k.y.kkk.y.y.y.k.", "ky.kkkkk.y.y.yk.",
        "k.y.yky.y.y.y.k.", "ky.y.k.y.y.y.yk.", "k.y.ykkkkkk.y.k.", "ky.y.y.y.y.y.yk.",
        "k.y.y.y.y.y.y.k.", "kkkkkkkkkkkkkkk.", "................", "................",
    ),
    "desktop": (
        "............rr..", "...........oRr..", "tttttgggggoyokgk", "tctb.wwwwoyokbbk",
        "ttb.ww.woyokn.bk", "tb.ww.goyokg.nbk", "t.ww.goyokg...nk", "gww.gwookg....gk",
        "gw.gwwkw.k....gk", "gwk.www.kg....gk", "gw.k.w.kg.....gk", "t.w.k.kg......bk",
        "tb...kg......btk", "tcb.........b.bk", "tttbgggggggbtbbk", "kkkkkkkkkkkkkkkk",
    ),
    "new": (
        "...........k....", "................", "...........k....", "........k.....k.",
        "..kkkk...k.k.k..", ".ky.y.k...k.k...", "kkkkkkkkkkk..k.k", "k.y.y.y.y.ykk...",
        "ky.y.y.y.y.k.k..", "k.y.y.y.y.yk..k.", "ky.y.y.y.y.k....", "k.y.y.y.y.yk....",
        "ky.y.y.y.y.k....", "k.y.y.y.y.yk....", "kkkkkkkkkkkk....", "................",
    ),
    "list": (
        "................", "kkkkkkkkkkkkkkkk", "knnnnnnnnnnnnnnk", "kkkkkkkkkkkkkkkk",
        "kwwwwwwwwwwwwwwk", "kwgnwkkwwgnwkkwk", "kwnnwwwwwnnwwwwk", "kwwwwwwwwwwwwwwk",
        "kwgnwkkwwgnwkkwk", "kwnnwwwwwnnwwwwk", "kwwwwwwwwwwwwwwk", "kwgnwkkwwwnwkkwk",
        "kwnnwwwwwnnwwwwk", "kwwwwwwwwwwwwwwk", "kkkkkkkkkkkkkkkk", "................",
    ),
    "details": (
        "................", "kkkkkkkkkkkkkkkk", "knnnnnnnnnnnnnnk", "kkkkkkkkkkkkkkkk",
        "kwwwwwwwwwwwwwwk", "kwwwwwkkkwkkkwwk", "kwwwwwwwwwwwwwwk", "kwwnnnnnnnnnnwwk",
        "kwwwwwwwwwwwwwwk", "kwwnwwkkkwkkkwwk", "kwwwwwwwwwwwwwwk", "kwwnwwkkkwkkkwwk",
        "kwwwwwwwwwwwwwwk", "kwwwwwwwwwwwwwwk", "kkkkkkkkkkkkkkkk", "................",
    ),
}
HINTS = {"up":"Up One Level", "desktop":"Desktop", "new":"Create New Folder",
         "list":"List", "details":"Details"}


@lru_cache(maxsize=None)
def glyph(key):
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32,16,16)
    cr = cairo.Context(image)
    for y,row in enumerate(TOOLS[key]):
        for x,ch in enumerate(row):
            if ch!=".":
                ui.rect(cr,x,y,1,1,INK[ch])
    return image


def toolbar(cr, key, bounds, pressed=False, selected=False):
    x,y,w,h = bounds
    if selected or pressed:
        ui.rect(cr,x,y,w,h,ui.WHITE)
        ui.rect(cr,x,y,w-1,h-1,ui.BLACK)
        ui.rect(cr,x+1,y+1,w-2,h-2,ui.LIGHT)
        ui.rect(cr,x+1,y+1,w-3,h-3,ui.GRAY)
        ui.rect(cr,x+2,y+2,w-4,h-4,ui.SILVER)
        if selected and not pressed:
            for j in range(h-4):
                for i in range(j%2,w-4,2):
                    ui.rect(cr,x+2+i,y+2+j,1,1,ui.WHITE)
    else:
        ui.bevel(cr,bounds)
    down = int(pressed or selected)
    cr.set_source_surface(glyph(key),x+3+down,y+3+down)
    cr.paint()


def location(path):
    if path == Path("/"):
        return "drive"
    if path.name == "Documents":
        return "docs"
    if path.name == "Desktop":
        return "desktop"
    return "folder"


TYPES = (
    ("text", "Text Document", "txt log md rst csv tsv py sh lua js c h rs css"),
    ("system", "Configuration Settings", "conf cfg ini inf toml json yaml yml"),
    ("image", "Image", "png jpg jpeg tif bmp ico gif webp svg"),
    ("web", "HTML Document", "html htm"),
    ("audio", "Audio", "wav ogg mp3 flac m4a"),
)
EXTENSIONS = {e:(icon,label) for icon,label,exts in TYPES for e in exts.split()}


def file_type(name, directory):
    if directory:
        return "folder","File Folder"
    return EXTENSIONS.get(Path(name).suffix[1:].casefold(), ("file","File"))


def draw(cr, key, x, y):
    cr.set_source_surface(sprite("picker-"+key), x,y)
    cr.paint()
