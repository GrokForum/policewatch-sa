"""Allowlisted fail-closed schemas for RFC-005 (Wave 3) datasets:
  - data/ipid_oversight.json
  - data/station_scorecard.json
  - data/politician_links.json
"""
import re

from data_schemas import DATE_RE, LABELS, _fields, _is_int, _list, _meta
from oversight_schemas import EVENT_DATE_RE, _links, _sources_ok, _strings
from station_keys import KEY_RE, PROVINCE_CODES

LINK_ID_RE = re.compile(r"^pw-link-\d{2,4}$")

# ---------------------------------------------------------------- IPID
IPID_TOP = (
    "dataset", "title", "label", "reporting_period", "signed_date", "sources",
    "intake_by_classification", "intake_by_province", "disciplinary_outcomes",
    "criminal_outcomes", "reconciliation", "notes",
)
IPID_CLASS_FIELDS = (
    "code", "statutory_section", "classification",
    "incidents_2024_25", "incidents_2025_26", "change_percent",
    "saps_2025_26", "mps_2025_26", "inmates_or_civilians_2025_26",
    "self_inflicted_2025_26", "natural_causes_2025_26",
)
IPID_PROV_FIELDS = ("province", "province_code", "incidents_2024_25", "incidents_2025_26", "change_percent")
IPID_DISC_FIELDS = (
    "saps_recommendations_total", "saps_recommendations_positive", "saps_recommendations_negative",
    "saps_negative_feedback", "disciplinary_convictions_total", "disciplinary_acquittals_total", "note",
)
IPID_FEEDBACK_FIELDS = (
    "disciplinary_initiated", "awaiting_feedback", "guilty", "not_guilty",
    "no_steps", "withdrawn", "resigned_from_service",
)
IPID_CRIM_FIELDS = (
    "npa_referrals_total", "npa_outcomes", "criminal_convictions_total", "criminal_acquittals_total", "note",
)
IPID_NPA_FIELDS = ("awaiting_response", "declined_to_prosecute", "mediation", "prosecute", "withdrawn")
IPID_REC_FIELDS = (
    "intake_2024_25_total", "intake_2025_26_total", "intake_change_percent",
    "intake_2025_26_saps", "intake_2025_26_mps", "intake_2025_26_inmates_or_civilians",
    "intake_2025_26_self_inflicted", "intake_2025_26_natural_causes",
)


