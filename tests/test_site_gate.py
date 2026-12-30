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
    assert got == ["assets/site.css", "firearms/index.html", "fleet/index.html", "index.html", "ipid/index.html", "leadership/index.html", "llms.txt", "madlanga/index.html", "manifest.json", "method/index.html", "oversight/index.html", "performance/index.html", "privacy/index.html", "robots.txt", "scorecard/index.html", "sitemap.xml", "stations/index.html"]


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


def test_internal_links_resolve(site):
    for rel in PAGES:
        for href in collect(site / rel).hrefs:
            if href.startswith("/"):
                target = site / href.lstrip("/")
                if href.endswith("/"):
                    target = target / "index.html"
                assert target.is_file(), (rel, href)


def test_no_scripts_on_pages(site):
    for rel in PAGES:
        assert "<script" not in (site / rel).read_text().lower()


def test_build_is_deterministic(site, tmp_path):
    other = tmp_path / "again"
    build_site.build(other)
    for rel in PAGES + ("robots.txt",):
        assert (site / rel).read_bytes() == (other / rel).read_bytes()


def test_build_refuses_bad_register(tmp_path):
    import pytest
    d = tmp_path / "data"
    shutil.copytree(ROOT / "data", d)
    (d / "sources.json").write_text('{"schema_version": 1, "register": "x", "last_tested": "2026-12-09", "sources": []}')
    with pytest.raises(SystemExit):
        build_site.build(tmp_path / "out", d / "sources.json")
    assert not (tmp_path / "out").exists()


# ---------------- negative: noindex
def test_noindex_only_in_comment_fails(site):
    rewrite(site, "index.html", lambda t: t.replace(META, f"<!-- {META} -->"))
    assert run(site) == 1


def test_noindex_in_template_fails(site):
    rewrite(site, "method/index.html", lambda t: t.replace(META, f"<template>{META}</template>"))
    assert run(site) == 1


def test_noindex_in_noscript_fails(site):
    rewrite(site, "privacy/index.html", lambda t: t.replace(META, f"<noscript>{META}</noscript>"))
    assert run(site) == 1


def test_noindex_in_body_fails(site):
    def f(t):
        return t.replace(META, "").replace("<body>", "<body>\n" + META)
    rewrite(site, "index.html", f)
    assert run(site) == 1


def test_noindex_missing_fails(site):
    rewrite(site, "index.html", lambda t: t.replace(META, ""))
    assert run(site) == 1


def test_index_follow_fails(site):
    rewrite(site, "index.html", lambda t: t.replace(META, '<meta name="robots" content="index, follow">'))
    assert run(site) == 1


def test_noindex_without_nofollow_fails(site):
    rewrite(site, "index.html", lambda t: t.replace(META, '<meta name="robots" content="noindex">'))
    assert run(site) == 1


def test_extra_indexable_robots_meta_fails(site):
    rewrite(site, "index.html", lambda t: t.replace(META, META + '\n<meta name="robots" content="all">'))
    assert run(site) == 1


# ---------------- negative: banner, robots, pages
def test_missing_draft_banner_fails(site):
    rewrite(site, "index.html", lambda t: re.sub(r'<div class="draft".*?</div>\n', "", t, flags=re.S))
    assert "class=\"draft\"" not in (site / "index.html").read_text()
    assert run(site) == 1


def test_draft_banner_only_in_comment_fails(site):
    rewrite(site, "index.html", lambda t: re.sub(r'(<div class="draft".*?</div>)', r"<!-- \1 -->", t, flags=re.S))
    assert run(site) == 1


def test_robots_allow_all_fails(site):
    (site / "robots.txt").write_text("User-agent: *\nAllow: /\n")
    assert run(site) == 1


def test_robots_missing_fails(site):
    (site / "robots.txt").unlink()
    assert run(site) == 1


def test_missing_page_fails(site):
    (site / "method/index.html").unlink()
    assert run(site) == 1


def test_missing_site_fails(tmp_path):
    assert run(tmp_path / "none") == 1


def test_empty_site_fails(tmp_path):
    (tmp_path / "empty").mkdir()
    assert run(tmp_path / "empty") == 1


# ---------------- negative: privacy rules
def test_missing_privacy_rule_fails(site):
    rule = PRIVACY_RULES[3]
    import html
    rewrite(site, "privacy/index.html", lambda t: t.replace(f"<li>{html.escape(rule, quote=True)}</li>\n", ""))
    assert html.escape(rule, quote=True) not in (site / "privacy/index.html").read_text()
    assert run(site) == 1


def test_altered_privacy_rule_fails(site):
    rewrite(site, "privacy/index.html", lambda t: t.replace("Junior police officers count as private people here.", "Junior police officers are public figures."))
    assert run(site) == 1


def test_privacy_rules_out_of_order_fails(site):
    import html
    a = f"<li>{html.escape(PRIVACY_RULES[0], quote=True)}</li>"
    b = f"<li>{html.escape(PRIVACY_RULES[1], quote=True)}</li>"
    def f(t):
        return t.replace(a, "@@A@@").replace(b, a).replace("@@A@@", b)
    rewrite(site, "privacy/index.html", f)
    assert run(site) == 1


def test_privacy_rules_only_in_comment_fails(site):
    rewrite(site, "privacy/index.html", lambda t: t.replace("<ol>", "<!-- <ol>").replace("</ol>", "</ol> -->"))
    assert run(site) == 1


# ---------------- negative: leaks
def test_director_wording_fails(site):
    rewrite(site, "privacy/index.html", lambda t: t.replace("</main>", "<p>Director: someone</p></main>"))
    assert run(site) == 1


def test_registration_number_fails(site):
    rewrite(site, "index.html", lambda t: t.replace("</main>", "<p>Reg 1998/123456/07</p></main>"))
    assert run(site) == 1


def test_encoded_registration_number_fails(site):
    rewrite(site, "index.html", lambda t: t.replace("</main>", "<p>1998&#47;123456&#47;07</p></main>"))
    assert run(site) == 1


def test_local_paths_fail(site):
    for leak in ("file:" + "///etc/hosts", "/" + "workspace/x", "/" + "home/box/x"):
        rewrite(site, "assets/site.css", lambda t, leak=leak: t + f"\n/* {leak} */\n")
        assert run(site) == 1, leak
        (site / "assets/site.css").write_text(build_site.CSS)


def test_identity_number_on_page_fails(site):
    rewrite(site, "index.html", lambda t: t.replace("</main>", "<p>8001015009087</p></main>"))
    assert run(site) == 1


def test_other_email_on_page_fails(site):
    rewrite(site, "index.html", lambda t: t.replace("</main>", "<p>someone&#64;example.org</p></main>"))
    assert run(site) == 1


def test_internal_name_on_page_fails(site, monkeypatch):
    import hashlib
    monkeypatch.setattr(site_gate, "load_banned_hashes", lambda: {hashlib.sha256(b"secretname").hexdigest()})
    rewrite(site, "index.html", lambda t: t.replace("</main>", "<p>SecretName</p></main>"))
    assert run(site) == 1


def test_changes_copied_into_site_fails(site):
    shutil.copytree(ROOT / "changes", site / "changes")
    assert run(site) == 1


def test_missing_changes_folder_fails(site, tmp_path):
    assert site_gate.check_site(site, tmp_path / "no-changes")
    empty = tmp_path / "changes"
    empty.mkdir()
    assert site_gate.check_site(site, empty)


def test_unexpected_file_type_fails(site):
    (site / "leak.pdf").write_bytes(b"%PDF")
    assert run(site) == 1
