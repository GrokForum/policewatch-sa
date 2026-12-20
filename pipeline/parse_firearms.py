"""U4: firearm-loss table from NW2490 Annexure A (SAPS firearms stolen or lost).

Usage: python pipeline/parse_firearms.py NW2490_ANNEXURE_A.pdf [data_dir]

The annexure lists, per financial year, province blocks and the stations in
each block, with stolen/lost counts by firearm type. Columns are read from word
positions (x centres), because the text layout alone does not show which column
a number sits in.

Block kinds:
  province                 the first block for a province in a year
  supplementary_province   a later block repeating a province in the same year
                           (2025/26 only; for the Western Cape the small
                           extra block is printed BEFORE the main block), not labelled P COMM
  p_comm                   a block labelled "P COMM <province>" (2025/26 only)

Rows under a P COMM block get entity_type "p_comm"; all other rows get
entity_type "station". Station rows are joined to station_key from
data/stations.json on province plus normalised name. Names that do not join are
kept with station_key null and listed in the reconciliation.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from pdf_bbox import group_lines, is_int, pdf_pages
from pw_common import DATA_DIR
from station_keys import PROVINCE_CODES, normalise_name

NW2490_URL = "https://pmg.org.za/committee-question/39889/"
NW2490_ANNEX_URL = "https://pmg.org.za/files/RNW2490-2026-08-13-Annexure_A.pdf"
NW2490_DATE = "2026-08-13"

PROV_LABELS = {
    "EASTERN CAPE": "Eastern Cape",
    "FREE STATE": "Free State",
    "GAUTENG": "Gauteng",
    "KWAZULU/NATAL": "KwaZulu-Natal",
    "LIMPOPO": "Limpopo",
    "MPUMALANGA": "Mpumalanga",
    "NORTH WEST": "North West",
    "NORTHERN CAPE": "Northern Cape",
    "WESTERN CAPE": "Western Cape",
}
# Column x centres from the annexure header, in order: (centre, type, stolen/lost)
COLUMNS = (
    (265, "pistol", "stolen"),
    (309, "pistol", "lost"),
    (353, "shotgun", "stolen"),
    (398, "shotgun", "lost"),
    (440, "vektor_r5", "stolen"),
    (482, "vektor_r5", "lost"),
    (524, "fn_r1", "stolen"),
    (566, "fn_r1", "lost"),
    (608, "target_rifle", "stolen"),
    (650, "target_rifle", "lost"),
    (690, "grenade_launcher", "stolen"),
    (726, "grenade_launcher", "lost"),
)
FIREARM_TYPES = ("pistol", "shotgun", "vektor_r5", "fn_r1", "target_rifle", "grenade_launcher")
LEFT_EDGE = 240
TOTAL_EDGE = 745

# Firearm-annexure station names joined to a current station only where the
# annexure itself records the link. (province, annexure name) -> (station name, note)
ANNEXURE_NAME_MAP = (
    ("Eastern Cape", "FORT BEAUFORT (NOW KWAMAQOMA)", "KwaMaqoma",
     "The annexure itself says 'FORT BEAUFORT (NOW KWAMAQOMA)'."),
    ("Eastern Cape", "MOUNT FRERE (NOW KWABHACA)", "KwaBhaca",
     "The annexure itself says 'MOUNT FRERE (NOW KWABHACA)'."),
)

CUSTODY_NOTE = (
    "NW2490 records official SAPS firearms stolen or lost against police stations. It does not split "
    "firearms lost by members on duty from firearms taken from station safes, and it does not cover "
    "exhibits. Figures are reported as SAPS classifies them."
)


def _column(word):
    centre = (word[0] + word[2]) / 2
    if centre > TOTAL_EDGE:
        return "total"
    return min(COLUMNS, key=lambda c: abs(c[0] - centre))[1:]


def parse_annexure(pdf) -> dict:
    rows, blocks, years, grand = [], [], {}, None
    year, block, seen = None, None, set()
    for page_no, words in enumerate(pdf_pages(pdf), start=1):
        for _, line in group_lines(words, tol=1.0):
            left = " ".join(w[4] for w in line if w[0] < LEFT_EDGE).strip()
            nums = [w for w in line if w[0] >= LEFT_EDGE and is_int(w[4])]
            if not nums:
                continue
            if left in ("(aaa)", "(bbb)") or left.startswith("(i"):
                continue
            vals = {}
            for w in nums:
                k = _column(w)
                vals[k] = vals.get(k, 0) + int(w[4])
            if re.fullmatch(r"\d{4}/\d{2}", left):
                year, seen = left, set()
                years[year] = vals
                block = None
                continue
            if left == "GRAND TOTAL":
                grand = vals
                continue
            if left in PROV_LABELS or left.startswith("P COMM "):
                if left.startswith("P COMM "):
                    prov, kind = PROV_LABELS[left[7:]], "p_comm"
                else:
                    prov = PROV_LABELS[left]
                    kind = "supplementary_province" if prov in seen else "province"
                seen.add(prov)
                block = {"year": year, "label": left, "province": prov, "kind": kind, "vals": vals, "rows": []}
                blocks.append(block)
                continue
            if block is None or year is None or not left:
                raise ValueError(f"NW2490: row outside a block on page {page_no}: {left!r}")
            row = {"year": year, "name": left, "block": block, "vals": vals}
            block["rows"].append(row)
            rows.append(row)
    if not rows or grand is None or not years:
        raise ValueError("NW2490: annexure structure not recognised (fails closed)")
    return {"rows": rows, "blocks": blocks, "years": years, "grand": grand}


def _split(vals) -> dict:
    stolen = sum(v for k, v in vals.items() if isinstance(k, tuple) and k[1] == "stolen")
    lost = sum(v for k, v in vals.items() if isinstance(k, tuple) and k[1] == "lost")
    return {"stolen": stolen, "lost": lost, "total": vals.get("total", 0)}


def _types(vals) -> dict:
    return {f"{t}_{sl}": vals.get((t, sl), 0) for t in FIREARM_TYPES for sl in ("stolen", "lost")}


def _check_total(vals, where, problems):
    s = _split(vals)
    if s["stolen"] + s["lost"] != s["total"]:
        problems.append(f"{where}: stolen + lost != total")


def build_firearms(parsed: dict, stations_doc: dict) -> dict:
    problems = []
    index = {}
    for s in stations_doc["stations"]:
        for n in {s["station"], s["rnw4070_name"], s["crimewatch_name"]}:
            if n:
                index.setdefault((s["province"], normalise_name(n)), set()).add(s["station_key"])
    amap = {(p, n): (t, note) for p, n, t, note in ANNEXURE_NAME_MAP}
    records = []
    for i, r in enumerate(parsed["rows"], start=1):
        b = r["block"]
        _check_total(r["vals"], f"row {r['name']}", problems)
        entity = "p_comm" if b["kind"] == "p_comm" else "station"
        prov = b["province"]
        key, status, note = None, None, None
        if entity == "station":
            cands = index.get((prov, normalise_name(r["name"])), set())
            if len(cands) == 1:
                key, status = next(iter(cands)), "matched"
            elif (prov, r["name"]) in amap:
                target, note = amap[(prov, r["name"])]
                cands = index.get((prov, normalise_name(target)), set())
                if len(cands) == 1:
                    key, status = next(iter(cands)), "matched_annexure_rename"
                else:
                    status = "unmatched"
            else:
                status = "unmatched"
            if status == "unmatched":
                note = _unmatched_note(prov, r["name"], index)
        s = _split(r["vals"])
        records.append({
            "row_no": i,
            "financial_year": r["year"],
            "province": prov,
            "province_code": PROVINCE_CODES[prov].upper(),
            "block_label": b["label"],
            "block_kind": b["kind"],
            "entity_type": entity,
            "station_name_annexure": r["name"],
            "station_key": key,
            "match_status": status if entity == "station" else "not_joined_p_comm",
            "match_note": note,
            "stolen": s["stolen"],
            "lost": s["lost"],
            "total": s["total"],
            "by_type": _types(r["vals"]),
        })

    # Block and year checks against the printed subtotals.
    block_out = []
    for b in parsed["blocks"]:
        _check_total(b["vals"], f"block {b['label']}", problems)
        s = sum(r["vals"].get("total", 0) for r in b["rows"])
        if s != b["vals"].get("total"):
            problems.append(f"block {b['year']} {b['label']}: rows sum {s} != printed {b['vals'].get('total')}")
        block_out.append({
            "financial_year": b["year"], "block_label": b["label"], "province": b["province"],
            "block_kind": b["kind"], "printed_total": b["vals"].get("total"), "rows": len(b["rows"]),
        })
    year_out = []
    for y, vals in parsed["years"].items():
        s = _split(vals)
        rows_sum = sum(r["vals"].get("total", 0) for r in parsed["rows"] if r["year"] == y)
        blocks_sum = sum(b["vals"].get("total", 0) for b in parsed["blocks"] if b["year"] == y)
        if rows_sum != s["total"] or blocks_sum != s["total"]:
            problems.append(f"year {y}: rows {rows_sum}, blocks {blocks_sum}, printed {s['total']}")
        year_out.append({"financial_year": y, **s, "by_type": _types(vals),
                         "rows_sum": rows_sum, "blocks_sum": blocks_sum})
    g = _split(parsed["grand"])
    all_rows = sum(r["vals"].get("total", 0) for r in parsed["rows"])
    if all_rows != g["total"] or sum(y["total"] for y in year_out) != g["total"]:
        problems.append(f"grand total: rows {all_rows}, printed {g['total']}")
    for t in FIREARM_TYPES:
        for sl in ("stolen", "lost"):
            got = sum(r["vals"].get((t, sl), 0) for r in parsed["rows"])
            if got != parsed["grand"].get((t, sl), 0):
                problems.append(f"grand total {t} {sl}: rows {got} != printed {parsed['grand'].get((t, sl), 0)}")

    station_rows = [r for r in records if r["entity_type"] == "station"]
    pcomm_rows = [r for r in records if r["entity_type"] == "p_comm"]
    unmatched = Counter((r["province"], r["station_name_annexure"]) for r in station_rows if r["station_key"] is None)
    recon = {
        "annexure_rows": len(records),
        "station_rows": len(station_rows),
        "p_comm_rows": len(pcomm_rows),
        "supplementary_province_rows": sum(1 for r in records if r["block_kind"] == "supplementary_province"),
        "station_rows_matched": sum(1 for r in station_rows if r["match_status"] == "matched"),
        "station_rows_matched_annexure_rename": sum(1 for r in station_rows if r["match_status"] == "matched_annexure_rename"),
        "station_rows_unmatched": sum(unmatched.values()),
        "unmatched_station_names": [
            {"province": p, "station_name_annexure": n, "rows": c, "note": _unmatched_note(p, n, index)}
            for (p, n), c in sorted(unmatched.items())
        ],
        "printed_grand_total": g,
        "parsed_rows_total": all_rows,
        "problems": problems,
    }
    by_kind = {}
    for kind in ("province", "supplementary_province", "p_comm"):
        by_kind[kind] = sum(r["total"] for r in records if r["block_kind"] == kind)
    recon["totals_by_block_kind"] = by_kind
    return {
        "dataset": "firearm_losses",
        "title": "Official SAPS firearms stolen or lost, by station and financial year (NW2490 Annexure A)",
        "label": "Proven",
        "sources": [
            {"name": "NW2490 reply (13 Aug 2026)", "url": NW2490_URL, "published": NW2490_DATE},
            {"name": "NW2490 Annexure A: SAPS firearms", "url": NW2490_ANNEX_URL, "published": NW2490_DATE},
        ],
        "period": "2022/23 to 1 April 2026 onwards (2026/27 year to date, as printed)",
        "custody_split_note": CUSTODY_NOTE,
        "notes": [
            "Rows under a 'P COMM' block are kept separately with entity_type 'p_comm'. The annexure does not say what 'P COMM' means.",
            "Later blocks that repeat a province within 2025/26 but are not labelled 'P COMM' are marked block_kind 'supplementary_province'. Their rows are station rows, kept separate by block_kind.",
            "Station rows that do not join to a station_key are kept with station_key null and listed under unmatched_station_names.",
        ],
        "years": year_out,
        "blocks": block_out,
        "reconciliation": recon,
        "records": records,
    }


def _unmatched_note(prov, name, index) -> str:
    base = re.sub(r"\(.*?\)", "", name).strip()
    same = sorted({p for (p, n) in index if n == normalise_name(name)})
    if same:
        return f"Same name appears in the station lists under {', '.join(same)}, but the annexure lists it under {prov}; not joined across provinces."
    if base and base != name:
        hits = sorted({p for (p, n) in index if n == normalise_name(base)})
        if prov in hits:
            return (f"The annexure adds a note to '{base}', which is in the station lists for {prov}; "
                    "not joined automatically because the note makes the row ambiguous.")
        if hits:
            return f"'{base}' appears in the station lists only under {', '.join(hits)}; not joined across provinces."
        return "Annexure name carries a note; base name not found in the station lists."
    return "Name not found in the station lists (RNW4070 Annexure A or CrimeWatch SA); possibly a former station name, not mapped."


def main(argv) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    data_dir = Path(argv[2]) if len(argv) > 2 else DATA_DIR
    stations_doc = json.loads((data_dir / "stations.json").read_text(encoding="utf-8"))
    doc = build_firearms(parse_annexure(argv[1]), stations_doc)
    (data_dir / "firearm_losses.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(doc["reconciliation"], indent=1, ensure_ascii=False))
    return 1 if doc["reconciliation"]["problems"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
