"""Build the PoliceWatch SA static draft site.

Usage: python pipeline/build_site.py [out_dir]   (default: build/site)

Writes index.html, privacy/index.html, method/index.html, stations/index.html,
firearms/index.html, fleet/index.html, assets/site.css and robots.txt. Every page carries a visible DRAFT banner and a
<meta name="robots" content="noindex, nofollow">; robots.txt disallows all
crawling. Indexing stays off: there is no opt-in in this build.
The build refuses to write anything if the source register fails its schema
or the data gate.
"""
import html
import json
import shutil
from collections import Counter, defaultdict
import sys
from pathlib import Path

import popia_gate
import groundwork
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
PAGES = (
    ("/", "Home"),
    ("/stations/", "Stations"),
    ("/firearms/", "Firearms"),
    ("/fleet/", "Fleet"),
    ("/performance/", "Performance"),
    ("/scorecard/", "Scorecard"),
    ("/ipid/", "IPID oversight"),
    ("/oversight/", "Oversight"),
    ("/leadership/", "Leadership"),
    ("/method/", "Method and labels"),
    ("/privacy/", "Privacy"),
)
CRIMEWATCH_BASE = SIBLINGS[0][1].rstrip("/")
DATA_FILES = ("stations.json", "satellites.json", "firearm_losses.json", "fleet_provinces.json",
              "performance.json", "oversight_timeline.json", "leadership.json",
              "ipid_oversight.json", "station_scorecard.json", "politician_links.json")

MATCH_TEXT = {
    "exact": "Matched exactly",
    "case_or_punctuation_only": "Matched (capitalisation or punctuation differs)",
    "mapped": "Matched by explicit mapping",
    "rnw4070_only": "Only in RNW4070 Annexure A",
    "crimewatch_only": "Only in CrimeWatch SA",
}
SAT_MATCH_TEXT = {
    "exact": "Linked exactly",
    "mapped": "Linked by explicit mapping",
    "main_station_not_in_station_lists": "Main station not in the station lists",
}
FIREARM_MATCH_TEXT = {
    "matched": "Joined",
    "matched_annexure_rename": "Joined (annexure states the new name)",
    "unmatched": "Not joined",
    "not_joined_p_comm": "P COMM row, not joined",
}
YEAR_BAND_TEXT = {
    "before_2010": "Before 2010",
    "2010_2014": "2010-2014",
    "2015_2019": "2015-2019",
    "2020_2024": "2020-2024",
    "2025_2026": "2025-2026",
}
ODO_BAND_TEXT = {
    "0_100000_km": "0-100 000 km",
    "100000_200000_km": "100 000-200 000 km",
    "200000_300000_km": "200 000-300 000 km",
    "over_300000_km": "Over 300 000 km",
}
REASON_TEXT = {"mechanical_repair": "Mechanical repair", "panel_beating": "Panel-beating", "service": "Service"}
BLOCK_KIND_TEXT = {
    "province": "Province block",
    "supplementary_province": "Supplementary province block",
    "p_comm": "P COMM block",
}
ROBOTS_TXT = "User-agent: *\nDisallow: /\n"
CSP = "default-src 'none'; style-src 'self'; img-src 'self' https://grokforum.goatcounter.com; base-uri 'none'; form-action 'none'"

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



SHARED_PRIVACY_PATH = ROOT / "shared" / "watch-privacy-shared-section.html"

def gc_pixel(path: str) -> str:
    norm = "/404/" if path == "/404.html" else path
    if not norm.startswith("/"):
        norm = "/" + norm
    if not norm.endswith("/"):
        norm = norm + "/"
    return f'<img src="https://grokforum.goatcounter.com/count?p=/policewatch{norm}" alt="" width="1" height="1">'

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
<footer><p>Fact labels: Proven, Established, Alleged, Disputed, Not established (<a href="/method/">Method</a>). <a href="/privacy/">Privacy notice</a>.</p>
<p>Privacy contact: <a href="mailto:{PRIVACY_EMAIL}">{PRIVACY_EMAIL}</a>.</p>
<p>Sister sites: {siblings}</p>
<p><a href="https://watch.grokforum.site/" rel="noopener noreferrer">Part of the Watch network — watch.grokforum.site</a></p>
<p>Software: AGPL-3.0. Data and text: CC BY-SA 4.0.</p>
<p><abbr title="Errors and omissions excepted">E&amp;OE</abbr>. Findings are subject to the source data. Our methodology is published on the <a href="/method/">Method</a> page. Report errors to <a href="mailto:{PRIVACY_EMAIL}">{PRIVACY_EMAIL}</a>; confirmed errors will be retracted.</p></footer>
{gc_pixel(path)}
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
<h2>Draft pages</h2>
<ul class="cards">
<li><a href="/stations/">Stations</a>: station master list and satellite stations.</li>
<li><a href="/firearms/">Firearms</a>: official SAPS firearms stolen or lost.</li>
<li><a href="/fleet/">Fleet</a>: SAPS vehicle fleet by province.</li>
<li><a href="/performance/">Performance</a>: murders, detection rate and targets.</li>
<li><a href="/scorecard/">Station scorecard</a>: pilot joining top-30 murder stations with firearm losses and satellites.</li>
<li><a href="/ipid/">IPID oversight</a>: IPID 2025/26 case intake, disciplinary and NPA outcomes.</li>
<li><a href="/oversight/">Oversight</a>: Madlanga Commission and Parliament ad hoc committee timeline.</li>
<li><a href="/leadership/">Leadership</a>: SAPS and police ministry leadership status.</li>
<li><a href="/method/">Method and labels</a>: the five fact labels and source rules.</li>
<li><a href="/privacy/">Privacy</a>: privacy notice and the ten shared privacy rules.</li>
</ul>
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
    shared_html = SHARED_PRIVACY_PATH.read_text(encoding="utf-8")
    per_site_html = """<section id="about-this-site">
<h2>About this site</h2>

<h3>What this site is</h3>
<p>PoliceWatch SA is a draft site about the police service as an institution. Our methodology and labels are published on the <a href="/method/">Method and labels</a> page.</p>

<h3>Sources</h3>
<ul>
<li>Official records, such as parliamentary replies, SAPS statistics and Presidency statements, come first. Where a speech or media report conflicts with the official table, the official table figure is used and the difference is noted.</li>
<li>IPID figures, for the IPID oversight page.</li>
<li>Social-media posts are leads only and are corroborated before use.</li>
</ul>

<h3>What this site publishes and holds</h3>
<p>Stations, firearms, fleet, performance, a scorecard, IPID oversight, oversight and leadership of the police service. Derived figures, such as province totals summed from a station annexure, are labelled as derived.</p>

<h3>Names and masking on this site</h3>
<ul>
<li>Junior police officers count as private people.</li>
<li>Where an item is about a private person, an accused person, a child or a child who has died, and a link's address or headline would identify them, only our link text changes, to the outlet and date. The link itself stays.</li>
<li>Allegations made before a commission or committee are reported as allegations, with the person's response where there is one.</li>
</ul>

<h3>Scores, ratings and replies</h3>
<p>This site does not publish scores or ratings of people. Its scorecard page ranks police stations, starting with the top 30 murder stations, using SAPS station counts and parliamentary replies.</p>

<h3>Visitor counter on this site</h3>
<p>This site uses the GoatCounter visitor counter on every page. No view count is shown on the pages.</p>

<h3>How long information stays</h3>
<p>Each build replaces the published pages. Earlier versions stay in the site's public repository history. E-mail sent to <a href="mailto:privacy@grokforum.site">privacy@grokforum.site</a> is kept in that mailbox while the request is handled.</p>

<h3>Corrections on this site</h3>
<p>Requests to correct or remove content, and privacy questions, go to <a href="mailto:privacy@grokforum.site">privacy@grokforum.site</a>.</p>
</section>
"""
    body = f"""<h1>Privacy notice</h1>
{shared_html}
{per_site_html}"""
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


