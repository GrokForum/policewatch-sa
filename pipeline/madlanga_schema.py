"""Allowlisted fail-closed schema for data/madlanga.json (Madlanga Commission section).

The Madlanga Commission section: commission basics, status and dates, milestones,
a session log of sitting days with sourced highlights (a flagged subset are
"bombshells"), a witness board and reporting chains for the diagrams.

Appending a sitting day means adding one object to "sessions"; the build sorts
sessions newest first and picks up new bombshells, witnesses and chain edges
without code changes. Any unknown field, bad label, missing source or dangling
reference fails the gate.
"""
import datetime as dt
import hashlib
import json
import re

from data_schemas import DATE_RE, LABELS, _fields

NAME = "madlanga.json"
LINK_TEXT_RE = re.compile(r"^[^,]+, (\d{4}-\d{2}-\d{2}|undated)$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{0,60}$")
NODE_RE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")

TOP = ("dataset", "title", "label", "refreshed", "sources", "commission", "milestones",
       "sessions", "witnesses", "chains", "notes", "totals")
TOP_OPTIONAL = ("source_exceptions",)
TOTALS = ("sitting_days", "witnesses", "as_of", "sources")
EXCEPTION = ("url", "result", "reason", "recorded")
EXCEPTION_RESULTS = ("403", "timeout")
BASES = ("testimony", "record")
ABOVE_ALLEGED = ("Proven", "Established")
COMMISSION = ("name", "short_name", "appointed_by", "announced", "established", "proclamation",
              "venue", "chair", "commissioners", "chief_evidence_leader", "origin",
              "terms_of_reference", "phases", "reports", "status", "sources")
PERSON = ("name", "role")
ORIGIN = ("text", "label", "sources")
REPORT = ("name", "date", "text", "label", "sources")
STATUS = ("state", "as_of", "next_sitting", "next_sitting_note", "report_due", "report_due_note",
          "summary", "label", "sources")
STATES = ("in_session", "adjourned", "concluded")
MILESTONE = ("date", "title", "text", "kind", "label", "sources")
KINDS = ("appointment", "hearings", "interim_report", "extension", "final_report", "other")
SESSION = ("id", "day", "date", "witnesses", "summary", "in_camera", "highlights")
HIGHLIGHT = ("id", "text", "label", "bombshell", "sources", "basis", "source_note")
HIGHLIGHT_OPTIONAL = ("finding",)
WITNESS = ("id", "name", "role", "days", "claims", "response")
CLAIM = ("text", "label", "sources", "basis", "source_note")
CLAIM_OPTIONAL = ("finding",)
CHAIN = ("id", "title", "description", "nodes", "edges")
NODE = ("id", "label", "kind")
NODE_KINDS = ("person", "body", "allegation")
EDGE = ("from", "to", "text", "label", "sources")


def _date(v) -> bool:
    if not (isinstance(v, str) and DATE_RE.match(v)):
        return False
    try:
        dt.date.fromisoformat(v)
    except ValueError:
        return False
    return True


def _str(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


from urllib.parse import urlparse

# Official-record domains (CAB-controlled; changing them is a normal change).
OFFICIAL_RECORD_DOMAINS = ("gov.za", "parliament.gov.za", "criminaljusticecommission.org.za",
                           "judiciary.org.za", "saflii.org")
DATED_LINK_RE = re.compile(r", \d{4}-\d{2}-\d{2}$")
FACT_WORDING_RE = re.compile(
    r"\b(?:confirm(?:s|ed|ing)?|established fact|proved|proven|it is a fact|was found to|were found to)\b", re.I)
QUOTE_RE = re.compile(r"[\"“‘][^\"“”‘’]+[\"”’]|(?<![A-Za-z])'[^']+'(?![A-Za-z])")
ATTRIBUTION_RE = re.compile(r"\b(?:said|says|testified|told|stated|quoted|testimony|evidence)\b", re.I)
LOWER_ALLEGED = ("Alleged", "Disputed")


def is_official_record(url) -> bool:
    if not isinstance(url, str) or not url.startswith("https://"):
        return False
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in OFFICIAL_RECORD_DOMAINS)


