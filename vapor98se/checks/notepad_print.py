"""Check rendering with GTK's PDF export only. No printer or print dialog."""
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "widgets"))
import notepad_print as printing


def check():
    stamp = datetime(1998, 6, 25, 12, 30)
    assert printing.expand("&l&F && &p&c&d&r&t", "A&p.txt", 12, stamp) == {
        "l":"A&p.txt & 12", "c":stamp.strftime("%x"), "r":stamp.strftime("%X")}
    assert printing.expand("&&f &x", "name", 4, stamp)["c"] == "&f &x"
    page = printing.default_page()
    assert page.get_paper_size().get_name()=="na_letter"
    for side, size in printing.MARGINS.items():
        inches = getattr(page, f"get_{side}_margin")(printing.Gtk.Unit.INCH)
        assert abs(inches-size) < .001
    with TemporaryDirectory() as directory:
        pdf = Path(directory) / "preview.pdf"
        font = printing.Pango.FontDescription.from_string("Monospace 12")
        text = "First line\n" + "W" * 2000 + "\n" + "A line of text\n" * 180 + "Final line"
        result = printing._run(None, "Example.txt", text, font, pdf=pdf)
        assert result == printing.Gtk.PrintOperationResult.APPLY
        assert pdf.read_bytes().startswith(b"%PDF-")
        if shutil.which("pdftotext"):
            rendered = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
            pages = [p for p in rendered.split("\f") if p.strip()]
            assert len(pages) >= 3
            assert "First line" in pages[0] and "Final line" in pages[-1]
            assert rendered.count("W") == 2000
            for n, page in enumerate(pages, 1):
                assert "Example.txt" in page and f"Page {n}" in page
        changed = printing.default_page()
        changed.set_orientation(printing.Gtk.PageOrientation.LANDSCAPE)
        changed.set_left_margin(1.5, printing.Gtk.Unit.INCH)
        assert changed.get_paper_width(printing.Gtk.Unit.INCH) > changed.get_paper_height(printing.Gtk.Unit.INCH)
        owner = SimpleNamespace(_page_setup=changed, _header="&lTest && &f&rSheet &p", _footer="")
        pdf = Path(directory) / "landscape.pdf"
        result = printing._run(owner, "Memo.txt", "Body", font, pdf=pdf)
        assert result == printing.Gtk.PrintOperationResult.APPLY
        if shutil.which("pdftotext"):
            rendered = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
            assert "Test & Memo.txt" in rendered and "Sheet 1" in rendered
            assert "Body" in rendered and "Page 1" not in rendered
        print("PASS Notepad margins, header/footer codes, landscape and multi-page PDF export")


if __name__ == "__main__":
    check()
