"""The Windows Memphis update property sheet, painted with the SE controls."""
import bar_face
import display_controls as ui
import display_type as font
import explorer_view
import keyboard_face as sheet
import update_banner
from update_model import CHANNELS

SIZE = 474, 414
CONSOLE = 706, 474
TABS = ((11, 99, "System Update"), (99, 199, "Release Channel"), (199, 287, "Update History"))
NAMES = dict(zip(CHANNELS, ("Stable", "RC", "Edge", "Dev")))
FILTERS = ("All packages", "Omarchy packages", "Linux kernels")
CHOICES = (
    "Tested releases for everyday use.",
    "Release candidates for the next stable version.",
    "The latest development packages. Expect occasional problems.",
    "Run Omarchy from a source checkout in ~/omarchy.",
)
GUIDE = (
    ("Check Now reads the package repositories in a temporary database.",
     "The list is a preview. Omarchy may also update AUR packages, tools",
     "and configuration files. Ignored packages follow your pacman settings.",
     "Update System starts Omarchy's interactive updater after confirmation."),
    ("Choosing a channel here only selects it. Click Apply to review the",
     "change. Switching channels replaces the package sources and runs",
     "a full system update immediately. Returning to a previous channel",
     "may replace installed packages. Dev links a source checkout."),
    ("This list shows the last 150 installations, upgrades and downgrades",
     "recorded in the local pacman log. Choose a filter to narrow the list.",
     "Click Refresh to read the log again. Use the mouse wheel or the",
     "Page Up and Page Down keys to scroll."),
)


def bold(cr, text, x, y, width=420, color=0):
    bar_face._task_text(cr, text, x, y, width, True, color)


def button(w, cr, name, rect, text, enabled=True, default=False, mnemonic=None):
    if enabled:
        w.targets.append((rect, name))
    ui.button(cr, rect, text, down=w.pressed == name, default=default,
              focus=enabled and w.focused == name, disabled=not enabled, mnemonic=mnemonic)


def progress(cr, x, y, width, phase, done=False):
    ui.bevel(cr, (x, y, width, 17), inset=True)
    count = (width-6)//10
    # A moving group means busy. Neither pacman nor checkupdates reports a percentage.
    for i in range(count):
        if done or (i-phase) % count < 6:
            ui.rect(cr, x+4+10*i, y+3, 8, 11, ui.NAVY)


def table(w, cr, x, y, width, columns, rows, visible):
    step = 16
    height = visible*step
    w.visible = visible
    w.limit = max(0, len(rows)-visible)
    w.first = min(w.first, w.limit)
    w.table = (x+2, y+22, width-4-(16 if w.limit else 0), visible*step), rows, step
    ui.bevel(cr, (x, y, width, height+24), inset=True, fill=ui.WHITE)
    left = x+2
    for name, span in columns:
        ui.bevel(cr, (left, y+2, span, 20))
        font.draw(cr, name, left+6, y+7)
        left += span
    for row, fields in enumerate(rows[w.first:w.first+visible]):
        left = x+2
        for i, (value, (_, span)) in enumerate(zip(fields, columns)):
            space = span-10-(16 if w.limit and i == len(columns)-1 else 0)
            font.draw(cr, ui.clipped(value, space), left+6, y+25+step*row)
            left += span
    if w.limit:
        w.ratio = explorer_view.scrollbar(cr, x+width-18, y+22, height, w.first*step,
                                         w.limit*step, "scroll", w.targets)/step


def updates(w, cr):
    update_banner.badge(cr, 22, 59)
    bold(cr, "Memphis 97", 192, 79)
    for i, (name, value) in enumerate((("Version", w.info.version), ("Release channel", w.channel),
                                       ("Restart required", "Yes" if w.info.reboot else "No"))):
        font.draw(cr, name + ":", 192, 104+18*i)
        font.draw(cr, ui.clipped(value if not w.reading else "Reading...", 166), 294, 104+18*i)
    ui.group(cr, (22, 188, 430, 176), "System updates")
    if w.pending:
        rows = []
        for line in w.pending:
            pkg, _, rest = line.partition(" ")
            old, _, new = rest.partition(" -> ")
            rows.append((pkg, old, new))
        table(w, cr, 34, 201, 406, (("Package", 167), ("Installed", 111), ("Available", 124)), rows, 5)
        count = "1 update" if len(rows) == 1 else f"{len(rows)} updates"
        font.draw(cr, f"{count} found.   Last checked: {w.checked}", 35, 310)
    else:
        bar_face.icon(cr, "update", 38, 210, 32)
        bold(cr, "Check for updates to Memphis 97 and installed packages.", 82, 213, 352)
        font.draw(cr, "Check Now lists available updates without installing them.", 82, 231)
        if w.checking:
            font.draw(cr, "Checking package repositories...", 35, 259)
        elif w.error:
            bold(cr, "The update check could not be completed.", 35, 259, color=0x800000)
            font.draw(cr, ui.clipped(w.error, 400), 35, 278)
        elif w.pending == []:
            font.draw(cr, "No new repository packages were found.", 35, 259)
        else:
            font.draw(cr, "Click Update System to start a full system update.", 35, 259)
            font.draw(cr, "You will be asked to confirm before any changes are made.", 35, 276)
        if w.checking or w.pending == []:
            progress(cr, 35, 280, 404, w.phase, w.pending == [])
        if w.checked:
            font.draw(cr, "Last checked: " + w.checked, 35, 310)
    button(w, cr, "check", (224, 330, 99, 23), "Check Now", w.ready, True, 0)
    button(w, cr, "update", (330, 330, 110, 23), "Update System...", w.ready, mnemonic=0)