def finding_ok(fd, w, f, links) -> bool:
    """A finding cites a court or official finding by source URL and date."""
    if not _fields(fd, ("sources",), (), f"{w}.finding", f):
        return False
    links(fd, f"{w}.finding")
    srcs = fd.get("sources")
    if not isinstance(srcs, list) or not srcs:
        f.append(f"{w}.finding: a finding must cite a source URL and date")
        return False
    ok = True
    for s in srcs:
        if not isinstance(s, dict):
            ok = False
            continue
        if not is_official_record(s.get("url")):
            f.append(f"{w}.finding: a finding must cite a court or official record")
            ok = False
        if not (isinstance(s.get("link_text"), str) and DATED_LINK_RE.search(s["link_text"])):
            f.append(f"{w}.finding: a finding must carry the date of the finding")
            ok = False
    return ok


def unquoted_fact_wording(text: str) -> bool:
    """Fact-asserting wording outside a direct quote attributed to testimony."""
    if not isinstance(text, str):
        return False
    spans = [(m.start(), m.end()) for m in QUOTE_RE.finditer(text)]
    attributed = bool(ATTRIBUTION_RE.search(QUOTE_RE.sub(" ", text)))
    for m in FACT_WORDING_RE.finditer(text):
        inside = any(a < m.start() and m.end() <= b for a, b in spans)
        if inside and attributed:
            continue
        return True
    return False


# Record-based highlights already on the page when the stricter label rules were
# added. They describe procedural events recorded by the hearing archive, which is
# not an official-record domain. An item is exempt only while its content is
# byte-for-byte the reviewed content (SHA-256 of its canonical JSON). Any edit,
# and every new item, must meet the current rules.
LEGACY_RECORD_HASHES = frozenset({
    "7b3df0b12ef7a59b8576f93ab68d80036ea72852c907f633c1df68bf188942c2",
    "b2608234466001660c47a364e7114a8b76dbb3ad056327224c53eb7490afcb95",
    "9fff521be7a1e74cdd338af20dfc091964ff1d7fb98c74d1f030ae8e8b52eaa9",
    "d23d0bae4d413e11d26fe6cea54c14bfd819fa855ff5105ac27cac39e5efac73",
    "2e23da394e930988da10bc6d984a65dc53d1b546fbd0f286322d89abcfaa02a4",
    "58111833f8eae5a1935ff654bf8ed850920980ae8db70bff85dff191dfe75cdc",
    "4c77ba1169ac0e999bc4bb8001462a1c759811c0a087971c0f252154934253ed",
    "25385a1b40f07a775b02ef43b9bda9128cc8227a94d8057fb7823705d4969937",
    "201773d3e28e56a8ccdef239cb713292d176b8350aac095f855d2665e9fab04a",
    "579167318c13574466b6eb2d589f531e75f2ab48f5226d97f94c6027cb13b70d",
    "1ef6bc3d4f5e6fa966916d3fbdfcdf21c66541b53b6b1d9b8b3f38e67fb24fa4",
    "21cf4b28b70c790c138753359f044c62cfa44101285cd6dceb107faba7b0fe23",
    "41732b3813e8d8321e7b8f588bfca566f1ebeb6452eee80ecb4cc25c75b2ff75",
    "0eb398c04f3aa4b94f265019ebfc195295c3016841bbf2e79faccdabb3b6f5c8",
})


def is_legacy_record(obj) -> bool:
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest() in LEGACY_RECORD_HASHES


