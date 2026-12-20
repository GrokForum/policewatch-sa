"""U3-U5: station master list, satellites, firearm losses and province fleet."""
import csv
import json
import shutil
from collections import Counter
from pathlib import Path

import pytest

import build_site
import data_schemas as ds
import popia_gate
import site_gate
from pw_common import DATA_DIR, ROOT
from station_keys import KEY_RE, SATELLITE_KEY_RE, station_key

CW_CSV = ROOT.parent / "crimewatch-sa" / "data" / "stations_q2_2026_27_layers.csv"


def load(name, base=DATA_DIR):
    return json.loads((Path(base) / name).read_text(encoding="utf-8"))


def run_popia(path):
    return popia_gate.main(["popia_gate.py", str(path)])


def mutate(data_copy, name, fn):
    p = data_copy / name
    doc = json.loads(p.read_text(encoding="utf-8"))
    fn(doc)
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return data_copy


@pytest.fixture(scope="module")
def st():
    return load("stations.json")


@pytest.fixture(scope="module")
def sat():
    return load("satellites.json")


@pytest.fixture(scope="module")
def fl():
    return load("firearm_losses.json")


@pytest.fixture(scope="module")
def fleet():
    return load("fleet_provinces.json")


# ---------------- metadata
@pytest.mark.parametrize("name", ["stations.json", "satellites.json", "firearm_losses.json", "fleet_provinces.json"])
def test_dataset_carries_sources_dates_and_label(name):
    doc = load(name)
    assert doc["label"] == "Proven"
    assert doc["sources"]
    for s in doc["sources"]:
        assert s["url"].startswith("https://")
        assert "published" in s
    if name != "stations.json":
        assert all(s["published"] for s in doc["sources"])


# ---------------- U3 stations
def test_station_reconciliation_counts(st):
    r = st["reconciliation"]
    assert r["rnw4070_annexure_a_rows"] == 1174
    assert r["crimewatch_station_rows"] == 1174
    assert (r["matched_exact"], r["matched_case_or_punctuation_only"], r["matched_by_explicit_mapping"]) == (1165, 2, 1)
    assert r["matched_total"] == 1168
    assert r["rnw4070_only"] == 6 and r["crimewatch_only"] == 6
    assert r["station_records"] == len(st["stations"]) == 1180
    counts = Counter(s["match_status"] for s in st["stations"])
    assert counts == {"exact": 1165, "case_or_punctuation_only": 2, "mapped": 1, "rnw4070_only": 6, "crimewatch_only": 6}


def test_station_keys_unique_and_well_formed(st):
    keys = [s["station_key"] for s in st["stations"]]
    assert len(keys) == len(set(keys))
    assert st["reconciliation"]["station_key_collisions"] == 0
    for s in st["stations"]:
        assert KEY_RE.match(s["station_key"]), s["station_key"]
        assert s["station_key"].startswith(s["province_code"].lower() + "-")
        if s["in_crimewatch"]:
            assert s["crimewatch_profile_path"] == "/stations/?station=" + s["station_key"]
        else:
            assert s["crimewatch_profile_path"] is None


def test_station_key_scheme_examples():
    assert station_key("Western Cape", "Khayelitsha") == "wc-khayelitsha"
    assert station_key("Gauteng", "Sandton") == "gp-sandton"
    assert station_key("KwaZulu-Natal", "A & B") == "kzn-a-and-b"


@pytest.mark.skipif(not CW_CSV.is_file(), reason="CrimeWatch SA station file not present")
def test_crimewatch_keys_zero_collisions_and_join(st):
    with CW_CSV.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1174
    keys = [station_key(r["province"], r["station"]) for r in rows]
    assert len(set(keys)) == 1174
    cw = {(r["province"], r["station"]): k for r, k in zip(rows, keys)}
    ours = {(s["province"], s["crimewatch_name"]): s for s in st["stations"] if s["in_crimewatch"]}
    assert set(ours) == set(cw)
    for k, s in ours.items():
        assert s["station_key"] == cw[k]
        cw_row = next(r for r in rows if (r["province"], r["station"]) == k)
        assert s["district"] == cw_row["district"]


