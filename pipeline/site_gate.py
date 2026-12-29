"""Hygiene gate for the generated PoliceWatch SA draft site.

Usage: python pipeline/site_gate.py [site_dir]   (default: build/site)

Fails closed (exit 1) if:
  - the site directory is missing or empty, or a required page is missing;
  - an HTML page lacks an *effective* robots meta of exactly
    "noindex, nofollow": the meta must be a real element inside <head>, before
    <body>. A meta inside an HTML comment, <template>, <noscript>, <script>,
    <style> or <textarea>, or placed in <body>, does not count. Any other
    robots meta (for example "index, follow") fails;
  - an HTML page lacks a visible DRAFT banner (an element with class "draft"
    outside comments and hidden containers whose text starts with "DRAFT");
  - an HTML page lacks the standard visible footer lines, links or order;
  - the privacy page does not list all ten shared privacy rules word for word,
    in order, as the items of one ordered list;
  - robots.txt is missing or does not disallow all crawling;
  - any generated text contains director or registration-number wording, an
    identity-number, phone, email (other than the published privacy contact),
    vehicle-registration or local file-system path pattern, or an internal
    name (checked against pipeline/banned_terms.sha256);
  - the repository's changes/ folder is missing or empty, or changes/ or
    STATUS.md has been copied into the site;
  - the site holds an unexpected file type;
  - on the oversight and leadership pages, an external source link's text is
    not '<outlet>, <YYYY-MM-DD>' (privacy rule 8), or the page has no source
    links;
  - a new page's visible text names a private person from the Madlanga
    Commission story who must be referred to by initials (privacy rule 3).
    Link addresses are not visible text and are kept as published.
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import privacy_names
import groundwork
from pw_common import (
    SIBLINGS,
    CHANGES_DIR,
    DIRECTOR_RE,
    PRIVACY_RULES,
    REG_NUMBER_RE,
    ROOT,
    banned_hits,
    decode_text,
    load_banned_hashes,
    normalise,
    personal_info_findings,
)

DEFAULT_SITE = ROOT / "build" / "site"
REQUIRED_PAGES = ("index.html", "privacy/index.html", "method/index.html", "stations/index.html", "firearms/index.html", "fleet/index.html",
                  "performance/index.html", "scorecard/index.html", "ipid/index.html", "oversight/index.html", "leadership/index.html",
                  "robots.txt", "assets/site.css")
# Pages whose external source links must use '<outlet>, <YYYY-MM-DD>' (or 'undated') as link text.
LINK_TEXT_PAGES = ("oversight/index.html", "leadership/index.html")
LINK_TEXT_RE = re.compile(r"^[^,]+, (\d{4}-\d{2}-\d{2}|undated)$")
TEXT_SUFFIXES = {".html", ".css", ".txt", ".json", ".js", ".xml", ".yml", ".svg"}
SCRIPT_TAG_RE = re.compile(r"<\s*/?\s*script\b", re.I)
HIDDEN_TAGS = {"template", "noscript", "script", "style", "textarea", "iframe", "noembed", "noframes"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
EXPECTED_ROBOTS = "noindex, nofollow"
NEVER_IN_SITE = ("changes", "STATUS.md", ".git")


def robots_value_ok(value: str) -> bool:
    parts = [p.strip().lower() for p in value.split(",")]
    return parts == ["noindex", "nofollow"]


class PageParser(HTMLParser):
    """Collect effective robots metas, the DRAFT banner, ordered lists, links and text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []  # open non-void tags
        self.seen_body = False
        self.in_head = False
        self.head_closed = False
        self.robots = []  # (content, effective)
        self.draft_depth = None
        self.draft_texts = []
        self._draft_buf = []
        self.ol_stack = []
        self.ordered_lists = []  # list of list of item texts
        self._li_buf = None
        self.text_parts = []
        self.attrs_values = []
        self.hrefs = []
        self.anchors = []  # (href, link text) for http(s) links
        self._a_href = None
        self._a_buf = []

    # -- helpers
    def _hidden(self) -> bool:
        return any(t in HIDDEN_TAGS for t in self.stack)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        for v in a.values():
            self.attrs_values.append(v)
        if "href" in a:
            self.hrefs.append(a["href"])
        if tag == "a":
            self._a_href = a.get("href", "")
            self._a_buf = []
        if tag == "head":
            self.in_head = True
        if tag == "body":
            self.seen_body = True
            self.in_head = False
        if tag == "meta" and a.get("name", "").strip().lower() == "robots":
            effective = (
                self.in_head and not self.seen_body and not self.head_closed
                and not self._hidden() and "head" in self.stack
            )
            self.robots.append((a.get("content", ""), effective))
        if tag in VOID_TAGS:
            return
        classes = a.get("class", "").split()
        if tag == "div" and "draft" in classes and self.draft_depth is None and not self._hidden():
            self.draft_depth = len(self.stack)
            self._draft_buf = []
        if tag == "ol":
            self.ol_stack.append([])
        if tag == "li" and self.ol_stack:
            self._li_buf = []
        self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS and self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if tag in self.stack:
            while self.stack:
                t = self.stack.pop()
                if t == "head" or (t == tag and tag == "head"):
                    self.head_closed = True
                if self.draft_depth is not None and t == "div" and len(self.stack) == self.draft_depth:
                    self.draft_texts.append(normalise("".join(self._draft_buf)))
                    self.draft_depth = None
                if t == "li" and self._li_buf is not None and self.ol_stack:
                    self.ol_stack[-1].append(normalise("".join(self._li_buf)))
                    self._li_buf = None
                if t == "ol" and self.ol_stack:
                    self.ordered_lists.append(self.ol_stack.pop())
                if t == tag:
                    break
            if tag == "head":
                self.head_closed = True
                self.in_head = False
        if tag == "a" and self._a_href is not None:
            self.anchors.append((self._a_href, normalise("".join(self._a_buf))))
            self._a_href = None
            self._a_buf = []

    def handle_data(self, data):
        if self._hidden():
            return
        self.text_parts.append(data)
        if self.draft_depth is not None:
            self._draft_buf.append(data)
        if self._li_buf is not None:
            self._li_buf.append(data)
        if self._a_href is not None:
            self._a_buf.append(data)

    def handle_comment(self, data):
        # Comments are never rendered: nothing inside them counts.
        return