def basis_ok(obj, w, f, links):
    """Labels above Alleged need a cited court or official finding; basis 'record' needs an
    official record or a finding; Alleged and Disputed prose must not assert the claim as fact."""
    basis = obj.get("basis")
    label = obj.get("label")
    if basis not in BASES:
        f.append(f"{w}: basis must be one of {list(BASES)}")
    if not _str(obj.get("source_note")):
        f.append(f"{w}: source_note must be a non-empty excerpt or note from the cited source")
    legacy = is_legacy_record(obj)
    has_finding = False
    if "finding" in obj:
        has_finding = finding_ok(obj["finding"], w, f, links)
        if label not in ABOVE_ALLEGED:
            f.append(f"{w}: finding is only used for an item labelled Proven or Established")
    if label in ABOVE_ALLEGED and "finding" not in obj and not legacy:
        f.append(f"{w}: {label} needs a cited court or official finding with source URL and date")
    if basis == "record" and not legacy:
        srcs = obj.get("sources") if isinstance(obj.get("sources"), list) else []
        official = any(isinstance(s, dict) and is_official_record(s.get("url")) for s in srcs)
        if not (official or has_finding):
            f.append(f"{w}: basis 'record' needs an official-record source or a cited finding")
    if label in LOWER_ALLEGED:
        for k in ("text", "source_note"):
            if unquoted_fact_wording(obj.get(k)):
                f.append(f"{w}: {k} states an {label} claim as fact")


# Reporting links, milestones, status and report entries already on the page when the
# stricter label rules were added, labelled Established from the hearing archive or news.
# Exempt only while unchanged (content hash), as for the legacy record highlights.
LEGACY_RECORD_ITEM_HASHES = frozenset({
    "03ce037e93f6b26efc832432d84034246bcf3b3819971405569d76bba1dffc6a",
    "90df2f7c638bf30fc8e6de3772e5c09777396601867b3fdca1365f7af1e9297c",
    "67a4ddaa7803a82f2f076556aa85fb444817d1cc3e3b85c72aa7362947f17d91",
})


def record_item_ok(obj, w, f):
    """Items without a basis field (status, milestones, reports, origin, reporting links):
    Proven or Established needs an official-record source; Alleged or Disputed prose must
    not state the claim as fact."""
    if not isinstance(obj, dict):
        return
    label = obj.get("label")
    if label in ABOVE_ALLEGED:
        srcs = obj.get("sources") if isinstance(obj.get("sources"), list) else []
        official = any(isinstance(s, dict) and is_official_record(s.get("url")) for s in srcs)
        blob = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
        if not official and hashlib.sha256(blob).hexdigest() not in LEGACY_RECORD_ITEM_HASHES:
            f.append(f"{w}: {label} needs a court or official-record source")
    if label in LOWER_ALLEGED:
        for k in ("text", "summary", "title", "next_sitting_note", "report_due_note"):
            if unquoted_fact_wording(obj.get(k)):
                f.append(f"{w}: {k} states an {label} claim as fact")


