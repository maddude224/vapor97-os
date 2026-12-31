"""Control painting for the 404 x 448 Display Properties property sheet."""
import cairo
import display_type as font

BLACK, WHITE, SILVER, LIGHT, GRAY, NAVY = 0, 0xffffff, 0xc0c0c0, 0xdfdfdf, 0x808080, 0x000080
LIST = (34, 285, 249, 96)
COMBO = (294, 361, 75, 21)
ROWS = 5
BUTTONS = {
    "ok": ((158, 415, 75, 23), "OK", 189),
    "cancel": ((239, 415, 75, 23), "Cancel", 261),
    "apply": ((320, 415, 75, 23), "Apply", 344),
    "browse": ((294, 285, 75, 23), "Browse...", 310),
    "pattern": ((294, 314, 75, 23), "Pattern...", 311),
}
_PALETTE = (WHITE, 0x400040, GRAY, BLACK, SILVER, 0xff0000,
            0x800000, 0x808000, 0xffff00, NAVY, 0x0000ff, 0x800080)
_EMPTY = (
    "..................", "......11111111....", ".....1111111111...", "....111......111..",
    "...111......11111.", "...11......111.11.", "...11.....111..11.", "...11....111...11.",
    "...11...111....11.", "...11..111.....11.", "...11.111......11.", "...11111......111.",
    "....111......111..", ".....1111111111...", "......11111111....",
)
_PAINT = (
    "....22222222222...", "....2..234....22..", "....2..424....2.2.", "..232..224..2.3333",
    "..2234.564.2334443", "...24345647834.443", "....9A3B678344..43", "....299678344...43",
    "..22222222234...43", "..24....44224...43", "...2442422344...43", "...2..4422244...43",
    "...2...422344...43", "...2...442244...43", "...2...44234444443", "....33333333333333",
)


def contains(rect, x, y):
    l, t, w, h = rect
    return l <= x < l+w and t <= y < t+h


def rect(cr, x, y, w, h, color):
    cr.set_source_rgb((color >> 16 & 255) / 255, (color >> 8 & 255) / 255, (color & 255) / 255)
    cr.rectangle(x, y, w, h)
    cr.fill()


def bevel(cr, bounds, inset=False, scroll=False, fill=SILVER):
    x, y, w, h = bounds
    a, b, c, d = (GRAY, WHITE, BLACK, LIGHT) if inset else (WHITE, BLACK, LIGHT, GRAY)
    if scroll and not inset:
        a, c = c, a
    for i, (top, bottom) in enumerate(((a, b), (c, d))):
        rect(cr, x+i, y+i, w-2*i, h-2*i, bottom)
        rect(cr, x+i, y+i, w-2*i-1, h-2*i-1, top)
    rect(cr, x+2, y+2, w-4, h-4, fill)


def focus_rect(cr, bounds, color=BLACK):
    x, y, w, h = bounds
    for dx in range(w):
        for dy in (0, h-1):
            if (dx+dy) & 1:
                rect(cr, x+dx, y+dy, 1, 1, color)
    for dy in range(1, h-1):
        for dx in (0, w-1):
            if (dx+dy) & 1:
                rect(cr, x+dx, y+dy, 1, 1, color)


def button(cr, bounds, label, *, down=False, default=False, disabled=False,
           focus=False, mnemonic=None, left=None):
    x, y, w, h = bounds
    if default:
        rect(cr, x, y, w, h, BLACK)
        bounds = x+1, y+1, w-2, h-2
    bevel(cr, bounds, inset=down)
    tx = (left if left is not None else x+(w-font.width(label)+1)//2) + int(down)
    ty = y+(h-11)//2 + int(down)
    if disabled:
        font.draw(cr, label, tx+1, ty+1, WHITE, mnemonic)
    font.draw(cr, label, tx, ty, GRAY if disabled else BLACK, mnemonic)
    if focus and not disabled:
        focus_rect(cr, (x+4, y+4, w-8, h-8))


def arrow(cr, x, y, up=False, down=False, disabled=False, h=16):
    bevel(cr, (x,y,16,h), inset=down, scroll=True)
    for offset, shade in ([(1, WHITE), (0, GRAY)] if disabled else [(0, BLACK)]):
        for i in range(4):
            rect(cr, x+4+i+offset+int(down), y+(9-i if up else 6+i)+offset+int(down),
                 7-2*i, 1, shade)


def group(cr, bounds, text):
    x,y,w,h = bounds
    for delta, color in ((1, WHITE), (0, GRAY)):
        a,b = x+delta, y+delta
        rect(cr, a,b,w-1,1,color)
        rect(cr, a,b,1,h-1,color)
        rect(cr, a,b+h-2,w-1,1,color)
        rect(cr, a+w-2,b,1,h-1,color)
    rect(cr, x+7,y-4,font.width(text)+4,10,SILVER)
    font.draw(cr, text, x+9, y-4)


def clipped(text, limit):
    if font.width(text) <= limit:
        return text
    while text and font.width(text + "...") > limit:
        text = text[:-1]
    return text + "..."


def thumb(top, count):
    travel = 46
    return 303 + round(travel * top / max(1, count - ROWS))


def file_list(cr, items, top, selected, focus, pressed):
    bevel(cr, LIST, inset=True, fill=WHITE)
    cr.save()
    cr.rectangle(36,287,229,92)
    cr.clip()
    for row, item in enumerate(items[top:top+6]):
        y = 287 + row*17
        for j, line in enumerate(_EMPTY if item.key == "none" else _PAINT):
            for i, p in enumerate(line):
                if p != ".":
                    rect(cr, 36+i, y+j, 1, 1, _PALETTE[int(p,16)])
        name = clipped(item.label, 200)
        current = row+top == selected
        if current:
            box = (54,y,font.width(name)+9,17)
            rect(cr, *box, NAVY)
            if focus:
                focus_rect(cr, box, 0xffff7f)
        font.draw(cr, name, 57, y+4, WHITE if current else BLACK)
    cr.restore()
    rect(cr,265,303,16,60,WHITE)
    for j in range(60):
        for i in range(1-j%2,16,2):
            rect(cr,265+i,303+j,1,1,SILVER)
    arrow(cr,265,287,True,pressed=="up")
    arrow(cr,265,363,False,pressed=="down")
    bevel(cr, (265,thumb(top,len(items)),16,14), scroll=True)


def combo(cr, mode, disabled, focused, pressed):
    bevel(cr, COMBO, inset=True, fill=SILVER if disabled else WHITE)
    if focused and not disabled:
        rect(cr,297,364,53,15,NAVY)
        focus_rect(cr,(297,364,53,15),WHITE)
    font.draw(cr, mode,299,367,GRAY if disabled else WHITE if focused else BLACK)
    arrow(cr,351,363,down=pressed=="mode",disabled=disabled,h=17)


def popup(cr, bounds, labels, active):
    x,y,w,h = bounds
    rect(cr,x,y,w,h,BLACK)
    rect(cr,x+1,y+1,w-2,h-2,WHITE)
    for n, name in enumerate(labels):
        yy = y+1+n*16
        if n == active:
            rect(cr,x+1,yy,w-2,16,NAVY)
        font.draw(cr, name, x+5, yy+3, WHITE if n == active else BLACK)
