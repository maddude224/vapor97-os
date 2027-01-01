"""Pure display layout model for Omarchy Display Manager's state/preview JSON.

Positions are logical pixels. Keep the live coordinate system during editing
and translate only the serialized preview, like DisplayModel.normalizePositions.
"""
from collections import deque
from copy import deepcopy
from itertools import combinations, product
from math import floor, isfinite
import re

_MODE = re.compile(r"([0-9]{1,5})x([0-9]{1,5})@([0-9]{1,5}(?:\.[0-9]{1,16})?)(?:Hz)?")
_CONNECTOR = re.compile(r"[A-Za-z0-9_.:-]+")
_SCALES = (1., 1.2, 1.25, 4/3, 1.5, 1.6, 1.75, 2., 2.25, 2.5, 3., 4.)
_LIMIT = 2**31 - 1


def _number(value):
    return type(value) in (int, float) and -_LIMIT <= value <= _LIMIT and isfinite(value)


def _parts(mode):
    match = _MODE.fullmatch(mode) if isinstance(mode, str) else None
    if not match:
        return None
    w, h, hz = match.groups()
    w, h, hz = int(w), int(h), floor(float(hz)*100 + .5)/100
    if 0 < w <= 65535 and 0 < h <= 65535 and 0 < hz <= 10000:
        return w, h, hz
    return None


def _mode(w, h, hz):
    return f"{w}x{h}@{hz:.2f}".rstrip("0").rstrip(".")


def _index(rows):
    if not isinstance(rows, list):
        raise ValueError("Expected a list of displays.")
    index = {}
    for row in rows:
        name = row.get("name") if isinstance(row, dict) else None
        if not isinstance(name, str) or not _CONNECTOR.fullmatch(name) or name in index:
            raise ValueError("Invalid or duplicate display connector.")
        if type(row.get("disabled", False)) is not bool:
            raise ValueError("Invalid display connection state.")
        index[name] = row
    return index


def _fingerprint(row):
    value = row.get("fingerprint")
    if isinstance(value, str) and value.strip() and value.strip("| "):
        return value
    fields = (row.get(k) for k in ("make", "model", "serial"))
    return "|".join(s for s in fields if isinstance(s, str) and s.strip()) or row["name"]


def topology(rows):
    """The helper's sorted EDID key includes disabled and identical outputs."""
    return "::".join(sorted(_fingerprint(row) for row in _index(rows).values()))


def _scale(value):
    if not _number(value) or not .25 <= value <= 8:
        raise ValueError("Invalid display scale.")
    # Hyprland may report 4/3 as 1.333333.
    return next((s for s in _SCALES if abs(s-value) < 1e-5), float(value))


def _fits(w, h, scale):
    return all(abs(n / scale - round(n / scale)) < .0001 for n in (w,h))


def _set_parts(row, parts):
    if parts is None:
        row.update(mode="", width=0, height=0, refresh=0.)
    else:
        w,h,hz = parts
        row.update(mode=_mode(w,h,hz), width=w, height=h, refresh=hz)


def normalize(rows):
    """Copy live state and keep the active mode even on virtual outputs without EDID."""
    _index(rows)
    result = deepcopy(rows)
    for row in result:
        disabled = row.setdefault("disabled", False)
        row["fingerprint"] = _fingerprint(row)
        row.setdefault("focused", False)
        mirror = row.get("mirror", row.get("mirrorOf", ""))
        if mirror is not None and not isinstance(mirror, str):
            raise ValueError("Invalid display mirror.")
        row["mirror"] = "" if disabled or mirror in (None, "none") else mirror
        modes = row.get("modes", row.get("availableModes")) or []
        if not isinstance(modes, list):
            raise ValueError("Invalid display mode list.")
        choices = list(dict.fromkeys(p for mode in modes if (p := _parts(mode))))
        current = row.get("mode")
        if current is None:
            refresh = row.get("refresh", row.get("refreshRate", 60))
            current = f"{row.get('width')}x{row.get('height')}@{refresh}"
        parts = _parts(current)
        if disabled and choices and parts not in choices:
            parts = choices[0]
        if not disabled and not parts:
            raise ValueError("No usable mode reported for " + row["name"] + ".")
        if parts and parts not in choices:
            choices.append(parts)
        row["modes"] = [_mode(*p) for p in choices]
        _set_parts(row, parts)
        for key in ("x", "y", "transform"):
            value = row.get(key, 0)
            if disabled and value is None:
                value = 0
            if not _number(value) or int(value) != value:
                raise ValueError("Invalid display coordinates or orientation.")
            row[key] = int(value)
        value = row.get("scale", 1)
        row["scale"] = _scale(1 if disabled and not value else value)
    return result