def validate_madlanga(doc) -> list:
    f = []
    if not _fields(doc, TOP, TOP_OPTIONAL, NAME, f):
        return f
    if doc["dataset"] != "madlanga":
        f.append(f"{NAME}: dataset must be 'madlanga'")
    if doc["label"] not in LABELS:
        f.append(f"{NAME}: label must be one of the five fact labels")
    if not _date(doc["refreshed"]):
        f.append(f"{NAME}: refreshed must be a valid YYYY-MM-DD date")
    known = set()
    srcs = doc["sources"]
    if not isinstance(srcs, list) or not srcs:
        f.append(f"{NAME}: sources must be a non-empty list")
        srcs = []
    for i, s in enumerate(srcs):
        w = f"{NAME}.sources[{i}]"
        if not _fields(s, ("name", "url", "published"), (), w, f):
            continue
        if not (_str(s["name"]) and isinstance(s["url"], str) and s["url"].startswith("https://")):
            f.append(f"{w}: name must be text and url must be https")
        if not (s["published"] is None or _date(s["published"])):
            f.append(f"{w}: published must be a date or null")
        if s["url"] in known:
            f.append(f"{w}: duplicate source url")
        known.add(s["url"])

    def label_ok(obj, w):
        if obj.get("label") not in LABELS:
            f.append(f"{w}: label must be one of the five fact labels")

    def links(obj, w):
        ls = obj.get("sources")
        if not isinstance(ls, list) or not ls:
            f.append(f"{w}: sources must be a non-empty list (source links are never dropped)")
            return
        for i, s in enumerate(ls):
            sw = f"{w}.sources[{i}]"
            if not _fields(s, ("link_text", "url"), (), sw, f):
                continue
            if not (isinstance(s["link_text"], str) and LINK_TEXT_RE.match(s["link_text"])):
                f.append(f"{sw}: link text must be '<outlet>, <YYYY-MM-DD>'")
            if s["url"] not in known:
                f.append(f"{sw}: url is not in the dataset sources list")

    def text_item(obj, fields, w):
        for k in fields:
            if not _str(obj.get(k)):
                f.append(f"{w}: {k} must be non-empty text")

    # commission
    c = doc["commission"]
    if _fields(c, COMMISSION, (), f"{NAME}.commission", f):
        text_item(c, ("name", "short_name", "appointed_by", "proclamation", "venue", "chief_evidence_leader"), f"{NAME}.commission")
        for k in ("announced", "established"):
            if not _date(c[k]):
                f.append(f"{NAME}.commission: {k} must be a date")
        if _fields(c["chair"], PERSON, (), f"{NAME}.commission.chair", f):
            text_item(c["chair"], PERSON, f"{NAME}.commission.chair")
        if not isinstance(c["commissioners"], list) or not c["commissioners"]:
            f.append(f"{NAME}.commission: commissioners must be a non-empty list")
        else:
            for i, p in enumerate(c["commissioners"]):
                if _fields(p, PERSON, (), f"{NAME}.commission.commissioners[{i}]", f):
                    text_item(p, PERSON, f"{NAME}.commission.commissioners[{i}]")
        links(c, f"{NAME}.commission")
        o = c["origin"]
        if _fields(o, ORIGIN, (), f"{NAME}.commission.origin", f):
            text_item(o, ("text",), f"{NAME}.commission.origin")
            label_ok(o, f"{NAME}.commission.origin")
            record_item_ok(o, f"{NAME}.commission.origin", f)
            links(o, f"{NAME}.commission.origin")
        tor = c["terms_of_reference"]
        if not isinstance(tor, list) or not tor or not all(_str(x) for x in tor):
            f.append(f"{NAME}.commission: terms_of_reference must be a non-empty list of text")
        ph = c["phases"]
        if not isinstance(ph, list) or not ph:
            f.append(f"{NAME}.commission: phases must be a non-empty list")
        else:
            for i, p in enumerate(ph):
                w = f"{NAME}.commission.phases[{i}]"
                if _fields(p, ("name", "text", "sources"), (), w, f):
                    text_item(p, ("name", "text"), w)
                    links(p, w)
        if not isinstance(c["reports"], list) or not c["reports"]:
            f.append(f"{NAME}.commission: reports must be a non-empty list")
        else:
            for i, r in enumerate(c["reports"]):
                w = f"{NAME}.commission.reports[{i}]"
                if _fields(r, REPORT, (), w, f):
                    text_item(r, ("name", "text"), w)
                    if not _date(r["date"]):
                        f.append(f"{w}: date must be a date")
                    label_ok(r, w)
                    record_item_ok(r, w, f)
                    links(r, w)
        s = c["status"]
        if _fields(s, STATUS, (), f"{NAME}.commission.status", f):
            w = f"{NAME}.commission.status"
            if s["state"] not in STATES:
                f.append(f"{w}: state must be one of {list(STATES)}")
            for k in ("as_of", "report_due"):
                if not _date(s[k]):
                    f.append(f"{w}: {k} must be a date")
            if not (s["next_sitting"] is None or _date(s["next_sitting"])):
                f.append(f"{w}: next_sitting must be a date or null")
            if s["state"] == "adjourned" and s["next_sitting"] is None:
                f.append(f"{w}: an adjourned commission needs next_sitting")
            text_item(s, ("next_sitting_note", "report_due_note", "summary"), w)
            label_ok(s, w)
            record_item_ok(s, w, f)
            links(s, w)

    # milestones
    ms = doc["milestones"]
    if not isinstance(ms, list) or not ms:
        f.append(f"{NAME}: milestones must be a non-empty list")
        ms = []
    for i, m in enumerate(ms):
        w = f"{NAME}.milestones[{i}]"
        if not _fields(m, MILESTONE, (), w, f):
            continue
        text_item(m, ("title", "text"), w)
        if not _date(m["date"]):
            f.append(f"{w}: date must be a date")
        if m["kind"] not in KINDS:
            f.append(f"{w}: kind must be one of {list(KINDS)}")
        label_ok(m, w)
        record_item_ok(m, w, f)
        links(m, w)

    # sessions
    sessions = doc["sessions"]
    highlight_ids = set()
    days_seen = set()
    dates_seen = set()
    if not isinstance(sessions, list) or not sessions:
        f.append(f"{NAME}: sessions must be a non-empty list")
        sessions = []
    for i, s in enumerate(sessions):
        w = f"{NAME}.sessions[{i}]"
        if not _fields(s, SESSION, (), w, f):
            continue
        if not (isinstance(s["id"], str) and ID_RE.match(s["id"])):
            f.append(f"{w}: id must be a lowercase slug")
        day = s["day"]
        if not (isinstance(day, int) and not isinstance(day, bool) and day > 0):
            f.append(f"{w}: day must be a positive integer")
        elif day in days_seen:
            f.append(f"{w}: duplicate day {day}")
        else:
            days_seen.add(day)
        if _date(s["date"]):
            if s["date"] in dates_seen:
                f.append(f"{w}: duplicate date {s['date']} (a sitting date already has a day)")
            dates_seen.add(s["date"])
        if s["id"] != f"day-{day}":
            f.append(f"{w}: id must be 'day-<day>'")
        if not _date(s["date"]):
            f.append(f"{w}: date must be a date")
        if not isinstance(s["in_camera"], bool):
            f.append(f"{w}: in_camera must be true or false")
        text_item(s, ("summary",), w)
        ws = s["witnesses"]
        if not isinstance(ws, list) or not ws:
            f.append(f"{w}: witnesses must be a non-empty list")
        else:
            for j, p in enumerate(ws):
                if _fields(p, PERSON, (), f"{w}.witnesses[{j}]", f):
                    text_item(p, PERSON, f"{w}.witnesses[{j}]")
        hs = s["highlights"]
        if not isinstance(hs, list) or not (1 <= len(hs) <= 5):
            f.append(f"{w}: highlights must be a list of 1 to 5 items")
            continue
        for j, h in enumerate(hs):
            hw = f"{w}.highlights[{j}]"
            if not _fields(h, HIGHLIGHT, HIGHLIGHT_OPTIONAL, hw, f):
                continue
            hid = h["id"]
            if not (isinstance(hid, str) and ID_RE.match(hid)):
                f.append(f"{hw}: id must be a lowercase slug")
            elif hid in highlight_ids:
                f.append(f"{hw}: duplicate highlight id {hid}")
            else:
                highlight_ids.add(hid)
            if isinstance(hid, str) and not hid.startswith(f"d{day}-"):
                f.append(f"{hw}: id must start with 'd{day}-'")
            text_item(h, ("text",), hw)
            label_ok(h, hw)
            if not isinstance(h["bombshell"], bool):
                f.append(f"{hw}: bombshell must be true or false")
            links(h, hw)
            basis_ok(h, hw, f, links)

    # witnesses
    wit = doc["witnesses"]
    wids = set()
    if not isinstance(wit, list) or not wit:
        f.append(f"{NAME}: witnesses must be a non-empty list")
        wit = []
    for i, x in enumerate(wit):
        w = f"{NAME}.witnesses[{i}]"
        if not _fields(x, WITNESS, (), w, f):
            continue
        if not (isinstance(x["id"], str) and ID_RE.match(x["id"])) or x["id"] in wids:
            f.append(f"{w}: id must be a unique lowercase slug")
        wids.add(x["id"])
        text_item(x, ("name", "role"), w)
        if not (x["response"] is None or _str(x["response"])):
            f.append(f"{w}: response must be text or null")
        ds = x["days"]
        if not isinstance(ds, list) or not ds or not all(isinstance(d, int) and not isinstance(d, bool) for d in ds):
            f.append(f"{w}: days must be a non-empty list of day numbers")
        else:
            for d in ds:
                if d not in days_seen:
                    f.append(f"{w}: day {d} is not in the session log")
        cs = x["claims"]
        if not isinstance(cs, list) or not cs:
            f.append(f"{w}: claims must be a non-empty list")
            continue
        for j, cl in enumerate(cs):
            cw = f"{w}.claims[{j}]"
            if _fields(cl, CLAIM, CLAIM_OPTIONAL, cw, f):
                text_item(cl, ("text",), cw)
                label_ok(cl, cw)
                links(cl, cw)
                basis_ok(cl, cw, f, links)
                continue

    # chains
    chains = doc["chains"]
    cids = set()
    if not isinstance(chains, list) or not chains:
        f.append(f"{NAME}: chains must be a non-empty list")
        chains = []
    for i, ch in enumerate(chains):
        w = f"{NAME}.chains[{i}]"
        if not _fields(ch, CHAIN, (), w, f):
            continue
        if not (isinstance(ch["id"], str) and ID_RE.match(ch["id"])) or ch["id"] in cids:
            f.append(f"{w}: id must be a unique lowercase slug")
        cids.add(ch["id"])
        text_item(ch, ("title", "description"), w)
        nids = set()
        if not isinstance(ch["nodes"], list) or len(ch["nodes"]) < 2:
            f.append(f"{w}: nodes must list at least two nodes")
        else:
            for j, n in enumerate(ch["nodes"]):
                nw = f"{w}.nodes[{j}]"
                if not _fields(n, NODE, (), nw, f):
                    continue
                if not (isinstance(n["id"], str) and NODE_RE.match(n["id"])) or n["id"] in nids:
                    f.append(f"{nw}: id must be a unique lowercase identifier")
                nids.add(n["id"])
                if not _str(n["label"]):
                    f.append(f"{nw}: label must be non-empty text")
                if n["kind"] not in NODE_KINDS:
                    f.append(f"{nw}: kind must be one of {list(NODE_KINDS)}")
        if not isinstance(ch["edges"], list) or not ch["edges"]:
            f.append(f"{w}: edges must be a non-empty list")
            continue
        for j, ed in enumerate(ch["edges"]):
            ew = f"{w}.edges[{j}]"
            if not _fields(ed, EDGE, (), ew, f):
                continue
            for k in ("from", "to"):
                if ed[k] not in nids:
                    f.append(f"{ew}: {k} is not a node in this chain")
            if not _str(ed["text"]):
                f.append(f"{ew}: text must be non-empty text")
            label_ok(ed, ew)
            record_item_ok(ed, ew, f)
            links(ed, ew)

    tot = doc["totals"]
    if _fields(tot, TOTALS, (), f"{NAME}.totals", f):
        for k in ("sitting_days", "witnesses"):
            if not (isinstance(tot[k], int) and not isinstance(tot[k], bool) and tot[k] > 0):
                f.append(f"{NAME}.totals: {k} must be a positive integer")
        if not _date(tot["as_of"]):
            f.append(f"{NAME}.totals: as_of must be a date")
        links(tot, f"{NAME}.totals")

    excs = doc.get("source_exceptions", [])
    if not isinstance(excs, list):
        f.append(f"{NAME}: source_exceptions must be a list")
    else:
        ex_urls = set()
        for i, x in enumerate(excs):
            w = f"{NAME}.source_exceptions[{i}]"
            if not _fields(x, EXCEPTION, (), w, f):
                continue
            if x["url"] not in known:
                f.append(f"{w}: url is not in the dataset sources list")
            if x["url"] in ex_urls:
                f.append(f"{w}: duplicate exception url")
            ex_urls.add(x["url"])
            if x["result"] not in EXCEPTION_RESULTS:
                f.append(f"{w}: result must be one of {list(EXCEPTION_RESULTS)}")
            if not _str(x["reason"]):
                f.append(f"{w}: reason must be non-empty text")
            if not _date(x["recorded"]):
                f.append(f"{w}: recorded must be a date")

    notes = doc["notes"]
    if not isinstance(notes, list) or not all(_str(x) for x in notes):
        f.append(f"{NAME}: notes must be a list of text")
    return f
