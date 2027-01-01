"""Run with python3 -B checks/clock.py on the Omarchy guest, no display needed."""
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
from unittest.mock import patch
from zoneinfo import ZoneInfo

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import clock_face
import clock_map
import clock_zone


def zones():
    assert clock_zone.coordinates("+1345+10031") == (13.75, 100+31/60)
    assert clock_zone.coordinates("-343603-0582654") == (-34-36/60-3/3600, -58-26/60-54/3600)
    with patch.dict(os.environ, TZ=":Asia/Bangkok"):
        zone, now = clock_zone.local_time()
        assert zone == "Asia/Bangkok" and clock_zone.offset(now) == "UTC+07:00"
    lat, lon = clock_zone.locations()["Asia/Bangkok"]
    assert 13 < lat < 14 and 100 < lon < 101
    u, v, visible = clock_map.project(lat, lon, (lat, lon))
    assert abs(u)+abs(v) < 1e-6 and visible > .99
    for key, month, expected in (("Asia/Kathmandu", 1, "+05:45"),
                                 ("America/St_Johns", 1, "-03:30"),
                                 ("America/New_York", 7, "-04:00"),
                                 ("America/New_York", 1, "-05:00")):
        moment = datetime(2026, month, 15, tzinfo=ZoneInfo(key))
        assert clock_zone.offset(moment) == "UTC"+expected
    print("PASS IANA city coordinates, UTC offsets, daylight saving and projection")


def faces():
    panel = clock_face.WorldClock()
    def frame(name, minute, w=882, h=1265, second=0):
        when = datetime(2026, 6, 15, 1, minute, second, tzinfo=ZoneInfo(name))
        screen = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
        with patch.object(clock_zone, "local_time", return_value=(name,when)):
            panel.draw(None, cairo.Context(screen), w, h)
        return bytes(screen.get_data())

    first = frame("Asia/Bangkok", 0)
    cached = panel.chart
    assert first != frame("Asia/Bangkok", 0, second=1)
    assert panel.chart is cached
    assert first != frame("Asia/Bangkok", 5) and panel.chart is not cached
    old = bytes(panel.chart.get_data())
    frame("Europe/London", 5)
    assert old != bytes(panel.chart.get_data())
    for zone in ("Pacific/Auckland", "UTC", "America/Argentina/Buenos_Aires"):
        frame(zone, 0, 304, 805)
    _, noon = clock_map.sun(datetime(2026, 3, 20, 12, tzinfo=timezone.utc))
    assert abs(noon) < .08
    print("PASS compact and ultrawide layouts, second hand, cached globe and zone change")


if __name__ == "__main__":
    zones()
    faces()
