"""Notepad page setup, print dialog and wrapped plain-text pagination."""
from datetime import datetime
import re

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Pango, PangoCairo


HEADER, FOOTER = "&f", "Page &p"
MARGINS = {"left": .75, "right": .75, "top": 1., "bottom": 1.}
GAP = 24


def default_page():
    page = Gtk.PageSetup()
    page.set_paper_size(Gtk.PaperSize.new("na_letter"))
    for side, inches in MARGINS.items():
        getattr(page, f"set_{side}_margin")(inches, Gtk.Unit.INCH)
    return page


def setup(parent):
    from notepad_page import PageSetup
    page = PageSetup(parent)
    page.present()
    page.canvas.grab_focus()
    return page


def expand(pattern, title, number, now):
    """Expand Notepad's single-letter codes once, keeping separate alignments."""
    parts = {"l": "", "c": "", "r": ""}
    values = {"&": "&", "f": title, "p": str(number),
              "d": now.strftime("%x"), "t": now.strftime("%X")}
    align = "c"
    for token in re.split(r"(&[&flcrpdt])", pattern, flags=re.I):
        key = token[1].lower() if len(token) == 2 and token.startswith("&") else ""
        if key in parts:
            align = key
        else:
            parts[align] += values.get(key, token)
    return parts


def _pages(context, text, font_desc, header, footer):
    layout = context.create_pango_layout()
    font = font_desc.copy()
    if font.get_size_is_absolute():
        font.set_size(round(font.get_size() * 72 / 96))
    layout.set_font_description(font)
    layout.set_text(text, -1)
    # The print context is already inset by the selected margins.
    layout.set_width(max(1, round(context.get_width() * Pango.SCALE)))
    layout.set_wrap(Pango.WrapMode.WORD_CHAR)
    pages = [[]]
    start = GAP if header else 0
    end = context.get_height() - (GAP if footer else 0)
    y = start
    it = layout.get_iter()
    while True:
        box = it.get_line_extents()[1]
        height = box.height / Pango.SCALE
        if pages[-1] and y + height > end:
            pages.append([])
            y = start
        baseline = y + (it.get_baseline() - box.y) / Pango.SCALE
        pages[-1].append((it.get_line_readonly(), box.x / Pango.SCALE, baseline))
        y += height
        if not it.next_line():
            return layout, pages  # The layout owns its lines throughout printing.


def _draw(context, title, number, lines, header, footer, now):
    cr = context.get_cairo_context()
    cr.set_source_rgb(0, 0, 0)
    label = context.create_pango_layout()
    label.set_font_description(Pango.FontDescription.from_string("Sans 10"))
    label.set_single_paragraph_mode(True)
    label.set_ellipsize(Pango.EllipsizeMode.END)
    width = context.get_width()
    for pattern, y in ((header, 0), (footer, context.get_height() - 14)):
        columns = expand(pattern, title, number + 1, now)
        # Keep multi-part headers from printing on top of each other.
        for key, alignment in zip("lcr", (Pango.Alignment.LEFT, Pango.Alignment.CENTER, Pango.Alignment.RIGHT)):
            if not columns[key]:
                continue
            span = width
            if any(columns[k] for k in columns if k != key):
                span = width / (3 if columns["c"] else 2)
            label.set_width(round(span * Pango.SCALE))
            label.set_alignment(alignment)
            label.set_text(columns[key], -1)
            cr.move_to({"l": 0, "c": (width-span)/2, "r": width-span}[key], y)
            PangoCairo.show_layout(cr, label)
    for line, x, baseline in lines:
        cr.move_to(x, baseline)
        PangoCairo.show_layout_line(cr, line)


def _run(parent, title, text, font_desc, pdf=None):
    op = Gtk.PrintOperation()
    op.set_unit(Gtk.Unit.POINTS)
    op.set_job_name(title)
    op.set_embed_page_setup(True)
    op.set_default_page_setup(getattr(parent, "_page_setup", None) or default_page())
    header, footer = getattr(parent, "_header", HEADER), getattr(parent, "_footer", FOOTER)
    now = datetime.now()
    if getattr(parent, "_print_settings", None):
        op.set_print_settings(parent._print_settings)
    errors = []
    layout = pages = None

    def begin(operation, context):
        nonlocal layout, pages
        try:
            layout, pages = _pages(context, text, font_desc, header, footer)
            operation.set_n_pages(len(pages))
        except Exception as exc:
            errors.append(exc)
            operation.cancel()

    def draw(operation, context, number):
        try:
            _draw(context, title, number, pages[number], header, footer, now)
        except Exception as exc:
            errors.append(exc)
            operation.cancel()

    op.connect("begin-print", begin)
    op.connect("draw-page", draw)
    if pdf is not None:
        op.set_export_filename(str(pdf))
        result = op.run(Gtk.PrintOperationAction.EXPORT, None)
    else:
        result = op.run(Gtk.PrintOperationAction.PRINT_DIALOG, parent)
    if errors:
        raise errors[0]
    if result == Gtk.PrintOperationResult.APPLY and parent is not None:
        parent._print_settings = op.get_print_settings()
        parent._page_setup = op.get_default_page_setup()
    return result


def print_text(parent, title, text, font_desc):
    return _run(parent, title, text, font_desc)
