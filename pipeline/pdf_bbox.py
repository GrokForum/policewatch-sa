"""PDF table helpers built on poppler's pdftotext -bbox word positions."""
import subprocess
from html.parser import HTMLParser
from pathlib import Path


class _BBoxParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pages = []
        self._word = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "page":
            self.pages.append([])
        elif tag == "word":
            self._word = [float(a["xmin"]), float(a["ymin"]), float(a["xmax"]), float(a["ymax"]), ""]

    def handle_data(self, data):
        if self._word is not None:
            self._word[4] += data

    def handle_endtag(self, tag):
        if tag == "word" and self._word is not None:
            self.pages[-1].append(tuple(self._word))
            self._word = None


def pdf_pages(pdf_path) -> list:
    """Return, per page, a list of words (xmin, ymin, xmax, ymax, text)."""
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise FileNotFoundError("PDF not found")
    out = subprocess.run(
        ["pdftotext", "-bbox", str(pdf_path), "-"],
        check=True, capture_output=True, text=True,
    ).stdout
    p = _BBoxParser()
    p.feed(out)
    if not p.pages:
        raise ValueError("PDF has no pages (fails closed)")
    return p.pages


def group_lines(words, tol: float = 1.0) -> list:
    """Group words into visual lines by their top coordinate."""
    out = []
    for w in sorted(words, key=lambda w: (w[1], w[0])):
        if out and abs(out[-1][0] - w[1]) <= tol:
            out[-1][1].append(w)
        else:
            out.append([w[1], [w]])
    return [(y, sorted(line, key=lambda w: w[0])) for y, line in out]


def text_of(words) -> str:
    return " ".join(w[4] for w in words)


def is_int(text: str) -> bool:
    return bool(text) and text.isascii() and text.isdigit()