def n(value) -> str:
    if value is None:
        return "&mdash;"
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:,}".replace(",", " ")
    return e(value)


def load_data(data_dir: Path = DATA_DIR) -> dict:
    docs = {}
    for name in DATA_FILES:
        docs[name] = json.loads((Path(data_dir) / name).read_text(encoding="utf-8"))
    return docs


def _sources(doc: dict) -> str:
    items = []
    for s in doc["sources"]:
        date = f", published {e(s['published'])}" if s.get("published") else ""
        items.append(f"<li>{_link(s['url'], s['name'])}{date}</li>")
    return "<ul>\n" + "\n".join(items) + "\n</ul>"


def _cw_link(path, text) -> str:
    if not path:
        return e(text)
    return _link(CRIMEWATCH_BASE + path, text)


def _notes(doc: dict) -> str:
    return "<ul>\n" + "\n".join(f"<li>{e(x)}</li>" for x in doc.get("notes", [])) + "\n</ul>"


def stations_page(st: dict, sat: dict) -> str:
    rec = st["reconciliation"]
    srec = sat["reconciliation"]
    by_prov = defaultdict(Counter)
    for s in st["stations"]:
        by_prov[s["province"]][s["match_status"]] += 1
        by_prov[s["province"]]["records"] += 1
    sat_by_prov = Counter(s["province"] for s in sat["satellites"])
    prov_rows = []
    for prov in sorted(by_prov):
        c = by_prov[prov]
        prov_rows.append(
            f"<tr><td>{e(prov)}</td><td>{n(c['records'])}</td><td>{n(c['exact'] + c['case_or_punctuation_only'] + c['mapped'])}</td>"
            f"<td>{n(c['rnw4070_only'])}</td><td>{n(c['crimewatch_only'])}</td><td>{n(sat_by_prov.get(prov, 0))}</td></tr>"
        )
    mapping = "\n".join(
        f"<tr><td>{e(m['province'])}</td><td>{e(m['rnw4070_name'])}</td><td>{e(m['crimewatch_name'])}</td><td>{e(m['note'])}</td></tr>"
        for m in st["name_mapping"]
    )
    only_rows = "\n".join(f"<tr><td>{e(x)}</td><td>Only in RNW4070 Annexure A</td></tr>" for x in rec["rnw4070_only_names"])
    only_rows += "\n" + "\n".join(f"<tr><td>{e(x)}</td><td>Only in CrimeWatch SA</td></tr>" for x in rec["crimewatch_only_names"])
    sat_map = "\n".join(
        f"<tr><td>{e(m['province'])}</td><td>{e(m['annexure_b_main'])}</td><td>{e(m['station_list_name'])}</td><td>{e(m['note'])}</td></tr>"
        for m in sat["main_station_mapping"]
    )
    sat_unlinked = "\n".join(f"<li>{e(x)}</li>" for x in srec["main_not_in_station_lists_names"])
    station_rows = []
    for s in sorted(st["stations"], key=lambda x: (x["province"], x["station"].lower())):
        key = s["station_key"]
        station_rows.append(
            "<tr>"
            f"<td>{e(s['province'])}</td><td>{e(s['station'])}</td><td>{e(s['district']) if s['district'] else '&mdash;'}</td>"
            f"<td><code>{e(key)}</code></td>"
            f"<td>{_cw_link(s['crimewatch_profile_path'], 'CrimeWatch profile') if s['crimewatch_profile_path'] else '&mdash;'}</td>"
            f"<td>{e(MATCH_TEXT.get(s['match_status'], s['match_status']))}</td>"
            f"<td>{n(s['ideal_posts'])}</td>"
            "</tr>"
        )
    sat_rows = []
    st_by_key = {s["station_key"]: s for s in st["stations"]}
    for s in sorted(sat["satellites"], key=lambda x: x["satellite_no"]):
        mk = s["main_station_key"]
        main = st_by_key.get(mk)
        main_cell = e(s["main_station_name_annexure_b"])
        if mk:
            main_cell += f" (<code>{e(mk)}</code>)"
            if main and main["crimewatch_profile_path"]:
                main_cell += " " + _cw_link(main["crimewatch_profile_path"], "CrimeWatch profile")
        sat_rows.append(
            f"<tr><td>{n(s['satellite_no'])}</td><td>{e(s['province'])}</td><td>{e(s['satellite'])}</td>"
            f"<td><code>{e(s['satellite_key'])}</code></td><td>{main_cell}</td>"
            f"<td>{e(SAT_MATCH_TEXT.get(s['main_match_status'], s['main_match_status']))}</td></tr>"
        )
    body = f"""<h1>Police stations and satellite stations</h1>
<p>Label: <strong>{e(st['label'])}</strong>. Station key scheme shared with CrimeWatch SA: <code>{e(st['key_scheme'])}</code>.</p>
<h2>Sources</h2>
{_sources(st)}
{_sources(sat)}
<h2>Summary</h2>
<table>
<tbody>
<tr><th>Stations in RNW4070 Annexure A</th><td>{n(rec['rnw4070_annexure_a_rows'])}</td></tr>
<tr><th>Stations in the CrimeWatch SA station file</th><td>{n(rec['crimewatch_station_rows'])}</td></tr>
<tr><th>Matched one to one</th><td>{n(rec['matched_total'])} ({n(rec['matched_exact'])} exactly, {n(rec['matched_case_or_punctuation_only'])} apart from capitalisation or punctuation, {n(rec['matched_by_explicit_mapping'])} by explicit mapping)</td></tr>
<tr><th>Only in RNW4070 Annexure A</th><td>{n(rec['rnw4070_only'])}</td></tr>
<tr><th>Only in CrimeWatch SA</th><td>{n(rec['crimewatch_only'])}</td></tr>
<tr><th>Station records in the master list</th><td>{n(rec['station_records'])}</td></tr>
<tr><th>Station key collisions</th><td>{n(rec['station_key_collisions'])} in the master list; {n(rec['crimewatch_key_collisions'])} across the {n(rec['crimewatch_station_rows'])} CrimeWatch SA stations</td></tr>
<tr><th>Designated satellite stations (RNW4070 Annexure B)</th><td>{n(srec['satellites'])}</td></tr>
<tr><th>Satellites linked to a main station</th><td>{n(srec['main_linked_exact'] + srec['main_linked_by_mapping'])} ({n(srec['main_linked_exact'])} exactly, {n(srec['main_linked_by_mapping'])} by explicit mapping)</td></tr>
<tr><th>Satellites whose main station is not in the station lists</th><td>{n(srec['main_not_in_station_lists'])}</td></tr>
</tbody>
</table>
<h2>Notes</h2>
{_notes(st)}
{_notes(sat)}
<h2>By province</h2>
<table>
<thead><tr><th>Province</th><th>Station records</th><th>Matched</th><th>Only in RNW4070</th><th>Only in CrimeWatch SA</th><th>Satellites</th></tr></thead>
<tbody>
{chr(10).join(prov_rows)}
</tbody>
</table>
<h2>Name mapping between RNW4070 and CrimeWatch SA</h2>
<table>
<thead><tr><th>Province</th><th>RNW4070 name</th><th>CrimeWatch SA name</th><th>Note</th></tr></thead>
<tbody>
{mapping}
</tbody>
</table>
<h2>Stations listed in only one source</h2>
<p>These are kept as separate records and flagged; none is dropped or merged without a source.</p>
<table>
<thead><tr><th>Province and station</th><th>Listed in</th></tr></thead>
<tbody>
{only_rows}
</tbody>
</table>
<h2>Satellite stations</h2>
<table>
<thead><tr><th>Province</th><th>Annexure B main station</th><th>Station list name</th><th>Note</th></tr></thead>
<tbody>
{sat_map}
</tbody>
</table>
<p>Satellites whose main station is not in the station lists (their main station key is left empty):</p>
<ul>
{sat_unlinked}
</ul>
<table>
<thead><tr><th>No.</th><th>Province</th><th>Satellite</th><th>Satellite key</th><th>Main station</th><th>Link</th></tr></thead>
<tbody>
{chr(10).join(sat_rows)}
</tbody>
</table>
<h2>Station master list</h2>
<table>
<thead><tr><th>Province</th><th>Station</th><th>District</th><th>Station key</th><th>CrimeWatch SA</th><th>Match</th><th>Ideal posts</th></tr></thead>
<tbody>
{chr(10).join(station_rows)}
</tbody>
</table>
"""
    return page("/stations/", "Stations", body)


