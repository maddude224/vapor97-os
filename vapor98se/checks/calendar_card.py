"""Exercise Calendar at desktop and ultrawide sizes. No display required."""
import calendar
from datetime import date
from pathlib import Path
import sys

import cairo

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"widgets"))
import calendar_face as view


def dates():
    assert view.shift(2024,2,1,True)==(2025,2)
    assert view.shift(2024,2,-1,True)==(2023,2)
    assert view.shift(2024,12,1,False)==(2025,1)
    assert view.shift(2024,1,-1,False)==(2023,12)
    for y,m,d in [(1,1,-1),(9999,12,1)]:
        for yearly in (False,True):
            assert view.shift(y,m,d,yearly)==(y,m)
    for year in (1,1900,2000,2024,2027,2100,9999):
        months = view.year_weeks(year)
        assert len(months)==12
        for month,weeks in enumerate(months,1):
            first,count = calendar.monthrange(year,month)
            dates = [n for week in weeks for n in week]
            assert dates.index(1)==first and len(weeks)<=6
            assert [n for n in dates if n]==list(range(1,count+1))
            cells = view.month_cells(year,month)
            assert len(cells)==42 and cells[first]==date(year,month,1)
            assert [d.day for d in cells if d and d.month==month]==list(range(1,count+1))
    print("PASS Monday-first weeks, leap days, six-week months, year and month navigation")


def layout():
    cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24,304,196))
    for m in range(1,13):
        view.month_sheet(cr,(0,0,304,196),2027,m,date(2027,m,15))
        view.navigation(cr,304,2027,m,False,None)
    assert view.nav_boxes(304)[1] == (282,1,22,21)
    for width,height,columns in [(304,772,2),(304,1100,2),(485,950,2),(665,1010,3),(882,1240,3)]:
        boxes = list(view.boxes(width,height))
        assert len(boxes)==12 and len({b[0] for b in boxes})==columns
        for i,(x,y,w,h) in enumerate(boxes,1):
            assert 0<=x<x+w<=width and 0<=y<y+h<=height
            assert view.month_at(width,height,x+w//2,y+h//2)==i
            assert view.month_at(width,height,x+w,y+h//2) is None
        assert view.month_at(width,height,-1,-1) is None
        image = cairo.ImageSurface(cairo.FORMAT_RGB24,width,height)
        def render(year,day):
            view.draw(cairo.Context(image),width,height,year,day)
            return bytes(image.get_data())
        a = render(2024,date(2024,2,29))
        assert a!=render(2024,date(2024,2,28))
        assert a!=render(2025,date(2024,2,29))
    print("PASS all twelve month hit targets, highlights and both year layouts")


if __name__=="__main__":
    dates()
    layout()
