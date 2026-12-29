"""Render the Madlanga Commission page (/madlanga/) from data/madlanga.json (Madlanga Commission section).

Static HTML and CSS only: the site stays script-free. The reporting-chain diagrams
are written as Mermaid source in the data model and drawn as inline SVG at build
time, because the site's content security policy allows no scripts. The bombshell
"drop" effect is CSS only and is switched off for visitors who prefer reduced motion.
"""
import datetime as dt
import html
import textwrap

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
STATE_TEXT = {"in_session": "In session", "adjourned": "Adjourned", "concluded": "Concluded"}
LABEL_CLASS = {
    "Proven": "proven", "Established": "established", "Alleged": "alleged",
    "Disputed": "disputed", "Not established": "notest",
}


def e(text) -> str:
    return html.escape(str(text), quote=True)


def _d(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def nice(s: str) -> str:
    d = _d(s)
    return f"{WEEKDAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]} {d.year}"


def short(s: str) -> str:
    d = _d(s)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def link(url: str, text: str) -> str:
    return f'<a href="{e(url)}" rel="noopener noreferrer">{e(text)}</a>'


def links(items) -> str:
    return " · ".join(link(s["url"], s["link_text"]) for s in items)


def badge(label: str) -> str:
    return f'<span class="lbl lbl-{LABEL_CLASS.get(label, "notest")}">{e(label)}</span>'


def sessions_newest_first(doc: dict) -> list:
    return sorted(doc["sessions"], key=lambda s: (s["date"], s["day"]), reverse=True)


def status_chip(status: dict) -> str:
    state = status["state"]
    if state == "adjourned" and status.get("next_sitting"):
        return f"Adjourned until {short(status['next_sitting'])}"
    return STATE_TEXT[state]


def _days_between(a: str, b: str) -> int:
    return (_d(b) - _d(a)).days


def _countdown(as_of: str, target: str, what: str) -> str:
    n = _days_between(as_of, target)
    if n > 1:
        value, unit = str(n), "days"
    elif n == 1:
        value, unit = "1", "day"
    elif n == 0:
        value, unit = "Today", ""
    else:
        value, unit = "Passed", ""
    return (f'<li class="count"><span class="count-n">{e(value)}</span> <span class="count-u">{e(unit)}</span>'
            f'<span class="count-l">{e(what)}: {e(nice(target))}</span></li>')


def hero(doc: dict) -> str:
    c = doc["commission"]
    s = c["status"]
    counts = []
    if s.get("next_sitting"):
        counts.append(_countdown(s["as_of"], s["next_sitting"], "Next sitting"))
    counts.append(_countdown(s["as_of"], s["report_due"], "Final report due"))
    n_sessions = len(doc["sessions"])
    n_high = sum(len(x["highlights"]) for x in doc["sessions"])
    n_bomb = sum(1 for x in doc["sessions"] for h in x["highlights"] if h["bombshell"])
    tot = doc["totals"]
    return f"""<section class="mc-hero" aria-labelledby="mc-title">
<p class="mc-kicker">{e(c["short_name"])} · {e(c["name"])}</p>
<h1 id="mc-title">Who polices the police?</h1>
<p class="mc-status"><span class="chip chip-{e(s['state'])}">{e(status_chip(s))}</span> <span class="chip chip-report">Report due {e(short(s['report_due']))}</span> {badge(s['label'])}</p>
<p>{e(s["summary"])} {e(s["next_sitting_note"])} {e(s["report_due_note"])} {links(s["sources"])}</p>
<ul class="counts" aria-label="Countdown as of {e(short(s['as_of']))}">
{chr(10).join(counts)}
</ul>
<p class="mc-asof">Countdown counted from {e(nice(s['as_of']))}, the date this page was last refreshed.</p>
<ul class="mc-stats">
<li><strong>{tot["sitting_days"]}</strong> sitting days to {e(short(tot["as_of"]))}</li>
<li><strong>{tot["witnesses"]}</strong> witnesses heard</li>
<li><strong>{n_sessions}</strong> sitting days in this log</li>
<li><strong>{n_high}</strong> highlights</li>
<li><strong>{n_bomb}</strong> bombshells</li>
</ul>
<p class="mc-stats-src">Sitting-day and witness totals: {links(tot["sources"])}.</p>
<nav class="mc-jump" aria-label="On this page"><a href="#live">Follow live</a> <a href="#highlights">Highlights reel</a> <a href="#witnesses">Witness board</a> <a href="#chains">Reporting chains</a> <a href="#timeline">Timeline</a> <a href="#about">About the commission</a> <a href="#sources">Sources</a></nav>
</section>"""


def _highlight_card(h: dict, s: dict, ticker: bool) -> str:
    bomb = h["bombshell"]
    cls = "hl" + (" bombshell" if bomb else "") + (" tick" if ticker else "")
    flag = '<span class="bomb-flag">Bombshell</span> ' if bomb else ""
    stamp = f'Day {s["day"]} · {e(nice(s["date"]))}'
    return (f'<li class="{cls}" id="{e(h["id"])}">{flag}<span class="stamp">{stamp}</span>'
            f'<p>{e(h["text"])}</p><p class="meta">{badge(h["label"])} {links(h["sources"])}</p></li>')


def ticker(doc: dict) -> str:
    latest = sessions_newest_first(doc)[0]
    cards = "\n".join(_highlight_card(h, latest, True) for h in reversed(latest["highlights"]))
    wit = "; ".join(f'{w["name"]} ({w["role"]})' for w in latest["witnesses"])
    state = doc["commission"]["status"]
    note = ""
    if state["state"] != "in_session":
        note = (f'<p class="mc-note">The commission is not sitting right now ({e(status_chip(state).lower())}). '
                f'This thread shows the latest sitting day on record and will be updated when hearings resume.</p>')
    return f"""<section id="live" class="mc-live">
<h2><span class="live-dot" aria-hidden="true"></span> Follow live: latest sitting day</h2>
{note}
<p><strong>Day {latest['day']} · {e(nice(latest['date']))}.</strong> {e(latest['summary'])} Witnesses: {e(wit)}.</p>
<ol class="thread">
{cards}
</ol>
</section>"""


def highlights(doc: dict) -> str:
    blocks = []
    for s in sessions_newest_first(doc):
        wit = "; ".join(w["name"] for w in s["witnesses"])
        cards = "\n".join(_highlight_card(h, s, False) for h in s["highlights"])
        cam = ' <span class="chip chip-closed">In camera</span>' if s["in_camera"] else ""
        blocks.append(f"""<li class="day" id="{e(s['id'])}">
<h3><span class="day-no">Day {s['day']}</span> <time datetime="{e(s['date'])}">{e(nice(s['date']))}</time>{cam}</h3>
<p class="day-wit">Witnesses: {e(wit)}</p>
<p>{e(s['summary'])}</p>
<ul class="hls">
{cards}
</ul>
</li>""")
    return f"""<section id="highlights">
<h2>Highlights reel</h2>
<p>Sitting days newest first. Cards marked <span class="bomb-flag">Bombshell</span> are major new allegations or turning points; they land with a short animated drop as they scroll into view (no motion if your device asks for reduced motion).</p>
<ol class="reel">
{chr(10).join(blocks)}
</ol>
</section>"""


def witness_board(doc: dict) -> str:
    dates = {s["day"]: s["date"] for s in doc["sessions"]}
    cards = []
    for w in doc["witnesses"]:
        days = ", ".join(f'<a href="#day-{d}">Day {d}</a> ({e(short(dates[d]))})' for d in w["days"])
        claims = "\n".join(f'<li>{e(c["text"])} {badge(c["label"])} {links(c["sources"])}</li>' for c in w["claims"])
        resp = f'<p class="resp"><strong>Response:</strong> {e(w["response"])}</p>' if w.get("response") else ""
        cards.append(f"""<li class="witness">
<h3>{e(w['name'])}</h3>
<p class="role">{e(w['role'])}</p>
<p class="days">Testified: {days}</p>
<ul>
{claims}
</ul>
{resp}
</li>""")
    return f"""<section id="witnesses">
<h2>Witness board</h2>
<p>Public officials and public figures, named in their public role. Private people and junior officers appear only by initials and a description.</p>
<ul class="board">
{chr(10).join(cards)}
</ul>
</section>"""


# ---------------------------------------------------------------- diagrams

def mermaid_source(chain: dict) -> str:
    """Mermaid flowchart source for a chain (kept in the page as text for reuse)."""
    lines = ["flowchart LR"]
    for n in chain["nodes"]:
        label = n["label"].replace('"', "'")
        if n["kind"] == "allegation":
            lines.append(f'  {n["id"]}{{{{"{label}"}}}}')
        elif n["kind"] == "body":
            lines.append(f'  {n["id"]}["{label}"]')
        else:
            lines.append(f'  {n["id"]}(["{label}"])')
    for ed in chain["edges"]:
        text = f'{ed["text"]} [{ed["label"]}]'.replace('"', "'")
        lines.append(f'  {ed["from"]} -->|"{text}"| {ed["to"]}')
    return "\n".join(lines)


def _wrap(text: str, width: int) -> list:
    return textwrap.wrap(text, width=width) or [""]


def chain_svg(chain: dict) -> str:
    """One row per link: a 'from' box, an arrow carrying the link text and label, and a 'to' box.

    Rows keep every label legible at page width, which a dense node-link layout did not.
    """
    byid = {n["id"]: n for n in chain["nodes"]}
    BW, BH, GAP, PAD, RGAP = 230, 58, 250, 10, 14
    width = PAD * 2 + BW * 2 + GAP
    rows = chain["edges"]
    height = PAD * 2 + len(rows) * BH + (len(rows) - 1) * RGAP
    out = [f'<svg class="chain-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
           f'role="img" aria-labelledby="{e(chain["id"])}-t {e(chain["id"])}-d" font-family="system-ui, sans-serif">',
           f'<title id="{e(chain["id"])}-t">{e(chain["title"])}</title>',
           f'<desc id="{e(chain["id"])}-d">{e(chain["description"])}</desc>',
           '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           '<path d="M 0 0 L 10 5 L 0 10 z" fill="#444"/></marker></defs>']
    label_colors = {"Alleged": "#8a5a00", "Disputed": "#8a1c1c", "Established": "#1d4e89", "Proven": "#1b6b3a", "Not established": "#555"}
    fills = {"person": "#e8f0fb", "body": "#eef6ec", "allegation": "#fff4d6"}
    strokes = {"person": "#1d4e89", "body": "#2f6b2f", "allegation": "#c98a00"}

    def box(nid, x, y):
        n = byid[nid]
        rx = 26 if n["kind"] == "person" else 6
        parts = [f'<rect x="{x}" y="{y}" width="{BW}" height="{BH}" rx="{rx}" fill="{fills[n["kind"]]}" stroke="{strokes[n["kind"]]}" stroke-width="1.5"/>']
        lines = _wrap(n["label"], 30)
        start = y + BH / 2 - (len(lines) - 1) * 8 + 5
        for j, t in enumerate(lines):
            parts.append(f'<text x="{x + BW / 2:.1f}" y="{start + j * 16:.1f}" font-size="13" text-anchor="middle" fill="#1b1b1b">{e(t)}</text>')
        return parts

    for k, ed in enumerate(rows):
        y = PAD + k * (BH + RGAP)
        out += box(ed["from"], PAD, y)
        out += box(ed["to"], PAD + BW + GAP, y)
        cy = y + BH / 2
        x1, x2 = PAD + BW + 6, PAD + BW + GAP - 6
        dash = ' stroke-dasharray="6 4"' if ed["label"] in ("Alleged", "Disputed") else ""
        out.append(f'<line x1="{x1}" y1="{cy:.1f}" x2="{x2}" y2="{cy:.1f}" stroke="#444" stroke-width="1.8"{dash} marker-end="url(#arrow)"/>')
        lines = _wrap(ed["text"], 34)
        mid = (x1 + x2) / 2
        top = cy - 8 - len(lines) * 14
        for j, t in enumerate(lines):
            out.append(f'<text x="{mid:.1f}" y="{top + (j + 1) * 14:.1f}" font-size="12" text-anchor="middle" fill="#222">{e(t)}</text>')
        colour = label_colors.get(ed["label"], "#333")
        out.append(f'<text x="{mid:.1f}" y="{cy + 17:.1f}" font-size="11.5" font-weight="700" text-anchor="middle" fill="{colour}">{e(ed["label"])}</text>')
    out.append("</svg>")
    return "\n".join(out)


def chains_section(doc: dict) -> str:
    parts = []
    for ch in doc["chains"]:
        rows = "\n".join(
            f'<tr><td>{e(_node_label(ch, ed["from"]))}</td><td>{e(ed["text"])}</td><td>{e(_node_label(ch, ed["to"]))}</td>'
            f'<td>{badge(ed["label"])}</td><td>{links(ed["sources"])}</td></tr>'
            for ed in ch["edges"])
        parts.append(f"""<h3>{e(ch['title'])}</h3>
<p>{e(ch['description'])}</p>
<figure class="diagram">
{chain_svg(ch)}
<figcaption>Drawn at build time from this Mermaid flowchart:</figcaption>
</figure>
<details><summary>Mermaid source</summary><pre class="mermaid-src"><code>{e(mermaid_source(ch))}</code></pre></details>
<div class="scroll"><table>
<thead><tr><th>From</th><th>Link</th><th>To</th><th>Label</th><th>Sources</th></tr></thead>
<tbody>
{rows}
</tbody>
</table></div>""")
    return f"""<section id="chains">
<h2>Reporting and allegation chains</h2>
<p>Solid arrows are established or proven links; dashed arrows are alleged or disputed links. Each arrow's label and source is listed in the table under its diagram.</p>
{chr(10).join(parts)}
</section>"""


def _node_label(chain: dict, nid: str) -> str:
    for n in chain["nodes"]:
        if n["id"] == nid:
            return n["label"]
    return nid


def timeline_svg(doc: dict) -> str:
    ms = sorted(doc["milestones"], key=lambda m: m["date"])
    step, pad, mid = 170, 30, 120
    width = pad * 2 + step * (len(ms) - 1) + 60
    height = 250
    colours = {"appointment": "#1d4e89", "hearings": "#2f6b2f", "interim_report": "#8a5a00",
               "extension": "#6b3fa0", "final_report": "#8a1c1c", "other": "#555"}
    out = [f'<svg class="timeline-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
           f'aria-labelledby="tl-t" font-family="system-ui, sans-serif">',
           '<title id="tl-t">Timeline of the Madlanga Commission, from the allegations to the final report due date</title>',
           f'<line x1="{pad}" y1="{mid}" x2="{width - pad}" y2="{mid}" stroke="#999" stroke-width="3"/>']
    for i, m in enumerate(ms):
        x = pad + 60 + i * step
        c = colours.get(m["kind"], "#555")
        future = m["date"] > doc["commission"]["status"]["as_of"]
        fill = "#fff" if future else c
        out.append(f'<circle cx="{x}" cy="{mid}" r="11" fill="{fill}" stroke="{c}" stroke-width="3"/>')
        above = i % 2 == 0
        lines = [m["title"]]
        if above:
            out.append(f'<text transform="translate({x - 6} {mid - 22}) rotate(-40)" font-size="13" font-weight="600" fill="#1b1b1b">{e(m["title"])}</text>')
            out.append(f'<text x="{x}" y="{mid + 30}" font-size="12" text-anchor="middle" fill="#444">{e(short(m["date"]))}</text>')
        else:
            out.append(f'<text transform="translate({x + 6} {mid + 22}) rotate(40)" font-size="13" font-weight="600" fill="#1b1b1b">{e(m["title"])}</text>')
            out.append(f'<text x="{x}" y="{mid - 20}" font-size="12" text-anchor="middle" fill="#444">{e(short(m["date"]))}</text>')
    out.append("</svg>")
    return "\n".join(out)


def timeline_section(doc: dict) -> str:
    rows = "\n".join(
        f'<tr><td>{e(nice(m["date"]))}</td><td>{e(m["title"])}</td><td>{e(m["text"])}</td><td>{badge(m["label"])}</td><td>{links(m["sources"])}</td></tr>'
        for m in sorted(doc["milestones"], key=lambda m: m["date"]))
    return f"""<section id="timeline">
<h2>The commission's life so far</h2>
<figure class="diagram">
{timeline_svg(doc)}
<figcaption>Hollow markers are dates still to come, as of {e(short(doc['commission']['status']['as_of']))}.</figcaption>
</figure>
<div class="scroll"><table>
<thead><tr><th>Date</th><th>Milestone</th><th>What happened</th><th>Label</th><th>Sources</th></tr></thead>
<tbody>
{rows}
</tbody>
</table></div>
</section>"""


def about_section(doc: dict) -> str:
    c = doc["commission"]
    panel = "; ".join(f'{p["name"]} ({p["role"].lower()})' for p in c["commissioners"])
    tor = "\n".join(f"<li>{e(t)}</li>" for t in c["terms_of_reference"])
    phases = "\n".join(f'<li><strong>{e(p["name"])}:</strong> {e(p["text"])} {links(p["sources"])}</li>' for p in c["phases"])
    reports = "\n".join(f'<tr><td>{e(r["name"])}</td><td>{e(nice(r["date"]))}</td><td>{e(r["text"])}</td><td>{badge(r["label"])}</td><td>{links(r["sources"])}</td></tr>' for r in c["reports"])
    o = c["origin"]
    return f"""<section id="about">
<h2>About the commission</h2>
<table>
<tbody>
<tr><th>Full name</th><td>{e(c['name'])}</td></tr>
<tr><th>Appointed by</th><td>{e(c['appointed_by'])}; announced {e(nice(c['announced']))}, established {e(nice(c['established']))}</td></tr>
<tr><th>Proclamation</th><td>{e(c['proclamation'])}</td></tr>
<tr><th>Chairperson</th><td>{e(c['chair']['name'])}, {e(c['chair']['role'].lower())}</td></tr>
<tr><th>Commissioners</th><td>{e(panel)}</td></tr>
<tr><th>Chief evidence leader</th><td>{e(c['chief_evidence_leader'])}</td></tr>
<tr><th>Venue</th><td>{e(c['venue'])}</td></tr>
</tbody>
</table>
<p>{links(c['sources'])}</p>
<h3>Why it was set up</h3>
<p>{e(o['text'])} {badge(o['label'])} {links(o['sources'])}</p>
<h3>Terms of reference</h3>
<p>The commission must investigate and report on the veracity, scope and extent of the allegations about infiltration of the criminal justice system by criminal syndicates, and make findings and recommendations for prosecutions, disciplinary action and institutional reform. It must inquire into:</p>
<ul>
{tor}
</ul>
<h3>Phases</h3>
<ul>
{phases}
</ul>
<h3>Reports</h3>
<table>
<thead><tr><th>Report</th><th>Date</th><th>What is known</th><th>Label</th><th>Sources</th></tr></thead>
<tbody>
{reports}
</tbody>
</table>
</section>"""


def how_to_read(doc: dict) -> str:
    notes = "\n".join(f"<li>{e(n)}</li>" for n in doc["notes"])
    srcs = []
    for s in doc["sources"]:
        date = s["published"] if s.get("published") else "undated"
        outlet = s["name"].split(":", 1)[0].strip()
        srcs.append(f"<li>{link(s['url'], outlet + ', ' + date)}</li>")
    return f"""<section id="how-to-read">
<h2>How to read this page</h2>
<p>Every item carries one of five labels (<a href="/method/">Method and labels</a>):</p>
<ul class="legend">
<li>{badge("Proven")} shown by an official record.</li>
<li>{badge("Established")} reliably reported, for example that a witness testified or said something.</li>
<li>{badge("Alleged")} a claim made in testimony or reporting that is not proven.</li>
<li>{badge("Disputed")} contested by the person or body concerned.</li>
<li>{badge("Not established")} not confirmed by the available sources.</li>
</ul>
<ul>
{notes}
</ul>
<p>The commission's deadlines and the parallel work of Parliament's ad hoc committee are also tracked on the <a href="/oversight/">Oversight</a> page.</p>
</section>
<section id="sources">
<h2>Sources</h2>
<ul>
{chr(10).join(srcs)}
</ul>
</section>"""


def body(doc: dict) -> str:
    return "\n".join([hero(doc), ticker(doc), highlights(doc), witness_board(doc),
                      chains_section(doc), timeline_section(doc), about_section(doc), how_to_read(doc)])


CSS = """
.mc-hero{background:#0f1f3d;color:#fff;border-radius:10px;padding:1.2rem 1.4rem;margin:1rem 0 1.5rem}
.mc-hero a{color:#cfe0ff}
.mc-kicker{text-transform:uppercase;letter-spacing:.06em;font-size:.8rem;opacity:.85;margin:.2rem 0}
.mc-hero h1{font-size:2.2rem;margin:.2rem 0 .6rem}
.chip{display:inline-block;border-radius:999px;padding:.15rem .7rem;font-weight:600;font-size:.9rem;background:#fff;color:#0f1f3d}
.chip-in_session{background:#d7263d;color:#fff}
.chip-report{background:#ffd166;color:#1b1b1b}
.chip-closed{background:#eee;color:#333;font-size:.75rem}
.counts{list-style:none;padding:0;display:flex;gap:1rem;flex-wrap:wrap;margin:.8rem 0 .2rem}
.count{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.25);border-radius:8px;padding:.5rem .9rem;min-width:12rem}
.count-n{font-size:2rem;font-weight:700}
.count-l{display:block;font-size:.85rem;opacity:.9}
.mc-asof{font-size:.8rem;opacity:.8;margin:.2rem 0}
.mc-stats{list-style:none;padding:0;display:flex;gap:1.2rem;flex-wrap:wrap;margin:.6rem 0 0}
.mc-stats strong{font-size:1.3rem;display:block}
.mc-stats-src{font-size:.8rem;opacity:.85}
.mc-jump{margin-top:.6rem;display:flex;gap:.8rem;flex-wrap:wrap;font-size:.9rem}
.lbl{display:inline-block;border-radius:4px;padding:0 .4rem;font-size:.78rem;font-weight:600;border:1px solid transparent}
.lbl-proven{background:#e3f4e8;color:#1b6b3a;border-color:#1b6b3a}
.lbl-established{background:#e6eef9;color:#1d4e89;border-color:#1d4e89}
.lbl-alleged{background:#fff4d6;color:#7a4f00;border-color:#c98a00}
.lbl-disputed{background:#fbe6e6;color:#8a1c1c;border-color:#8a1c1c}
.lbl-notest{background:#eee;color:#444;border-color:#999}
.live-dot{display:inline-block;width:.7rem;height:.7rem;border-radius:50%;background:#d7263d;margin-right:.3rem}
.thread{list-style:none;padding:0 0 0 1.2rem;border-left:3px solid #d7263d;margin:1rem 0}
.thread .tick{position:relative;background:#fff;border:1px solid #ddd;border-radius:8px;padding:.6rem .8rem;margin:.6rem 0}
.thread .tick::before{content:"";position:absolute;left:-1.65rem;top:.9rem;width:.7rem;height:.7rem;border-radius:50%;background:#d7263d;border:2px solid #fff}
.stamp{font-size:.8rem;color:#555}
.hl p{margin:.25rem 0}
.meta{font-size:.85rem}
.bomb-flag{display:inline-block;background:#d7263d;color:#fff;border-radius:4px;padding:0 .4rem;font-size:.75rem;font-weight:700;text-transform:uppercase;letter-spacing:.04em}
.reel{list-style:none;padding:0;border-left:3px solid #0f1f3d;margin-left:.5rem}
.day{position:relative;padding:.2rem 0 1rem 1.4rem}
.day::before{content:"";position:absolute;left:-.55rem;top:.7rem;width:.8rem;height:.8rem;border-radius:50%;background:#0f1f3d}
.day h3{margin:.2rem 0}
.day-no{background:#0f1f3d;color:#fff;border-radius:4px;padding:0 .4rem;font-size:.85rem}
.day-wit{font-size:.9rem;color:#444;margin:.2rem 0}
.hls{list-style:none;padding:0}
.hls .hl{border:1px solid #ddd;border-radius:8px;padding:.5rem .8rem;margin:.5rem 0;background:#fafafa}
.hls .hl.bombshell{border:2px solid #d7263d;background:#fff7f7;position:relative}
.board{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(17rem,1fr));gap:.8rem}
.witness{border:1px solid #ccd;border-top:4px solid #0f1f3d;border-radius:8px;padding:.6rem .8rem}
.witness h3{margin:.1rem 0}
.witness .role,.witness .days{font-size:.88rem;color:#444;margin:.15rem 0}
.witness ul{padding-left:1.1rem}
.diagram{margin:1rem 0;overflow-x:auto}
.diagram svg{max-width:100%;height:auto}
.diagram svg.chain-svg{width:46rem}
.diagram svg.timeline-svg{width:100%;min-width:44rem}
.diagram figcaption{font-size:.85rem;color:#555}
.mermaid-src{background:#f5f5f5;padding:.6rem;overflow-x:auto;font-size:.85rem}
.scroll{overflow-x:auto}
@media (prefers-reduced-motion: no-preference){
.hls .hl.bombshell{animation:bomb-drop .9s cubic-bezier(.2,.8,.3,1.2) both}
.hls .hl.bombshell::after{content:"";position:absolute;inset:-2px;border-radius:8px;border:3px solid #d7263d;pointer-events:none;animation:bomb-ring 1.4s ease-out .3s both}
.live-dot{animation:live-pulse 1.6s ease-in-out infinite}
}
@supports (animation-timeline: view()){
@media (prefers-reduced-motion: no-preference){
.hls .hl.bombshell{animation-timeline:view();animation-range:entry 0% entry 60%}
.hls .hl.bombshell::after{animation-timeline:view();animation-range:entry 10% entry 90%}
}
}
@keyframes bomb-drop{0%{opacity:0;transform:translateY(-28px) scale(.96)}70%{opacity:1;transform:translateY(4px) scale(1.01)}100%{opacity:1;transform:none}}
@keyframes bomb-ring{0%{opacity:.9;transform:scale(1)}100%{opacity:0;transform:scale(1.06)}}
@keyframes live-pulse{0%,100%{box-shadow:0 0 0 0 rgba(215,38,61,.6)}50%{box-shadow:0 0 0 6px rgba(215,38,61,0)}}
@media (prefers-reduced-motion: reduce){
.hls .hl.bombshell,.hls .hl.bombshell::after,.live-dot{animation:none}
}
"""
