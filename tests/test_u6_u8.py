"""U6-U8: performance table, oversight timeline and leadership tracker."""
import csv
import json
import re
from html.parser import HTMLParser

import pytest

import build_site
import oversight_schemas as ovs
import popia_gate
import privacy_names
import site_gate
from pw_common import DATA_DIR, ROOT
from station_keys import station_key

CW = ROOT.parent / "crimewatch-sa" / "data"
NEW_JSON = ("performance.json", "oversight_timeline.json", "leadership.json")
NEW_PAGES = ("performance/index.html", "oversight/index.html", "leadership/index.html")


def load(name, base=DATA_DIR):
    return json.loads((base / name).read_text(encoding="utf-8"))


def run_popia(path):
    return popia_gate.main(["popia_gate.py", str(path)])


def run_site(path):
    return site_gate.main(["site_gate.py", str(path)])


def mutate(data_copy, name, fn):
    p = data_copy / name
    doc = json.loads(p.read_text(encoding="utf-8"))
    fn(doc)
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return data_copy


def rewrite(site, rel, fn):
    p = site / rel
    p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self._href = None
        self._buf = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href", "")
            self._buf = []

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.items.append((self._href, "".join(self._buf).strip()))
            self._href = None

    def handle_data(self, d):
        self.text.append(d)
        if self._href is not None:
            self._buf.append(d)


def anchors(path):
    a = Anchors()
    a.feed(path.read_text(encoding="utf-8"))
    return a


@pytest.fixture(scope="module")
def pf():
    return load("performance.json")


@pytest.fixture(scope="module")
def ov():
    return load("oversight_timeline.json")


@pytest.fixture(scope="module")
def ld():
    return load("leadership.json")


# ---------------- U6
def test_murder_totals(pf):
    nat = pf["murders"]["national"]
    assert nat == {"murders_q2_2026_27": 5590, "murders_q2_2025_26": 5794, "change": -204, "change_percent": -3.5}


def test_province_murders_sum_to_national(pf):
    provs = pf["murders"]["provinces"]
    nat = pf["murders"]["national"]
    assert len(provs) == 9
    assert sum(p["murders_q2_2026_27"] for p in provs) == nat["murders_q2_2026_27"] == 5590
    assert sum(p["murders_q2_2025_26"] for p in provs) == nat["murders_q2_2025_26"] == 5794
    got = {p["province"]: (p["murders_q2_2026_27"], p["murders_q2_2025_26"]) for p in provs}
    assert got == {
        "Eastern Cape": (1068, 1032), "Free State": (197, 188), "Gauteng": (1418, 1443),
        "KwaZulu-Natal": (1090, 1189), "Limpopo": (160, 194), "Mpumalanga": (242, 267),
        "North West": (223, 249), "Northern Cape": (83, 72), "Western Cape": (1109, 1160),
    }


def test_station_row_differences_recorded(pf):
    diffs = {d["province"]: d["difference"] for d in pf["murders"]["station_rows_vs_province_rows"]}
    assert diffs == {"Eastern Cape": -4, "Western Cape": 4}
    assert pf["murders"]["station_rows_total_q2_2026_27"] == 5590


@pytest.mark.skipif(not (CW / "stations_q2_2026_27_layers.csv").is_file(), reason="CrimeWatch SA files not present")
def test_performance_matches_crimewatch_files(pf):
    rows = list(csv.DictReader((CW / "stations_q2_2026_27_layers.csv").open(newline="", encoding="utf-8")))
    assert len(rows) == 1174
    assert sum(int(r["murder"]) for r in rows) == pf["murders"]["national"]["murders_q2_2026_27"]
    ranked = sorted(rows, key=lambda s: (-int(s["murder"]), s["province"], s["station"]))[:30]
    for t, s in zip(pf["top_stations"], ranked):
        assert t["station"] == s["station"] and t["province"] == s["province"]
        assert t["murders_q2_2026_27"] == int(s["murder"])


def test_top_30_joined_to_station_keys(pf):
    st = load("stations.json")
    keys = {s["station_key"]: s for s in st["stations"]}
    top = pf["top_stations"]
    assert len(top) == 30
    assert pf["reconciliation"]["top_stations_joined"] == 30
    assert pf["reconciliation"]["top_30_cutoff_ties_beyond_rank_30"] == []
    counts = [t["murders_q2_2026_27"] for t in top]
    assert counts == sorted(counts, reverse=True)
    for t in top:
        assert t["station_key"] == station_key(t["province"], t["station"])
        assert t["station_key"] in keys
        assert t["crimewatch_profile_path"] == "/stations/?station=" + t["station_key"]
    assert (top[0]["station"], top[0]["murders_q2_2026_27"]) == ("Delft", 66)
    assert (top[1]["station"], top[1]["murders_q2_2026_27"]) == ("Khayelitsha", 66)


def test_detection_and_targets(pf):
    d = pf["detection_and_targets_2025_26"]
    assert d["murder_detection_rate_percent"] == 9.5
    assert d["murder_detection_rate_target_percent"] == 60
    assert d["targets_achieved_percent"] == 52.13
    assert d["targets_achieved_by_programme_percent"]["detective_services"] == 40.91
    assert (d["detectives_placed"], d["detectives_placement_target"]) == (2444, 4000)
    assert d["label"] == "Proven"