def test_name_mapping_is_explicit(st):
    m = {(x["province"], x["rnw4070_name"], x["crimewatch_name"]) for x in st["name_mapping"]}
    assert m == {
        ("Eastern Cape", "Kwabhaca", "KwaBhaca"),
        ("Eastern Cape", "Maxesibeni", "MaXesibeni"),
        ("Mpumalanga", "Middelburg Mpumalanga", "Middelburg Mpumalang"),
    }
    # Kwamagoma is not silently mapped to KwaMaqoma.
    by_key = {s["station_key"]: s for s in st["stations"]}
    assert by_key["ec-kwamagoma"]["match_status"] == "rnw4070_only"
    assert by_key["ec-kwamaqoma"]["match_status"] == "crimewatch_only"
    assert by_key["ec-tafalehashe"]["match_status"] == "rnw4070_only"
    assert by_key["wc-tafalehashe"]["match_status"] == "crimewatch_only"


def test_rnw4070_ideal_posts_present(st):
    rnw = [s for s in st["stations"] if s["in_rnw4070"]]
    assert len(rnw) == 1174
    assert all(isinstance(s["ideal_posts"], int) for s in rnw)


# ---------------- U3 satellites
def test_satellite_counts(sat):
    r = sat["reconciliation"]
    assert r["annexure_b_rows"] == r["satellites"] == len(sat["satellites"]) == 195
    assert r["main_linked_exact"] == 188
    assert r["main_linked_by_mapping"] == 1
    assert r["main_not_in_station_lists"] == 6
    assert sorted(s["satellite_no"] for s in sat["satellites"]) == list(range(1, 196))


def test_satellite_keys_unique_and_distinct_from_stations(sat, st):
    keys = [s["satellite_key"] for s in sat["satellites"]]
    assert len(keys) == len(set(keys))
    assert all(SATELLITE_KEY_RE.match(k) for k in keys)
    assert not set(keys) & {s["station_key"] for s in st["stations"]}


def test_satellite_main_keys_exist(sat, st):
    station_keys = {s["station_key"] for s in st["stations"]}
    for s in sat["satellites"]:
        if s["main_station_key"] is None:
            assert s["main_match_status"] == "main_station_not_in_station_lists"
        else:
            assert s["main_station_key"] in station_keys


def test_bekkersdal_zuurbekom(sat):
    hits = [s for s in sat["satellites"] if s["satellite"] == "Zuurbekom"]
    assert len(hits) == 1
    z = hits[0]
    assert z["satellite_no"] == 48
    assert z["satellite_key"] == "gp-sat-zuurbekom"
    assert z["main_station_name_annexure_b"] == "Bekkersdal"
    assert z["main_station_key"] == "gp-bekkersdal"
    assert z["main_match_status"] == "exact"
    assert z["province"] == "Gauteng"


def test_brook_street_wrapped_row(sat):
    names = [s["satellite"] for s in sat["satellites"] if s["satellite_no"] == 53]
    assert names == ["Brook Street Berea Railway Station"]


def test_krugerdorp_mapping(sat):
    m = sat["main_station_mapping"]
    assert len(m) == 1 and m[0]["annexure_b_main"] == "Krugerdorp" and m[0]["station_list_name"] == "Krugersdorp"
    linked = [s for s in sat["satellites"] if s["main_match_status"] == "mapped"]
    assert linked and all(s["main_station_key"] == "gp-krugersdorp" for s in linked)


# ---------------- U4 firearms
def test_firearm_row_counts(fl):
    r = fl["reconciliation"]
    assert r["annexure_rows"] == len(fl["records"]) == 1362
    assert r["station_rows"] == 1351 and r["p_comm_rows"] == 11
    assert r["supplementary_province_rows"] == 22
    assert r["station_rows_matched"] == 1292
    assert r["station_rows_matched_annexure_rename"] == 2
    assert r["station_rows_unmatched"] == 57
    assert len(r["unmatched_station_names"]) == 30
    assert sum(u["rows"] for u in r["unmatched_station_names"]) == 57


def test_firearm_national_total_reconciles(fl):
    r = fl["reconciliation"]
    assert r["printed_grand_total"] == {"stolen": 2342, "lost": 181, "total": 2523}
    assert sum(x["total"] for x in fl["records"]) == 2523 == r["parsed_rows_total"]
    assert sum(x["stolen"] for x in fl["records"]) == 2342
    assert sum(x["lost"] for x in fl["records"]) == 181
    assert r["problems"] == []
    years = {y["financial_year"]: y["total"] for y in fl["years"]}
    assert years == {"2022/23": 743, "2023/24": 741, "2024/25": 572, "2025/26": 437, "2026/27": 30}
    for y in fl["years"]:
        assert y["stolen"] + y["lost"] == y["total"]
        assert sum(x["total"] for x in fl["records"] if x["financial_year"] == y["financial_year"]) == y["total"]


