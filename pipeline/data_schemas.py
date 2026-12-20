"""Allowlisted schemas for the U3-U5 data files.

Each validator returns a list of failures; an empty list means valid. Validators
fail closed: a missing list, an empty list, an unexpected field or a wrong type
is a failure. Cross-file checks confirm that station keys used by satellites and
firearm rows exist in the station master list.
"""
import re

from station_keys import KEY_RE, SATELLITE_KEY_RE, PROVINCE_CODES, profile_path

LABELS = {"Proven", "Established", "Alleged", "Disputed", "Not established"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CODE_RE = re.compile(r"^(ec|fs|gp|kzn|lp|mp|nc|nw|wc)$")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _fields(obj, required, optional, where, f):
    if not isinstance(obj, dict):
        f.append(f"{where}: must be an object")
        return False
    extra = sorted(set(obj) - set(required) - set(optional))
    missing = [k for k in required if k not in obj]
    if extra:
        f.append(f"{where}: fields not on the allowlist {extra}")
    if missing:
        f.append(f"{where}: required fields missing {missing}")
    return not missing


def _meta(doc, required, optional, f, name):
    if not _fields(doc, required, optional, name, f):
        return False
    if doc.get("label") not in LABELS:
        f.append(f"{name}: label must be one of the five fact labels")
    srcs = doc.get("sources")
    if not isinstance(srcs, list) or not srcs:
        f.append(f"{name}: sources must be a non-empty list")
    else:
        for i, s in enumerate(srcs):
            if not _fields(s, ("name", "url", "published"), (), f"{name}.sources[{i}]", f):
                continue
            if not isinstance(s["url"], str) or not s["url"].startswith("https://"):
                f.append(f"{name}.sources[{i}]: url must be https")
            if s["published"] is not None and not (isinstance(s["published"], str) and DATE_RE.match(s["published"])):
                f.append(f"{name}.sources[{i}]: published must be a date or null")
    return True


def _list(doc, key, name, f):
    v = doc.get(key) if isinstance(doc, dict) else None
    if not isinstance(v, list):
        f.append(f"{name}: '{key}' must be a list")
        return None
    if not v:
        f.append(f"{name}: '{key}' is empty (fails closed)")
        return None
    return v


def _str_or_none(v):
    return v is None or (isinstance(v, str) and v.strip() != "")


META_REQ = ("dataset", "title", "label", "sources", "notes", "reconciliation")


def validate_stations(doc) -> list:
    f = []
    if not isinstance(doc, dict):
        return ["stations.json: top level must be an object"]
    _meta(doc, META_REQ + ("key_scheme", "name_mapping", "stations"), (), f, "stations.json")
    if doc.get("dataset") != "stations":
        f.append("stations.json: dataset must be 'stations'")
    rows = _list(doc, "stations", "stations.json", f)
    if rows is None:
        return f
    req = ("station_key", "station", "district", "province", "province_code", "crimewatch_profile_path",
           "crimewatch_name", "rnw4070_name", "rnw4070_no", "ideal_posts", "in_rnw4070", "in_crimewatch", "match_status")
    seen = set()
    statuses = {"exact", "case_or_punctuation_only", "mapped", "rnw4070_only", "crimewatch_only"}
    for i, s in enumerate(rows):
        where = f"stations.json.stations[{i}]"
        if not _fields(s, req, (), where, f):
            continue
        key = s["station_key"]
        if not isinstance(key, str) or not KEY_RE.match(key):
            f.append(f"{where}: station_key has the wrong format")
        elif key in seen:
            f.append(f"{where}: duplicate station_key {key}")
        else:
            seen.add(key)
        if s["province"] not in PROVINCE_CODES or PROVINCE_CODES.get(s["province"], "").upper() != s["province_code"]:
            f.append(f"{where}: province and province_code do not match")
        elif isinstance(key, str) and (not isinstance(s["province_code"], str) or not key.startswith(s["province_code"].lower() + "-")):
            f.append(f"{where}: station_key prefix does not match province_code")
        if not isinstance(s["station"], str) or not s["station"].strip():
            f.append(f"{where}: station must be a non-empty string")
        for k in ("district", "crimewatch_name", "rnw4070_name"):
            if not _str_or_none(s[k]):
                f.append(f"{where}: {k} must be a string or null")
        for k in ("rnw4070_no", "ideal_posts"):
            if not (s[k] is None or _is_int(s[k])):
                f.append(f"{where}: {k} must be an integer or null")
        if not isinstance(s["in_rnw4070"], bool) or not isinstance(s["in_crimewatch"], bool):
            f.append(f"{where}: in_rnw4070 and in_crimewatch must be true or false")
        if s["match_status"] not in statuses:
            f.append(f"{where}: unknown match_status")
        if s["in_crimewatch"] is True:
            if s["crimewatch_profile_path"] != profile_path(key) if isinstance(key, str) else True:
                f.append(f"{where}: crimewatch_profile_path does not match station_key")
            if not s["district"]:
                f.append(f"{where}: a CrimeWatch station needs a district")
        elif s["crimewatch_profile_path"] is not None:
            f.append(f"{where}: crimewatch_profile_path must be null when not in CrimeWatch SA")
    if not isinstance(doc.get("name_mapping"), list):
        f.append("stations.json: name_mapping must be a list")
    else:
        for i, m in enumerate(doc["name_mapping"]):
            _fields(m, ("province", "rnw4070_name", "crimewatch_name", "kind", "note"), (), f"stations.json.name_mapping[{i}]", f)
    return f


def validate_satellites(doc, stations_doc=None) -> list:
    f = []
    if not isinstance(doc, dict):
        return ["satellites.json: top level must be an object"]
    _meta(doc, META_REQ + ("main_station_mapping", "satellites"), (), f, "satellites.json")
    rows = _list(doc, "satellites", "satellites.json", f)
    if rows is None:
        return f
    known = None
    if isinstance(stations_doc, dict) and isinstance(stations_doc.get("stations"), list):
        known = {s.get("station_key") for s in stations_doc["stations"] if isinstance(s, dict)}
    req = ("satellite_no", "satellite_key", "satellite", "main_station_name_annexure_b", "main_station_key",
           "main_station_in_crimewatch", "main_match_status", "satellite_name_is_also_a_station", "province", "province_code")
    seen, nos = set(), set()
    for i, s in enumerate(rows):
        where = f"satellites.json.satellites[{i}]"
        if not _fields(s, req, (), where, f):
            continue
        k = s["satellite_key"]
        if not isinstance(k, str) or not SATELLITE_KEY_RE.match(k):
            f.append(f"{where}: satellite_key has the wrong format")
        elif k in seen:
            f.append(f"{where}: duplicate satellite_key {k}")
        else:
            seen.add(k)
        if not _is_int(s["satellite_no"]) or s["satellite_no"] in nos:
            f.append(f"{where}: satellite_no must be a unique integer")
        nos.add(s["satellite_no"])
        if s["province"] not in PROVINCE_CODES or PROVINCE_CODES.get(s["province"], "").upper() != s["province_code"]:
            f.append(f"{where}: province and province_code do not match")
        mk = s["main_station_key"]
        if mk is None:
            if s["main_match_status"] != "main_station_not_in_station_lists":
                f.append(f"{where}: null main_station_key must be flagged as not in station lists")
        else:
            if not isinstance(mk, str) or not KEY_RE.match(mk):
                f.append(f"{where}: main_station_key has the wrong format")
            elif known is not None and mk not in known:
                f.append(f"{where}: main_station_key {mk} is not in stations.json")
            if s["main_match_status"] not in ("exact", "mapped"):
                f.append(f"{where}: linked main station must have status exact or mapped")
        for b in ("main_station_in_crimewatch", "satellite_name_is_also_a_station"):
            if not isinstance(s[b], bool):
                f.append(f"{where}: {b} must be true or false")
    return f


def validate_firearms(doc, stations_doc=None) -> list:
    f = []
    if not isinstance(doc, dict):
        return ["firearm_losses.json: top level must be an object"]
    _meta(doc, META_REQ + ("period", "custody_split_note", "years", "blocks", "records"), (), f, "firearm_losses.json")
    if not isinstance(doc.get("custody_split_note"), str) or "does not split" not in doc.get("custody_split_note", ""):
        f.append("firearm_losses.json: custody_split_note missing")
    rows = _list(doc, "records", "firearm_losses.json", f)
    if rows is None:
        return f
    known = None
    if isinstance(stations_doc, dict) and isinstance(stations_doc.get("stations"), list):
        known = {s.get("station_key") for s in stations_doc["stations"] if isinstance(s, dict)}
    req = ("row_no", "financial_year", "province", "province_code", "block_label", "block_kind", "entity_type",
           "station_name_annexure", "station_key", "match_status", "match_note", "stolen", "lost", "total", "by_type")
    kinds = {"province", "supplementary_province", "p_comm"}
    nos = set()
    sums = {"stolen": 0, "lost": 0, "total": 0}
    for i, r in enumerate(rows):
        where = f"firearm_losses.json.records[{i}]"
        if not _fields(r, req, (), where, f):
            continue
        if not _is_int(r["row_no"]) or r["row_no"] in nos:
            f.append(f"{where}: row_no must be a unique integer")
        nos.add(r["row_no"])
        if r["block_kind"] not in kinds:
            f.append(f"{where}: unknown block_kind")
        if r["entity_type"] not in ("station", "p_comm"):
            f.append(f"{where}: entity_type must be station or p_comm")
        if (r["block_kind"] == "p_comm") != (r["entity_type"] == "p_comm"):
            f.append(f"{where}: P COMM block rows must have entity_type p_comm, and only those")
        if r["province"] not in PROVINCE_CODES or PROVINCE_CODES.get(r["province"], "").upper() != r["province_code"]:
            f.append(f"{where}: province and province_code do not match")
        for k in ("stolen", "lost", "total"):
            if not _is_int(r[k]) or r[k] < 0:
                f.append(f"{where}: {k} must be a non-negative integer")
        if all(_is_int(r[k]) for k in ("stolen", "lost", "total")):
            if r["stolen"] + r["lost"] != r["total"]:
                f.append(f"{where}: stolen + lost != total")
            for k in sums:
                sums[k] += r[k]
        k = r["station_key"]
        if r["entity_type"] == "p_comm" and k is not None:
            f.append(f"{where}: P COMM rows are not joined to a station_key")
        if k is not None:
            if not isinstance(k, str) or not KEY_RE.match(k):
                f.append(f"{where}: station_key has the wrong format")
            elif known is not None and k not in known:
                f.append(f"{where}: station_key {k} is not in stations.json")
        if r["entity_type"] == "station":
            if k is None and r["match_status"] != "unmatched":
                f.append(f"{where}: a station row without station_key must be marked unmatched")
            if k is not None and r["match_status"] not in ("matched", "matched_annexure_rename"):
                f.append(f"{where}: a joined station row must be marked matched")
        bt = r["by_type"]
        if not isinstance(bt, dict) or not all(_is_int(v) and v >= 0 for v in bt.values()):
            f.append(f"{where}: by_type must map to non-negative integers")
        elif _is_int(r["total"]) and sum(bt.values()) != r["total"]:
            f.append(f"{where}: by_type does not sum to total")
    rec = doc.get("reconciliation")
    if isinstance(rec, dict):
        printed = rec.get("printed_grand_total")
        if not isinstance(printed, dict) or any(printed.get(k) != sums[k] for k in sums):
            f.append("firearm_losses.json: records do not reconcile to the printed grand total")
        if rec.get("problems"):
            f.append("firearm_losses.json: parser recorded reconciliation problems")
    return f


def validate_fleet(doc) -> list:
    f = []
    if not isinstance(doc, dict):
        return ["fleet_provinces.json: top level must be an object"]
    _meta(doc, META_REQ + ("national", "nw4407_national", "rows"), (), f, "fleet_provinces.json")
    rows = _list(doc, "rows", "fleet_provinces.json", f)
    if rows is None:
        return f
    req = ("province", "province_code", "is_province", "fleet_total", "year_of_manufacture", "odometer",
           "booked_in_total", "booked_in_by_reason", "annexure_a_rows_counted")
    seen = set()
    tot_fleet = tot_booked = 0
    for i, r in enumerate(rows):
        where = f"fleet_provinces.json.rows[{i}]"
        if not _fields(r, req, (), where, f):
            continue
        if r["province"] in seen:
            f.append(f"{where}: duplicate province")
        seen.add(r["province"])
        if r["is_province"] is True:
            if PROVINCE_CODES.get(r["province"], "").upper() != r["province_code"] or not isinstance(r["province_code"], str):
                f.append(f"{where}: province and province_code do not match")
        elif not (r["province"] == "Head Office" and r["province_code"] is None):
            f.append(f"{where}: only Head Office may be a non-province row")
        for k in ("fleet_total", "booked_in_total", "annexure_a_rows_counted"):
            if not _is_int(r[k]) or r[k] < 0:
                f.append(f"{where}: {k} must be a non-negative integer")
        for k, bands in (("year_of_manufacture", 5), ("odometer", 4), ("booked_in_by_reason", 3)):
            v = r[k]
            if not isinstance(v, dict) or len(v) != bands or not all(_is_int(x) and x >= 0 for x in v.values()):
                f.append(f"{where}: {k} must have {bands} non-negative integer bands")
            elif k != "booked_in_by_reason" and _is_int(r["fleet_total"]) and sum(v.values()) != r["fleet_total"]:
                f.append(f"{where}: {k} bands do not sum to fleet_total")
            elif k == "booked_in_by_reason" and _is_int(r["booked_in_total"]) and sum(v.values()) != r["booked_in_total"]:
                f.append(f"{where}: booked_in_by_reason does not sum to booked_in_total")
        if _is_int(r["annexure_a_rows_counted"]) and r["annexure_a_rows_counted"] != r["booked_in_total"]:
            f.append(f"{where}: Annexure A row count differs from booked_in_total")
        if _is_int(r["fleet_total"]):
            tot_fleet += r["fleet_total"]
        if _is_int(r["booked_in_total"]):
            tot_booked += r["booked_in_total"]
    nat = doc.get("national")
    if isinstance(nat, dict):
        if nat.get("fleet_total") != tot_fleet:
            f.append("fleet_provinces.json: rows do not sum to the national fleet total")
        if nat.get("booked_in_total") != tot_booked:
            f.append("fleet_provinces.json: rows do not sum to the national booked-in total")
    else:
        f.append("fleet_provinces.json: national must be an object")
    if isinstance(doc.get("reconciliation"), dict) and doc["reconciliation"].get("problems"):
        f.append("fleet_provinces.json: parser recorded reconciliation problems")
    return f