def firearms_page(fl: dict, st: dict) -> str:
    rec = fl["reconciliation"]
    g = rec["printed_grand_total"]
    year_rows = "\n".join(
        f"<tr><td>{e(y['financial_year'])}</td><td>{n(y['stolen'])}</td><td>{n(y['lost'])}</td><td>{n(y['total'])}</td></tr>"
        for y in fl["years"]
    )
    kinds = rec["totals_by_block_kind"]
    kind_rows = "\n".join(
        f"<tr><td>{e(BLOCK_KIND_TEXT.get(k, k))}</td><td>{n(v)}</td></tr>" for k, v in kinds.items()
    )
    pcomm = [r for r in fl["records"] if r["entity_type"] == "p_comm"]
    pcomm_rows = "\n".join(
        f"<tr><td>{e(r['financial_year'])}</td><td>{e(r['block_label'])}</td><td>{e(r['station_name_annexure'])}</td>"
        f"<td>{n(r['stolen'])}</td><td>{n(r['lost'])}</td><td>{n(r['total'])}</td></tr>"
        for r in pcomm
    )
    agg = defaultdict(lambda: {"stolen": 0, "lost": 0, "total": 0, "years": Counter()})
    for r in fl["records"]:
        if r["entity_type"] != "station":
            continue
        k = (r["province"], r["station_key"] or "", r["station_name_annexure"] if not r["station_key"] else "")
        a = agg[k]
        a["stolen"] += r["stolen"]
        a["lost"] += r["lost"]
        a["total"] += r["total"]
        a["years"][r["financial_year"]] += r["total"]
        a["name"] = r["station_name_annexure"]
        a["status"] = r["match_status"]
    st_by_key = {s["station_key"]: s for s in st["stations"]}
    top = sorted(agg.items(), key=lambda kv: (-kv[1]["total"], kv[0][0], kv[1]["name"]))[:20]
    top_rows = []
    for (prov, key, _), a in top:
        if key and key in st_by_key:
            name = _cw_link(st_by_key[key]["crimewatch_profile_path"], st_by_key[key]["station"])
            keycell = f"<code>{e(key)}</code>"
        else:
            name = e(a["name"])
            keycell = "&mdash;"
        top_rows.append(
            f"<tr><td>{e(prov)}</td><td>{name}</td><td>{keycell}</td><td>{n(a['stolen'])}</td><td>{n(a['lost'])}</td><td>{n(a['total'])}</td>"
            f"<td>{e(FIREARM_MATCH_TEXT.get(a['status'], a['status']))}</td></tr>"
        )
    unmatched = "\n".join(
        f"<tr><td>{e(u['province'])}</td><td>{e(u['station_name_annexure'])}</td><td>{n(u['rows'])}</td><td>{e(u['note'])}</td></tr>"
        for u in rec["unmatched_station_names"]
    )
    blocks = "\n".join(
        f"<tr><td>{e(b['financial_year'])}</td><td>{e(b['block_label'])}</td><td>{e(BLOCK_KIND_TEXT.get(b['block_kind'], b['block_kind']))}</td>"
        f"<td>{n(b['rows'])}</td><td>{n(b['printed_total'])}</td></tr>"
        for b in fl["blocks"]
    )
    body = f"""<h1>Official SAPS firearms stolen or lost</h1>
<p>Label: <strong>{e(fl['label'])}</strong>. Period: {e(fl['period'])}.</p>
<h2>Sources</h2>
{_sources(fl)}
<h2>Custody split</h2>
<p>{e(fl['custody_split_note'])}</p>
<h2>National totals by financial year</h2>
<p>"Stolen" and "lost" are summed over all firearm types from the annexure's stolen and lost columns.</p>
<table>
<thead><tr><th>Financial year</th><th>Stolen</th><th>Lost</th><th>Total</th></tr></thead>
<tbody>
{year_rows}
<tr><th>All years (printed grand total)</th><td>{n(g['stolen'])}</td><td>{n(g['lost'])}</td><td>{n(g['total'])}</td></tr>
</tbody>
</table>
<p>The parsed rows add up to {n(rec['parsed_rows_total'])}, equal to the printed grand total of {n(g['total'])}.</p>
<h2>Station rows and P COMM rows</h2>
<p>The annexure has {n(rec['annexure_rows'])} rows: {n(rec['station_rows'])} station rows and {n(rec['p_comm_rows'])} rows under blocks labelled "P COMM". P COMM rows are kept apart from station counts. The annexure does not say what "P COMM" means.</p>
<table>
<thead><tr><th>Block kind</th><th>Firearms</th></tr></thead>
<tbody>
{kind_rows}
</tbody>
</table>
<p>Of the {n(rec['station_rows'])} station rows, {n(rec['station_rows_matched'])} join to a station key, {n(rec['station_rows_matched_annexure_rename'])} join because the annexure itself states the new name, and {n(rec['station_rows_unmatched'])} do not join. Unjoined rows are kept, with no station key.</p>
<table>
<thead><tr><th>Financial year</th><th>Block label</th><th>Block kind</th><th>Rows</th><th>Printed block total</th></tr></thead>
<tbody>
{blocks}
</tbody>
</table>
<h2>P COMM rows</h2>
<table>
<thead><tr><th>Financial year</th><th>Block</th><th>Name in annexure</th><th>Stolen</th><th>Lost</th><th>Total</th></tr></thead>
<tbody>
{pcomm_rows}
</tbody>
</table>
<h2>Top 20 stations by firearms stolen or lost, all years</h2>
<p>Station rows only; P COMM rows are excluded. Where a name did not join to a station key, the annexure name is shown.</p>
<table>
<thead><tr><th>Province</th><th>Station</th><th>Station key</th><th>Stolen</th><th>Lost</th><th>Total</th><th>Join</th></tr></thead>
<tbody>
{chr(10).join(top_rows)}
</tbody>
</table>
<h2>Station names not joined to a station key</h2>
<table>
<thead><tr><th>Province</th><th>Name in annexure</th><th>Rows</th><th>Note</th></tr></thead>
<tbody>
{unmatched}
</tbody>
</table>
<h2>Notes</h2>
{_notes(fl)}
"""
    return page("/firearms/", "Firearms", body)


