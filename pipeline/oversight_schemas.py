"""Allowlisted schemas for the U6-U8 data files.

Each validator returns a list of failures; an empty list means valid. Validators
fail closed on missing or empty lists, unexpected fields and wrong types.
Cross-file checks confirm that station keys in the performance table exist in
the station master list. Source links used by timeline and leadership entries
must be listed in the dataset's own sources list.
"""
import re

from data_schemas import LABELS, DATE_RE, _fields, _is_int, _list, _meta
from station_keys import KEY_RE, PROVINCE_CODES

LINK_TEXT_RE = re.compile(r"^[^,]+, (\d{4}-\d{2}-\d{2}|undated)$")
EVENT_DATE_RE = re.compile(r"^\d{4}-\d{2}(-\d{2})?$")
BODIES = {"Background", "Madlanga Commission", "Parliament ad hoc committee"}


def _sources_ok(doc, name, f):
    _meta(doc, tuple(doc.keys()) if isinstance(doc, dict) else (), (), f, name)
    urls = set()
    for s in doc.get("sources") or []:
        if isinstance(s, dict) and isinstance(s.get("url"), str):
            urls.add(s["url"])
    if doc.get("label") not in LABELS:
        f.append(f"{name}: label must be one of the five fact labels")
    if not (isinstance(doc.get("refreshed"), str) and DATE_RE.match(doc.get("refreshed", ""))):
        f.append(f"{name}: refreshed must be a date")
    return urls


def _links(links, known, where, f):
    if not isinstance(links, list) or not links:
        f.append(f"{where}: sources must be a non-empty list (source links are never dropped)")
        return
    for i, s in enumerate(links):
        w = f"{where}.sources[{i}]"
        if not _fields(s, ("link_text", "url"), (), w, f):
            continue
        if not isinstance(s["link_text"], str) or not LINK_TEXT_RE.match(s["link_text"]):
            f.append(f"{w}: link text must be '<outlet>, <YYYY-MM-DD>'")
        if s["url"] not in known:
            f.append(f"{w}: url is not in the dataset sources list")


def _strings(doc, key, name, f):
    v = doc.get(key)
    if not isinstance(v, list) or not v or not all(isinstance(x, str) and x.strip() for x in v):
        f.append(f"{name}: '{key}' must be a non-empty list of strings")


# ---------------------------------------------------------------- U6
PERF_TOP = ("dataset", "title", "label", "sources", "period", "murders", "top_stations",
            "detection_and_targets_2025_26", "minister_speech_discrepancy", "notes", "reconciliation")
PROV_FIELDS = ("province", "province_code", "murders_q2_2026_27", "murders_q2_2025_26", "change",
               "station_rows_sum_q2_2026_27", "station_rows_sum_q2_2025_26")
TOP_FIELDS = ("rank", "station_key", "station", "district", "province", "province_code",
              "crimewatch_profile_path", "murders_q2_2026_27", "murders_q2_2025_26")
DET_FIELDS = ("label", "source_url", "murder_detection_rate_percent", "murder_detection_rate_detail",
              "murder_detection_rate_target_percent", "murder_detection_rate_status",
              "contact_crime_detection_rate_percent", "contact_crime_detection_rate_target_percent",
              "targets_achieved_percent", "targets_achieved_by_programme_percent", "budget_spent_percent",
              "budget_rand_billion", "detectives_placed", "detectives_placement_target",
              "annual_murders_2024_25", "annual_murders_2025_26", "annual_murder_change_percent")
DISC_FIELDS = ("label", "saps_table_change", "speech_quote", "speech_url", "speech_published", "note")


