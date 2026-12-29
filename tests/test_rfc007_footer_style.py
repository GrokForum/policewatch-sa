import re

import pytest

import site_gate

NETWORK = '<p><a href="https://watch.grokforum.site/" rel="noopener noreferrer">Part of the Watch network — watch.grokforum.site</a></p>'
LICENCE = "<p>Software: AGPL-3.0. Data and text: CC BY-SA 4.0.</p>"
NOTICE = (
    '<p><abbr title="Errors and omissions excepted">E&amp;OE</abbr>. Findings are subject to the source data. '
    'Our methodology is published on the <a href="/method/">Method</a> page. '
    'Report errors to <a href="mailto:privacy@grokforum.site">privacy@grokforum.site</a>; '
    "confirmed errors will be retracted.</p>"
)


def footer_of(text):
    match = re.search(r"<footer>(.*?)</footer>", text, re.S)
    assert match
    return match.group(1)


def test_every_page_has_shared_footer_in_order(site):
    pages = sorted(site.rglob("*.html"))
    assert len(pages) == 12
    for page in pages:
        text = page.read_text(encoding="utf-8")
        footer = footer_of(text)
        first = footer.splitlines()[0]
        assert '<a href="/method/">Method</a>' in first, page
        assert '<a href="/privacy/">Privacy notice</a>' in first, page
        assert footer.endswith("\n".join([NETWORK, LICENCE, NOTICE])), page
        for line in (NETWORK, LICENCE, NOTICE):
            assert text.count(line) == 1, (page, line)
    assert site_gate.check_site(site) == []


def replace_in_footer(line, replacement):
    def change(text):
        before, sep, footer = text.partition("<footer>")
        assert sep and line in footer
        return before + sep + footer.replace(line, replacement)
    return change


CASES = []
for name, line in (("network", NETWORK), ("licence", LICENCE), ("notice", NOTICE)):
    CASES.extend([
        pytest.param(replace_in_footer(line, ""), id=f"remove-{name}"),
        pytest.param(replace_in_footer(line, "<!--" + line + "-->"), id=f"comment-{name}"),
        pytest.param(replace_in_footer(line, "<template>" + line + "</template>"), id=f"template-{name}"),
        pytest.param(replace_in_footer(line, "<div hidden>" + line + "</div>"), id=f"hidden-{name}"),
        pytest.param(replace_in_footer(line, line + line), id=f"duplicate-{name}"),
    ])

CASES.extend([
    pytest.param(lambda t: t.replace(NETWORK + "\n" + LICENCE, LICENCE + "\n" + NETWORK), id="swap-order"),
    pytest.param(lambda t: t.replace("</footer>", "<p>Extra line.</p></footer>"), id="notice-not-last"),
    pytest.param(replace_in_footer(NETWORK, NETWORK.replace("https://watch.grokforum.site/", "https://example.org/")), id="wrong-network-url"),
    pytest.param(replace_in_footer(NETWORK, NETWORK.replace(' rel="noopener noreferrer"', "")), id="missing-rel"),
    pytest.param(replace_in_footer(NOTICE, NOTICE.replace("Our methodology is published on the <a href=\"/method/\">Method</a> page. ", "")), id="missing-methodology"),
    pytest.param(replace_in_footer(NOTICE, NOTICE.replace('href="/method/"', 'href="/privacy/"')), id="wrong-method-link"),
    pytest.param(replace_in_footer(NOTICE, NOTICE.replace("retracted", "corrected")), id="old-corrected-wording"),
    pytest.param(lambda t: t.replace("<footer>", "<main>").replace("</footer>", "</main>"), id="footer-removed"),
    pytest.param(replace_in_footer('<a href="/privacy/">Privacy notice</a>', ""), id="missing-privacy-link"),
    pytest.param(lambda t: t.replace("<footer>", '<footer style="display: none">'), id="hidden-footer"),
])


CASES.extend([
    pytest.param(replace_in_footer(LICENCE, LICENCE.replace("AGPL-3.0", "MIT")), id="licence-mit-swap"),
    pytest.param(replace_in_footer(LICENCE, LICENCE.replace("CC BY-SA 4.0", "CC BY 4.0")), id="licence-data-swap"),
    pytest.param(replace_in_footer("<a href='/method/'>Method</a>).".replace("'", '"'), "<a href='/method/'>Method and labels</a>).".replace("'", '"')), id="old-method-label"),
    pytest.param(replace_in_footer("<a href='/method/'>Method</a>).".replace("'", '"'), "<a href='/method/'>method</a>).".replace("'", '"')), id="lowercase-method-label"),
    pytest.param(lambda t: t.replace(
        '<a href="https://crimewatch.grokforum.site/" rel="noopener noreferrer">',
        '<a href="https://crimewatch.grokforum.site/">'), id="sister-link-missing-rel"),
    pytest.param(replace_in_footer(NETWORK, NETWORK.replace("noopener noreferrer", "noopener")), id="network-missing-noreferrer"),
])


def test_every_external_footer_link_is_safe(site):
    from html.parser import HTMLParser

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links = []

        def handle_starttag(self, tag, attrs):
            if tag == "a":
                self.links.append(dict(attrs))

    for page in sorted(site.rglob("*.html")):
        links = Links()
        links.feed(footer_of(page.read_text(encoding="utf-8")))
        external = [a for a in links.links if a.get("href", "").startswith(("http://", "https://", "//"))]
        assert len(external) == 4, page
        for a in external:
            assert {"noopener", "noreferrer"} <= set((a.get("rel") or "").split()), (page, a)


@pytest.mark.parametrize("change", CASES)
def test_site_gate_rejects_nonstandard_footer(site, change):
    path = site / "leadership" / "index.html"
    text = path.read_text(encoding="utf-8")
    changed = change(text)
    assert changed != text
    path.write_text(changed, encoding="utf-8")
    failures = site_gate.check_site(site)
    assert any(f.startswith("leadership/index.html: footer ") for f in failures), failures
    assert site_gate.main(["site_gate.py", str(site)]) == 1
