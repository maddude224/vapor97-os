"""Year view for the Windows Memphis desktop calendar."""
import calendar
from datetime import date
from functools import lru_cache

import cairo
from display_controls import BLACK, WHITE, NAVY, SILVER, bevel, contains, rect

WEEKS = calendar.Calendar(calendar.MONDAY)


def shift(year, month, step, yearly):
    """Preserve the selected month when browsing full years."""
    index = (year-1)*12 + month-1 + step*(12 if yearly else 1)
    if 0 <= index < date.max.year*12:
        return index//12+1, index%12+1
    return year, month


def month_cells(year, month):
    """Six weeks for the normal view. Allow blank cells beyond date.max."""
    first = date(year,month,1)
    start = first.toordinal()-first.weekday()
    return [date.fromordinal(i) if 1 <= i <= date.max.toordinal() else None
            for i in range(start,start+42)]


@lru_cache(maxsize=4)
def year_weeks(year):
    return tuple(WEEKS.monthdayscalendar(year,m) for m in range(1,13))


def boxes(width,height):
    """Use the drawing area's measured size, including on narrow side panels."""
    cols = 3 if width >= 490 else 2
    rows = 12//cols
    gap = 8 if width >= 720 else 4
    for i in range(12):
        r,c = divmod(i,cols)
        x = c*(width+gap)//cols
        y = r*(height+gap)//rows
        right = (c+1)*(width+gap)//cols-gap
        bottom = (r+1)*(height+gap)//rows-gap
        yield x,y,right-x,bottom-y


def month_at(width,height,x,y):
    return next((m for m,box in enumerate(boxes(width,height),1) if contains(box,x,y)),None)


def center(cr, text, x, y, color=BLACK, bold=False):
    import display_type as font
    if bold:
        # The caption face gives each bold glyph an extra column of its own.
        from bar_face import _task_text
        width = font.width(text) + len(text) - text.count("-")
        _task_text(cr, text, int(x)-width//2, int(y)-4, width, True, color)
    else:
        font.draw(cr, text, int(x)-font.width(text)//2, int(y)-4, color)


def nav_boxes(width):
    return {-1:(0,1,22,21), 1:(width-22,1,22,21), 0:(width-84,0,58,23)}


def navigation(cr, width, year, month, yearly, pressed):
    from display_controls import button
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    keys = nav_boxes(width)
    for d in (-1,1):
        x,y,w,h = keys[d]
        down = int(d == pressed)
        bevel(cr, keys[d], inset=bool(down))
        ink = 0x808080 if shift(year,month,d,yearly)==(year,month) else BLACK
        for i in range(5):
            rect(cr,x+w//2+d*(i-2)+down,y+h//2-4+i+down,1,9-2*i,ink)
    label = str(year) if yearly else f"{calendar.month_name[month]} {year}"
    center(cr,label,(width-61)//2,11,BLACK,True)
    button(cr,keys[0],"Today",down=pressed==0)


def month_sheet(cr, bounds, year, month, today, heading=False, hover=False):
    from display_controls import focus_rect
    x,y,w,h = bounds
    cr.save()
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    cr.rectangle(*bounds)
    cr.clip()
    current = (year,month)==(today.year,today.month)
    bevel(cr,bounds,inset=True,fill=WHITE)
    top = y+2
    if heading:
        fill = NAVY if current or hover else SILVER
        rect(cr,x+2,top,w-4,18,fill)
        center(cr,calendar.month_name[month],x+w//2,top+8,WHITE if fill==NAVY else BLACK,True)
        top += 18
    # An integer cell pitch keeps every digit and every divider on the pixel grid.
    pitch = (w-10)//7
    row = (h-(top-y)-8)//7
    start = x+(w-pitch*7)//2
    top += max(0, (h-(top-y)-row*7-6)//2)
    cols = [start+i*pitch+pitch//2 for i in range(7)]
    days = 3 if pitch>=30 else 2 if pitch>=18 else 1
    for i,cx in enumerate(cols):
        center(cr,calendar.day_abbr[i][:days],cx,top+row//2-1,NAVY)
    rect(cr,start,top+row,pitch*7,1,0x808080)
    for index,day in enumerate(month_cells(year,month)):
        if not day or (heading and day.month!=month):
            continue
        r,c = divmod(index,7)
        cx,cy = cols[c],top+row*(r+1)+row//2+2
        marked = day==today and current
        if marked:
            bw,bh = min(27,pitch-2),min(19,row-1)
            box = cx-bw//2,cy-bh//2,bw,bh
            rect(cr,*box,NAVY)
            focus_rect(cr,box,WHITE)
        ink = WHITE if marked else (BLACK if day.month==month else 0x808080)
        center(cr,str(day.day),cx,cy,ink)
    cr.restore()


def draw(cr,width,height,year,today,hover=None):
    for month,bounds in enumerate(boxes(width,height),1):
        month_sheet(cr,bounds,year,month,today,True,month==hover)