def test_speech_discrepancy_note(pf):
    d = pf["minister_speech_discrepancy"]
    assert d["label"] == "Disputed"
    assert d["saps_table_change"] == -204
    assert d["speech_quote"] == "between 1 July and 30 September this year, there were over 1 600 fewer murders than the same period last year"
    assert "204 fewer" in d["note"] and "over 1 600 fewer murders" in d["note"]


# ---------------- U7
def test_oversight_deadlines(ov):
    d = {x["deadline"] for x in ov["deadlines"]}
    assert d == {"2026-12-31", "2027-01-25"}
    assert ov["refreshed"] == "2026-12-19"


def test_oversight_refresh_events(ov):
    by_date = {}
    for e in ov["events"]:
        by_date.setdefault(e["event_date"], []).append(e)
    adopted = [e for e in by_date["2026-12-14"] if "adopted its final report" in e["event"]]
    assert len(adopted) == 1
    cachalia = [e for e in by_date["2026-12-15"] if "Cachalia testified" in e["event"]]
    assert len(cachalia) == 1 and "13 Jan 2027" in cachalia[0]["event"]
    assert any("Mchunu disputes" in r for e in ov["events"] for r in e["responses"])
    dates = [e["event_date"] for e in ov["events"]]
    assert dates == sorted(dates)


def test_oversight_uses_initials_for_private_people(ov):
    text = json.dumps(ov, ensure_ascii=False)
    assert "B.M. (described as a political fixer)" in text
    assert "V.M. (a businessman)" in text
    assert privacy_names.findings_in_json(ov) == []


def test_link_texts_outlet_and_date(ov, ld):
    rx = re.compile(r"^[^,]+, (\d{4}-\d{2}-\d{2}|undated)$")
    for e in ov["events"]:
        for s in e["sources"]:
            assert rx.match(s["link_text"]), s["link_text"]
    for p in ld["people"]:
        for s in p["sources"]:
            assert rx.match(s["link_text"]), s["link_text"]


# ---------------- U8
def test_leadership_people(ld):
    names = [p["person"] for p in ld["people"]]
    for want in ("Lt-Gen Nhlanhla Mkhwanazi", "Firoz Cachalia", "Senzo Mchunu", "Gen Fannie Masemola", "Lt-Gen Shadrack Sibiya"):
        assert want in names
    mk = next(p for p in ld["people"] if p["person"] == "Lt-Gen Nhlanhla Mkhwanazi")
    assert "the officer whose July 2025 allegations led to the Madlanga Commission" in mk["role"]
    assert "appointed national head of the hawks" in mk["role"].lower()
    assert "whistleblower" not in json.dumps(ld).lower()
    assert "No source found by 19 Dec 2026 reports whether Parliament has been informed" in mk["status"]
    assert ld["refreshed"] == "2026-12-19"


def test_leadership_labels_valid(ld, ov, pf):
    labels = {"Proven", "Established", "Alleged", "Disputed", "Not established"}
    assert all(p["label"] in labels for p in ld["people"])
    assert all(e["label"] in labels for e in ov["events"])


# ---------------- pages
def test_new_pages_draft_noindex(site):
    for rel in NEW_PAGES:
        text = (site / rel).read_text(encoding="utf-8")
        assert '<meta name="robots" content="noindex, nofollow">' in text
        assert 'class="draft"' in text
    assert run_site(site) == 0


def test_home_links_all_sections(site):
    hrefs = {h for h, _ in anchors(site / "index.html").items}
    for h in ("/stations/", "/firearms/", "/fleet/", "/performance/", "/oversight/", "/leadership/", "/method/", "/privacy/"):
        assert h in hrefs


def test_performance_page_content(site):
    text = (site / "performance/index.html").read_text(encoding="utf-8")
    assert "5 590" in text and "5 794" in text and "204" in text
    assert "over 1 600 fewer murders" in text
    assert "9,50%" in text
    assert "https://crimewatch.grokforum.site/stations/?station=wc-delft" in text


def test_oversight_page_initials_and_links(site):
    a = anchors(site / "oversight/index.html")
    text = " ".join(a.text)
    assert "B.M. (described as a political fixer)" in text
    assert privacy_names.hits(text) == 0
    assert "adopted its final report" in text


def test_changes_not_copied(site):
    assert not (site / "changes").exists()
    assert (ROOT / "changes" / "RFC-003-performance-oversight-leadership.md").is_file()


# ---------------- negative / mutation
@pytest.mark.parametrize("name", NEW_JSON)
def test_missing_new_dataset_fails(data_copy, name):
    (data_copy / name).unlink()
    assert run_popia(data_copy) == 1


@pytest.mark.parametrize("name", NEW_JSON)
def test_empty_new_dataset_fails(data_copy, name):
    (data_copy / name).write_text("")
    assert run_popia(data_copy) == 1