def test_firearm_blocks_match_printed_totals(fl):
    for b in fl["blocks"]:
        rows = [x for x in fl["records"] if x["financial_year"] == b["financial_year"] and x["block_label"] == b["block_label"]
                and x["block_kind"] == b["block_kind"]]
        # Western Cape 2025/26 has two blocks with the same label but different kinds, separated by block_kind.
        assert len(rows) == b["rows"]
        assert sum(x["total"] for x in rows) == b["printed_total"], b


def test_p_comm_separated(fl):
    pc = [x for x in fl["records"] if x["entity_type"] == "p_comm"]
    assert len(pc) == 11
    assert all(x["block_kind"] == "p_comm" and x["block_label"].startswith("P COMM") for x in pc)
    assert all(x["station_key"] is None for x in pc)
    assert sum(x["total"] for x in pc) == 12 == fl["reconciliation"]["totals_by_block_kind"]["p_comm"]
    others = [x for x in fl["records"] if x["entity_type"] == "station"]
    assert not any(x["block_label"].startswith("P COMM") for x in others)
    assert {x["entity_type"] for x in fl["records"]} == {"station", "p_comm"}


def test_firearm_station_keys_valid(fl, st):
    keys = {s["station_key"] for s in st["stations"]}
    for x in fl["records"]:
        if x["station_key"] is not None:
            assert x["station_key"] in keys
            assert x["match_status"] in ("matched", "matched_annexure_rename")
        elif x["entity_type"] == "station":
            assert x["match_status"] == "unmatched"


def test_annexure_renames_only_where_stated(fl):
    ren = {(x["station_name_annexure"], x["station_key"]) for x in fl["records"] if x["match_status"] == "matched_annexure_rename"}
    assert ren == {("FORT BEAUFORT (NOW KWAMAQOMA)", "ec-kwamaqoma"), ("MOUNT FRERE (NOW KWABHACA)", "ec-kwabhaca")}
    amb = [x for x in fl["records"] if x["station_name_annexure"] == "IKAMVELIHLE(NOW NQANQARHU)"]
    assert amb and all(x["station_key"] is None for x in amb)


def test_custody_split_note(fl):
    note = fl["custody_split_note"]
    assert "does not split" in note and "members on duty" in note and "station safes" in note


# ---------------- U5 fleet
def test_fleet_national_totals(fleet):
    n = fleet["national"]
    assert n["fleet_total"] == 42648
    assert n["booked_in_total"] == 6925 == n["annexure_a_rows_counted"]
    assert sum(r["fleet_total"] for r in fleet["rows"]) == 42648
    assert sum(r["booked_in_total"] for r in fleet["rows"]) == 6925
    assert n["year_of_manufacture"] == {"before_2010": 1875, "2010_2014": 3971, "2015_2019": 12450, "2020_2024": 18198, "2025_2026": 6154}
    assert n["odometer"] == {"0_100000_km": 11699, "100000_200000_km": 10932, "200000_300000_km": 10639, "over_300000_km": 9378}
    assert n["booked_in_by_reason"] == {"mechanical_repair": 5565, "panel_beating": 892, "service": 468}
    assert fleet["reconciliation"]["problems"] == []


def test_fleet_province_rows(fleet):
    got = {r["province"]: (r["fleet_total"], r["booked_in_total"]) for r in fleet["rows"]}
    assert got == {
        "Eastern Cape": (4046, 983), "Free State": (2541, 484), "Gauteng": (7439, 1642),
        "KwaZulu-Natal": (5226, 1416), "Limpopo": (2485, 398), "Mpumalanga": (1875, 289),
        "Northern Cape": (1636, 394), "North West": (2197, 376), "Western Cape": (5046, 863),
        "Head Office": (10157, 80),
    }
    for r in fleet["rows"]:
        assert sum(r["year_of_manufacture"].values()) == r["fleet_total"]
        assert sum(r["odometer"].values()) == r["fleet_total"]
        assert sum(r["booked_in_by_reason"].values()) == r["booked_in_total"]
        assert r["annexure_a_rows_counted"] == r["booked_in_total"]
    assert [r["province"] for r in fleet["rows"] if not r["is_province"]] == ["Head Office"]


def test_nw4407_national_labelled_established(fleet):
    n7 = fleet["nw4407_national"]
    assert n7["label"] == "Established"
    assert (n7["fleet_total"], n7["operational"], n7["booked_in"], n7["unserviceable_board_of_survey"]) == (42648, 35377, 6925, 1531)