def fleet_page(fl: dict) -> str:
    nat = fl["national"]
    n7 = fl["nw4407_national"]
    rows = []
    for r in fl["rows"]:
        rows.append(
            f"<tr><td>{e(r['province'])}</td><td>{n(r['fleet_total'])}</td><td>{n(r['booked_in_total'])}</td>"
            + "".join(f"<td>{n(r['year_of_manufacture'][k])}</td>" for k in YEAR_BAND_TEXT)
            + "".join(f"<td>{n(r['odometer'][k])}</td>" for k in ODO_BAND_TEXT)
            + "".join(f"<td>{n(r['booked_in_by_reason'][k])}</td>" for k in REASON_TEXT)
            + "</tr>"
        )
    nat_row = (
        f"<tr><th>National total</th><td>{n(nat['fleet_total'])}</td><td>{n(nat['booked_in_total'])}</td>"
        + "".join(f"<td>{n(nat['year_of_manufacture'][k])}</td>" for k in YEAR_BAND_TEXT)
        + "".join(f"<td>{n(nat['odometer'][k])}</td>" for k in ODO_BAND_TEXT)
        + "".join(f"<td>{n(nat['booked_in_by_reason'][k])}</td>" for k in REASON_TEXT)
        + "</tr>"
    )
    heads = "".join(f"<th>{e(v)}</th>" for v in list(YEAR_BAND_TEXT.values()) + list(ODO_BAND_TEXT.values()) + list(REASON_TEXT.values()))
    body = f"""<h1>SAPS vehicle fleet by province</h1>
<p>Label: <strong>{e(fl['label'])}</strong> for the NW4408 figures.</p>
<h2>Sources</h2>
{_sources(fl)}
<h2>Fleet by province (NW4408)</h2>
<p>"Booked in" means vehicles booked in for maintenance or repairs (reply section (2)(a)). NW4408 does not give operational or unserviceable counts by province, so those columns are not shown by province.</p>
<table>
<thead><tr><th>Province</th><th>Fleet</th><th>Booked in</th>{heads}</tr></thead>
<tbody>
{chr(10).join(rows)}
{nat_row}
</tbody>
</table>
<h2>National status figures (NW4407)</h2>
<p>Label: <strong>{e(n7['label'])}</strong>. As at {e(n7['as_at'])}.</p>
<table>
<tbody>
<tr><th>Fleet</th><td>{n(n7['fleet_total'])}</td></tr>
<tr><th>Operational</th><td>{n(n7['operational'])}</td></tr>
<tr><th>Booked in</th><td>{n(n7['booked_in'])}</td></tr>
<tr><th>Unserviceable (board of survey)</th><td>{n(n7['unserviceable_board_of_survey'])}</td></tr>
</tbody>
</table>
<p>{e(n7['note'])}</p>
<h2>Station-level vehicle data</h2>
<p>Station-level vehicle data is not in the primary parliamentary replies; fleet figures are province level only.</p>
<h2>Notes</h2>
{_notes(fl)}
"""
    return page("/fleet/", "Fleet", body)