@pytest.mark.parametrize("name,key", [("performance.json", "top_stations"), ("oversight_timeline.json", "events"), ("leadership.json", "people")])
def test_empty_new_list_fails(data_copy, name, key):
    assert run_popia(mutate(data_copy, name, lambda d: d.__setitem__(key, []))) == 1


@pytest.mark.parametrize("name", NEW_JSON)
def test_unexpected_new_field_fails(data_copy, name):
    assert run_popia(mutate(data_copy, name, lambda d: d.__setitem__("extra_field", 1))) == 1


def test_province_sum_mismatch_fails(data_copy):
    assert run_popia(mutate(data_copy, "performance.json", lambda d: d["murders"]["provinces"][0].__setitem__("murders_q2_2026_27", 1))) == 1


def test_top_station_unknown_key_fails(data_copy):
    def bad(d):
        d["top_stations"][0]["station_key"] = "wc-nowhere"
        d["top_stations"][0]["crimewatch_profile_path"] = "/stations/?station=wc-nowhere"
    assert run_popia(mutate(data_copy, "performance.json", bad)) == 1


def test_top_station_profile_mismatch_fails(data_copy):
    assert run_popia(mutate(data_copy, "performance.json", lambda d: d["top_stations"][0].__setitem__("crimewatch_profile_path", "/stations/?station=wc-other"))) == 1


def test_discrepancy_label_changed_fails(data_copy):
    assert run_popia(mutate(data_copy, "performance.json", lambda d: d["minister_speech_discrepancy"].__setitem__("label", "Proven"))) == 1


def test_private_name_in_oversight_fails(data_copy):
    name = "Mogo" + "tsi"
    assert run_popia(mutate(data_copy, "oversight_timeline.json", lambda d: d["events"][0].__setitem__("event", "met " + name))) == 1


def test_private_name_in_leadership_fails(data_copy):
    name = "Mat" + "lala"
    assert run_popia(mutate(data_copy, "leadership.json", lambda d: d["people"][0].__setitem__("status", "linked to " + name))) == 1


def test_private_name_inside_source_url_is_kept(ov):
    assert any(("mogo" + "tsi") in s["url"] for s in ov["sources"])
    assert privacy_names.findings_in_json(ov) == []


def test_station_named_after_surname_is_not_flagged():
    st = load("stations.json")
    assert any(s["station"] == "Mat" + "lala" for s in st["stations"])
    assert popia_gate.check_tree(DATA_DIR) == []


def test_bad_link_text_in_data_fails(data_copy):
    assert run_popia(mutate(data_copy, "oversight_timeline.json", lambda d: d["events"][0]["sources"][0].__setitem__("link_text", "Read the story"))) == 1


def test_event_link_not_in_sources_fails(data_copy):
    assert run_popia(mutate(data_copy, "leadership.json", lambda d: d["people"][0]["sources"][0].__setitem__("url", "https://example.org/x"))) == 1


def test_oversight_bad_label_fails(data_copy):
    assert run_popia(mutate(data_copy, "oversight_timeline.json", lambda d: d["events"][0].__setitem__("label", "Reported"))) == 1


def test_leadership_invalid_label_fails(data_copy):
    assert run_popia(mutate(data_copy, "leadership.json", lambda d: d["people"][0].__setitem__("label", "Confirmed"))) == 1


@pytest.mark.parametrize("name", NEW_JSON)
def test_box_path_in_new_dataset_fails(data_copy, name):
    assert run_popia(mutate(data_copy, name, lambda d: d["notes"].append("/" + "workspace/x"))) == 1


@pytest.mark.parametrize("rel", NEW_PAGES)
def test_new_page_missing_fails(site, rel):
    (site / rel).unlink()
    assert run_site(site) == 1


@pytest.mark.parametrize("rel", NEW_PAGES)
def test_new_page_without_noindex_fails(site, rel):
    rewrite(site, rel, lambda t: t.replace('<meta name="robots" content="noindex, nofollow">', ""))
    assert run_site(site) == 1


@pytest.mark.parametrize("rel", NEW_PAGES)
def test_new_page_without_draft_fails(site, rel):
    rewrite(site, rel, lambda t: t.replace('class="draft"', 'class="x"'))
    assert run_site(site) == 1


@pytest.mark.parametrize("rel", ("oversight/index.html", "leadership/index.html"))
def test_page_link_text_with_headline_fails(site, rel):
    rewrite(site, rel, lambda t: t.replace(">TimesLIVE, 2026-12-09<", ">Mchunu pushes back against report<", 1)
            if ">TimesLIVE, 2026-12-09<" in t else t.replace(">SAnews, 2026-10-29<", ">headline text here<", 1))
    assert run_site(site) == 1


@pytest.mark.parametrize("rel", NEW_PAGES)
def test_private_name_on_page_fails(site, rel):
    name = "Mogo" + "tsi"
    rewrite(site, rel, lambda t: t.replace("</main>", "<p>" + name + "</p></main>"))
    assert run_site(site) == 1


def test_schemas_clean(pf, ov, ld):
    st = load("stations.json")
    assert ovs.validate_performance(pf, st) == []
    assert ovs.validate_oversight(ov) == []
    assert ovs.validate_leadership(ld) == []
