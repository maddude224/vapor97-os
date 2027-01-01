"""Read the guest's local time zone and its representative city offline."""
from datetime import datetime
from functools import lru_cache
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, TZPATH


def zone_name():
    name = os.getenv("TZ", "").lstrip(":")
    if not name:
        try:
            name = os.readlink("/etc/localtime")
        except OSError:
            try:
                name = Path("/etc/timezone").read_text().strip()
            except OSError:
                return ""
    return name.split("zoneinfo/")[-1].removeprefix("posix/").removeprefix("right/")


def local_time():
    name = zone_name()
    if name:
        try:
            return name, datetime.now(ZoneInfo(name))
        except (ZoneInfoNotFoundError, ValueError):
            pass
    now = datetime.now().astimezone()
    return now.tzname() or "Local time", now


def offset(now):
    minutes = int(now.utcoffset().total_seconds() / 60)
    hours, rest = divmod(abs(minutes), 60)
    return f"UTC{'-' if minutes < 0 else '+'}{hours:02d}:{rest:02d}"


def coordinates(value):
    # IANA zone.tab and zone1970.tab use signed ISO 6709 degrees/minutes
    # with optional seconds. The longitude has three degree digits.
    match = re.fullmatch(r"([+-]\d{4}(?:\d{2})?)([+-]\d{5}(?:\d{2})?)", value)
    def decimal(part, end):
        degrees, minutes = int(part[1:end]), int(part[end:end+2])
        seconds = int(part[end+2:] or "0")
        return (-1 if part[0] == "-" else 1) * (degrees + minutes/60 + seconds/3600)
    if not match:
        raise ValueError(value)
    return decimal(match[1], 3), decimal(match[2], 4)


@lru_cache(maxsize=1)
def locations():
    places, aliases = {}, {}
    for root in TZPATH:
        for source in ("zone1970.tab", "zone.tab", "tzdata.zi"):
            try:
                rows = (Path(root) / source).read_text().splitlines()
            except OSError:
                continue
            for line in rows:
                if not line or line.startswith("#"):
                    continue
                fields = line.split()
                if source == "tzdata.zi":
                    if fields[0] in ("Link", "L"):
                        aliases[fields[2]] = fields[1]
                else:
                    places.setdefault(fields[2], coordinates(fields[1]))
        if places:
            break
    for alias, target in aliases.items():
        if target in places:
            places.setdefault(alias, places[target])
    return places
