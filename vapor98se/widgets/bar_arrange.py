"""Arrange floating task windows within the active workspace's usable area."""
from math import floor, isqrt

import bar_system as system


def eligible(windows, workspace):
    """Leave master tiles, pinned windows and maximized clients alone."""
    if not workspace or workspace < 1:
        return []
    return [w for w in windows if w["workspace"].get("id") == workspace
            and w.get("floating") and not w.get("pinned")
            and not w.get("fullscreen") and not w.get("fullscreenClient")
            and system.regular(w)]


def _work_area(monitor):
    # Only the output resolution is physical. Origins and layer reservations
    # (including the taskbar) are already expressed in logical coordinates.
    w, h = monitor["width"], monitor["height"]
    if monitor.get("transform", 0) % 2:
        w, h = h, w
    scale = monitor.get("scale", 1)
    left, top, right, bottom = monitor["reserved"]
    return (monitor["x"] + left, monitor["y"] + top,
            floor(w / scale) - left - right, floor(h / scale) - top - bottom)


def _boxes(mode, area, count):
    x, y, w, h = area
    if mode == "cascade":
        # Leave title bars exposed. Restart the stack before hitting the bar.
        step = min(22, min(w, h) // 4)
        layers = min(w, h) // (4 * max(1, step)) + 1
        for i in range(count):
            offset = (i % layers) * step
            yield x + offset, y + offset, w * 3 // 4, h * 3 // 4
        return

    # Tile horizontally in rows or vertically in columns. For larger sets,
    # split each band again instead of reducing windows to thin strips.
    vertical = mode == "vertical"
    across, along = (h, w) if vertical else (w, h)
    bands = (count + isqrt(count) - 1) // isqrt(count)
    for i in range(bands):
        start, end = along * i // bands, along * (i + 1) // bands
        cells = count // bands + (i < count % bands)
        for j in range(cells):
            a, b = across * j // cells, across * (j + 1) // cells
            if vertical:
                yield x + start, y + a, end - start, b - a
            else:
                yield x + a, y + start, b - a, end - start


def arrange(mode):
    if mode not in ("cascade", "horizontal", "vertical"):
        raise ValueError("Unknown window arrangement")
    clients, active, workspace = system.snapshot()
    windows = eligible(clients, workspace)
    if not windows:
        return
    output = next((m for m in system.hypr("monitors")
                   if m["activeWorkspace"]["id"] == workspace and not m.get("disabled")), None)
    if not output:
        return
    area = _work_area(output)
    x, y, width, height = area
    if mode == "cascade":
        # Raise back to front without changing keyboard focus.
        windows.sort(key=lambda w: (w["address"] == active, -w.get("focusHistoryID", 0)))
    targets = []
    for window, (left, top, w, h) in zip(windows, _boxes(mode, area, len(windows))):
        if min(w, h) <= 2:
            return
        # Leave a pixel for the theme's border on each side.
        targets.append(f'{{"address:{window["address"]}", {left+1}, {top+1}, {w-2}, {h-2}}}')

    # Recheck each target inside the compositor before dispatch. A task can
    # close, switch workspaces or rejoin the master layout after snapshot().
    # Respect clients that impose a minimum size on their floating window.
    raise_window = 'hl.dispatch(hl.dsp.window.alter_zorder({window = win, mode = "top"}))'
    system.query("hyprctl", "eval", f"""
local ws = hl.get_active_workspace()
if not ws or ws.id ~= {workspace} then return end
for _, box in ipairs({{{",".join(targets)}}}) do
    local win = hl.get_window(box[1])
    if win and win.mapped and not win.hidden and win.floating and not win.pinned
        and win.workspace and win.workspace.id == ws.id and win.fullscreen == 0
        and win.fullscreen_client == 0 then
        hl.dispatch(hl.dsp.window.resize({{window = win, x = box[4], y = box[5], relative = false}}))
        local size = win.size
        local x = math.max({x+1}, math.min(box[2], {x+width-1} - size.x))
        local y = math.max({y+1}, math.min(box[3], {y+height-1} - size.y))
        hl.dispatch(hl.dsp.window.move({{window = win, x = x, y = y, relative = false}}))
        {raise_window if mode == "cascade" else ""}
    end
end
""")
