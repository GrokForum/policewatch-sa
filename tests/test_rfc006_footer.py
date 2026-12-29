import re
from html.parser import HTMLParser

EXPECTED = (
    "E&OE. Findings are subject to the source data. "
    "Our methodology is published on the Method page. "
    "Report errors to privacy@grokforum.site; confirmed errors will be retracted."
)


class FooterText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_footer = False
        self.paragraphs = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "footer":
            self.in_footer = True
        elif self.in_footer and tag == "p":
            self.current = []

    def handle_endtag(self, tag):
        if self.in_footer and tag == "p" and self.current is not None:
            self.paragraphs.append("".join(self.current))
            self.current = None
        elif tag == "footer":
            self.in_footer = False

    def handle_data(self, data):
        if self.in_footer and self.current is not None:
            self.current.append(data)


def test_every_page_footer_uses_retraction_wording(site):
    pages = sorted(site.rglob("*.html"))
    assert pages
    for page in pages:
        text = page.read_text(encoding="utf-8")
        rel = page.relative_to(site).as_posix()
        parser = FooterText()
        parser.feed(text)
        assert parser.paragraphs, rel
        assert parser.paragraphs[-1] == EXPECTED, rel
        assert parser.paragraphs.count(EXPECTED) == 1, rel
        assert "Report errors to privacy@grokforum.site; confirmed errors will be retracted." in parser.paragraphs[-1], rel
        assert not re.search(r"confirmed errors will be corrected", text, re.IGNORECASE), rel