def channels(w, cr):
    bar_face.icon(cr, "update", 27, 65, 32)
    bold(cr, "Current release channel: " + w.channel, 72, 69, 370)
    font.draw(cr, "Choose which releases to receive on Memphis 97.", 72, 87)
    ui.group(cr, (22, 120, 430, 183), "Release channel")
    for i, channel in enumerate(CHANNELS):
        y = 135+40*i
        key = "radio-" + channel
        label = NAMES[channel] + (" (recommended)" if not i else " (release candidate)" if i == 1 else "")
        sheet.radio(cr, 36, y, w.choice == channel, w.pressed == key)
        font.draw(cr, label, 54, y+2)
        font.draw(cr, CHOICES[i], 54, y+18)
        if w.focused == key:
            ui.focus_rect(cr, (52, y, font.width(label)+5, 15))
        if not w.reading:
            w.targets.append(((34, y-1, 406, 34), key))
    font.draw(cr, "Changing channels also runs a full system update.", 25, 319)
    font.draw(cr, "Click Apply to review the change before it starts.", 25, 336)


def history(w, cr):
    font.draw(cr, "Show:", 23, 73, mnemonic=0)
    box = (61, 67, 182, 21)
    ui.bevel(cr, box, inset=True, fill=ui.WHITE)
    on = w.focused == "filter"
    if on:
        ui.rect(cr, 64, 70, 159, 15, ui.NAVY)
    font.draw(cr, FILTERS[w.filter], 67, 73, ui.WHITE if on else 0)
    ui.arrow(cr, 225, 69, down=w.popup, h=17)
    w.targets.append((box, "filter"))
    button(w, cr, "refresh", (376, 66, 75, 23), "Refresh", not w.reading, mnemonic=0)
    rows = w.info.history
    if w.filter == 1:
        rows = [row for row in rows if row[1].startswith("omarchy")]
    elif w.filter == 2:
        rows = [row for row in rows if row[1] in ("linux", "linux-lts", "linux-hardened", "linux-zen", "linux-cachyos")]
    table(w, cr, 23, 100, 428, (("Date", 82), ("Package", 187), ("Version", 155)), rows, 13)
    count = "1 recent package change" if len(rows) == 1 else f"{len(rows)} recent package changes"
    font.draw(cr, count if rows else "No recent entries to display.", 24, 344)
    if w.popup:
        ui.popup(cr, (61, 88, 182, 50), FILTERS, w.highlight)
        w.targets = [((62, 89+16*i, 180, 16), ("item", i)) for i in range(len(FILTERS))]


def dialog(w, cr):
    w.targets = []
    help_view = w.dialog == "help"
    title = "Memphis Update Help" if help_view else "Confirm System Update"
    sheet.frame(cr, (20, 118, 434, 174), title, w.pressed, w.is_active(), help_button=False)
    w.targets.append(((433, 123, 16, 14), "dismiss"))
    bar_face.icon(cr, "help" if help_view else "update", 33, 155, 32)
    if help_view:
        question, lines = TABS[w.tab][2], GUIDE[w.tab]
    else:
        switch = w.dialog == "switch"
        question = f"Switch from {w.channel} to {NAMES[w.choice]}?" if switch else "Update this computer now?"
        lines = (("Omarchy will switch package sources and immediately run" if switch else
                  "Omarchy will update system packages, tools and settings."),
                 ("a full update. Some packages may be replaced." if switch else
                  "This can include packages outside the preview list."),
                 "Save your work first. Applications may close and you may",
                 "need to restart. Follow the instructions in the update window.")
    bold(cr, question, 77, 153, 355)
    for i, line in enumerate(lines):
        font.draw(cr, ui.clipped(line, 362), 77, 175+15*i)
    if help_view:
        button(w, cr, "cancel", (367, 257, 75, 23), "OK", default=True)
    else:
        button(w, cr, "confirm", (273, 257, 87, 23), "Switch" if switch else "Update")
        button(w, cr, "cancel", (367, 257, 75, 23), "Cancel", default=True)


def paint(w, cr, width=SIZE[0], height=SIZE[1]):
    w.targets = []
    w.limit = 0
    w.table = None
    if w.term:
        sheet.frame(cr, (0, 0, width, height), "Memphis Update", w.pressed,
                    w.is_active(), help_button=False, icon="update")
        w.targets = [((width-21, 5, 16, 14), "dismiss"), ((3, 3, width-26, 18), "drag")]
        ui.bevel(cr, (9, 30, width-18, height-91), inset=True, fill=0)
        font.draw(cr, ui.clipped(w.result, width-129), 12, height-48)
        if w.running:
            progress(cr, 11, height-31, width-123, w.phase)
        button(w, cr, "done", (width-92, height-40, 81, 23), "Done", not w.running, True)
        return
    sheet.frame(cr, (0, 0, *SIZE), "Memphis Update", w.pressed, w.is_active() and not w.dialog, icon="update")
    w.targets = [((435, 5, 16, 14), "help"), ((453, 5, 16, 14), "close"), ((3, 3, 427, 18), "drag")]
    sheet.tabs(cr, w.tab, w.focused == "tabs", TABS, *SIZE)
    for i, (x, end, _) in enumerate(TABS):
        w.targets.append(((x, 29, end-x, 21), ("tab", i)))
    (updates, channels, history)[w.tab](w, cr)
    button(w, cr, "help", (10, 381, 75, 23), "Help")
    button(w, cr, "close", (309, 381, 75, 23), "Close")
    button(w, cr, "apply", (390, 381, 75, 23), "Apply...",
           w.tab == 1 and w.ready and w.choice in CHANNELS and w.choice != w.info.channel)
    if w.dialog:
        dialog(w, cr)
