"""Windows Memphis connection status, in the 327 x 131 Dial-Up Networking frame."""
import cairo

import bar_face
import display_controls as ui
import display_type as font
from keyboard_face import frame, hit

WIDTH, HEIGHT, EXPANDED = 327, 131, 297
TITLE = {"help": (288, 5, 16, 14), "close": (306, 5, 16, 14), "drag": (3, 3, 321, 18)}
BUTTONS = {"ok": (236, 35, 74, 23), "link": (236, 64, 75, 23), "details": (236, 94, 75, 23)}
CHOICE = {"yes": (236, 35, 75, 23), "no": (236, 64, 75, 23)}


def caption(state):
    return "Connected to " + state.name if state.connected else "Network Connection"


def summary(state):
    if not state.connected:
        return ("Not connected", "Duration:  000:00:00", "Bytes received:  0", "Bytes sent:  0")
    hours, rest = divmod(state.duration, 3600)
    speed = f"Connected at {state.speed_mbps * 1_000_000:,} bps"
    if not state.speed_mbps:
        speed = "Connected via " + state.kind
    elif font.width(speed) > 165:
        speed = f"Connected at {state.speed_mbps:,} Mbps"
    return (speed, f"Duration:  {hours:03}:{rest//60:02}:{rest%60:02}",
            f"Bytes received:  {state.rx_bytes:,}", f"Bytes sent:  {state.tx_bytes:,}")


def details(state):
    return (("Device", f"{state.kind} ({state.interface})" if state.interface else ""),
            ("IP address", state.address), ("Subnet mask", state.netmask),
            ("Gateway", state.gateway), ("Hardware address", state.mac.upper()),
            ("Packets received", f"{state.rx_packets:,}"), ("Packets sent", f"{state.tx_packets:,}"))


def controls(page):
    if page == "confirm":
        return CHOICE
    if page:
        return {"ok": BUTTONS["ok"]}
    return BUTTONS


def target(page, x, y):
    return hit(TITLE, x, y) or hit(controls(page), x, y)


def draw(cr, state, *, expanded=False, page="", focused="ok", pressed=None, active=True):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    h = EXPANDED if expanded else HEIGHT
    frame(cr, (0, 0, WIDTH, h), caption(state), pressed, active, icon="rasapi32_104-1")
    bar_face.icon(cr, "rasapi32_104-0", 15, 35, 32)
    if page == "confirm":
        lines = ("Disconnect from", ui.clipped(state.name, 155) + "?", "This will interrupt active", "network connections.")
    elif page == "help":
        lines = ("Speed is the link rate.", "Duration is time connected.", "Bytes count interface traffic.", "Details shows TCP/IP settings.")
    elif page == "busy":
        lines = ("Disconnecting...",)
    elif page:
        lines = (page, "Check Network Settings", "in the tray shortcut menu.")
    else:
        lines = summary(state)
    for y, line in zip((37, 56, 76, 95), lines):
        # The resource places the three counters in separate static controls.
        label, separator, value = line.partition(":  ") if not page else (line, "", "")
        if separator:
            font.draw(cr, label + ":", 64, y)
            x = 63 + font.width(label + separator)
            font.draw(cr, ui.clipped(value, 230-x), x, y)
        else:
            font.draw(cr, ui.clipped(line, 165), 64, y)
    labels = {"ok": ("OK", None), "yes": ("Yes", 0), "no": ("No", 0),
              "link": ("Disconnect", None) if state.connected else ("Connect...", 0),
              "details": ("Details", 0)}
    for key, bounds in controls(page).items():
        label, mnemonic = labels[key]
        down = pressed == key
        ui.button(cr, bounds, label, default=focused == key, focus=focused == key and active,
                  down=down, mnemonic=mnemonic, left=251 if key == "details" else None)
        if key == "link" and state.connected:
            ui.rect(cr, 261+down, 80+down, 6, 1, ui.BLACK)
        if key == "details":
            for x in (286, 292):
                font.draw(cr, "<" if expanded else ">", x+down, 101+down)
    if expanded:
        ui.group(cr, (15, 133, 296, 149), "Connection details")
        for i, (label, value) in enumerate(details(state)):
            y = 146 + 18*i
            font.draw(cr, label + ":", 26, y)
            font.draw(cr, ui.clipped(value or "Unavailable", 177), 123, y)