def test_fleet_has_no_registration_fields_or_tokens(fleet):
    allowed = {"province", "province_code", "is_province", "fleet_total", "year_of_manufacture", "odometer",
               "booked_in_total", "booked_in_by_reason", "annexure_a_rows_counted"}
    for r in fleet["rows"]:
        assert set(r) == allowed
    text = (DATA_DIR / "fleet_provinces.json").read_text(encoding="utf-8")
    assert popia_gate.registration_tokens(text) == []
    assert "reg" not in json.dumps(fleet["rows"]).lower().replace("region", "")


# ---------------- draft pages
NEW_PAGES = ("stations/index.html", "firearms/index.html", "fleet/index.html")


def test_new_pages_built_with_draft_and_noindex(site):
    for rel in NEW_PAGES:
        text = (site / rel).read_text(encoding="utf-8")
        assert '<meta name="robots" content="noindex, nofollow">' in text
        assert 'class="draft"' in text
        assert "<script" not in text.lower()
    assert site_gate.check_site(site) == []


def test_stations_page_content(site):
    text = (site / "stations/index.html").read_text(encoding="utf-8")
    assert "1 168" in text and "1 180" in text
    assert "gp-sat-zuurbekom" in text and "gp-bekkersdal" in text
    assert "https://crimewatch.grokforum.site/stations/?station=gp-sandton" in text or "/stations/?station=" in text
    assert "published 2026-08-27" in text


def test_firearms_page_content(site):
    text = (site / "firearms/index.html").read_text(encoding="utf-8")
    assert "2 523" in text and "P COMM GAUTENG" in text
    assert "does not split" in text
    assert "published 2026-08-13" in text


def test_fleet_page_content(site):
    text = (site / "fleet/index.html").read_text(encoding="utf-8")
    assert "42 648" in text and "35 377" in text
    assert "Station-level vehicle data is not in the primary parliamentary replies" in text


def test_changes_not_in_build(site):
    assert not (site / "changes").exists() and not (site / "STATUS.md").exists()
    assert (ROOT / "changes").is_dir() and any((ROOT / "changes").iterdir())


@pytest.mark.parametrize("rel", NEW_PAGES)
def test_new_page_without_noindex_fails(site, rel):
    p = site / rel
    p.write_text(p.read_text().replace('<meta name="robots" content="noindex, nofollow">', ""))
    assert site_gate.main(["site_gate.py", str(site)]) == 1


@pytest.mark.parametrize("rel", NEW_PAGES)
def test_new_page_without_draft_banner_fails(site, rel):
    p = site / rel
    p.write_text(p.read_text().replace('class="draft"', 'class="x"'))
    assert site_gate.main(["site_gate.py", str(site)]) == 1


@pytest.mark.parametrize("rel", NEW_PAGES)
def test_new_page_missing_fails(site, rel):
    (site / rel).unlink()
    assert site_gate.main(["site_gate.py", str(site)]) == 1


@pytest.mark.parametrize("rel", NEW_PAGES)
def test_new_page_with_leak_fails(site, rel):
    p = site / rel
    p.write_text(p.read_text().replace("</main>", "<p>" + "/" + "workspace/leak</p></main>"))
    assert site_gate.main(["site_gate.py", str(site)]) == 1


# ---------------- negative / mutation: data gate
FILES = ("stations.json", "satellites.json", "firearm_losses.json", "fleet_provinces.json")


@pytest.mark.parametrize("name", FILES)
def test_missing_dataset_fails(data_copy, name):
    (data_copy / name).unlink()
    assert run_popia(data_copy) == 1


@pytest.mark.parametrize("name", FILES)
def test_empty_dataset_file_fails(data_copy, name):
    (data_copy / name).write_text("")
    assert run_popia(data_copy) == 1


@pytest.mark.parametrize("name,key", [("stations.json", "stations"), ("satellites.json", "satellites"),
                                      ("firearm_losses.json", "records"), ("fleet_provinces.json", "rows")])
def test_empty_record_list_fails(data_copy, name, key):
    assert run_popia(mutate(data_copy, name, lambda d: d.__setitem__(key, []))) == 1


@pytest.mark.parametrize("name", FILES)
def test_unexpected_top_level_field_fails(data_copy, name):
    assert run_popia(mutate(data_copy, name, lambda d: d.__setitem__("extra_field", 1))) == 1


def test_unexpected_station_field_fails(data_copy):
    assert run_popia(mutate(data_copy, "stations.json", lambda d: d["stations"][0].__setitem__("officer_name", "x"))) == 1


def test_unexpected_satellite_field_fails(data_copy):
    assert run_popia(mutate(data_copy, "satellites.json", lambda d: d["satellites"][0].__setitem__("officer_name", "x"))) == 1


