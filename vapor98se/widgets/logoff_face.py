"""The 288 × 123 Windows Memphis Log Off confirmation."""
import textwrap

import cairo

import bar_face
import display_type as font
from display_controls import BLACK, SILVER, bevel, button, clipped, contains, rect


SIZE = 288, 123
CLOSE = (267, 5, 16, 14)
YES = (77, 84, 65, 23)
NO = (152, 84, 65, 23)
OK = (111, 84, 65, 23)

# The captioned key in GUIdebook's Windows 98 Log Off screen has a different
# silhouette and palette from the smaller icon in the Start menu.
_COLORS = {
    "K": BLACK, "R": 0xff0000, "G": 0x00ff00, "B": 0x0000ff, "O": 0x808000,
    "Y": 0xffff00, "j": 0x868686, "k": 0xf8f8f8, "l": 0xb2b2b2, "m": 0x777777,
    "n": 0x009933, "o": 0x006633, "p": 0xa50021, "q": 0xcc0033, "r": 0xcccc00,
    "s": 0x080808, "t": 0x999900, "u": 0x000080,
}
_KEY = (
    "...............jjK..............",
    "..............jkklK.............",
    ".............jkkkklK............",
    "............jkkkkkklK...........",
    "...........mk.jKKKkklK..........",
    "..........jk.KKnnnKkk.K.........",
    ".........jkkKKoGGnoKkklK........",
    "........jkkjKpKnGGnKKkklK.......",
    ".......jkkkKpqpKooKrrKkklK......",
    ".......jkkkKqRRpssrYrtOkk.K.....",
    ".......jkkkKpRRqssjYrKKKk.K.....",
    ".......jkkkBKqqKBusjKj.kk.K.....",
    ".......jkkkB.KKBBBuKj.kklK......",
    ".......jkkB.R.KBBBKjkkklK.......",
    ".......jk.kkRklKBBj.kk.K........",
    ".......j...R.kB.uK.kklK.........",
    "......KKKKjkkB.klKkklK..........",
    "....OOKjjjj..kkkkkklK...........",
    "...OrKmtrrOK.......K............",
    "..OYKmtrYYYOKKKKKKK.............",
    ".OYYKjttYrYYO...................",
    "OYYrKjKKtYrYYOOOOOOOOOOOOOOO....",
    "OYrtKKjjKtYrYYYYYYYYYYYYYYYYO...",
    "OYrtK.KKKtrYrYYrYrYrYrYrYrYrYK..",
    "OYrtK...KtYrYrrrrrrrrrrrrrrrrtK.",
    "OYrrtKKKtrrYrrrtrtrtrtrtrtrtrtK.",
    "OrrrrtttrrrrrttttstttKtttstttK..",
    "Otrrrrrrrrrtrtsss.stK.KtK.stK...",
    ".Ktrtrtrtrtrts.....K...K...K....",
    "..Ktrtrtrtrts...................",
    "...Kttttttts....................",
    "....KKKKKKK.....................",
)


def _frame(cr, down):
    bevel(cr, (0, 0, *SIZE), scroll=True)
    rect(cr, 3, 3, 282, 18, 0x1084d0)
    for i in range(1, 133):
        r, g, b = ((i+1)*step//128 for step in (15, 124, 75))
        rect(cr, max(3, 2*i), 3, 1 if i in (1, 132) else 2, 18, (r<<16)|(g<<8)|(128+b))
    cr.push_group()
    for x, word in ((6, "Log"), (31, "Off"), (51, "Windows")):
        bar_face._task_text(cr, word, x, 7, 80, True)
    mask = cr.pop_group()
    cr.set_source_rgb(1, 1, 1)
    cr.mask(mask)
    bevel(cr, CLOSE, inset=down)
    for i in range(7):
        rect(cr, 271+i+down, 8+i+down, 2, 1, BLACK)
        rect(cr, 277-i+down, 8+i+down, 2, 1, BLACK)
    for y, row in enumerate(_KEY, 40):
        for x, pixel in enumerate(row, 24):
            if pixel != ".":
                rect(cr, x, y, 1, 1, _COLORS[pixel])


class Dialog:
    def __init__(self):
        self.focus = "yes"
        self.pressed = self.drag = self.message = None
        self.busy = False

    def draw(self, cr):
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        _frame(cr, self.pressed=="dismiss")
        if self.message:
            font.draw(cr, "Could not log off.", 77, 32)
            for i, line in enumerate(textwrap.wrap(" ".join(self.message.split()), 34)[:2]):
                font.draw(cr, clipped(line, 196), 77, 47+14*i)
            button(cr, OK, "OK", default=True, focus=True, down=self.pressed=="back")
            return
        font.draw(cr, "Are you sure you want to log off?", 77, 48)
        for key, box, label, x in (("yes", YES, "Yes", 100), ("no", NO, "No", 178)):
            button(cr, box, label, default=self.focus==key, focus=self.focus==key,
                   disabled=self.busy, down=self.pressed==key, left=x, mnemonic=0)
        if not self.busy:
            # This sheet uses a wider fork and a seven-pixel underline for Y.
            d = int(self.pressed=="yes")
            rect(cr, 99+d, 100+d, 1, 1, SILVER)
            for x in (100, 106):
                rect(cr, x+d, 91+d, 1, 1, BLACK)
            for x in (101, 105):
                rect(cr, x+d, 91+d, 1, 1, SILVER)

    def hit(self, x, y):
        if contains(CLOSE, x, y):
            return "dismiss"
        if contains((3, 3, 282, 18), x, y):
            return "title"
        if self.message:
            return "back" if contains(OK, x, y) else None
        if contains(YES, x, y):
            return "yes"
        if contains(NO, x, y):
            return "no"

    def press(self, x, y):
        if self.busy:
            return
        self.pressed = self.hit(x, y)
        if self.pressed=="title":
            self.drag = x, y
        elif self.pressed in ("yes", "no"):
            self.focus = self.pressed

    def release(self, x, y):
        key, self.pressed, self.drag = self.pressed, None, None
        if key is not None and key==self.hit(x, y):
            return self.activate(key)

    def activate(self, key):
        if self.busy:
            return
        if self.message:
            if key in ("back", "dismiss"):
                self.message = None
                self.focus = "no"
        elif key in ("no", "dismiss"):
            return "cancel"
        elif key=="yes":
            self.busy = True
            return "logout"

    def key(self, key, reverse=False):
        if self.busy:
            return
        if key=="Escape":
            return self.activate("dismiss")
        if key in ("Return", "KP_Enter", "space"):
            return self.activate("back" if self.message else self.focus)
        if self.message:
            return
        if key in ("Tab", "ISO_Left_Tab", "Left", "Right", "Up", "Down"):
            self.focus = "no" if self.focus=="yes" else "yes"
        elif key.lower() in ("y", "n"):
            return self.activate("yes" if key.lower()=="y" else "no")