def _links_html(links) -> str:
    return " · ".join(_link(s["url"], s["link_text"]) for s in links)


def _dataset_sources(doc) -> str:
    items = []
    for s in doc["sources"]:
        date = s["published"] if s.get("published") else "undated"
        outlet = s["name"].split(":", 1)[0].strip()
        items.append(f"<li>{_link(s['url'], outlet + ', ' + date)}</li>")
    return "<ul>\n" + "\n".join(items) + "\n</ul>"


def _signed(v) -> str:
    if v is None:
        return "&mdash;"
    return ("+" if v > 0 else "&minus;" if v < 0 else "") + n(abs(v))


def performance_page(pf: dict) -> str:
    m = pf["murders"]
    nat = m["national"]
    prov_rows = "\n".join(
        f"<tr><td>{e(p['province'])}</td><td>{n(p['murders_q2_2026_27'])}</td><td>{n(p['murders_q2_2025_26'])}</td>"
        f"<td>{_signed(p['change'])}</td><td>{n(p['station_rows_sum_q2_2026_27'])}</td></tr>"
        for p in m["provinces"]
    )
    diff_items = "\n".join(
        f"<li>{e(d['province'])}: province row {n(d['province_row'])}, station rows add up to {n(d['station_rows_sum'])} ({_signed(d['difference'])}).</li>"
        for d in m["station_rows_vs_province_rows"]
    )
    top_rows = "\n".join(
        f"<tr><td>{n(t['rank'])}</td><td>{_cw_link(t['crimewatch_profile_path'], t['station'])}</td><td>{e(t['district'])}</td>"
        f"<td>{e(t['province'])}</td><td><code>{e(t['station_key'])}</code></td><td>{n(t['murders_q2_2026_27'])}</td><td>{n(t['murders_q2_2025_26'])}</td></tr>"
        for t in pf["top_stations"]
    )
    d = pf["detection_and_targets_2025_26"]
    prog_names = {
        "administration": "Administration",
        "visible_policing": "Visible Policing",
        "detective_services": "Detective Services",
        "crime_intelligence": "Crime Intelligence",
        "protection_and_security_services": "Protection and Security Services",
    }
    prog_rows = "\n".join(
        f"<tr><td>{e(prog_names.get(k, k))}</td><td>{e(v)}%</td></tr>" for k, v in d["targets_achieved_by_programme_percent"].items()
    )
    disc = pf["minister_speech_discrepancy"]
    body = f"""<h1>Police performance</h1>
<p>Murder counts are charges recorded by SAPS, not court findings. Period: {e(pf['period'])}.</p>
<h2>Sources</h2>
{_dataset_sources(pf)}
<h2>Murders, July-September 2026</h2>
<p>Label: <strong>{e(m['label'])}</strong>. SAPS recorded {n(nat['murders_q2_2026_27'])} murders in July-September 2026, against {n(nat['murders_q2_2025_26'])} in July-September 2025: {_signed(nat['change'])} ({e(abs(nat['change_percent']))}% {'fewer' if nat['change'] < 0 else 'more'}).</p>
<table>
<thead><tr><th>Province</th><th>Jul-Sep 2026</th><th>Jul-Sep 2025</th><th>Change</th><th>Sum of station rows, Jul-Sep 2026</th></tr></thead>
<tbody>
{prov_rows}
<tr><th>South Africa</th><td>{n(nat['murders_q2_2026_27'])}</td><td>{n(nat['murders_q2_2025_26'])}</td><td>{_signed(nat['change'])}</td><td>{n(m['station_rows_total_q2_2026_27'])}</td></tr>
</tbody>
</table>
<p>Province figures are the SAPS workbook's own province rows. The province rows add up to the national total. Station rows add up to the national total, but not to the province row in every province:</p>
<ul>
{diff_items}
</ul>
<h2>SAPS table and the minister's speech</h2>
<p>Label: <strong>{e(disc['label'])}</strong>. {e(disc['note'])} Source: {_link(disc['speech_url'], 'gov.za speech, ' + disc['speech_published'])}.</p>
<h2>Top 30 stations by murders, July-September 2026</h2>
<p>Station names link to the CrimeWatch SA station profile.</p>
<table>
<thead><tr><th>Rank</th><th>Station</th><th>District</th><th>Province</th><th>Station key</th><th>Jul-Sep 2026</th><th>Jul-Sep 2025</th></tr></thead>
<tbody>
{top_rows}
</tbody>
</table>
<h2>Detection rate and targets, 2025/26</h2>
<p>Label: <strong>{e(d['label'])}</strong>. Source: {_link(d['source_url'], 'SAPS annual report presentation, 2026-10-22')}.</p>
<table>
<tbody>
<tr><th>Murder detection rate</th><td>{e(d['murder_detection_rate_detail'])}, against a target of {e(d['murder_detection_rate_target_percent'])}% ({e(d['murder_detection_rate_status'].lower())})</td></tr>
<tr><th>Contact crime detection rate</th><td>{e(d['contact_crime_detection_rate_percent'])}%, against a target of {e(d['contact_crime_detection_rate_target_percent'])}%</td></tr>
<tr><th>Predetermined targets achieved</th><td>{e(d['targets_achieved_percent'])}% of targets, with {e(d['budget_spent_percent'])}% of the R{e(d['budget_rand_billion'])} billion budget spent</td></tr>
<tr><th>Detectives placed</th><td>{n(d['detectives_placed'])} against a target of {n(d['detectives_placement_target'])}</td></tr>
<tr><th>Murders, full year</th><td>{n(d['annual_murders_2024_25'])} in 2024/25 to {n(d['annual_murders_2025_26'])} in 2025/26 ({e(d['annual_murder_change_percent'])}%)</td></tr>
</tbody>
</table>
<table>
<thead><tr><th>Programme</th><th>Targets achieved</th></tr></thead>
<tbody>
{prog_rows}
</tbody>
</table>
<h2>Notes</h2>
{_notes(pf)}
"""
    return page("/performance/", "Performance", body)