def parse_page(text: str) -> PageParser:
    p = PageParser()
    p.feed(text)
    p.close()
    return p


def check_html(rel: str, text: str) -> tuple:
    p = parse_page(text)
    failures = []
    effective = [c for c, ok in p.robots if ok]
    if not effective:
        failures.append(f"{rel}: no effective robots noindex meta in <head>")
    for c in effective:
        if not robots_value_ok(c):
            failures.append(f"{rel}: effective robots meta is not 'noindex, nofollow'")
    for c, ok in p.robots:
        if not ok and re.search(r"\bindex\b", c.lower()) and not re.search(r"\bnoindex\b", c.lower()):
            failures.append(f"{rel}: an indexable robots meta is present")
    if not any(t.upper().startswith("DRAFT") for t in p.draft_texts):
        failures.append(f"{rel}: visible DRAFT banner missing")
    if re.search(r"http-equiv\s*=\s*[\"']?refresh", text, re.I):
        failures.append(f"{rel}: meta refresh present")
    # The site is static and script-free: any <script> tag fails closed.
    if SCRIPT_TAG_RE.search(text):
        failures.append(f"{rel}: <script> tag present (site must stay script-free)")
    return failures, p



class FooterParser(HTMLParser):
    """Collect visible footer paragraphs and their links in document order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.paragraphs = []
        self.current = None

    def _hidden(self):
        return any(tag in HIDDEN_TAGS or hidden for tag, hidden in self.stack)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        style = re.sub(r"\s+", "", a.get("style", "").lower())
        hidden = "hidden" in a or "display:none" in style or "visibility:hidden" in style
        if tag not in VOID_TAGS:
            self.stack.append((tag, hidden))
        if self._hidden() or not any(t == "footer" for t, _ in self.stack):
            return
        if tag == "p":
            self.current = {"text": [], "links": []}
            self.paragraphs.append(self.current)
        elif tag == "a" and self.current is not None:
            self.current["links"].append({"href": a.get("href"), "rel": a.get("rel"), "text": []})

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        tags = [t for t, _ in self.stack]
        if tag in tags:
            while self.stack:
                t, _ = self.stack.pop()
                if t in ("p", "footer"):
                    self.current = None
                if t == tag:
                    break

    def handle_data(self, data):
        if self.current is not None and not self._hidden():
            self.current["text"].append(data)
            if self.stack and self.stack[-1][0] == "a" and self.current["links"]:
                self.current["links"][-1]["text"].append(data)


class ExternalFooterLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_footer = 0
        self.bad = False

    def handle_starttag(self, tag, attrs):
        if tag == "footer":
            self.in_footer += 1
        elif tag == "a" and self.in_footer:
            a = {k.lower(): (v or "") for k, v in attrs}
            href = a.get("href", "").strip()
            if re.match(r"(?i)(?:https?:)?//", href):
                if not {"noopener", "noreferrer"} <= set(a.get("rel", "").lower().split()):
                    self.bad = True

    def handle_endtag(self, tag):
        if tag == "footer" and self.in_footer:
            self.in_footer -= 1


WATCH_NETWORK_TEXT = "Part of the Watch network — watch.grokforum.site"
LICENCE_LINE = "Software: AGPL-3.0. Data and text: CC BY-SA 4.0."
FOOTER_NOTICE = (
    "E&OE. Findings are subject to the source data. Our methodology is published on the Method page. "
    "Report errors to privacy@grokforum.site; confirmed errors will be retracted."
)


def check_footer(rel: str, text: str) -> list:
    p = FooterParser()
    p.feed(text)
    p.close()
    paragraphs = []
    for item in p.paragraphs:
        links = [(l["href"], l["rel"], normalise("".join(l["text"]))) for l in item["links"]]
        paragraphs.append((normalise("".join(item["text"])), links))
    expected = [
        ("watch network link", WATCH_NETWORK_TEXT,
         [("https://watch.grokforum.site/", "noopener noreferrer", WATCH_NETWORK_TEXT)]),
        ("licence line", LICENCE_LINE, []),
        ("standard footer notice", FOOTER_NOTICE,
         [("/method/", None, "Method"),
          ("mailto:privacy@grokforum.site", None, "privacy@grokforum.site")]),
    ]
    failures = []
    positions = []
    for name, want, links in expected:
        found = [i for i, para in enumerate(paragraphs) if para == (want, links)]
        if len(found) != 1:
            failures.append(f"{rel}: footer {name} missing, changed or duplicated")
        else:
            positions.append(found[0])
    context = [
        i for i, (shown, links) in enumerate(paragraphs)
        if i == 0
        and any(h == "/method/" and t == "Method" for h, _, t in links)
        and any(h == "/privacy/" and t == "Privacy notice" for h, _, t in links)
    ]
    if not context:
        failures.append(f"{rel}: footer site context with Method and Privacy notice links missing")
    if len(positions) == len(expected) and positions != list(range(len(paragraphs) - 3, len(paragraphs))):
        failures.append(f"{rel}: footer lines are not in the standard order")
    external = ExternalFooterLinks()
    external.feed(text)
    external.close()
    if external.bad:
        failures.append(f"{rel}: footer external link lacks rel noopener noreferrer")
    if re.search(r"confirmed errors will be corrected", text, re.I):
        failures.append(f"{rel}: footer uses the old wording 'confirmed errors will be corrected'")
    return failures



def check_shared_privacy(site: Path) -> list:
    import hashlib
    shared_path = ROOT / "shared" / "watch-privacy-shared-section.html"
    if not shared_path.is_file():
        return ["shared/watch-privacy-shared-section.html: missing"]
    raw = shared_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != "53ed3da8555d18ea0f6153fb1f8546fcf74399561517f2995045c2c502a0896b":
        return ["shared/watch-privacy-shared-section.html: sha256 mismatch"]
    text = (site / "privacy" / "index.html").read_text(encoding="utf-8")
    shared_text = raw.decode("utf-8")
    if text.count(shared_text) != 1 or '<section id="about-this-site">' not in text:
        return ["privacy/index.html: shared privacy section missing or duplicated"]
    if text.index(shared_text) > text.index('<section id="about-this-site">'):
        return ["privacy/index.html: shared privacy section must precede about-this-site"]
    return []

def check_privacy_rules(rel: str, p: PageParser) -> list:
    want = [normalise(r) for r in PRIVACY_RULES]
    for ol in p.ordered_lists:
        if [normalise(x) for x in ol] == want:
            return []
    found = set()
    for ol in p.ordered_lists:
        found.update(normalise(x) for x in ol)
    missing = [i + 1 for i, r in enumerate(want) if r not in found]
    if missing:
        return [f"{rel}: privacy rules missing or not word for word: rules {missing}"]
    return [f"{rel}: privacy rules not listed in order as one ordered list of ten"]


def check_robots_txt(site: Path) -> list:
    path = site / "robots.txt"
    if not path.is_file():
        return ["robots.txt missing"]
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if lines != ["User-agent: *", "Disallow: /"]:
        return ["robots.txt does not disallow all crawling"]
    return []


def check_changes(changes_dir: Path = CHANGES_DIR) -> list:
    changes_dir = Path(changes_dir)
    if not changes_dir.is_dir():
        return ["changes/ folder missing from the repository"]
    if not any(p.is_file() for p in changes_dir.iterdir()):
        return ["changes/ folder is empty"]
    return []


def check_visitor_counter(rel: str, text: str) -> list:
    if rel == "index.html":
        canon = "/"
    elif rel == "404.html":
        canon = "/404/"
    elif rel.endswith("/index.html"):
        canon = "/" + rel[: -len("index.html")]
    else:
        canon = "/" + rel
    expected = f'<img src="https://grokforum.goatcounter.com/count?p=/policewatch{canon}" alt="" width="1" height="1">'
    visible = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if expected not in visible:
        return [f"{rel}: must have exactly one GoatCounter count pixel for {canon}"]
    images = [m.group(0) for m in re.finditer(r"<img\b[^>]*>", text, re.I)]
    if text.count(expected) != 1 or images != [expected] or text.count("/count?p=") != 1:
        return [f"{rel}: must have exactly one GoatCounter count pixel for {canon}"]
    failures = []
    if "count.js" in text or "gc.zgo.at" in text:
        failures.append(f"{rel}: has a GoatCounter script")
    if "goatcounter.com/counter" in text:
        failures.append(f"{rel}: must not have a GoatCounter SVG badge")
    return failures


def check_site(site: Path = DEFAULT_SITE, changes_dir: Path = CHANGES_DIR) -> list:
    site = Path(site)
    failures = check_changes(changes_dir)
    if not site.is_dir():
        return failures + ["site directory missing (fails closed)"]
    files = sorted(p for p in site.rglob("*") if p.is_file())
    if not files:
        return failures + ["site directory empty (fails closed)"]
    for req in REQUIRED_PAGES:
        if not (site / req).is_file():
            failures.append(f"{req}: required page missing")
    for name in NEVER_IN_SITE:
        if (site / name).exists():
            failures.append(f"{name} must not be copied into the site")
    try:
        banned = load_banned_hashes()
    except (OSError, ValueError) as exc:
        return failures + [f"banned-terms list unusable: {exc} (fails closed)"]
    failures.extend(check_robots_txt(site))
    for fname, checker in (("sitemap.xml", groundwork.check_sitemap), ("llms.txt", groundwork.check_llms),
                           ("manifest.json", groundwork.check_manifest)):
        fp = site / fname
        if not fp.is_file():
            failures.append(f"{fname}: required groundwork file missing")
        else:
            failures.extend(checker(fp.read_text(encoding="utf-8", errors="replace")))
    for path in files:
        rel = path.relative_to(site).as_posix()
        if path.suffix.lower() not in TEXT_SUFFIXES:
            failures.append(f"{rel}: unexpected file type in site")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        scan = text
        if path.suffix.lower() == ".html":
            page_failures, p = check_html(rel, text)
            failures.extend(page_failures)
            failures.extend(check_visitor_counter(rel, text))
            failures.extend(check_footer(rel, text))
            if rel == "privacy/index.html":
                failures.extend(check_privacy_rules(rel, p))
                failures.extend(check_shared_privacy(site))
            # Scan rendered text and attribute values (decoded), plus raw source.
            scan = text + "\n" + "\n".join(p.text_parts) + "\n" + "\n".join(p.attrs_values)
            for href in p.hrefs:
                if decode_text(href).strip().lower().startswith(("file:", "javascript:", "data:")):
                    failures.append(f"{rel}: unsafe link scheme")
            if rel in LINK_TEXT_PAGES:
                sibling_urls = {u for _, u in SIBLINGS}
                external = [(h, x) for h, x in p.anchors if h.lower().startswith(("http://", "https://")) and h not in sibling_urls]
                if not external:
                    failures.append(f"{rel}: no source links found (fails closed)")
                for h, x in external:
                    if not LINK_TEXT_RE.match(x):
                        failures.append(f"{rel}: source link text is not '<outlet>, <date>'")
            if rel in LINK_TEXT_PAGES or rel in ("performance/index.html", "ipid/index.html", "index.html"):
                visible = "\n".join(p.text_parts)
                if privacy_names.hits(visible):
                    failures.append(f"{rel}: names a private person who must be referred to by initials")
        decoded = decode_text(scan)
        failures.extend(personal_info_findings(scan, rel))
        if REG_NUMBER_RE.search(decoded):
            failures.append(f"{rel}: registration-number pattern")
        if DIRECTOR_RE.search(decoded):
            failures.append(f"{rel}: director or registration wording")
        if banned_hits(scan, banned):
            failures.append(f"{rel}: internal name")
    return failures


def main(argv) -> int:
    site = Path(argv[1]) if len(argv) > 1 else DEFAULT_SITE
    failures = check_site(site)
    if failures:
        for item in failures:
            print("FAIL", item)
        return 1
    print("PASS site gate")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
