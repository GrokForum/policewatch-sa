import re
import shutil
from html.parser import HTMLParser

import build_site
import site_gate
from pw_common import LABELS, PRIVACY_RULES, ROOT

PAGES = ("index.html", "privacy/index.html", "method/index.html", "stations/index.html", "firearms/index.html", "fleet/index.html", "performance/index.html", "oversight/index.html", "leadership/index.html")
META = '<meta name="robots" content="noindex, nofollow">'


def run(site):
    return site_gate.main(["site_gate.py", str(site)])


def rewrite(site, rel, fn):
    p = site / rel
    p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")


class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.metas = []
        self.hrefs = []
        self.text = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            self.metas.append(a)
        if "href" in a:
            self.hrefs.append(a["href"])
        if tag in ("script", "template", "noscript"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "template", "noscript") and self.hidden:
            self.hidden -= 1

    def handle_data(self, d):
        if not self.hidden:
            self.text.append(d)


def collect(path):
    c = Collector()
    c.feed(path.read_text(encoding="utf-8"))
    return c


# ---------------- positive
def test_built_site_passes(site):
    assert site_gate.check_site(site) == []
    assert run(site) == 0


def test_build_writes_expected_files(site):
    got = sorted(p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file())
    assert got == ["assets/site.css", "firearms/index.html", "fleet/index.html", "index.html", "ipid/index.html", "leadership/index.html", "llms.txt", "manifest.json", "method/index.html", "oversight/index.html", "performance/index.html", "privacy/index.html", "robots.txt", "scorecard/index.html", "sitemap.xml", "stations/index.html"]


def test_every_page_has_parsed_noindex_and_draft(site):
    for rel in PAGES:
        c = collect(site / rel)
        robots = [m.get("content") for m in c.metas if m.get("name") == "robots"]
        assert robots == ["noindex, nofollow"], rel
        assert "DRAFT." in "".join(c.text), rel


def test_robots_txt_disallows_all(site):
    assert (site / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n"


PINNED_RULES = [
    "Politicians, officials and very public figures are named in their public role, with sources, even when they're accused or caught up in a scandal over public funds. The same rule applies on every site.",
    "People convicted by a court may be named.",
    "Private people who are accused, arrested or out on bail get initials or a description, like \"a man, 34\". Junior police officers count as private people here.",
    "Children are never named and their school is never given, whether they're a victim, a witness or accused, living or dead. We only link the article.",
    "Dead adults may be named the way the source names them.",
    "Places stay at town or police-station level, with no suburb, village, street, farm name or mall.",
    "Private people are never doxxed. That means no home address, phone, email, ID number, account details or family members.",
    "Source links are always kept and never dropped. If a link's address or headline breaks these rules, only our link text changes, to the outlet and date.",
    "Claims stay marked Alleged until they're proven or a court rules, and every fact has a source.",
    "Anything naming a private person gets a privacy review before it's published. Corrections and removal requests go to privacy@grokforum.site."
]


def test_privacy_rules_word_for_word(site):
    # PINNED_RULES is copied from the shared watch-site privacy rules, independently of the builder.
    import html as html_lib
    text = (site / "privacy/index.html").read_text(encoding="utf-8")
    items = [html_lib.unescape(x) for x in re.findall(r"<li>(.*?)</li>", text)]
    start = items.index(PINNED_RULES[0])
    assert items[start:start + 10] == PINNED_RULES
    assert list(PRIVACY_RULES) == PINNED_RULES


def test_method_page_defines_five_labels(site):
    text = "".join(collect(site / "method/index.html").text)
    for label, meaning in LABELS.items():
        assert label in text
        assert meaning in text


def test_home_links_sister_sites_and_lists_register(site):
    c = collect(site / "index.html")
    assert "https://crimewatch.grokforum.site/" in c.hrefs
    assert "https://politicianwatch.grokforum.site/" in c.hrefs
    import json
    reg = json.loads((ROOT / "data/sources.json").read_text())
    text = "".join(c.text)
    for s in reg["sources"]:
        assert s["name"] in text, s["id"]
        if s["url"]:
            assert s["url"] in c.hrefs, s["id"]