def test_unexpected_firearm_field_fails(data_copy):
    assert run_popia(mutate(data_copy, "firearm_losses.json", lambda d: d["records"][0].__setitem__("member", "x"))) == 1


@pytest.mark.parametrize("field", ["reg_no", "registration", "vehicle_desc"])
def test_unexpected_fleet_column_fails(data_copy, field):
    assert run_popia(mutate(data_copy, "fleet_provinces.json", lambda d: d["rows"][0].__setitem__(field, "x"))) == 1


@pytest.mark.parametrize("token", ["ZZZ999Z", "ZZ99ZZZZ", "ZZZ999ZZ", "ZZ999999"])
def test_fleet_registration_token_fails(data_copy, token):
    assert run_popia(mutate(data_copy, "fleet_provinces.json", lambda d: d["notes"].append("vehicle " + token))) == 1


def test_fleet_registration_in_key_fails(data_copy):
    assert run_popia(mutate(data_copy, "fleet_provinces.json", lambda d: d["national"].__setitem__("ZZZ999Z", 1))) == 1


def test_duplicate_station_key_fails(data_copy):
    def dup(d):
        d["stations"][1]["station_key"] = d["stations"][0]["station_key"]
    assert run_popia(mutate(data_copy, "stations.json", dup)) == 1


def test_bad_station_key_format_fails(data_copy):
    assert run_popia(mutate(data_copy, "stations.json", lambda d: d["stations"][0].__setitem__("station_key", "XX-addo"))) == 1


def test_satellite_pointing_to_missing_station_fails(data_copy):
    assert run_popia(mutate(data_copy, "satellites.json", lambda d: d["satellites"][0].__setitem__("main_station_key", "gp-nowhere"))) == 1


def test_bekkersdal_link_broken_fails(data_copy):
    def brk(d):
        for s in d["satellites"]:
            if s["satellite"] == "Zuurbekom":
                s["main_station_key"] = "gp-nowhere"
    assert run_popia(mutate(data_copy, "satellites.json", brk)) == 1


def test_firearm_row_sum_mismatch_fails(data_copy):
    assert run_popia(mutate(data_copy, "firearm_losses.json", lambda d: d["records"][0].__setitem__("total", 99))) == 1


def test_firearm_dropped_row_fails_reconciliation(data_copy):
    assert run_popia(mutate(data_copy, "firearm_losses.json", lambda d: d["records"].pop())) == 1


def test_firearm_unknown_station_key_fails(data_copy):
    def bad(d):
        r = next(x for x in d["records"] if x["station_key"])
        r["station_key"] = "gp-nowhere"
    assert run_popia(mutate(data_copy, "firearm_losses.json", bad)) == 1


def test_p_comm_mixed_into_stations_fails(data_copy):
    def mix(d):
        r = next(x for x in d["records"] if x["entity_type"] == "p_comm")
        r["entity_type"] = "station"
    assert run_popia(mutate(data_copy, "firearm_losses.json", mix)) == 1


def test_custody_note_removed_fails(data_copy):
    assert run_popia(mutate(data_copy, "firearm_losses.json", lambda d: d.__setitem__("custody_split_note", ""))) == 1


def test_fleet_band_sum_mismatch_fails(data_copy):
    assert run_popia(mutate(data_copy, "fleet_provinces.json", lambda d: d["rows"][0]["odometer"].__setitem__("over_300000_km", 1))) == 1


def test_fleet_national_mismatch_fails(data_copy):
    assert run_popia(mutate(data_copy, "fleet_provinces.json", lambda d: d["national"].__setitem__("fleet_total", 42649))) == 1


@pytest.mark.parametrize("name", FILES)
def test_identity_number_in_dataset_fails(data_copy, name):
    assert run_popia(mutate(data_copy, name, lambda d: d["notes"].append("ID " + "800101" + "5009087"))) == 1


@pytest.mark.parametrize("name", FILES)
def test_box_path_in_dataset_fails(data_copy, name):
    assert run_popia(mutate(data_copy, name, lambda d: d["notes"].append("/" + "workspace/x"))) == 1


def test_build_refuses_when_data_gate_fails(data_copy):
    (data_copy / "fleet_provinces.json").write_text("{}")
    with pytest.raises(SystemExit):
        build_site.build(data_copy.parent / "out", data_copy / "sources.json")


def test_schema_validators_report_clean_data(st, sat, fl, fleet):
    assert ds.validate_stations(st) == []
    assert ds.validate_satellites(sat, st) == []
    assert ds.validate_firearms(fl, st) == []
    assert ds.validate_fleet(fleet) == []
