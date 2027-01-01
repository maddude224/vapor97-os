"""The two 344 by 400 Taskbar Properties pages and the taskbar's context menu."""
import cairo
import bar_face as bar
import display_type as font
import start_face
from display_controls import (BLACK, WHITE, SILVER, GRAY, LIGHT, NAVY,
                              bevel, button, focus_rect, group, rect)
from keyboard_face import frame, sprite, tabs

WIDTH, HEIGHT = 344, 400
TABS = ((11, 101, "Taskbar Options"), (101, 212, "Start Menu Programs"))
CHECKS = {"on_top": (226, "Always on top", 10), "auto_hide": (257, "Auto hide", 1),
          "small": (288, "Show small icons in Start menu", 5), "show_clock": (319, "Show clock", 5)}
FOOT = {"ok": ((98,367,75,23), "OK", None), "cancel": ((179,367,75,23), "Cancel", None),
        "apply": ((260,367,75,23), "Apply", 0)}
TOOLS = {"add": ((48,166,78,23), "Add...", 0), "remove": ((132,166,80,23), "Remove...", 0),
         "advanced": ((217,166,78,23), "Advanced...", 1), "clear": ((217,280,78,23), "Clear", 0)}
HITS = {"help": (305,5,16,14), "close": (323,5,16,14), "drag": (3,3,338,18),
        "options": (9,29,92,21), "programs": (101,29,113,21),
        **{k:v[0] for k,v in FOOT.items()}}
PAGES = ({k:(34,y-2,21+font.width(label),17) for k,(y,label,_) in CHECKS.items()},
         {k:v[0] for k,v in TOOLS.items()})


def check(cr,x,y,color):
    for i,dy in enumerate((2,3,4,3,2,1,0)):
        rect(cr,x+i,y+dy,1,3,color)


