"""Windows Memphis Network control panel, 367 × 460 logical pixels."""
import cairo
import bar_face
import display_type as font
from display_controls import (BLACK, WHITE, SILVER, NAVY, GRAY, LIGHT, arrow, bevel,
                              button, clipped, contains, focus_rect, group, rect)
from keyboard_face import frame, tabs, hit


WIDTH, HEIGHT = 367, 460
TABS = ((11, 85, "Configuration"), (85, 156, "Identification"), (156, 239, "Access Control"))
TOP = {"help": (328, 5, 16, 14), "close": (346, 5, 16, 14), "drag": (3, 3, 361, 18),
       **{f"tab{i}": (left, 29, right-left, 20) for i, (left, right, _) in enumerate(TABS)}}
FOOT = {"ok": ((202, 427, 75, 23), "OK", None), "cancel": ((283, 427, 75, 23), "Cancel", None)}
MAIN = {"connect": ((28, 210, 99, 23), "Connect...", 0),
        "disconnect": ((133, 210, 101, 23), "Disconnect...", 0),
        "properties": ((240, 210, 99, 23), "Properties", 0),
        "wifi": ((28, 292, 147, 26), "Wi-Fi Networks...", 0),
        "status": ((192, 292, 147, 26), "Connection Status...", 11)}
LIST = (28, 85, 311, 106)
COMBO = (28, 259, 311, 21)
DIALOG = (17, 79, 333, 301)
AP_LIST = (33, 148, 301, 106)
AUTO = (34, 308, 279, 15)
SECRET = (40, 250, 287, 21)
DISMISS = (329, 84, 16, 14)
WIFI = {"radio": ((33, 265, 112, 23), "", 0), "scan": ((259, 265, 75, 23), "Refresh", 0)}
ACCEPT = (178, 343, 75, 23)
BACK = (259, 343, 75, 23)

# Client, adapter and protocol list glyphs on the original Network sheet.
_COLORS = {".": BLACK, "a": GRAY, "b": SILVER, "c": NAVY, "d": 0x00FFFF, "e": 0x0000FF,
           "f": 0x00FF00, "g": 0x008000, "h": 0xFF0000, "i": 0xFFFF00, "j": 0x808000}
_ICONS = (
    ("___aaaaaaaaaa___", "__abbbbbbbbba.__", "__abcccccccba.__", "__abcdeeeeeba.__",
     "__abcdeeeeeba.__", "__abceeeeeeba.__", "__abceeeeeeba.__", "__abbbbbbbbba.__",
     "__aaaaaaaaaaa.__", "_a___________a._", "_a_bffbbb...ba._", "_a_bbbbbbbbbba._",
     "_aaaaaaaaaaaaa._", "__............__"),
    ("", "", "aaaaaaaaaaaaaa._", "agggggggbfgfbg._", "ahbagb.gbgb.bb..", "ag.....gbg..bg..",
     "ahbagb.gbgggbb..", "ag.....gbbbbbg..", "agbagb.gbgbgbg..", "ag.....gbg.g.g._",
     "agggggggbggggg._", ".......aijij..._", "_______aijij.___", "_______......___"),
    ("", "", "", "aaaa___aaaaaaaaa", "bbb_._a_bbbbbbbb", "...b_._a........", "___.b_a.________",
     "____ab._________", "____ab._________", "___jjjj.________", "___j_ij.________",
     "___j_ij.________", "___.....________", "____ab._________", "____ab._________")
)


def popup(count):
    return (28, 280, 311, 4+16*min(6, count))


def component(cr, index, x, y):
    for j, line in enumerate(_ICONS[index]):
        for i, color in enumerate(line):
            if color != "_":
                rect(cr, x+i, y+j, 1, 1, _COLORS[color])


def label(cr, value, x, y, width, color=BLACK):
    font.draw(cr, clipped(value or "Unavailable", width), x, y, color)


def rows(cr, lines, x, y, width=282):
    for i, line in enumerate(lines):
        if line:
            label(cr, line, x, y+15*i, width)