def validate_ipid(doc) -> list:
    name = "ipid_oversight.json"
    f = []
    if not _meta(doc, IPID_TOP, (), f, name):
        return f
    if doc["dataset"] != "ipid_oversight":
        f.append(f"{name}: dataset must be 'ipid_oversight'")
    if doc["label"] not in LABELS:
        f.append(f"{name}: invalid label")
    if not isinstance(doc["reporting_period"], str) or not doc["reporting_period"].strip():
        f.append(f"{name}: reporting_period must be a non-empty string")
    if not isinstance(doc["signed_date"], str) or not DATE_RE.match(doc["signed_date"]):
        f.append(f"{name}: signed_date must be YYYY-MM-DD")
    _strings(doc, "notes", name, f)

    cls_rows = _list(doc, "intake_by_classification", f, name)
    seen_codes = set()
    sum_24 = sum_25 = sum_saps = sum_mps = sum_inm = sum_self = sum_nat = 0
    for i, r in enumerate(cls_rows):
        w = f"{name}.intake_by_classification[{i}]"
        if not _fields(r, IPID_CLASS_FIELDS, (), w, f):
            continue
        if r["code"] in seen_codes:
            f.append(f"{w}: duplicate code")
        seen_codes.add(r["code"])
        int_keys = (
            "incidents_2024_25", "incidents_2025_26", "saps_2025_26", "mps_2025_26",
            "inmates_or_civilians_2025_26", "self_inflicted_2025_26", "natural_causes_2025_26",
        )
        if not all(_is_int(r[k]) and r[k] >= 0 for k in int_keys):
            f.append(f"{w}: incident counts must be non-negative integers")
            continue
        if r["change_percent"] is not None and not _is_int(r["change_percent"]):
            f.append(f"{w}: change_percent must be an integer or null")
        part_sum = (
            r["saps_2025_26"] + r["mps_2025_26"] + r["inmates_or_civilians_2025_26"]
            + r["self_inflicted_2025_26"] + r["natural_causes_2025_26"]
        )
        if part_sum != r["incidents_2025_26"]:
            f.append(f"{w}: Table 1(c) breakdown ({part_sum}) does not equal incidents_2025_26 ({r['incidents_2025_26']})")
        sum_24 += r["incidents_2024_25"]
        sum_25 += r["incidents_2025_26"]
        sum_saps += r["saps_2025_26"]
        sum_mps += r["mps_2025_26"]
        sum_inm += r["inmates_or_civilians_2025_26"]
        sum_self += r["self_inflicted_2025_26"]
        sum_nat += r["natural_causes_2025_26"]

    prov_rows = _list(doc, "intake_by_province", f, name)
    if len(prov_rows) != 9:
        f.append(f"{name}: intake_by_province must have 9 provinces")
    seen_p = set()
    p_sum_24 = p_sum_25 = 0
    for i, r in enumerate(prov_rows):
        w = f"{name}.intake_by_province[{i}]"
        if not _fields(r, IPID_PROV_FIELDS, (), w, f):
            continue
        if r["province"] not in PROVINCE_CODES or PROVINCE_CODES[r["province"]].upper() != r["province_code"]:
            f.append(f"{w}: province/province_code mismatch")
        if r["province_code"] in seen_p:
            f.append(f"{w}: duplicate province")
        seen_p.add(r["province_code"])
        if not (_is_int(r["incidents_2024_25"]) and r["incidents_2024_25"] >= 0
                and _is_int(r["incidents_2025_26"]) and r["incidents_2025_26"] >= 0
                and _is_int(r["change_percent"])):
            f.append(f"{w}: invalid counts")
            continue
        p_sum_24 += r["incidents_2024_25"]
        p_sum_25 += r["incidents_2025_26"]

    disc = doc["disciplinary_outcomes"]
    if _fields(disc, IPID_DISC_FIELDS, (), f"{name}.disciplinary_outcomes", f):
        if all(_is_int(disc[k]) and disc[k] >= 0 for k in (
            "saps_recommendations_total", "saps_recommendations_positive",
            "saps_recommendations_negative", "disciplinary_convictions_total", "disciplinary_acquittals_total",
        )):
            if disc["saps_recommendations_positive"] + disc["saps_recommendations_negative"] != disc["saps_recommendations_total"]:
                f.append(f"{name}: SAPS positive + negative recommendations do not equal total")
        else:
            f.append(f"{name}: disciplinary counts must be non-negative integers")
        fb = disc["saps_negative_feedback"]
        if _fields(fb, IPID_FEEDBACK_FIELDS, (), f"{name}.disciplinary_outcomes.saps_negative_feedback", f):
            if all(_is_int(fb[k]) and fb[k] >= 0 for k in IPID_FEEDBACK_FIELDS):
                if sum(fb[k] for k in IPID_FEEDBACK_FIELDS) != disc["saps_recommendations_negative"]:
                    f.append(f"{name}: SAPS negative feedback sum does not equal saps_recommendations_negative")
            else:
                f.append(f"{name}: feedback counts must be non-negative integers")

    crim = doc["criminal_outcomes"]
    if _fields(crim, IPID_CRIM_FIELDS, (), f"{name}.criminal_outcomes", f):
        if not all(_is_int(crim[k]) and crim[k] >= 0 for k in (
            "npa_referrals_total", "criminal_convictions_total", "criminal_acquittals_total",
        )):
            f.append(f"{name}: criminal counts must be non-negative integers")
        npa = crim["npa_outcomes"]
        if _fields(npa, IPID_NPA_FIELDS, (), f"{name}.criminal_outcomes.npa_outcomes", f):
            if all(_is_int(npa[k]) and npa[k] >= 0 for k in IPID_NPA_FIELDS):
                if sum(npa[k] for k in IPID_NPA_FIELDS) != crim["npa_referrals_total"]:
                    f.append(f"{name}: NPA outcome sum does not equal npa_referrals_total")
            else:
                f.append(f"{name}: NPA outcome counts must be non-negative integers")

    rec = doc["reconciliation"]
    if _fields(rec, IPID_REC_FIELDS, (), f"{name}.reconciliation", f):
        if sum_24 != rec["intake_2024_25_total"] or p_sum_24 != rec["intake_2024_25_total"]:
            f.append(f"{name}: 2024/25 intake does not reconcile to reconciliation total")
        if sum_25 != rec["intake_2025_26_total"] or p_sum_25 != rec["intake_2025_26_total"]:
            f.append(f"{name}: 2025/26 intake does not reconcile to reconciliation total")
        if (sum_saps != rec["intake_2025_26_saps"] or sum_mps != rec["intake_2025_26_mps"]
                or sum_inm != rec["intake_2025_26_inmates_or_civilians"]
                or sum_self != rec["intake_2025_26_self_inflicted"]
                or sum_nat != rec["intake_2025_26_natural_causes"]):
            f.append(f"{name}: Table 1(c) breakdown sums do not reconcile")
    return f