def ipid_page(ip: dict) -> str:
    rec = ip["reconciliation"]
    disc = ip["disciplinary_outcomes"]
    fb = disc["saps_negative_feedback"]
    crim = ip["criminal_outcomes"]
    npa = crim["npa_outcomes"]
    cls_rows = []
    for r in ip["intake_by_classification"]:
        chg = "&mdash;" if r["change_percent"] is None else f"{_signed(r['change_percent'])}%"
        cls_rows.append(
            f"<tr><td>{e(r['statutory_section'])}</td><td>{e(r['classification'])}</td>"
            f"<td>{n(r['incidents_2024_25'])}</td><td>{n(r['incidents_2025_26'])}</td><td>{chg}</td>"
            f"<td>{n(r['saps_2025_26'])}</td><td>{n(r['mps_2025_26'])}</td></tr>"
        )
    prov_rows = []
    for r in ip["intake_by_province"]:
        prov_rows.append(
            f"<tr><td>{e(r['province'])} (<code>{e(r['province_code'])}</code>)</td>"
            f"<td>{n(r['incidents_2024_25'])}</td><td>{n(r['incidents_2025_26'])}</td><td>{_signed(r['change_percent'])}%</td></tr>"
        )
    body = f"""<h1>IPID oversight (2025/26)</h1>
<p>Label: <strong>{e(ip['label'])}</strong>. Reporting period: {e(ip['reporting_period'])}. Signed by the Acting Accounting Officer on {e(ip['signed_date'])}. Intake figures are reported incidents registered by IPID, not court findings of guilt.</p>
<h2>Sources</h2>
{_sources(ip)}
<h2>Annual intake by statutory classification (Tables 1(a)-(c))</h2>
<p>IPID registered {n(rec['intake_2025_26_total'])} cases in 2025/26, down from {n(rec['intake_2024_25_total'])} in 2024/25 ({_signed(rec['intake_change_percent'])}%). Of the 2025/26 total, {n(rec['intake_2025_26_saps'])} involved SAPS members and {n(rec['intake_2025_26_mps'])} involved Municipal Police Services (MPS); the remaining {n(rec['intake_2025_26_inmates_or_civilians'] + rec['intake_2025_26_self_inflicted'] + rec['intake_2025_26_natural_causes'])} custody/police-action cases were classified under inmates/civilians ({n(rec['intake_2025_26_inmates_or_civilians'])}), self-inflicted causes ({n(rec['intake_2025_26_self_inflicted'])}) or natural causes ({n(rec['intake_2025_26_natural_causes'])}).</p>
<table>
<thead><tr><th>Section</th><th>Classification</th><th>2024/25</th><th>2025/26</th><th>Change</th><th>SAPS (2025/26)</th><th>MPS (2025/26)</th></tr></thead>
<tbody>
{chr(10).join(cls_rows)}
<tr><th>Total</th><th>All classifications</th><td>{n(rec['intake_2024_25_total'])}</td><td>{n(rec['intake_2025_26_total'])}</td><td>{_signed(rec['intake_change_percent'])}%</td><td>{n(rec['intake_2025_26_saps'])}</td><td>{n(rec['intake_2025_26_mps'])}</td></tr>
</tbody>
</table>
<h2>Annual intake by province (Table 15(b))</h2>
<table>
<thead><tr><th>Province</th><th>2024/25</th><th>2025/26</th><th>Change</th></tr></thead>
<tbody>
{chr(10).join(prov_rows)}
<tr><th>South Africa</th><td>{n(rec['intake_2024_25_total'])}</td><td>{n(rec['intake_2025_26_total'])}</td><td>{_signed(rec['intake_change_percent'])}%</td></tr>
</tbody>
</table>
<h2>Disciplinary recommendations and outcomes (Tables 22(a), 22(e), 23, 25)</h2>
<p>{e(disc['note'])}</p>
<table>
<tbody>
<tr><th>Recommendations referred to SAPS (2025/26)</th><td>{n(disc['saps_recommendations_total'])} ({n(disc['saps_recommendations_positive'])} positive, {n(disc['saps_recommendations_negative'])} negative advising disciplinary action)</td></tr>
<tr><th>SAPS feedback on negative recommendations (Section 30)</th><td>{n(fb['disciplinary_initiated'])} initiated; {n(fb['awaiting_feedback'])} awaiting feedback; {n(fb['guilty'])} guilty; {n(fb['not_guilty'])} not guilty; {n(fb['no_steps'])} no steps; {n(fb['withdrawn'])} withdrawn; {n(fb['resigned_from_service'])} resigned</td></tr>
<tr><th>Disciplinary convictions reported (SAPS + MPS, incl. prior years)</th><td>{n(disc['disciplinary_convictions_total'])}</td></tr>
<tr><th>Disciplinary acquittals reported (SAPS + MPS, incl. prior years)</th><td>{n(disc['disciplinary_acquittals_total'])}</td></tr>
</tbody>
</table>
<h2>Criminal referrals to the NPA and outcomes (Tables 27(a)-(b), 28, 30)</h2>
<p>{e(crim['note'])}</p>
<table>
<tbody>
<tr><th>Criminal referrals submitted to NPA (2025/26)</th><td>{n(crim['npa_referrals_total'])}</td></tr>
<tr><th>NPA decision status on 2025/26 referrals</th><td>{n(npa['awaiting_response'])} awaiting response; {n(npa['declined_to_prosecute'])} declined to prosecute; {n(npa['prosecute'])} prosecute; {n(npa['withdrawn'])} withdrawn; {n(npa['mediation'])} mediation</td></tr>
<tr><th>Criminal convictions reported (incl. prior years)</th><td>{n(crim['criminal_convictions_total'])}</td></tr>
<tr><th>Criminal acquittals reported (incl. prior years)</th><td>{n(crim['criminal_acquittals_total'])}</td></tr>
</tbody>
</table>
<h2>Notes</h2>
{_notes(ip)}
"""
    return page("/ipid/", "IPID oversight", body)


