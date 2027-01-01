"""Rebuild Notepad's 8 × 15 strike from the public domain Fixedsys Excelsior.

Run with FontTools and the upstream v3.09.10 FSEX302.ttf as the argument.
The outlines and advances stay intact. Reducing the ascent by ten font units
keeps GTK's baseline on a whole pixel at 16 px, even on Cairo.
"""
from hashlib import sha256
from pathlib import Path
import sys

from fontTools.ttLib import TTFont


def build(source):
    if sha256(source.read_bytes()).hexdigest() != "842f8fbf80f57d867aeb1d2988140d3ea8b4718e5f687035b0a3b66756df3899":
        raise ValueError("Expected upstream FSEX302.ttf from v3.09.10")
    dest = Path(__file__).resolve().parents[1] / "vapor98se/widgets/FSEX302.ttf"
    with TTFont(source, recalcTimestamp=False) as font:
        assert font["head"].unitsPerEm == 160
        assert font["hhea"].descent == -30
        font["hhea"].ascent = 120
        font["OS/2"].sTypoAscender = 120
        font["OS/2"].usWinAscent = 120
        font.save(dest)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
