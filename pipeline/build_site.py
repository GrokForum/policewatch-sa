"""Build the PoliceWatch SA static draft site.

Usage: python pipeline/build_site.py [out_dir]   (default: build/site)

Writes index.html, privacy/index.html, method/index.html, assets/site.css and
robots.txt. Every page carries a visible DRAFT banner and a
<meta name="robots" content="noindex, nofollow">; robots.txt disallows all
crawling. Indexing stays off: there is no opt-in in this build.
The build refuses to write anything if the source register fails its schema
or the data gate.
"""
import html
import shutil
import sys
from pathlib import Path

import popia_gate
import sources_schema as ss
from pw_common import (
    DATA_DIR,
    LABELS,
    PRIVACY_EMAIL,
    PRIVACY_RULES,
    ROOT,
    SIBLINGS,
    SITE_NAME,
    SOURCES_PATH,
)

DEFAULT_OUT = ROOT / "build" / "site"
PAGES = (("/", "Home"), ("/method/", "Method and labels"), ("/privacy/", "Privacy"))
ROBOTS_TXT = "User-agent: *\nDisallow: /\n"
CSP = "default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'"

STATUS_TEXT = {
    "ok": "Readable by bots",
    "partial": "Partly readable",
    "webfetch_only": "Readable by the web fetch tool only",
    "untested": "Not tested",
    "lead_only": "Lead only",
}
FETCH_TEXT = {
    "curl": "Direct HTTP",
    "webfetch": "Web fetch tool",
    "curl_or_webfetch": "Direct HTTP or web fetch tool",
    "mixed": "Mixed",
    "not_tested": "Not tested",
}

CSS = """body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.5;margin:0;color:#1b1b1b;background:#fff}
.skip{position:absolute;left:-9999px}
.draft{background:#fff4d6;border-bottom:2px solid #c98a00;padding:.5rem 1rem}
header,main,footer{max-width:60rem;margin:0 auto;padding:0 1rem}
.brand{font-weight:700;font-size:1.2rem}
nav ul{list-style:none;padding:0;display:flex;gap:1rem;flex-wrap:wrap}
table{border-collapse:collapse;width:100%;margin:1rem 0}
th,td{border:1px solid #ccc;padding:.35rem .5rem;text-align:left;vertical-align:top}
th{background:#f3f3f3}
footer{border-top:1px solid #ccc;margin-top:2rem;padding-top:1rem;font-size:.9rem}
"""


def e(text) -> str:
    return html.escape(str(text), quote=True)


def page(path: str, title: str, body: str) -> str:
    nav = "".join(
        f'<li><a href="{href}"{" aria-current=\"page\"" if href == path else ""}>{e(name)}</a></li>'
        for href, name in PAGES
    )
    siblings = " · ".join(f'<a href="{e(url)}" rel="noopener noreferrer">{e(name)}</a>' for name, url in SIBLINGS)
    return f"""<!doctype html>
<html lang="en-ZA">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="no-referrer">
<link rel="stylesheet" href="/assets/site.css">
<title>DRAFT · {e(title)} · {e(SITE_NAME)}</title>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="draft" role="note"><p><strong>DRAFT.</strong> This site is an unfinished draft and is not published. It is not indexed. Every fact carries a source and a label.</p></div>
<header><p class="brand"><a href="/">{e(SITE_NAME)}</a></p>
<nav aria-label="Site"><ul>{nav}</ul></nav></header>
<main id="main">
{body}
</main>
<footer><p>Fact labels: Proven, Established, Alleged, Disputed, Not established (<a href="/method/">Method and labels</a>). <a href="/privacy/">Privacy notice</a>.</p>
<p>Privacy contact: <a href="mailto:{PRIVACY_EMAIL}">{PRIVACY_EMAIL}</a>.</p>
<p>Sister sites: {siblings}</p>
<p>E&amp;OE. Findings are subject to the source data. Report errors to <a href="mailto:{PRIVACY_EMAIL}">{PRIVACY_EMAIL}</a>; confirmed errors will be corrected.</p></footer>
</body>
</html>
"""


def _link(url: str, text: str) -> str:
    return f'<a href="{e(url)}" rel="noopener noreferrer">{e(text)}</a>'


