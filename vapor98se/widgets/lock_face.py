"""Static Memphis chrome for the stock Omarchy lock view. No input handling."""
import cairo
import display_type as font
from display_controls import WHITE, bevel, button
from keyboard_face import frame

SIZE = (284, 102)
FIELD = (15, 54, 145, 23)
OK = (196, 34, 75, 23)
CANCEL = (196, 63, 75, 23)


def render(folder):
    render_states(folder, "memphis-", "Unlock Computer", "Type your password to unlock.", "panel:passwords")
    render_states(folder, "saver-", "Windows Screen Saver", "Type your screen saver password.")


def render_states(folder, prefix, title, message, icon=None):
    for state in ("normal", "ok", "cancel", "close"):
        surface = cairo.ImageSurface(cairo.FORMAT_RGB24, *SIZE)
        cr = cairo.Context(surface)
        frame(cr, (0, 0, *SIZE), title,
              "dismiss" if state == "close" else None, help_button=False, icon=icon)
        font.draw(cr, message, 15, 36, mnemonic=0)
        bevel(cr, FIELD, inset=True, fill=WHITE)
        button(cr, OK, "OK", down=state == "ok", default=True)
        button(cr, CANCEL, "Cancel", down=state == "cancel")
        surface.write_to_png(str(folder / f"{prefix}{state}.png"))
