"""U3: station master list and satellite list from RNW4070 annexures A and B.

Usage:
  python pipeline/parse_stations.py ANNEXURE_A.pdf ANNEXURE_B.pdf CRIMEWATCH_STATIONS.csv [out_dir]

Annexure A lists the 1 174 police stations (number, province, station, ideal
posts). Annexure B lists the 195 designated satellite stations with their main
police station. Both are read from word positions, so wrapped cells (Annexure B
row 53) are joined to the right row.

The CrimeWatch SA station file supplies district and the CrimeWatch station
name. Names are joined on province plus a normalised name (case, accents,
spaces and punctuation ignored). Differences that remain are reconciled only
through the explicit mapping table below; anything else stays unmatched and is
listed, never dropped.
"""
import csv
import json
import re
import sys
from pathlib import Path

from pdf_bbox import group_lines, is_int, pdf_pages, text_of
from pw_common import DATA_DIR
from station_keys import (
    canonical_province_code,
    PROVINCE_CODES,
    normalise_name,
    profile_path,
    province_code,
    satellite_key,
    station_key,
)

RNW4070_URL = "https://pmg.org.za/committee-question/40096/"
RNW4070_DATE = "2026-08-27"
CW_SOURCE = "CrimeWatch SA station file derived from the SAPS Q2 2026/27 workbook (stations_q2_2026_27_layers.csv)"

# Explicit reconciliation between RNW4070 Annexure A names and CrimeWatch SA names.
# Each entry: (province, RNW4070 name, CrimeWatch name, kind, note)
NAME_MAP = (
    ("Mpumalanga", "Middelburg Mpumalanga", "Middelburg Mpumalang", "truncated_in_crimewatch",
     "CrimeWatch SA's station file truncates the name to 20 characters."),
)

# Satellite main-station names in Annexure B that differ from the station list.
SATELLITE_MAIN_MAP = (
    ("Gauteng", "Krugerdorp", "Krugersdorp", "spelling_in_annexure_b",
     "Annexure B spells the main station 'Krugerdorp'; the station lists spell it 'Krugersdorp'."),
)


def parse_annexure_a(pdf) -> list:
    rows = {}
    for words in pdf_pages(pdf):
        for _, line in group_lines(words, tol=2.0):
            t = text_of(line)
            if t.startswith(("ANNEXURE", "QUESTION", "IDEAL POST", "Note:", "Annexure", "No.")):
                continue
            halves = ([w for w in line if w[0] < 420], [w for w in line if w[0] >= 420])
            for half in halves:
                if not half:
                    continue
                if not is_int(half[0][4]) or not is_int(half[-1][4]):
                    raise ValueError(f"Annexure A: unexpected row layout: {t!r}")
                no = int(half[0][4])
                posts = int(half[-1][4])
                body = [w[4] for w in half[1:-1]]
                prov = None
                for n in (1, 2):
                    cand = " ".join(body[:n])
                    if cand in PROVINCE_CODES:
                        prov, station = cand, " ".join(body[n:])
                        break
                if prov is None or not station:
                    raise ValueError(f"Annexure A: cannot read province/station in {t!r}")
                if no in rows:
                    raise ValueError(f"Annexure A: duplicate number {no}")
                rows[no] = {"no": no, "province": prov, "station": station, "ideal_posts": posts}
    if sorted(rows) != list(range(1, len(rows) + 1)):
        raise ValueError("Annexure A: numbering is not consecutive")
    return [rows[n] for n in sorted(rows)]


def parse_annexure_b(pdf) -> list:
    rows = {}
    sides = ((116, 214, 314, 420), (428, 529, 628, 820))
    for words in pdf_pages(pdf):
        headers = [w for w in words if w[4] == "Province"]
        top = max(w[3] for w in headers) + 1 if headers else 50
        for nx, mx, sx, end in sides:
            side = [w for w in words if nx - 12 <= w[0] < end and top < w[1] < 560]
            anchors = [w for w in side if is_int(w[4]) and abs(w[0] - nx) < 8]
            cells = {int(a[4]): {"prov": [], "main": [], "sat": []} for a in anchors}
            for w in sorted(side, key=lambda w: (w[1], w[0])):
                if w in anchors or not anchors:
                    continue
                a = min(anchors, key=lambda a: abs((a[1] + a[3]) / 2 - (w[1] + w[3]) / 2))
                col = "prov" if w[0] < mx - 5 else "main" if w[0] < sx - 5 else "sat"
                cells[int(a[4])][col].append(w[4])
            for no, c in cells.items():
                if no in rows:
                    raise ValueError(f"Annexure B: duplicate number {no}")
                prov = " ".join(c["prov"])
                if prov not in PROVINCE_CODES or not c["main"] or not c["sat"]:
                    raise ValueError(f"Annexure B: incomplete row {no}")
                rows[no] = {"no": no, "province": prov, "main": " ".join(c["main"]), "satellite": " ".join(c["sat"])}
    if sorted(rows) != list(range(1, len(rows) + 1)):
        raise ValueError("Annexure B: numbering is not consecutive")
    return [rows[n] for n in sorted(rows)]


