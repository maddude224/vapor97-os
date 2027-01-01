"""A centered view of the shipped Memphis 97 wallpaper at uniform 1:6 scale."""
from functools import lru_cache
from pathlib import Path

from explorer_view import Gdk, GdkPixbuf
import display_controls as ui


@lru_cache(maxsize=1)
def _art():
    wallpaper = Path(__file__).resolve().parents[1] / "theme/backgrounds/0-memphis-97.png"
    image = GdkPixbuf.Pixbuf.new_from_file(str(wallpaper))
    # The complete flag and wordmark occupy x=2226..2914, y=431..1011.
    # Keep the original sky behind the type. Only the outer sky is clipped.
    return image.new_subpixbuf(2128, 378, 864, 684).scale_simple(144, 114, GdkPixbuf.InterpType.HYPER)


def badge(cr, x, y):
    ui.bevel(cr, (x, y, 148, 118), inset=True)
    cr.save()
    Gdk.cairo_set_source_pixbuf(cr, _art(), x+2, y+2)
    cr.rectangle(x+2, y+2, 144, 114)
    cr.fill()
    cr.restore()