# ---------------------------------------------------------------- U10 Scorecard
SCORECARD_TOP = (
    "dataset", "title", "label", "period", "sources",
    "fleet_scope_note", "reconciliation", "notes", "stations",
)
SCORECARD_ROW_FIELDS = (
    "rank", "station_key", "station", "district", "province", "province_code",
    "q2_2026_27_murders", "q2_2025_26_murders",
    "nw2490_firearms_total", "nw2490_firearms_stolen", "nw2490_firearms_lost",
    "satellite_count", "ideal_posts", "crimewatch_profile_path",
)
SCORECARD_REC_FIELDS = (
    "stations_count", "q2_2026_27_murders_sum",
    "nw2490_firearms_total_sum", "nw2490_firearms_stolen_sum", "nw2490_firearms_lost_sum",
    "satellites_sum", "stations_with_firearm_losses", "stations_with_satellites",
)


def validate_scorecard(doc, stations_doc=None) -> list:
    name = "station_scorecard.json"
    f = []
    if not _meta(doc, SCORECARD_TOP, (), f, name):
        return f
    if doc["dataset"] != "station_scorecard":
        f.append(f"{name}: dataset must be 'station_scorecard'")
    if doc["label"] not in LABELS:
        f.append(f"{name}: invalid label")
    if not isinstance(doc["fleet_scope_note"], str) or "province" not in doc["fleet_scope_note"].lower():
        f.append(f"{name}: fleet_scope_note must explain that fleet data is province-level only")
    _strings(doc, "notes", name, f)

    rows = _list(doc, "stations", f, name)
    if len(rows) != 30:
        f.append(f"{name}: pilot scorecard must have 30 stations")
    known_keys = {s["station_key"] for s in stations_doc["stations"]} if isinstance(stations_doc, dict) and "stations" in stations_doc else None
    seen = set()
    for i, r in enumerate(rows):
        w = f"{name}.stations[{i}]"
        if not _fields(r, SCORECARD_ROW_FIELDS, (), w, f):
            continue
        if r["rank"] != i + 1:
            f.append(f"{w}: rank must be sequential 1..30")
        key = r["station_key"]
        if not isinstance(key, str) or not KEY_RE.match(key):
            f.append(f"{w}: invalid station_key")
        if key in seen:
            f.append(f"{w}: duplicate station_key")
        seen.add(key)
        if known_keys is not None and key not in known_keys:
            f.append(f"{w}: station_key '{key}' not in stations.json")
        if r["province"] not in PROVINCE_CODES or PROVINCE_CODES[r["province"]].upper() != r["province_code"]:
            f.append(f"{w}: province/province_code mismatch")
        int_keys = (
            "q2_2026_27_murders", "q2_2025_26_murders",
            "nw2490_firearms_total", "nw2490_firearms_stolen", "nw2490_firearms_lost", "satellite_count",
        )
        if not all(_is_int(r[k]) and r[k] >= 0 for k in int_keys):
            f.append(f"{w}: counts must be non-negative integers")
            continue
        if r["nw2490_firearms_stolen"] + r["nw2490_firearms_lost"] != r["nw2490_firearms_total"]:
            f.append(f"{w}: firearms stolen + lost does not equal total")
        if r["ideal_posts"] is not None and not (_is_int(r["ideal_posts"]) and r["ideal_posts"] >= 0):
            f.append(f"{w}: ideal_posts must be non-negative int or null")
        if r["crimewatch_profile_path"] != f"/stations/?station={key}":
            f.append(f"{w}: crimewatch_profile_path mismatch")

    rec = doc["reconciliation"]
    if _fields(rec, SCORECARD_REC_FIELDS, (), f"{name}.reconciliation", f) and len(rows) == 30:
        if rec["stations_count"] != len(rows):
            f.append(f"{name}: reconciliation stations_count mismatch")
        if rec["q2_2026_27_murders_sum"] != sum(r["q2_2026_27_murders"] for r in rows):
            f.append(f"{name}: reconciliation q2_2026_27_murders_sum mismatch")
        if rec["nw2490_firearms_total_sum"] != sum(r["nw2490_firearms_total"] for r in rows):
            f.append(f"{name}: reconciliation nw2490_firearms_total_sum mismatch")
        if rec["nw2490_firearms_stolen_sum"] != sum(r["nw2490_firearms_stolen"] for r in rows):
            f.append(f"{name}: reconciliation nw2490_firearms_stolen_sum mismatch")
        if rec["nw2490_firearms_lost_sum"] != sum(r["nw2490_firearms_lost"] for r in rows):
            f.append(f"{name}: reconciliation nw2490_firearms_lost_sum mismatch")
        if rec["satellites_sum"] != sum(r["satellite_count"] for r in rows):
            f.append(f"{name}: reconciliation satellites_sum mismatch")
        if rec["stations_with_firearm_losses"] != sum(1 for r in rows if r["nw2490_firearms_total"] > 0):
            f.append(f"{name}: reconciliation stations_with_firearm_losses mismatch")
        if rec["stations_with_satellites"] != sum(1 for r in rows if r["satellite_count"] > 0):
            f.append(f"{name}: reconciliation stations_with_satellites mismatch")
    return f


