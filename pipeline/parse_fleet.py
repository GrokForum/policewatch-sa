"""U5: province fleet table from the NW4408 reply and its Annexure A workbook.

Usage: python pipeline/parse_fleet.py NW4408_REPLY.pdf NW4408_ANNEXURE_A.xlsx [out_path]

Reads, by province:
  - fleet total and year-of-manufacture bands, from reply section (1)(b);
  - odometer bands, from reply section (1)(d);
  - vehicles booked in for maintenance or repairs, with the reason split
    (mechanical repair, panel-beating, service), from reply section (2)(a);
  - the same booked-in counts from Annexure A, counted per province.

POPIA: Annexure A lists vehicle registration numbers. The parser never stores,
prints or returns the registration column; it only counts rows per province.

Operational and unserviceable counts by province are not in NW4408. The
national figures from NW4407 (17 Sep 2026) are recorded only as cited by the
project's scoping research, because the NW4407 reply is not among the source
files; they are labelled Established, not Proven.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from pw_common import DATA_DIR
from station_keys import PROVINCE_CODES

NW4408_URL = "https://pmg.org.za/committee-question/40098/"
NW4408_DATE = "2026-08-27"
NW4407_URL = "https://pmg.org.za/committee-question/40777/"
NW4407_DATE = "2026-09-17"

YEAR_BANDS = ("before_2010", "2010_2014", "2015_2019", "2020_2024", "2025_2026")
ODO_BANDS = ("0_100000_km", "100000_200000_km", "200000_300000_km", "over_300000_km")
REASONS = ("mechanical_repair", "panel_beating", "service")
HEAD_OFFICE = "Head Office"
NUM = r"(\d{1,3}(?: \d{3})*|–|-)"


def _int(tok: str) -> int:
    tok = tok.strip()
    if tok in ("\u2013", "-"):
        return 0  # the reply prints an en dash for none
    return int(tok.replace(" ", ""))


def reply_text(pdf) -> str:
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True,
                          capture_output=True, text=True).stdout


def _section(text: str, start: str, end: str) -> str:
    i = text.find(start)
    j = text.find(end, i + 1) if i >= 0 else -1
    if i < 0 or j < 0:
        raise ValueError(f"NW4408 reply: section {start!r} not found (fails closed)")
    return text[i:j]


def _rows(section: str, names, ncols: int) -> dict:
    out = {}
    for line in section.splitlines():
        s = line.strip()
        for name in names:
            if s.startswith(name + " ") or s == name:
                toks = re.findall(NUM, s[len(name):])
                if len(toks) == ncols:
                    if name in out:
                        raise ValueError(f"NW4408 reply: duplicate row {name}")
                    out[name] = [_int(t) for t in toks]
    missing = [n for n in names if n not in out]
    if missing:
        raise ValueError(f"NW4408 reply: rows missing {missing} (fails closed)")
    return out


def parse_reply(pdf) -> dict:
    text = reply_text(pdf)
    provinces = list(PROVINCE_CODES)
    names = provinces + [HEAD_OFFICE, "Total"]
    years = _rows(_section(text, "(1)(b)", "(1)(c)"), names, 6)
    odo = _rows(_section(text, "(1)(d)", "(2)(a)"), names, 5)
    garage = _rows(_section(text, "(2)(a)", "(2)(b)"), provinces + ["National Head Garage", "Total"], 4)
    return {"years": years, "odometer": odo, "garage": garage}


def count_annexure_rows(xlsx) -> dict:
    """Count Annexure A rows per province. The registration column is never read into output."""
    import openpyxl

    wb = openpyxl.load_workbook(xlsx, read_only=True)
    ws = wb.worksheets[0]
    counts, printed, prov = {}, {}, None
    header_seen = False
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        first = row[0]
        if i == 1:
            header_seen = str(first).strip().upper() == "PROVINCE"
            continue
        if not header_seen:
            continue
        if first == "Grand Total":
            printed["Grand Total"] = row[6]
            continue
        if isinstance(first, str) and first.strip().endswith(" Total"):
            printed[first.strip()[:-6].strip()] = row[6]
            continue
        if isinstance(first, str) and first.strip():
            prov = first.strip()
        if prov is None:
            raise ValueError("Annexure A: row before any province")
        counts[prov] = counts.get(prov, 0) + 1
    if not counts:
        raise ValueError("Annexure A: no rows (fails closed)")
    return {"counted": counts, "printed_totals": printed}


ANNEX_NAMES = {
    "EASTERN CAPE": "Eastern Cape", "FREE STATE": "Free State", "GAUTENG": "Gauteng",
    "KWAZULU/NATAL": "KwaZulu-Natal", "LIMPOPO": "Limpopo", "MPUMALANGA": "Mpumalanga",
    "NAT HEAD OFFICE": HEAD_OFFICE, "NORTH WEST": "North West", "NORTHERN CAPE": "Northern Cape",
    "WESTERN CAPE": "Western Cape",
}


def build_fleet(reply: dict, annex: dict) -> dict:
    problems = []
    counted = {ANNEX_NAMES.get(k, k): v for k, v in annex["counted"].items()}
    printed = {ANNEX_NAMES.get(k, k): v for k, v in annex["printed_totals"].items() if k != "Grand Total"}
    rows = []
    for name in list(PROVINCE_CODES) + [HEAD_OFFICE]:
        y = reply["years"][name]
        o = reply["odometer"][name]
        gname = "National Head Garage" if name == HEAD_OFFICE else name
        g = reply["garage"][gname]
        fleet = y[5]
        if sum(y[:5]) != fleet:
            problems.append(f"{name}: year bands do not sum to fleet total")
        if sum(o[:4]) != o[4] or o[4] != fleet:
            problems.append(f"{name}: odometer bands do not sum to fleet total")
        if sum(g[:3]) != g[3]:
            problems.append(f"{name}: reason split does not sum to booked-in total")
        if counted.get(name) != g[3] or printed.get(name) != g[3]:
            problems.append(f"{name}: Annexure A count {counted.get(name)} / printed {printed.get(name)} != reply booked-in {g[3]}")
        rows.append({
            "province": name,
            "province_code": PROVINCE_CODES[name].upper() if name in PROVINCE_CODES else None,
            "is_province": name in PROVINCE_CODES,
            "fleet_total": fleet,
            "year_of_manufacture": dict(zip(YEAR_BANDS, y[:5])),
            "odometer": dict(zip(ODO_BANDS, o[:4])),
            "booked_in_total": g[3],
            "booked_in_by_reason": dict(zip(REASONS, g[:3])),
            "annexure_a_rows_counted": counted.get(name),
        })
    tot_fleet = reply["years"]["Total"][5]
    tot_garage = reply["garage"]["Total"][3]
    if sum(r["fleet_total"] for r in rows) != tot_fleet:
        problems.append("fleet totals by row do not sum to printed national total")
    if sum(r["booked_in_total"] for r in rows) != tot_garage:
        problems.append("booked-in totals by row do not sum to printed national total")
    if sum(counted.values()) != tot_garage or annex["printed_totals"].get("Grand Total") != tot_garage:
        problems.append("Annexure A grand total does not match reply booked-in total")
    return {
        "dataset": "fleet_provinces",
        "title": "SAPS vehicle fleet by province (NW4408) with national NW4407 figures",
        "label": "Proven",
        "sources": [
            {"name": "NW4408 reply (27 Aug 2026), sections (1)(b), (1)(d) and (2)(a)", "url": NW4408_URL, "published": NW4408_DATE},
            {"name": "NW4408 Annexure A workbook: vehicles booked in for maintenance or repairs", "url": NW4408_URL, "published": NW4408_DATE},
            {"name": "NW4407 reply (17 Sep 2026), national figures as cited in the scoping research", "url": NW4407_URL, "published": NW4407_DATE},
        ],
        "national": {
            "fleet_total": tot_fleet,
            "booked_in_total": tot_garage,
            "year_of_manufacture": dict(zip(YEAR_BANDS, reply["years"]["Total"][:5])),
            "odometer": dict(zip(ODO_BANDS, reply["odometer"]["Total"][:4])),
            "booked_in_by_reason": dict(zip(REASONS, reply["garage"]["Total"][:3])),
            "annexure_a_rows_counted": sum(counted.values()),
        },
        "nw4407_national": {
            "label": "Established",
            "as_at": "2026-08-14",
            "fleet_total": 42648,
            "operational": 35377,
            "booked_in": 6925,
            "unserviceable_board_of_survey": 1531,
            "note": "National figures only, as cited by the scoping research from NW4407. The NW4407 reply is not among the source files, so these figures were not re-read from the primary reply. Operational plus booked in plus unserviceable is 43 833, which is more than the fleet of 42 648, so the categories overlap or are counted differently; they are not added or reconciled here.",
        },
        "notes": [
            "Head Office (called National Head Garage in reply section (2)(a) and NAT HEAD OFFICE in Annexure A) is listed separately from the nine provinces.",
            "Vehicles booked in for maintenance or repairs are not the same as vehicles classified unserviceable.",
            "Station-level vehicle data is not in the primary parliamentary replies; fleet figures are province level only.",
            "Vehicle registration numbers in Annexure A are not stored.",
            "A dash in the reply is recorded as 0.",
        ],
        "reconciliation": {"problems": problems},
        "rows": rows,
    }


def main(argv) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    out = Path(argv[3]) if len(argv) > 3 else DATA_DIR / "fleet_provinces.json"
    doc = build_fleet(parse_reply(argv[1]), count_annexure_rows(argv[2]))
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"national": doc["national"], "problems": doc["reconciliation"]["problems"]}, indent=1))
    return 1 if doc["reconciliation"]["problems"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