def action(cr, w, key, bounds, title, mnemonic=None, default=False):
    button(cr, bounds, title, mnemonic=mnemonic, default=default, down=w.pressed == key,
           disabled=w.disabled(key), focus=w.focused == key and w.is_active())


def list_box(cr, w, box, entries, placeholder):
    x, y, width, height = box
    bevel(cr, box, inset=True, fill=WHITE)
    count = len(entries)
    scroll = count > 6
    width -= 4 + 16*scroll
    x += 2
    y += 2
    if not count:
        label(cr, placeholder, x+4, y+4, width-8, GRAY)
    selected_row, top = (w.selected, w.top) if box == LIST else (w.index, w.offset)
    for i, (icon, title) in enumerate(entries[top:top+6]):
        ty = y+16*i
        selected = i+top == selected_row
        if selected:
            rect(cr, x+17, ty, width-17, 16, NAVY)
            if w.focused == "list":
                focus_rect(cr, (x+17, ty, width-17, 16), WHITE)
        if isinstance(icon, int):
            component(cr, icon, x, ty)
        else:
            bar_face.icon(cr, icon, x, ty)
        label(cr, title, x+19, ty+3, width-22, WHITE if selected else BLACK)
    if scroll:
        x += width
        rect(cr, x, y, 16, height-4, LIGHT)
        arrow(cr, x, y, up=True, down=w.pressed == "up")
        arrow(cr, x, y+height-20, down=w.pressed == "down")
        track = height - 36
        size = max(9, round(6*track/count))
        pos = round(top*(track-size)/(count-6))
        bevel(cr, (x, y+16+pos, 16, size), scroll=True)


def configuration(cr, w):
    font.draw(cr, "The following network components are installed:", 28, 69, mnemonic=14)
    list_box(cr, w, LIST, [(icon, title) for icon, title, _ in w.items], w.message or "Reading network settings...")
    for key, values in MAIN.items():
        action(cr, w, key, *values)
    font.draw(cr, "Network connection:", 28, 245, mnemonic=8)
    bevel(cr, COMBO, inset=True, fill=WHITE)
    selected = w.focused == "profile"
    if selected:
        rect(cr, 31, 262, 289, 15, NAVY)
        focus_rect(cr, (31, 262, 289, 15), WHITE)
    profile = w.profile
    label(cr, profile.name if profile else "(No saved connection)", 33, 265, 285, WHITE if selected else BLACK)
    arrow(cr, 321, 261, down=w.modal == "profiles", h=17)
    group(cr, (28, 332, 311, 69), "Description")
    rows(cr, w.description(), 39, 348, 289)


def field(cr, title, value, y):
    font.draw(cr, title, 28, y+5)
    bevel(cr, (146, y, 193, 20), inset=True, fill=SILVER)
    label(cr, value, 151, y+5, 183)


def identification(cr, w):
    bar_face.icon(cr, "computer", 28, 72, 32)
    rows(cr, ("The following information identifies your", "computer on the network."), 76, 74, 266)
    d = w.device
    field(cr, "Computer name:", w.state.hostname, 132)
    field(cr, "Network adapter:", d.name if d else "", 166)
    field(cr, "Network address:", d.address if d else "", 200)
    field(cr, "Hardware address:", d.mac if d else "", 234)
    group(cr, (28, 290, 311, 83), "Description")
    rows(cr, ("Select a network adapter on the Configuration tab",
              "to view its current addresses here.", "Press F5 to refresh."), 39, 306)


def access(cr, w):
    rows(cr, ("NetworkManager controls access to network settings.",
              "Your current permissions are shown below."), 28, 73, 310)
    names = ("Use connections:", "Change own profiles:", "Change system profiles:", "Control Wi-Fi:")
    for i, (title, value) in enumerate(zip(names, w.state.permissions or ("",)*4)):
        field(cr, title, {"yes": "Allowed", "auth": "Authentication required",
                          "no": "Access denied"}.get(value, "Unavailable"), 135+i*34)
    group(cr, (28, 290, 311, 83), "Access Control")
    rows(cr, ("Your Linux account and the system policy determine",
              "what you can change. Some actions may require",
              "an administrator's permission."), 39, 306)


