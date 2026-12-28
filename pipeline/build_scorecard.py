"""Build data/station_scorecard.json (U10: station scorecard pilot).

Deterministically joins the top-30 murder stations from data/performance.json
with NW2490 Annexure A firearm losses (data/firearm_losses.json), designated
satellite counts (data/satellites.json), and master station metadata
(data/stations.json) using canonical <prov>-<station-slug> station keys.

Vehicle fleet data is province-level only (data/fleet_provinces.json) and is
not joined at station level.

Usage: python3 pipeline/build_scorecard.py [data_dir]
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from pw_common import DATA_DIR


def build_scorecard(data_dir: Path = DATA_DIR) -> dict:
    data_dir = Path(data_dir)
    perf = json.loads((data_dir / "performance.json").read_text(encoding="utf-8"))
    stations_doc = json.loads((data_dir / "stations.json").read_text(encoding="utf-8"))
    firearms_doc = json.loads((data_dir / "firearm_losses.json").read_text(encoding="utf-8"))
    sats_doc = json.loads((data_dir / "satellites.json").read_text(encoding="utf-8"))

    st_by_key = {s["station_key"]: s for s in stations_doc["stations"]}

    fa_totals = defaultdict(lambda: {"stolen": 0, "lost": 0, "total": 0})
    for rec in firearms_doc["records"]:
        key = rec.get("station_key")
        if key and rec.get("entity_type") == "station":
            fa_totals[key]["stolen"] += rec["stolen"]
            fa_totals[key]["lost"] += rec["lost"]
            fa_totals[key]["total"] += rec["total"]

    sat_counts = Counter()
    for sat in sats_doc["satellites"]:
        mkey = sat.get("main_station_key")
        if mkey:
            sat_counts[mkey] += 1

    rows = []
    for top in perf["top_stations"]:
        key = top["station_key"]
        st = st_by_key[key]
        fa = fa_totals[key]
        rows.append({
            "rank": top["rank"],
            "station_key": key,
            "station": st["station"],
            "district": top["district"],
            "province": top["province"],
            "province_code": top["province_code"],
            "q2_2026_27_murders": top["murders_q2_2026_27"],
            "q2_2025_26_murders": top["murders_q2_2025_26"],
            "nw2490_firearms_total": fa["total"],
            "nw2490_firearms_stolen": fa["stolen"],
            "nw2490_firearms_lost": fa["lost"],
            "satellite_count": sat_counts.get(key, 0),
            "ideal_posts": st["ideal_posts"],
            "crimewatch_profile_path": top["crimewatch_profile_path"],
        })

    return {
        "dataset": "station_scorecard",
        "title": "Station scorecard pilot: top-30 murder stations joined with firearm losses and satellites",
        "label": "Proven",
        "period": perf["period"],
        "sources": [
            {
                "name": "SAPS Q2 2026/27 station murder counts via CrimeWatch SA (data/performance.json)",
                "url": "https://www.saps.gov.za/services/crimestats.php",
                "published": "2026-11-20",
            },
            {
                "name": "NW2490 Annexure A: official SAPS firearms stolen or lost by station (2022/23 to 2026/27 YTD)",
                "url": "https://pmg.org.za/files/RNW2490-2026-08-13-Annexure_A.pdf",
                "published": "2026-08-13",
            },
            {
                "name": "RNW4070 Annexures A and B: ideal posts and designated satellite stations",
                "url": "https://pmg.org.za/committee-question/40096/",
                "published": "2026-08-27",
            },
        ],
        "fleet_scope_note": "Vehicle fleet data (NW4408 / NW4407) is available at province level only. No primary station-level vehicle fleet dataset is published in our records, so fleet figures are intentionally omitted from this station scorecard.",
        "reconciliation": {
            "stations_count": len(rows),
            "q2_2026_27_murders_sum": sum(r["q2_2026_27_murders"] for r in rows),
            "nw2490_firearms_total_sum": sum(r["nw2490_firearms_total"] for r in rows),
            "nw2490_firearms_stolen_sum": sum(r["nw2490_firearms_stolen"] for r in rows),
            "nw2490_firearms_lost_sum": sum(r["nw2490_firearms_lost"] for r in rows),
            "satellites_sum": sum(r["satellite_count"] for r in rows),
            "stations_with_firearm_losses": sum(1 for r in rows if r["nw2490_firearms_total"] > 0),
            "stations_with_satellites": sum(1 for r in rows if r["satellite_count"] > 0),
        },
        "notes": [
            "Pilot scope: the 30 stations with the highest recorded murder counts in SAPS Q2 2026/27 (July-September 2026), joined deterministically on canonical <prov>-<station-slug> station_key.",
            "nw2490_firearms_total sums all station-entity rows in NW2490 Annexure A (2022/23 through 2026/27 YTD) matching that station_key; 0 means no NW2490 Annexure A loss row matched that station_key.",
            "satellite_count counts designated satellite police stations in RNW4070 Annexure B whose main_station_key equals station_key; 0 means no designated satellite is linked to that station.",
            "Vehicle fleet data is province-level only (see /fleet/); there is no primary station-level vehicle dataset.",
            "Murder counts are SAPS-recorded charges, not court findings. Firearm totals do not split duty losses from station-safe thefts.",
        ],
        "stations": rows,
    }


def write_scorecard(data_dir: Path = DATA_DIR) -> Path:
    data_dir = Path(data_dir)
    doc = build_scorecard(data_dir)
    dest = data_dir / "station_scorecard.json"
    dest.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dest


def main(argv) -> int:
    data_dir = Path(argv[1]) if len(argv) > 1 else DATA_DIR
    dest = write_scorecard(data_dir)
    print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