def scorecard_page(sc: dict) -> str:
    rec = sc["reconciliation"]
    rows = []
    for r in sc["stations"]:
        rows.append(
            "<tr>"
            f"<td>{n(r['rank'])}</td>"
            f"<td>{_cw_link(r['crimewatch_profile_path'], r['station'])}</td>"
            f"<td>{e(r['district'])}</td>"
            f"<td>{e(r['province'])} (<code>{e(r['province_code'])}</code>)</td>"
            f"<td><code>{e(r['station_key'])}</code></td>"
            f"<td>{n(r['q2_2026_27_murders'])}</td>"
            f"<td>{n(r['nw2490_firearms_total'])} ({n(r['nw2490_firearms_stolen'])} stolen / {n(r['nw2490_firearms_lost'])} lost)</td>"
            f"<td>{n(r['satellite_count'])}</td>"
            f"<td>{n(r['ideal_posts'])}</td>"
            "</tr>"
        )
    body = f"""<h1>Station scorecard pilot (top 30 murder stations)</h1>
<p>Label: <strong>{e(sc['label'])}</strong>. Period: {e(sc['period'])}. Joins SAPS Q2 2026/27 top-30 murder stations with NW2490 Annexure A official firearm losses (2022/23 to 2026/27 YTD) and RNW4070 Annexure B designated satellite counts on canonical <code>&lt;prov&gt;-&lt;station-slug&gt;</code> station keys.</p>
<p><strong>Fleet scope note:</strong> {e(sc['fleet_scope_note'])}</p>
<h2>Sources</h2>
{_sources(sc)}
<h2>Pilot summary</h2>
<table>
<tbody>
<tr><th>Stations in pilot</th><td>{n(rec['stations_count'])}</td></tr>
<tr><th>Combined Q2 2026/27 murders</th><td>{n(rec['q2_2026_27_murders_sum'])}</td></tr>
<tr><th>Combined NW2490A official firearm losses</th><td>{n(rec['nw2490_firearms_total_sum'])} across {n(rec['stations_with_firearm_losses'])} stations ({n(rec['nw2490_firearms_stolen_sum'])} stolen, {n(rec['nw2490_firearms_lost_sum'])} lost)</td></tr>
<tr><th>Linked designated satellites</th><td>{n(rec['satellites_sum'])} across {n(rec['stations_with_satellites'])} stations</td></tr>
</tbody>
</table>
<h2>Joined station table</h2>
<p>Station names link to their CrimeWatch SA station profiles.</p>
<table>
<thead><tr><th>Rank</th><th>Station</th><th>District</th><th>Province</th><th>Station key</th><th>Jul-Sep 2026 murders</th><th>NW2490A firearms (total / split)</th><th>Satellites</th><th>Ideal posts</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
<h2>Notes</h2>
{_notes(sc)}
"""
    return page("/scorecard/", "Station scorecard", body)


