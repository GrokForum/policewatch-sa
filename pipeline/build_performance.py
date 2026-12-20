"""U6: performance table from CrimeWatch SA's SAPS Q2 2026/27 station data.

Usage:
  python pipeline/build_performance.py STATIONS_LAYERS.csv SAPS_LONG.csv DISTRICTS_LAYERS.csv [data_dir]

Reads CrimeWatch SA's derived files (not copied into this repository) and writes
data/performance.json:
  - murders in Q2 2026/27 (Jul-Sep 2026) and Q2 2025/26 (Jul-Sep 2025), by
    province and nationally, from the workbook's province and national rows;
  - the sum of station rows by province, with any difference from the province
    row recorded;
  - the top 30 stations by Q2 2026/27 murders, joined to station_key from
    data/stations.json;
  - 2025/26 murder detection rate and targets-met figures, typed from the SAPS
    annual report presentation to Parliament (checked against the saved copy);
  - the minister's speech figure, quoted word for word, beside the SAPS table.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from pw_common import DATA_DIR
from station_keys import PROVINCE_CODES, station_key

SAPS_Q2_PDF = "https://www.saps.gov.za/services/downloads/2026/2026-2027_-_2nd_Quarter_WEB.pdf"
SAPS_Q2_XLSX = "https://www.saps.gov.za/services/downloads/2026/2026-2027_-_2nd_Quarter_WEB.xlsx"
SPEECH = "https://www.gov.za/news/speeches/acting-minister-firoz-cachalia-release-second-quarter-crime-statistics-20-nov-2026"
PRESENTATION = "https://pmg.org.za/files/261022SAPS_PRESENTATION_FOR_THE_SELECT_COMMIITTEE.pdf"
PMG_MEETING = "https://pmg.org.za/committee-meeting/43956/"
SPEECH_QUOTE = "between 1 July and 30 September this year, there were over 1 600 fewer murders than the same period last year"


def _int(v):
    return int(v) if v not in (None, "") else 0


def build(stations_csv, long_csv, districts_csv, stations_doc):
    layers = list(csv.DictReader(open(stations_csv, newline="", encoding="utf-8")))
    long_rows = list(csv.DictReader(open(long_csv, newline="", encoding="utf-8")))
    districts = list(csv.DictReader(open(districts_csv, newline="", encoding="utf-8")))
    problems = []

    nat = [r for r in long_rows if r["level"] == "National" and r["category"] == "Murder"]
    if len(nat) != 1:
        raise SystemExit("national murder row not found exactly once")
    national = {"murders_q2_2026_27": _int(nat[0]["q2_2026"]), "murders_q2_2025_26": _int(nat[0]["q2_2025"])}
    national["change"] = national["murders_q2_2026_27"] - national["murders_q2_2025_26"]
    national["change_percent"] = round(national["change"] / national["murders_q2_2025_26"] * 100, 1)

    prov_rows = {r["area"]: r for r in long_rows if r["level"] == "Province" and r["category"] == "Murder"}
    dist_sum = defaultdict(lambda: [0, 0])
    for d in districts:
        dist_sum[d["province"]][0] += _int(d["murder"])
        dist_sum[d["province"]][1] += _int(d["murder_q2_2025"])
    st_sum = defaultdict(lambda: [0, 0])
    for s in layers:
        st_sum[s["province"]][0] += _int(s["murder"])
        st_sum[s["province"]][1] += _int(s["murder_q2_2025"])

    provinces = []
    for prov in PROVINCE_CODES:
        r = prov_rows.get(prov)
        if r is None:
            problems.append(f"province row missing: {prov}")
            continue
        cur, prev = _int(r["q2_2026"]), _int(r["q2_2025"])
        if dist_sum[prov] != [cur, prev]:
            problems.append(f"{prov}: district rows {dist_sum[prov]} differ from province row {[cur, prev]}")
        provinces.append({
            "province": prov,
            "province_code": PROVINCE_CODES[prov].upper(),
            "murders_q2_2026_27": cur,
            "murders_q2_2025_26": prev,
            "change": cur - prev,
            "station_rows_sum_q2_2026_27": st_sum[prov][0],
            "station_rows_sum_q2_2025_26": st_sum[prov][1],
        })
    if sum(p["murders_q2_2026_27"] for p in provinces) != national["murders_q2_2026_27"]:
        problems.append("province rows do not sum to the national Q2 2026/27 total")
    if sum(p["murders_q2_2025_26"] for p in provinces) != national["murders_q2_2025_26"]:
        problems.append("province rows do not sum to the national Q2 2025/26 total")
    station_total = sum(_int(s["murder"]) for s in layers)
    if station_total != national["murders_q2_2026_27"]:
        problems.append("station rows do not sum to the national Q2 2026/27 total")

    by_key = {s["station_key"]: s for s in stations_doc["stations"] if s["in_crimewatch"]}
    ranked = sorted(layers, key=lambda s: (-_int(s["murder"]), s["province"], s["station"]))
    cutoff = _int(ranked[29]["murder"])
    ties_beyond = [s["station"] for s in ranked[30:] if _int(s["murder"]) == cutoff]
    top = []
    for i, s in enumerate(ranked[:30], 1):
        key = station_key(s["province"], s["station"])
        m = by_key.get(key)
        if m is None:
            problems.append(f"top-30 station not joined: {s['province']} {s['station']}")
        top.append({
            "rank": i,
            "station_key": key if m else None,
            "station": s["station"],
            "district": s["district"],
            "province": s["province"],
            "province_code": PROVINCE_CODES[s["province"]].upper(),
            "crimewatch_profile_path": m["crimewatch_profile_path"] if m else None,
            "murders_q2_2026_27": _int(s["murder"]),
            "murders_q2_2025_26": _int(s["murder_q2_2025"]),
        })

    diffs = [
        {
            "province": p["province"],
            "province_row": p["murders_q2_2026_27"],
            "station_rows_sum": p["station_rows_sum_q2_2026_27"],
            "difference": p["station_rows_sum_q2_2026_27"] - p["murders_q2_2026_27"],
        }
        for p in provinces if p["station_rows_sum_q2_2026_27"] != p["murders_q2_2026_27"]
    ]

    return {
        "dataset": "performance",
        "title": "SAPS performance: murders in Q2 2026/27, top-30 murder stations, and 2025/26 detection and targets",
        "label": "Proven",
        "sources": [
            {"name": "SAPS quarterly crime statistics, Q2 2026/27 (station workbook, via CrimeWatch SA's derived station, district, province and national files)", "url": SAPS_Q2_XLSX, "published": "2026-11-20"},
            {"name": "SAPS quarterly crime statistics report, Q2 2026/27", "url": SAPS_Q2_PDF, "published": "2026-11-20"},
            {"name": "Acting Minister Firoz Cachalia: release of the second quarter crime statistics (speech)", "url": SPEECH, "published": "2026-11-20"},
            {"name": "SAPS presentation to the Select Committee on Security and Justice: annual report 2025/26, achievement of predetermined targets", "url": PRESENTATION, "published": "2026-10-22"},
            {"name": "PMG meeting summary: SAPS annual report 2025/26, NCOP Security and Justice, 22 Oct 2026", "url": PMG_MEETING, "published": "2026-10-22"},
        ],
        "period": "Q2 2026/27 (July-September 2026), compared with Q2 2025/26 (July-September 2025); annual figures for 2025/26 (April 2025-March 2026)",
        "murders": {
            "label": "Proven",
            "national": national,
            "provinces": provinces,
            "station_rows_total_q2_2026_27": station_total,
            "station_rows_vs_province_rows": diffs,
        },
        "top_stations": top,
        "detection_and_targets_2025_26": {
            "label": "Proven",
            "source_url": PRESENTATION,
            "murder_detection_rate_percent": 9.5,
            "murder_detection_rate_detail": "9,50% (10 741 of 113 064)",
            "murder_detection_rate_target_percent": 60,
            "murder_detection_rate_status": "Not achieved",
            "contact_crime_detection_rate_percent": 49.25,
            "contact_crime_detection_rate_target_percent": 60,
            "targets_achieved_percent": 52.13,
            "targets_achieved_by_programme_percent": {
                "administration": 37.93,
                "visible_policing": 70.83,
                "detective_services": 40.91,
                "crime_intelligence": 58.33,
                "protection_and_security_services": 71.43,
            },
            "budget_spent_percent": 100,
            "budget_rand_billion": 120.889,
            "detectives_placed": 2444,
            "detectives_placement_target": 4000,
            "annual_murders_2024_25": 25573,
            "annual_murders_2025_26": 23171,
            "annual_murder_change_percent": -9.4,
        },
        "minister_speech_discrepancy": {
            "label": "Disputed",
            "saps_table_change": national["change"],
            "speech_quote": SPEECH_QUOTE,
            "speech_url": SPEECH,
            "speech_published": "2026-11-20",
            "note": "SAPS's own Q2 2026/27 figures show 5 590 murders in July-September 2026 against 5 794 in July-September 2025, 204 fewer (3.5%). In the speech releasing the figures, the Acting Minister said there were 'over 1 600 fewer murders than the same period last year'. The speech does not explain the difference. This site uses the SAPS table figure.",
        },
        "notes": [
            "Murder counts are charges recorded by SAPS, not court findings.",
            "Province figures are the workbook's own province rows, which equal the sum of its district rows.",
            "Station rows for two provinces do not add up to the province row; CrimeWatch SA lists the districts concerned (Amathole, City of Cape Town) as Disputed. Nationally the station rows add up to the national total.",
            "Top-30 stations are ranked by Q2 2026/27 murders from the station rows; stations with equal counts are ordered by province and name.",
            "Station-level counts are reused from CrimeWatch SA; the raw CrimeWatch SA files are not copied into this repository.",
            "Detection rates and targets-met figures are from the SAPS presentation on its 2025/26 annual report to Parliament's Select Committee on Security and Justice on 22 Oct 2026.",
        ],
        "reconciliation": {
            "station_rows": len(layers),
            "top_stations": len(top),
            "top_stations_joined": sum(1 for t in top if t["station_key"]),
            "top_30_cutoff_ties_beyond_rank_30": ties_beyond,
            "problems": problems,
        },
    }


def main(argv) -> int:
    if len(argv) < 4:
        print(__doc__)
        return 2
    data_dir = Path(argv[4]) if len(argv) > 4 else DATA_DIR
    stations_doc = json.loads((data_dir / "stations.json").read_text(encoding="utf-8"))
    doc = build(argv[1], argv[2], argv[3], stations_doc)
    (data_dir / "performance.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"national": doc["murders"]["national"], "diffs": doc["murders"]["station_rows_vs_province_rows"], "reconciliation": doc["reconciliation"]}, indent=1))
    return 1 if doc["reconciliation"]["problems"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