def home_page(register: dict) -> str:
    sources = register["sources"]
    rows = []
    for s in sources:
        if s["url"] is None:
            main = "Various (see notes)"
        else:
            label = s["url"] + (" (folder prefix)" if s.get("url_is_prefix") else "")
            main = _link(s["url"], label)
        extra = len(s["extra_urls"])
        checked = s["last_checked"] if s["last_checked"] else "Not checked"
        rows.append(
            "<tr>"
            f"<td>{e(s['name'])}</td>"
            f"<td>{main}</td>"
            f"<td>{extra}</td>"
            f"<td>{e(FETCH_TEXT[s['fetch_method']])}</td>"
            f"<td>{e(STATUS_TEXT[s['status']])}</td>"
            f"<td>{e(checked)}</td>"
            "</tr>"
        )
    body = f"""<h1>{e(SITE_NAME)}</h1>
<p>A fact-first record of the South African Police Service as an institution: who leads it, how it is overseen, whether members and stations have working vehicles, equipment and buildings, how many official firearms are stolen or lost and from where, and what the crime and detection figures say about performance.</p>
<h2>Scope</h2>
<ul>
<li><strong>Leadership and oversight:</strong> the Madlanga Commission, Parliament's ad hoc committee on Mkhwanazi's allegations, senior appointments, and links between police and politicians.</li>
<li><strong>Firearm losses:</strong> official SAPS firearms stolen or lost, by station and province, as SAPS records them in parliamentary replies.</li>
<li><strong>Vehicles, equipment and buildings:</strong> the SAPS fleet by province, and sourced reports on station condition.</li>
<li><strong>Performance:</strong> crime and detection figures, targets met, audit findings and IPID figures.</li>
</ul>
<p>Every published fact carries a source and one of five labels: Proven, Established, Alleged, Disputed, Not established. Station-level crime counts are reused from {_link(SIBLINGS[0][1], SIBLINGS[0][0])}, and sourced police-politician links go to {_link(SIBLINGS[1][1], SIBLINGS[1][0])}.</p>
<h2>Source register</h2>
<p>{len(sources)} sources, as tested on {e(register['last_tested'])}. "Last checked" is the date the source's bot-fetchability was tested.</p>
<table>
<thead><tr><th>Source</th><th>Main URL</th><th>Extra URLs</th><th>Fetch method</th><th>Status</th><th>Last checked</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
"""
    return page("/", "Home", body)


def privacy_page() -> str:
    rules = "\n".join(f"<li>{e(r)}</li>" for r in PRIVACY_RULES)
    body = f"""<h1>Privacy notice</h1>
<p>{e(SITE_NAME)} is a draft site about the police service as an institution. It does not ask visitors for personal information, set cookies or run scripts.</p>
<h2>Privacy rules</h2>
<p>These ten rules apply on every watch site.</p>
<ol>
{rules}
</ol>
<h2>Contact</h2>
<p>Corrections, privacy questions and removal requests go to <a href="mailto:{PRIVACY_EMAIL}">{PRIVACY_EMAIL}</a>.</p>
"""
    return page("/privacy/", "Privacy notice", body)


def method_page() -> str:
    rows = "\n".join(f"<tr><td><strong>{e(k)}</strong></td><td>{e(v)}</td></tr>" for k, v in LABELS.items())
    body = f"""<h1>Method and labels</h1>
<h2>Fact labels</h2>
<p>Fact labels follow the MediaWatch SA methodology, the same five labels CrimeWatch SA uses.</p>
<table>
<thead><tr><th>Label</th><th>Meaning</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<p>Earlier research notes used the labels Reported and Unconfirmed. On this site, Reported maps to Alleged and Unconfirmed maps to Not established.</p>
<h2>Source rules</h2>
<ul>
<li>Every fact has a source, and source links are always kept and never dropped.</li>
<li>Official records, such as parliamentary replies, SAPS statistics and Presidency statements, come first. Where a speech or media report conflicts with the official table, the official table figure is used and the difference is noted.</li>
<li>Claims stay marked Alleged until they are proven or a court rules. Allegations made before a commission or committee are reported as allegations, with the person's response where there is one.</li>
<li>Derived figures, such as province totals summed from a station annexure, are labelled as derived.</li>
<li>Social-media posts are leads only and are corroborated before use.</li>
</ul>
<h2>Link text</h2>
<p>Where an item is about a private person, an accused person, a child or a child who has died, and a link's address or headline would identify them, only our link text changes, to the outlet and date. The link itself stays.</p>
<h2>Privacy</h2>
<p>The ten shared watch-site privacy rules are published word for word in the <a href="/privacy/">privacy notice</a>. Junior police officers count as private people.</p>
"""
    return page("/method/", "Method and labels", body)


def build(out: Path = DEFAULT_OUT, sources_path: Path = SOURCES_PATH) -> Path:
    out = Path(out)
    failures = popia_gate.check_tree(Path(sources_path).parent)
    if failures:
        raise SystemExit("FAIL build refused: data gate failed\n" + "\n".join("FAIL " + f for f in failures))
    register = ss.load_register(sources_path)
    files = {
        "index.html": home_page(register),
        "privacy/index.html": privacy_page(),
        "method/index.html": method_page(),
        "assets/site.css": CSS,
        "robots.txt": ROBOTS_TXT,
    }
    if out.exists():
        shutil.rmtree(out)
    for rel, text in files.items():
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
    return out


def main(argv) -> int:
    out = Path(argv[1]) if len(argv) > 1 else DEFAULT_OUT
    build(out)
    print(f"built {len(list(out.rglob('*')))} entries")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