def validate_performance(doc, stations_doc=None) -> list:
    name = "performance.json"
    f = []
    if not _meta(doc, PERF_TOP, (), f, name):
        return f
    m = doc["murders"]
    if _fields(m, ("label", "national", "provinces", "station_rows_total_q2_2026_27", "station_rows_vs_province_rows"), (), f"{name}.murders", f):
        nat = m["national"]
        if _fields(nat, ("murders_q2_2026_27", "murders_q2_2025_26", "change", "change_percent"), (), f"{name}.murders.national", f):
            if all(_is_int(nat[k]) for k in ("murders_q2_2026_27", "murders_q2_2025_26", "change")):
                if nat["murders_q2_2026_27"] - nat["murders_q2_2025_26"] != nat["change"]:
                    f.append(f"{name}: national change does not equal the difference of the two quarters")
            else:
                f.append(f"{name}: national murder counts must be integers")
        provs = m["provinces"]
        if not isinstance(provs, list) or not provs:
            f.append(f"{name}: murders.provinces is empty (fails closed)")
        else:
            seen = set()
            tot = [0, 0]
            st_tot = 0
            for i, p in enumerate(provs):
                w = f"{name}.murders.provinces[{i}]"
                if not _fields(p, PROV_FIELDS, (), w, f):
                    continue
                if PROVINCE_CODES.get(p["province"], "").upper() != p["province_code"]:
                    f.append(f"{w}: province and province_code do not match")
                seen.add(p["province"])
                nums = [p[k] for k in PROV_FIELDS[2:]]
                if not all(_is_int(x) for x in nums):
                    f.append(f"{w}: counts must be integers")
                    continue
                if p["murders_q2_2026_27"] - p["murders_q2_2025_26"] != p["change"]:
                    f.append(f"{w}: change does not equal the difference of the two quarters")
                tot[0] += p["murders_q2_2026_27"]
                tot[1] += p["murders_q2_2025_26"]
                st_tot += p["station_rows_sum_q2_2026_27"]
            if seen != set(PROVINCE_CODES):
                f.append(f"{name}: province rows must cover the nine provinces exactly once")
            if isinstance(nat, dict) and _is_int(nat.get("murders_q2_2026_27")) and tot[0] != nat["murders_q2_2026_27"]:
                f.append(f"{name}: province murders do not sum to the national Q2 2026/27 total")
            if isinstance(nat, dict) and _is_int(nat.get("murders_q2_2025_26")) and tot[1] != nat["murders_q2_2025_26"]:
                f.append(f"{name}: province murders do not sum to the national Q2 2025/26 total")
            if st_tot != m.get("station_rows_total_q2_2026_27"):
                f.append(f"{name}: station-row sums by province do not add up to station_rows_total")
            if isinstance(nat, dict) and m.get("station_rows_total_q2_2026_27") != nat.get("murders_q2_2026_27"):
                f.append(f"{name}: station rows do not sum to the national total")
    top = _list(doc, "top_stations", name, f)
    if top is not None:
        if len(top) != 30:
            f.append(f"{name}: top_stations must have 30 rows")
        keys = set()
        if isinstance(stations_doc, dict):
            keys = {s.get("station_key") for s in stations_doc.get("stations", []) if isinstance(s, dict)}
        prev = None
        for i, t in enumerate(top):
            w = f"{name}.top_stations[{i}]"
            if not _fields(t, TOP_FIELDS, (), w, f):
                continue
            if t["rank"] != i + 1:
                f.append(f"{w}: rank must be {i + 1}")
            k = t["station_key"]
            if not isinstance(k, str) or not KEY_RE.match(k):
                f.append(f"{w}: station_key missing or badly formed")
            elif stations_doc is not None and k not in keys:
                f.append(f"{w}: station_key not in stations.json")
            if t["crimewatch_profile_path"] != f"/stations/?station={k}":
                f.append(f"{w}: crimewatch_profile_path does not match station_key")
            if PROVINCE_CODES.get(t["province"], "").upper() != t["province_code"]:
                f.append(f"{w}: province and province_code do not match")
            if not _is_int(t["murders_q2_2026_27"]):
                f.append(f"{w}: murders must be an integer")
            elif prev is not None and t["murders_q2_2026_27"] > prev:
                f.append(f"{w}: top stations not in descending order")
            else:
                prev = t["murders_q2_2026_27"]
        if len({t.get("station_key") for t in top if isinstance(t, dict)}) != len(top):
            f.append(f"{name}: duplicate station in top_stations")
    d = doc["detection_and_targets_2025_26"]
    if _fields(d, DET_FIELDS, (), f"{name}.detection_and_targets_2025_26", f):
        if d["label"] not in LABELS:
            f.append(f"{name}: detection label invalid")
        if not isinstance(d["targets_achieved_by_programme_percent"], dict) or len(d["targets_achieved_by_programme_percent"]) != 5:
            f.append(f"{name}: targets by programme must list five programmes")
    disc = doc["minister_speech_discrepancy"]
    if _fields(disc, DISC_FIELDS, (), f"{name}.minister_speech_discrepancy", f):
        if disc["label"] != "Disputed":
            f.append(f"{name}: the speech discrepancy must be labelled Disputed")
        nat = doc["murders"].get("national", {}) if isinstance(doc["murders"], dict) else {}
        if disc["saps_table_change"] != nat.get("change"):
            f.append(f"{name}: discrepancy note's SAPS table change differs from the national change")
    rec = doc["reconciliation"]
    if isinstance(rec, dict) and rec.get("problems"):
        f.append(f"{name}: builder recorded reconciliation problems")
    _strings(doc, "notes", name, f)
    return f


