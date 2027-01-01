"""Static Windows Memphis welcome panel, in native 459 × 142 dialog pixels."""
import cairo

import bar_face
import display_type as font
from display_controls import BLACK, WHITE, bevel, button, rect
from display_face import _bold


SIZE = (459, 142)
BACKGROUND = 0x008080
USER = (165, 68, 135, 23)
PASSWORD = (165, 98, 135, 24)
HELP = (420, 5, 16, 14)
CLOSE = (438, 5, 16, 14)
OK = (371, 33, 75, 23)
CANCEL = (372, 63, 74, 23)
PROMPT = "Type your name and password for Windows Memphis."

# The Windows 98 login icon in GUIdebook is a 48 × 48 upright key with a tag.
# The Log Off icon is a separate, horizontal design.
_COLORS = {
    "K": BLACK, "W": WHITE, "S": 0x808080, "Y": 0xffff00, "O": 0x808000,
    "G": 0x00ff00, "g": 0x008000, "R": 0xff0000, "r": 0x800000,
    "B": 0x0000ff, "b": 0x000080,
}
_KEY = (
    "..................SSSSSSSSSSSSSSS...............",
    ".......KKKKKK....S..............SK..............",
    "......KSSSSSSK..S.WWWWWWWWWWWWWW.SK.............",
    ".....KS......SKS.WWWWWWWWWWWSKKWW.SK............",
    "....KS........KSWWWWWWWWWWSKKKKKWW.SK...........",
    "....KS.OOOOOOOOKOWWWWWWWWKKKKKKKKWW.SK..........",
    "....KSOWWWWWWWWKOKWWWWWWKKKKgGgKKKWW.SK.........",
    "....KOWYYYYYYYYKYOKWWWWSKKKgGGGGKKKWW.SK........",
    "....OWYYYYKKKKKKYYOKWWWKKKKKGGGGgKKKWW.SK.......",
    "...OWYYYYKSSSSKKYYYOKWSKKrrKKGGgKKKKKWW.SK......",
    "..OWYYYYYKSWWKSKYYYYOKKKrRRKKKgKKKKKKKWW.SK.....",
    "..OWYYYYYKKKKSWKYYYYYSKKrRRRKKKKKOYYKKKWW.SK....",
    "..OWYYY..KSWWWWK..YYYOKrRRRRrKKKOYYYYKKKWW.SK...",
    "..OWYYYYYKSWWWSKYYYYYOKKRRRrKKKKKYYYYYKKKWW.SK..",
    "..OWYYY...KKKKK...YYYOKKKRRKKKbKKKYYYKKKKKWW.SK.",
    "..OWYYYYYYYYYYYYYYYYYOKKKKrKKbBBKKKOKKKKKWWW.SK.",
    "..OWYYY...........YYYOKWKKKKKbBBBKKKKKKWWWWW.SK.",
    "..OWYYYYYYYYYYYYYYYYYOKWWKKKKBBBBbKKKWWWWWW.SK..",
    "...OWYYYY.......YYYYOKWRSWKKKBBBBKKKWWWWWW.SK...",
    "....OWYYYYYYYYYYYYYOKWWRRWWKKKBBKKKWWWWWW.SK....",
    ".....OWYYYYYYYYYYYOKWR.RWWWWKKKBKKKWWWWW.SK.....",
    "......OWYYYYYYYYYOKWWRRWWWBSWKKKKKWWWWW.SK......",
    ".......OWYYYYYYOORWRRWRWWWBBWWKKKKWWWW.SK.......",
    "........OWYYY.OOKWRWRWWWB.BWWWWKKWWWW.SK........",
    ".........OWY.OSYKWWWWWWWBBWWWKSWKWWW.SK.........",
    ".........OWY.OSYK.WWBWBBWBWWWKKWWWW.SK..........",
    "........OWYY.OSYKS.WWBWBWWWK.KWWWW.SK...........",
    ".......OWYYY.OSYK.S.WWWWWWWKKWWWW.SK............",
    ".......OWYYY.OSYK..S.WWKWKKWKWWW.SK.............",
    "........OOYY.OSYK...S.WWKWKWWWW.SK..............",
    ".........KOY.OSYK....S.WWWWWWW.SK...............",
    "..........KY.OSYK.....S.WWWWW.SK................",
    ".........OKY.OSYK......S.WWW.SK.................",
    "........OOWY.OSYK.......S...SK..................",
    ".......OWWYY.OSYK........SKKK...................",
    ".......OWYYY.OSYK...............................",
    "........OWYY.OSYK...............................",
    "........OOWY.OSYK...............................",
    ".........OOY.OSYK...............................",
    "..........KW.OSYK...............................",
    ".........OKY.OSYK...............................",
    "........OWYY.OSYK...............................",
    "........OWYY.OSYK...............................",
    "........KOYY.OSYK...............................",
    ".........KOY.OSOK...............................",
    "..........KOYOSK................................",
    "...........KOOSK................................",
    "............KKK.................................",
)


def _caption(cr, state):
    # Two-pixel gradient bands aligned to the frame and a solid button strip.
    for i in range(1, 210):
        r, g, b = ((i+2)*step//128 for step in (9, 78, 47))
        rect(cr, max(3, 2*i), 3, 1 if i==1 else 2, 18, (r<<16)|(g<<8)|(128+b))
    rect(cr, 420, 3, 36, 18, 0x1084d0)
    cr.push_group()
    for x, word in ((5, "Welcome"), (62, "to"), (76, "Windows"), (132, "Memphis")):
        bar_face._task_text(cr, word, x, 7, 90, True)
    mask = cr.pop_group()
    cr.set_source_rgb(1, 1, 1)
    cr.mask(mask)
    down = state=="help"
    bevel(cr, HELP, inset=down)
    _bold(cr, "?", HELP[0]+5+down, 7+down, BLACK)
    down = state=="close"
    bevel(cr, CLOSE, inset=down)
    for i in range(7):
        rect(cr, CLOSE[0]+4+i+down, 8+i+down, 2, 1, BLACK)
        rect(cr, CLOSE[0]+10-i+down, 8+i+down, 2, 1, BLACK)


def draw(cr, state="normal"):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    bevel(cr, (0, 0, *SIZE), scroll=True)
    _caption(cr, state)
    for y, row in enumerate(_KEY, 33):
        for x, pixel in enumerate(row, 23):
            if pixel != ".":
                rect(cr, x, y, 1, 1, _COLORS[pixel])
    font.draw(cr, PROMPT, 94, 35)
    font.draw(cr, "User name:", 94, 73, mnemonic=0)
    font.draw(cr, "Password:", 94, 104, mnemonic=0)
    for box in (USER, PASSWORD):
        bevel(cr, box, inset=True, fill=WHITE)
    button(cr, OK, "OK", down=state=="ok", default=True, left=402)
    button(cr, CANCEL, "Cancel", down=state=="cancel", left=393)


def render(folder):
    for state in ("normal", "ok", "cancel", "close", "help"):
        surface = cairo.ImageSurface(cairo.FORMAT_RGB24, *SIZE)
        draw(cairo.Context(surface), state)
        surface.write_to_png(str(folder / f"login-{state}.png"))