def resolution(row):
    return row["mode"].partition("@")[0]


def resolutions(row):
    return list(dict.fromkeys(mode.partition("@")[0] for mode in row["modes"]))


def _rates(row, area):
    return list(dict.fromkeys(p[2] for m in row["modes"]
                              if m.partition("@")[0] == area and (p := _parts(m))))


def rates(row):
    return _rates(row, resolution(row))


def scales(row):
    parts = _parts(row.get("mode"))
    if not parts:
        return []
    w,h,_ = parts
    values = set(_SCALES)
    values.add(_scale(row.get("scale", 1)))
    return sorted(s for s in values if _fits(w,h,s))


def size(row):
    parts = _parts(row.get("mode"))
    if not parts:
        if row.get("disabled"):
            return 0,0
        raise ValueError("Invalid display mode.")
    w,h,_ = parts
    if row.get("transform", 0) % 2:
        w,h = h,w
    scale = _scale(row.get("scale", 1))
    return floor(w/scale+.5), floor(h/scale+.5)


def _extended(row):
    return not row.get("disabled") and not row.get("mirror")


def _rect(row):
    w,h = size(row)
    return row["x"], row["y"], row["x"]+w, row["y"]+h


def _overlap(a,b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _touching(first, second, axis):
    along = 1-axis
    return ((first[axis+2] == second[axis] or first[axis] == second[axis+2])
            and min(first[along+2],second[along+2]) > max(first[along],second[along]))


def validate(rows):
    index = _index(rows)
    if not any(_extended(row) for row in rows):
        raise ValueError("Keep at least one independent display on.")
    for row in rows:
        if row.get("disabled"):
            continue
        target = row.get("mirror", "")
        if not isinstance(target, str) or target and (target not in index or not _extended(index[target])):
            raise ValueError("Choose an active, independent display to duplicate.")
        parts = _parts(row.get("mode"))
        if not parts or ("modes" in row and (not isinstance(row["modes"], list)
                         or not any(_parts(m) == parts for m in row["modes"]))):
            raise ValueError("This display mode is not available.")
        if type(row.get("transform")) is not int or not 0 <= row["transform"] <= 7:
            raise ValueError("Choose a valid display orientation.")
        if not _fits(*parts[:2], _scale(row.get("scale"))):
            raise ValueError("Choose a scale that gives whole logical pixels.")
        if any(type(row.get(key)) is not int for key in ("x","y")) or not all(map(_number, _rect(row))):
            raise ValueError("Display positions must be whole logical pixels.")
    rects = [_rect(row) for row in rows if _extended(row)]
    if any(_overlap(a,b) for a,b in combinations(rects,2)):
        raise ValueError("Move the displays so they do not overlap.")
    if any(max(r[i+2] for r in rects)-min(r[i] for r in rects) > _LIMIT for i in (0,1)):
        raise ValueError("Displays are too far apart.")


def config(rows):
    """Return stable helper input without transient focus, EDID or preferred modes."""
    validate(rows)
    index = _index(rows)
    sources = [row for row in rows if _extended(row)]
    x = min(r["x"] for r in sources)
    y = min(r["y"] for r in sources)
    result = []
    # Activate independent outputs first. Never switch off a sole working
    # screen before bringing up its replacement.
    for row in sorted(rows, key=lambda r: (bool(r.get("disabled")), bool(r.get("mirror")), r["name"])):
        entry = {"name": row["name"], "disabled": row.get("disabled", False)}
        if not entry["disabled"]:
            target = row.get("mirror", "")
            source = index[target] if target else row
            entry.update(mode=_mode(*_parts(row["mode"])), x=source["x"]-x, y=source["y"]-y,
                         scale=_scale(row["scale"]), transform=row["transform"], mirror=target)
        result.append(entry)
    return result


def _edit(rows, name):
    draft = [row.copy() for row in _index(rows).values()]
    selected = next((r for r in draft if r["name"] == name), None)
    if not selected:
        raise ValueError("The selected display is no longer connected.")
    return draft, selected


def _commit(rows, draft):
    index = _index(draft)
    for row in draft:
        target = row.get("mirror")
        if target and target in index:
            row.update(x=index[target]["x"], y=index[target]["y"])
    validate(draft)
    for original, edited in zip(rows, draft):
        original.update(edited)


def _place(row, x, y, rects, tolerance=0):
    """Snap aligned edges, then project out of overlaps at the closest free boundary."""
    w,h = size(row)
    sx, sy = set(), set()
    xs, ys = set(), set()
    for left, top, right, bottom in rects:
        xs.update((left-w,right))
        ys.update((top-h,bottom))
        if top-tolerance <= y+h and y <= bottom+tolerance:
            sx.update((left-w,left,right-w,right))
        if left-tolerance <= x+w and x <= right+tolerance:
            sy.update((top-h,top,bottom-h,bottom))

    def snap(n, options):
        near = [p for p in options if abs(p-n) <= tolerance]
        return min(near, key=lambda p: (abs(p-n),p), default=n)

    x,y = snap(x,sx),snap(y,sy)
    xs.add(x)
    ys.add(y)
    # Each blocked region is a rectangle in the moving output's origin
    # space. The nearest free point is on a side or at an intersection.
    def free(a,b):
        return not any(_overlap((a,b,a+w,b+h),other) for other in rects)
    choices = ((a,b) for a,b in product(xs,ys) if free(a,b))
    row["x"],row["y"] = min(choices, key=lambda p: ((p[0]-x)**2+(p[1]-y)**2,
                                                   abs(p[1]-y),p[0],p[1]))


def move(rows, name, x, y, tolerance=12):
    draft,row = _edit(rows,name)
    if not _extended(row):
        raise ValueError("Only independent displays can be moved.")
    if not all(map(_number, (x,y,tolerance))) or tolerance < 0:
        raise ValueError("Invalid display position.")
    others = [_rect(r) for r in draft if r is not row and _extended(r)]
    _place(row,round(x),round(y),others,tolerance)
    _commit(rows,draft)


def _neighbor(old, new, other):
    """Carry a touching output along with the same side of a resized display."""
    for a,b in ((0,1),(1,0)):
        if not _touching(old,other,a):
            continue
        p = list(other[:2])
        if old[a+2] == other[a]:
            p[a] = new[a+2]
        else:
            p[a] = new[a]-(other[a+2]-other[a])
        # Retain aligned edges or the relative offset. A rotation that
        # shortens the side must still leave a shared edge for the pointer.
        length = other[b+2]-other[b]
        p[b] += new[b]-old[b]
        if old[b] != other[b] and old[b+2] == other[b+2]:
            p[b] = new[b+2]-length
        elif old[b] != other[b] and old[b] + old[b+2] == other[b] + other[b+2]:
            p[b] = (new[b]+new[b+2]-length)//2
        if p[b] >= new[b+2]:
            p[b] = max(new[b],new[b+2]-length)
        elif p[b]+length <= new[b]:
            p[b] = new[b]
        return p
    return None


def _reflow(rows, draft, selected):
    old = {r["name"]:_rect(r) for r in rows if _extended(r)}
    todo = {r["name"]:r for r in draft if _extended(r)}
    queue = deque([todo.pop(selected["name"])])
    placed = [_rect(selected)]
    while todo:
        if not queue:
            # A disconnected island of outputs may now intersect the resized one.
            first = todo.pop(next(iter(todo)))
            _place(first,first["x"],first["y"],placed)
            placed.append(_rect(first))
            queue.append(first)
        root = queue.popleft()
        for key, row in list(todo.items()):
            point = _neighbor(old[root["name"]],_rect(root),old[key])
            if point is not None:
                _place(row,*point,placed)
                placed.append(_rect(row))
                queue.append(todo.pop(key))


def set_mode(rows, name, resolution=None, rate=None, scale=None, transform=None):
    draft,row = _edit(rows,name)
    if row["disabled"]:
        raise ValueError("Turn on this display before changing its mode.")
    before = size(row)
    area = row["mode"].partition("@")[0] if resolution is None else resolution
    options = _rates(row,area)
    if not options:
        raise ValueError("This resolution is not available.")
    if rate is not None and (not _number(rate) or floor(rate*100+.5)/100 not in options):
        raise ValueError("This refresh rate is not available.")
    hz = min(options,key=lambda f: abs(f-(row["refresh"] if rate is None else rate)))
    _set_parts(row,_parts(f"{area}@{hz}"))
    choices = scales(row)
    if scale is not None:
        scale = _scale(scale)
        if scale not in choices:
            raise ValueError("This scale is not available at the selected resolution.")
        row["scale"] = scale
    elif row["scale"] not in choices:
        row["scale"] = 1.
    if transform is not None:
        if type(transform) is not int or not 0 <= transform <= 7:
            raise ValueError("Choose a valid display orientation.")
        row["transform"] = transform
    if _extended(row) and before != size(row):
        _reflow(rows,draft,row)
    _commit(rows,draft)


def _close_gap(rows, removed):
    """Reconnect only groups that touched the detached screen. Move each group intact."""
    todo = {r["name"]:r for r in rows if _extended(r)}
    groups = []
    while todo:
        group = [todo.pop(next(iter(todo)))]
        for member in group:
            rect = _rect(member)
            for name, row in list(todo.items()):
                if any(_touching(rect,_rect(row),axis) for axis in (0,1)):
                    group.append(todo.pop(name))
        if any(_touching(removed,_rect(r),axis) for r in group for axis in (0,1)):
            groups.append(group)
    if len(groups) < 2:
        return
    groups.sort(key=lambda g: min((r["x"],r["y"]) for r in g))
    fixed = groups[0]
    for group in groups[1:]:
        moving = [_rect(r) for r in group]
        other = [_rect(r) for r in rows if _extended(r) and r not in group]
        shifts = set()
        for edge,part in product(map(_rect,fixed),moving):
            for a,b in ((0,1),(1,0)):
                # Prefer a straight slide. At an elbow, align the nearest ends.
                delta = [0,0]
                if edge[b+2] <= part[b]:
                    delta[b] = edge[b+2]-part[b+2]
                elif part[b+2] <= edge[b]:
                    delta[b] = edge[b]-part[b]
                for offset in (edge[a+2]-part[a],edge[a]-part[a+2]):
                    delta[a] = offset
                    shifts.add(tuple(delta))
        for dx,dy in sorted(shifts,key=lambda p:(p[0]**2+p[1]**2,abs(p[1]),p)):
            if any(_overlap((l+dx,t+dy,r+dx,b+dy),obstacle)
                   for (l,t,r,b),obstacle in product(moving,other)):
                continue
            for r in group:
                r["x"] += dx
                r["y"] += dy
            fixed.extend(group)
            break


def set_output(rows, name, mode):
    draft,row = _edit(rows,name)
    original = _rect(row) if _extended(row) else None
    if not isinstance(mode,str):
        raise ValueError("Invalid display connection mode.")
    if mode != "extend" and any(r.get("mirror") == name for r in draft):
        raise ValueError("Stop duplicating this display first.")
    if mode == "off":
        row.update(disabled=True, mirror="")
    elif mode == "extend":
        if not _extended(row):
            others = [_rect(r) for r in draft if _extended(r)]
            row.update(disabled=False, mirror="")
            if others and any(_overlap(_rect(row),r) for r in others):
                right = max(others,key=lambda r:r[2])
                row.update(x=right[2],y=right[1])
    else:
        target = _index(draft).get(mode)
        if not target or target is row or not _extended(target):
            raise ValueError("Choose another independent display to duplicate.")
        row.update(disabled=False, mirror=mode)
    if original and not _extended(row):
        _close_gap(draft,original)
    _commit(rows,draft)