# ---------------------------------------------------------------- U7
OVS_TOP = ("dataset", "title", "label", "refreshed", "sources", "deadlines", "events", "notes")


def validate_oversight(doc) -> list:
    name = "oversight_timeline.json"
    f = []
    if not _fields(doc, OVS_TOP, (), name, f):
        return f
    known = _sources_ok(doc, name, f)
    dls = _list(doc, "deadlines", name, f)
    for i, d in enumerate(dls or []):
        w = f"{name}.deadlines[{i}]"
        if not _fields(d, ("body", "deadline", "what", "status_as_of_refresh", "label", "source_urls"), (), w, f):
            continue
        if not (isinstance(d["deadline"], str) and DATE_RE.match(d["deadline"])):
            f.append(f"{w}: deadline must be a date")
        if d["label"] not in LABELS:
            f.append(f"{w}: label invalid")
        if not isinstance(d["source_urls"], list) or not d["source_urls"]:
            f.append(f"{w}: source_urls must be a non-empty list")
        else:
            for u in d["source_urls"]:
                if u not in known:
                    f.append(f"{w}: source url is not in the dataset sources list")
    evs = _list(doc, "events", name, f)
    last = None
    for i, e in enumerate(evs or []):
        w = f"{name}.events[{i}]"
        if not _fields(e, ("event_date", "date_note", "body", "event", "label", "responses", "sources"), (), w, f):
            continue
        if not (isinstance(e["event_date"], str) and DATE_RE.match(e["event_date"])):
            f.append(f"{w}: event_date must be a date")
        elif last is not None and e["event_date"] < last:
            f.append(f"{w}: events not in date order")
        else:
            last = e["event_date"]
        if e["body"] not in BODIES:
            f.append(f"{w}: body not recognised")
        if e["label"] not in LABELS:
            f.append(f"{w}: label invalid")
        if not isinstance(e["event"], str) or not e["event"].strip():
            f.append(f"{w}: event text missing")
        if not isinstance(e["responses"], list) or not all(isinstance(x, str) for x in e["responses"]):
            f.append(f"{w}: responses must be a list of strings")
        _links(e["sources"], known, w, f)
    _strings(doc, "notes", name, f)
    return f


# ---------------------------------------------------------------- U8
LEAD_TOP = ("dataset", "title", "label", "refreshed", "sources", "people", "notes")


def validate_leadership(doc) -> list:
    name = "leadership.json"
    f = []
    if not _fields(doc, LEAD_TOP, (), name, f):
        return f
    known = _sources_ok(doc, name, f)
    ppl = _list(doc, "people", name, f)
    seen = set()
    for i, p in enumerate(ppl or []):
        w = f"{name}.people[{i}]"
        if not _fields(p, ("person", "role", "status", "status_short", "label", "events", "sources"), (), w, f):
            continue
        for k in ("person", "role", "status", "status_short"):
            if not isinstance(p[k], str) or not p[k].strip():
                f.append(f"{w}: {k} missing")
        if p["person"] in seen:
            f.append(f"{w}: duplicate person")
        seen.add(p["person"])
        if p["label"] not in LABELS:
            f.append(f"{w}: label invalid")
        if not isinstance(p["events"], list) or not p["events"]:
            f.append(f"{w}: events must be a non-empty list")
        else:
            for j, ev in enumerate(p["events"]):
                ew = f"{w}.events[{j}]"
                if _fields(ev, ("date", "what"), (), ew, f):
                    if not (isinstance(ev["date"], str) and EVENT_DATE_RE.match(ev["date"])):
                        f.append(f"{ew}: date must be YYYY-MM-DD or YYYY-MM")
        _links(p["sources"], known, w, f)
    _strings(doc, "notes", name, f)
    return f