def dialog(cr, w):
    title = {"properties": "Connection Properties", "wifi": "Wi-Fi Networks",
             "join": "Connect to Network", "help": "Network Help"}.get(w.modal, "Network")
    frame(cr, DIALOG, title, w.pressed, True, False)
    if w.modal == "properties":
        d, p = w.device, w.profile
        bar_face.icon(cr, "computer", 35, 113, 32)
        rows(cr, (p.name if p else d.name, f"{d.kind} ({d.name})  -  {d.state}"), 82, 117, 245)
        group(cr, (33, 161, 301, 135), "TCP/IP")
        method = {"auto": "Automatic (DHCP)", "manual": "Manual"}.get(p.method, p.method) if p else ""
        for i, (name, value) in enumerate((
            ("Address method", method), ("Current IP address", d.address), ("Default gateway", d.gateway),
            ("DNS servers", d.dns), ("Hardware address", d.mac), ("Link speed", f"{d.speed:,} Mbps" if d.speed else "")
        )):
            font.draw(cr, name + ":", 44, 176+i*19)
            label(cr, value, 153, 176+i*19, 170)
        if p and not p.temporary:
            bevel(cr, (34, 308, 13, 13), inset=True, fill=WHITE)
            if w.automatic:
                for i, dy in enumerate((5, 6, 7, 6, 5, 4, 3)):
                    rect(cr, 37+i, 308+dy, 1, 3, BLACK)
            font.draw(cr, "Connect automatically when available", 53, 309, mnemonic=8)
            if w.focused == "auto":
                focus_rect(cr, (51, 306, 191, 16))
        else:
            font.draw(cr, "No saved profile selected.", 35, 309)
    elif w.modal == "wifi":
        font.draw(cr, "Select a wireless network:", 33, 126)
        entries = [("network", f"{clipped(ap.name, 156)}    {ap.security}    {ap.strength}%")
                   for ap in w.points]
        info = "No networks found." if w.state.wireless else "Wi-Fi is turned off."
        if not w.state.hardware:
            info = "The wireless hardware is switched off."
        list_box(cr, w, AP_LIST, entries, "Please wait..." if w.busy else info)
        action(cr, w, "radio", WIFI["radio"][0], "Turn Wi-Fi " + ("Off" if w.state.wireless else "On"))
        action(cr, w, "scan", *WIFI["scan"])
        rows(cr, ("For a saved network, use the connection list on the",
                  "Configuration tab."), 33, 301)
    else:
        bar_face.icon(cr, "computer", 37, 118, 32)
        rows(cr, w.lines, 83, 120, 246)
        if w.modal == "join" and w.point.security != "Open":
            font.draw(cr, "Network password:", 40, 232, mnemonic=8)
            bevel(cr, SECRET, inset=True, fill=WHITE)
            stars = "*" * min(len(w.password), 42)
            font.draw(cr, stars, 45, 255)
            if w.focused == "password":
                rect(cr, 45+font.width(stars)+1, 254, 1, 13, BLACK)
    if w.busy:
        font.draw(cr, "Please wait...", 34, 349)
    if w.modal not in ("help", "message"):
        action(cr, w, "back", BACK, "Cancel", default=w.modal in ("confirm", "join"))
        action(cr, w, "accept", ACCEPT, "Connect" if w.modal in ("wifi", "join") else "OK",
               default=w.modal not in ("confirm", "join"))
    else:
        action(cr, w, "back", BACK, "OK", default=True)


def draw(cr, w):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    frame(cr, (0, 0, WIDTH, HEIGHT), "Network", w.pressed, w.is_active() and w.modal in ("", "profiles"))
    tabs(cr, w.tab, w.focused == "tabs", TABS, WIDTH, HEIGHT)
    (configuration, identification, access)[w.tab](cr, w)
    for key, values in FOOT.items():
        action(cr, w, key, *values, default=key == "ok")
    if w.modal == "profiles":
        list_box(cr, w, popup(len(w.device.profiles)), [("network", p.name) for p in w.device.profiles], "")
    elif w.modal:
        dialog(cr, w)