def read_crimewatch(csv_path) -> list:
    with open(csv_path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    need = {"station", "district", "province"}
    if not rows or not need <= set(rows[0]):
        raise ValueError("CrimeWatch station file missing or missing columns")
    return [{"station": r["station"], "district": r["district"], "province": r["province"]} for r in rows]


def build_stations(annex_a: list, cw: list) -> dict:
    cw_by = {}
    for r in cw:
        k = (r["province"], normalise_name(r["station"]))
        if k in cw_by:
            raise ValueError("CrimeWatch station file has duplicate province+name")
        cw_by[k] = r
    mapping = {(p, normalise_name(a)): (b, kind, note) for p, a, b, kind, note in NAME_MAP}
    used_cw = set()
    stations = []
    counts = {"exact": 0, "case_or_punctuation_only": 0, "mapped": 0, "rnw4070_only": 0}
    mapping_rows = []
    for a in annex_a:
        prov = a["province"]
        k = (prov, normalise_name(a["station"]))
        rec = {
            "province": prov,
            "province_code": canonical_province_code(prov),
            "rnw4070_no": a["no"],
            "rnw4070_name": a["station"],
            "ideal_posts": a["ideal_posts"],
        }
        match = None
        if k in cw_by:
            match = cw_by[k]
            if match["station"] == a["station"]:
                status = "exact"
            else:
                status = "case_or_punctuation_only"
                mapping_rows.append({"province": prov, "rnw4070_name": a["station"], "crimewatch_name": match["station"],
                                     "kind": status, "note": "Same name apart from capitalisation or punctuation."})
        elif (prov, a["station"]) in {(p, n) for p, n, *_ in NAME_MAP}:
            target, kind, note = mapping[k]
            match = cw_by.get((prov, normalise_name(target)))
            if match is None:
                raise ValueError("mapping target missing from CrimeWatch file")
            status = "mapped"
            mapping_rows.append({"province": prov, "rnw4070_name": a["station"], "crimewatch_name": match["station"],
                                 "kind": kind, "note": note})
        if match is not None:
            used_cw.add((match["province"], match["station"]))
            name = match["station"]
            rec.update({
                "station": name,
                "crimewatch_name": match["station"],
                "district": match["district"],
                "in_crimewatch": True,
                "match_status": status,
            })
            counts[status] += 1
        else:
            name = a["station"]
            rec.update({
                "station": name,
                "crimewatch_name": None,
                "district": None,
                "in_crimewatch": False,
                "match_status": "rnw4070_only",
            })
            counts["rnw4070_only"] += 1
        key = station_key(prov, name)
        rec["station_key"] = key
        rec["crimewatch_profile_path"] = profile_path(key) if match is not None else None
        rec["in_rnw4070"] = True
        stations.append(rec)
    cw_only = []
    for r in cw:
        if (r["province"], r["station"]) in used_cw:
            continue
        key = station_key(r["province"], r["station"])
        cw_only.append({
            "station_key": key,
            "station": r["station"],
            "crimewatch_name": r["station"],
            "rnw4070_name": None,
            "rnw4070_no": None,
            "district": r["district"],
            "province": r["province"],
            "province_code": canonical_province_code(r["province"]),
            "crimewatch_profile_path": profile_path(key),
            "ideal_posts": None,
            "in_rnw4070": False,
            "in_crimewatch": True,
            "match_status": "crimewatch_only",
        })
    stations.extend(cw_only)
    order = list(PROVINCE_CODES)
    stations.sort(key=lambda s: (order.index(s["province"]), s["station"].lower(), s["station_key"]))
    keys = [s["station_key"] for s in stations]
    cw_keys = [station_key(r["province"], r["station"]) for r in cw]
    recon = {
        "rnw4070_annexure_a_rows": len(annex_a),
        "crimewatch_station_rows": len(cw),
        "matched_exact": counts["exact"],
        "matched_case_or_punctuation_only": counts["case_or_punctuation_only"],
        "matched_by_explicit_mapping": counts["mapped"],
        "matched_total": counts["exact"] + counts["case_or_punctuation_only"] + counts["mapped"],
        "rnw4070_only": counts["rnw4070_only"],
        "crimewatch_only": len(cw_only),
        "station_records": len(stations),
        "station_key_collisions": len(keys) - len(set(keys)),
        "crimewatch_key_collisions": len(cw_keys) - len(set(cw_keys)),
        "rnw4070_only_names": sorted(f"{s['province']}: {s['station']}" for s in stations if s["match_status"] == "rnw4070_only"),
        "crimewatch_only_names": sorted(f"{s['province']}: {s['station']}" for s in cw_only),
    }
    return {
        "dataset": "stations",
        "title": "Police station master list (RNW4070 Annexure A joined to CrimeWatch SA stations)",
        "label": "Proven",
        "sources": [
            {"name": "RNW4070 Annexure A: ideal post requirement (2026/2027) for the 1 174 police stations",
             "url": RNW4070_URL, "published": RNW4070_DATE},
            {"name": CW_SOURCE, "url": "https://crimewatch.grokforum.site/", "published": None},
        ],
        "key_scheme": "<province_code>-<station-slug>; slug is the lower-case ASCII station name, & becomes and, non-alphanumeric runs become -, trimmed",
        "notes": [
            "Station names, provinces and ideal posts come from RNW4070 Annexure A; district and the CrimeWatch name come from CrimeWatch SA.",
            "Stations listed only in one source are kept and flagged by match_status; none is dropped.",
            "Tafalehashe is listed in Eastern Cape by RNW4070 Annexure A but in Western Cape (City of Cape Town District) by CrimeWatch SA; both records are kept.",
            "crimewatch_profile_path is the CrimeWatch SA station profile path and is null when the station is not in CrimeWatch SA.",
        ],
        "reconciliation": recon,
        "name_mapping": mapping_rows,
        "stations": stations,
    }


def build_satellites(annex_b: list, stations_doc: dict) -> dict:
    by = {}
    for s in stations_doc["stations"]:
        by.setdefault((s["province"], normalise_name(s["station"])), []).append(s)
        if s["rnw4070_name"]:
            by.setdefault((s["province"], normalise_name(s["rnw4070_name"])), []).append(s)
    main_map = {(p, normalise_name(a)): (b, kind, note) for p, a, b, kind, note in SATELLITE_MAIN_MAP}
    out = []
    mapping_rows = []
    for b in annex_b:
        prov = b["province"]
        k = (prov, normalise_name(b["main"]))
        status = "exact"
        cands = by.get(k, [])
        if not cands and k in main_map:
            target, kind, note = main_map[k]
            cands = by.get((prov, normalise_name(target)), [])
            status = "mapped"
            mapping_rows.append({"province": prov, "annexure_b_main": b["main"], "station_list_name": target,
                                 "kind": kind, "note": note})
        cands = list({c["station_key"]: c for c in cands}.values())
        if len(cands) == 1:
            main = cands[0]
            main_key = main["station_key"]
            main_in_cw = main["in_crimewatch"]
        else:
            main_key, main_in_cw, status = None, False, "main_station_not_in_station_lists"
        sat_is_station = bool(by.get((prov, normalise_name(b["satellite"]))))
        out.append({
            "satellite_no": b["no"],
            "satellite_key": satellite_key(prov, b["satellite"]),
            "satellite": b["satellite"],
            "main_station_name_annexure_b": b["main"],
            "main_station_key": main_key,
            "main_station_in_crimewatch": main_in_cw,
            "main_match_status": status,
            "satellite_name_is_also_a_station": sat_is_station,
            "province": prov,
            "province_code": canonical_province_code(prov),
        })
    keys = [s["satellite_key"] for s in out]
    recon = {
        "annexure_b_rows": len(annex_b),
        "satellites": len(out),
        "main_linked_exact": sum(1 for s in out if s["main_match_status"] == "exact"),
        "main_linked_by_mapping": sum(1 for s in out if s["main_match_status"] == "mapped"),
        "main_not_in_station_lists": sum(1 for s in out if s["main_station_key"] is None),
        "main_not_in_station_lists_names": sorted(f"{s['province']}: {s['main_station_name_annexure_b']} (satellite {s['satellite']})"
                                                  for s in out if s["main_station_key"] is None),
        "satellite_key_collisions": len(keys) - len(set(keys)),
    }
    return {
        "dataset": "satellites",
        "title": "Designated satellite police stations and their main stations (RNW4070 Annexure B)",
        "label": "Proven",
        "sources": [
            {"name": "RNW4070 Annexure B: list of designated satellite police stations (195)",
             "url": RNW4070_URL, "published": RNW4070_DATE},
        ],
        "notes": [
            "RNW4070 says 195 designated satellite stations: 167 active and 28 not currently active. Annexure B does not mark which satellites are inactive, so no active flag is recorded here.",
            "Annexure B does not give each satellite's operating hours.",
            "A main station not found in the station lists keeps main_station_key null and is listed in the reconciliation.",
        ],
        "reconciliation": recon,
        "main_station_mapping": mapping_rows,
        "satellites": out,
    }


def write_json(path: Path, doc: dict) -> None:
    Path(path).write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv) -> int:
    if len(argv) < 4:
        print(__doc__)
        return 2
    out_dir = Path(argv[4]) if len(argv) > 4 else DATA_DIR
    a = parse_annexure_a(argv[1])
    b = parse_annexure_b(argv[2])
    cw = read_crimewatch(argv[3])
    stations = build_stations(a, cw)
    sats = build_satellites(b, stations)
    write_json(out_dir / "stations.json", stations)
    write_json(out_dir / "satellites.json", sats)
    print(json.dumps({"stations": stations["reconciliation"], "satellites": sats["reconciliation"]}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