# ---------------------------------------------------------------- U11 Politician links
PLINKS_TOP = ("dataset", "title", "label", "refreshed", "consumer", "sources", "links", "notes")
PLINKS_ROW_FIELDS = ("link_id", "person", "role", "link_summary", "response", "label", "event_date", "sources")


def validate_politician_links(doc) -> list:
    name = "politician_links.json"
    f = []
    if not _meta(doc, PLINKS_TOP, (), f, name):
        return f
    if doc["dataset"] != "politician_links":
        f.append(f"{name}: dataset must be 'politician_links'")
    known = _sources_ok(doc, name, f)
    if not isinstance(doc["consumer"], str) or "politicianwatch" not in doc["consumer"].lower():
        f.append(f"{name}: consumer must reference PoliticianWatch SA")
    _strings(doc, "notes", name, f)
    rows = _list(doc, "links", f, name)
    seen_ids = set()
    for i, r in enumerate(rows):
        w = f"{name}.links[{i}]"
        if not _fields(r, PLINKS_ROW_FIELDS, (), w, f):
            continue
        if not isinstance(r["link_id"], str) or not LINK_ID_RE.match(r["link_id"]):
            f.append(f"{w}: link_id must match pw-link-NN")
        if r["link_id"] in seen_ids:
            f.append(f"{w}: duplicate link_id")
        seen_ids.add(r["link_id"])
        for k in ("person", "role", "link_summary", "response"):
            if not isinstance(r[k], str) or not r[k].strip():
                f.append(f"{w}: {k} must be a non-empty string")
        if r["label"] not in LABELS:
            f.append(f"{w}: invalid label")
        if not isinstance(r["event_date"], str) or not EVENT_DATE_RE.match(r["event_date"]):
            f.append(f"{w}: invalid event_date")
        _links(r["sources"], known, w, f)
    return f