def oversight_page(ov: dict, pl: dict) -> str:
    dl_rows = "\n".join(
        f"<tr><td>{e(d['body'])}</td><td>{e(d['deadline'])}</td><td>{e(d['what'])}</td><td>{e(d['status_as_of_refresh'])}</td><td>{e(d['label'])}</td></tr>"
        for d in ov["deadlines"]
    )
    ev_rows = []
    for ev in ov["events"]:
        note = f"<br>{e(ev['date_note'])}" if ev.get("date_note") else ""
        resp = "<br>".join(e(r) for r in ev["responses"]) if ev["responses"] else "&mdash;"
        ev_rows.append(
            f"<tr><td>{e(ev['event_date'])}{note}</td><td>{e(ev['body'])}</td><td>{e(ev['event'])}</td>"
            f"<td>{resp}</td><td>{e(ev['label'])}</td><td>{_links_html(ev['sources'])}</td></tr>"
        )
    body = f"""<h1>Oversight: Madlanga Commission and Parliament's ad hoc committee</h1>
<p>Refreshed on {e(ov['refreshed'])}. Committee and commission findings are findings of those bodies, not court findings. Allegations stay Alleged until proven or decided by a court.</p>
<h2>Deadlines</h2>
<table>
<thead><tr><th>Body</th><th>Deadline</th><th>What is due</th><th>Status at refresh</th><th>Label</th></tr></thead>
<tbody>
{dl_rows}
</tbody>
</table>
<h2>Timeline</h2>
<table>
<thead><tr><th>Event date</th><th>Body</th><th>What happened</th><th>Response</th><th>Label</th><th>Sources</th></tr></thead>
<tbody>
{chr(10).join(ev_rows)}
</tbody>
</table>
<h2>Police-politician link feed (for PoliticianWatch SA)</h2>
<p>Structured feed for {_link(SIBLINGS[1][1], SIBLINGS[1][0])} profiles (dataset <code>data/politician_links.json</code>, listed in <a href="/manifest.json">manifest.json</a>, refreshed {e(pl['refreshed'])}). Private individuals are masked by initials and description per privacy rule 3.</p>
<table>
<thead><tr><th>ID</th><th>Date</th><th>Public official</th><th>Role</th><th>Link summary</th><th>Response</th><th>Label</th><th>Sources</th></tr></thead>
<tbody>
{chr(10).join(
    f"<tr><td><code>{e(x['link_id'])}</code></td><td>{e(x['event_date'])}</td><td>{e(x['person'])}</td><td>{e(x['role'])}</td>"
    f"<td>{e(x['link_summary'])}</td><td>{e(x['response'])}</td><td>{e(x['label'])}</td><td>{_links_html(x['sources'])}</td></tr>"
    for x in pl["links"]
)}
</tbody>
</table>
<h2>Sources</h2>
{_dataset_sources(ov)}
<h2>Notes</h2>
{_notes(ov)}
"""
    return page("/oversight/", "Oversight", body)


def leadership_page(ld: dict) -> str:
    rows = []
    for p in ld["people"]:
        evs = "<br>".join(f"{e(x['date'])}: {e(x['what'])}" for x in p["events"])
        rows.append(
            f"<tr><td>{e(p['person'])}</td><td>{e(p['role'])}</td><td>{e(p['status_short'])}</td><td>{e(p['status'])}</td>"
            f"<td>{evs}</td><td>{e(p['label'])}</td><td>{_links_html(p['sources'])}</td></tr>"
        )
    body = f"""<h1>Leadership tracker</h1>
<p>SAPS and police ministry leadership, as of {e(ld['refreshed'])}.</p>
<table>
<thead><tr><th>Person</th><th>Role</th><th>Status</th><th>Detail</th><th>Events</th><th>Label</th><th>Sources</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
<h2>Sources</h2>
{_dataset_sources(ld)}
<h2>Notes</h2>
{_notes(ld)}
"""
    return page("/leadership/", "Leadership", body)


def build(out: Path = DEFAULT_OUT, sources_path: Path = SOURCES_PATH) -> Path:
    out = Path(out)
    data_dir = Path(sources_path).parent
    failures = popia_gate.check_tree(data_dir)
    if failures:
        raise SystemExit("FAIL build refused: data gate failed\n" + "\n".join("FAIL " + f for f in failures))
    register = ss.load_register(sources_path)
    docs = load_data(data_dir)
    files = {
        "index.html": home_page(register),
        "privacy/index.html": privacy_page(),
        "method/index.html": method_page(),
        "stations/index.html": stations_page(docs["stations.json"], docs["satellites.json"]),
        "firearms/index.html": firearms_page(docs["firearm_losses.json"], docs["stations.json"]),
        "fleet/index.html": fleet_page(docs["fleet_provinces.json"]),
        "performance/index.html": performance_page(docs["performance.json"]),
        "scorecard/index.html": scorecard_page(docs["station_scorecard.json"]),
        "ipid/index.html": ipid_page(docs["ipid_oversight.json"]),
        "oversight/index.html": oversight_page(docs["oversight_timeline.json"], docs["politician_links.json"]),
        "leadership/index.html": leadership_page(docs["leadership.json"]),
        "assets/site.css": CSS,
        "robots.txt": ROBOTS_TXT,
        "sitemap.xml": groundwork.sitemap_xml(),
        "llms.txt": groundwork.llms_txt(),
        "manifest.json": groundwork.manifest_json(data_dir),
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