def preview(cr,options):
    rect(cr,34,74,276,132,WHITE)
    rect(cr,34,74,275,131,GRAY)
    cr.save()
    cr.rectangle(35,75,274,130)
    cr.clip()
    rect(cr,35,75,274,130,0x008080)

    def document():
        bevel(cr,(247,48,120,144))
        bevel(cr,(251,54,112,134),inset=True,fill=WHITE)
        bar.icon(cr,"sound",271,56,32)
        font.draw(cr,"Sound Recorder",262,94)
        cr.set_source_surface(sprite("write_1-0"),272,117)
        cr.paint()
        font.draw(cr,"Wordpad",266,155)

    document()
    if not options.auto_hide:
        # The menu continues above the clipped preview. Keep the full name visible.
        bevel(cr,(37,48,152,126),scroll=True)
        rect(cr,40,75,21,96,NAVY)
        start_face.preview_branding(cr,45,169)
        small = options.small
        rows = [("run","Run...",0), ("logoff","Log Off...",0), ("shutdown","Shut Down...",3)]
        if small:
            rows[:0] = [("find","Find",0),("help","Help",0)]
        y = 171
        for icon,label,m in reversed(rows):
            h = 19 if small else 32
            y -= h
            bar.icon(cr,icon,66 if small else 67,y+(2 if small else 0),16 if small else 32)
            font.draw(cr,label,89 if small else 105,y+(h-11)//2,mnemonic=m)
            if icon == "logoff":
                y -= 7
                rect(cr,63,y+2,123,1,GRAY)
                rect(cr,63,y+3,123,1,WHITE)
    cr.save()
    cr.translate(37,203 if options.auto_hide else 175)
    rect(cr,0,0,269,28,SILVER)
    rect(cr,0,0,269,1,LIGHT)
    rect(cr,0,1,269,1,WHITE)
    rect(cr,268,0,1,28,BLACK)
    bevel(cr,(2,3,60,22),inset=not options.auto_hide)
    bar.icon(cr,"start",6,7)
    bar._ink(cr,bar._START,27,10)
    bar._divider(cr,64,grip=True)
    x = 163 if options.show_clock else 217
    bar._divider(cr,x-4)
    bevel(cr,(x,3,241-x,22),inset=True)
    bar.icon(cr,"mail",x+5,6)
    if options.show_clock:
        bar._clock(cr,"12:45 PM",213,9)
    bar.desktop_control(cr,243,3)
    cr.restore()
    if not options.on_top:
        document()
    cr.restore()


def programs(cr):
    group(cr,(24,68,296,135),"Customize Start menu")
    cr.set_source_surface(sprite("start_menu_shortcuts"),43,92)
    cr.paint()
    font.draw(cr,"You can customize your Start menu by",91,94)
    font.draw(cr,"adding or removing items from it.",91,107)
    group(cr,(24,215,296,101),"Documents menu")
    cr.set_source_surface(sprite("explorer_108"),43,238)
    cr.paint()
    for i,line in enumerate(("Click Clear to remove recently opened", "items from the Windows Memphis",
                             "Documents menu.")):
        font.draw(cr,line,91,229+i*13)


def draw(cr,w):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    frame(cr,(0,0,WIDTH,HEIGHT),"Taskbar Properties",w.pressed,w.is_active())
    tabs(cr,w.tab,w.focused=="tabs",TABS,WIDTH,HEIGHT)
    buttons = FOOT.copy()
    if w.tab:
        programs(cr)
        buttons.update(TOOLS)
    else:
        preview(cr,w.settings)
        for key,(y,label,m) in CHECKS.items():
            down = w.pressed==key
            bevel(cr,(34,y,13,13),inset=True,fill=SILVER if down else WHITE)
            if getattr(w.settings,key) != down:
                check(cr,37,y+2,BLACK)
            font.draw(cr,label,53,y+2,mnemonic=m)
            if w.focused==key:
                focus_rect(cr,(51,y-1,font.width(label)+5,16))
    for key,(bounds,label,m) in buttons.items():
        button(cr,bounds,label,down=w.pressed==key,focus=w.focused==key,
               default=key==(w.focused if w.focused in buttons else "ok"),
               disabled=not w.enabled(key),mnemonic=m)


def context_items(arrange, minimize, undo, quick):
    tools = [("checked" if quick else "", "Quick Launch", "quick-launch")]
    return [("", "Toolbars", tools), None,
            ("", "Cascade Windows", "arrange:cascade" if arrange else None),
            ("", "Tile Windows Horizontally", "arrange:horizontal" if arrange else None),
            ("", "Tile Windows Vertically", "arrange:vertical" if arrange else None), None,
            ("", "Undo Minimize All" if undo else "Minimize All Windows",
             "show" if undo or minimize else None), None, ("", "Properties", "taskbar-properties")]


def mnemonic(item):
    return {"Cascade Windows":2, "Tile Windows Horizontally":13, "Tile Windows Vertically":14,
            "Properties":1}.get(item[1],0)


def geometry(items):
    width = 169 if len(items)>1 else 118
    if items and items[0] and items[0][0] == "default":
        # Bold default entries advance one extra pixel per letter.
        width = max(font.width(label) + (len(label)-label.count("-") if mark=="default" else 0)
                    for mark,label,_ in filter(None,items)) + 42
    rows, y = [], 3
    for item in items:
        h = 17 if item else 9
        rows.append((3,y,width-6,h))
        y += h
    return width, y+3, rows


def draw_context(cr,panel):
    bevel(cr,(0,0,panel.w,panel.h),scroll=True)
    for i,(item,bounds) in enumerate(zip(panel.items,panel.rows)):
        x,y,w,h = bounds
        if not item:
            rect(cr,x,y+3,w,1,GRAY)
            rect(cr,x,y+4,w,1,WHITE)
            continue
        mark,label,action = item
        selected = i==panel.selected
        color = WHITE if selected else BLACK
        if selected:
            rect(cr,*bounds,NAVY)
        if action is None:
            color = GRAY
            if not selected:
                font.draw(cr,label,25,y+5,WHITE,mnemonic(item))
        if mark=="default":
            bar._task_text(cr,label,24,y+4,w-23,True,color,mnemonic(item))
        else:
            font.draw(cr,label,24,y+4,color,mnemonic(item))
        if mark=="checked":
            check(cr,9,y+4,color)
        if isinstance(action,list):
            for j in range(4):
                rect(cr,panel.w-13+j,y+5+j,1,7-2*j,color)
