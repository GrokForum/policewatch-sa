"""RFC-005: Wave 3 expansion tests.

Covers:
  - data/ipid_oversight.json + /ipid/index.html (IPID 2025/26 Annual Report)
  - pipeline/build_scorecard.py + data/station_scorecard.json + /scorecard/index.html (U10)
  - data/politician_links.json + PoliticianWatch feed section on /oversight/index.html (U11)
  - RFC-004 follow-ups: lettered SAPS B-series plates & removal of hard-coded worktree path
  - Negative/mutation checks for every new gate rule.
"""
import hashlib
import json
import shutil
from pathlib import Path

import pytest

import build_scorecard
import build_site
import groundwork
import popia_gate
import privacy_names
import site_gate
from pw_common import DATA_DIR, ROOT, personal_info_findings


def load(name, base=DATA_DIR):
    return json.loads((base / name).read_text(encoding="utf-8"))


def run_popia(path):
    return popia_gate.main(["popia_gate.py", str(path)])


def run_site(path):
    return site_gate.main(["site_gate.py", str(path)])


def copy_data(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(DATA_DIR, d)
    shutil.copy2(ROOT / "geo-ref.lock.json", tmp_path / "geo-ref.lock.json")
    return d


def edit_json(data_copy, name, fn):
    p = data_copy / name
    doc = json.loads(p.read_text(encoding="utf-8"))
    fn(doc)
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")


# ---------------- IPID 2025/26 oversight dataset
def test_ipid_verified_primary_figures():
    doc = load("ipid_oversight.json")
    assert doc["dataset"] == "ipid_oversight"
    assert doc["label"] == "Proven"
    assert doc["signed_date"] == "2026-08-21"
    assert len(doc["intake_by_classification"]) == 11
    assert len(doc["intake_by_province"]) == 9
    rec = doc["reconciliation"]
    assert rec["intake_2024_25_total"] == 5497
    assert rec["intake_2025_26_total"] == 5259
    assert rec["intake_2025_26_saps"] == 4992
    assert rec["intake_2025_26_mps"] == 104
    assert sum(r["incidents_2025_26"] for r in doc["intake_by_classification"]) == 5259
    assert sum(r["incidents_2024_25"] for r in doc["intake_by_classification"]) == 5497
    assert sum(r["incidents_2025_26"] for r in doc["intake_by_province"]) == 5259
    assert sum(r["incidents_2024_25"] for r in doc["intake_by_province"]) == 5497
    disc = doc["disciplinary_outcomes"]
    assert disc["saps_recommendations_total"] == 2336
    assert disc["saps_recommendations_positive"] == 1509
    assert disc["saps_recommendations_negative"] == 827
    assert sum(disc["saps_negative_feedback"].values()) == 827
    assert disc["disciplinary_convictions_total"] == 277
    assert disc["disciplinary_acquittals_total"] == 85
    crim = doc["criminal_outcomes"]
    assert crim["npa_referrals_total"] == 2081
    assert sum(crim["npa_outcomes"].values()) == 2081
    assert crim["criminal_convictions_total"] == 84
    assert crim["criminal_acquittals_total"] == 72


@pytest.mark.parametrize("mut", [
    lambda d: d["intake_by_classification"][0].__setitem__("incidents_2025_26", 187),
    lambda d: d["intake_by_province"][0].__setitem__("incidents_2025_26", 718),
    lambda d: d["intake_by_province"][0].__setitem__("province_code", "ec"),
    lambda d: d["disciplinary_outcomes"].__setitem__("saps_recommendations_total", 9999),
    lambda d: d["criminal_outcomes"]["npa_outcomes"].__setitem__("prosecute", 75),
    lambda d: d.__setitem__("extra_unreviewed_field", True),
])
def test_ipid_mutations_fail_popia_gate(tmp_path, mut):
    d = copy_data(tmp_path)
    edit_json(d, "ipid_oversight.json", mut)
    assert run_popia(d) == 1


# ---------------- U10: Station scorecard pilot
def test_scorecard_builder_is_deterministic_and_matches_committed():
    rebuilt = build_scorecard.build_scorecard(DATA_DIR)
    committed = load("station_scorecard.json")
    assert rebuilt == committed
    assert len(committed["stations"]) == 30
    assert "province" in committed["fleet_scope_note"].lower()
    st_keys = {s["station_key"] for s in load("stations.json")["stations"]}
    for row in committed["stations"]:
        assert row["station_key"] in st_keys
        assert row["province_code"] == row["province_code"].upper()
        assert row["nw2490_firearms_stolen"] + row["nw2490_firearms_lost"] == row["nw2490_firearms_total"]
        assert row["crimewatch_profile_path"] == f"/stations/?station={row['station_key']}"


@pytest.mark.parametrize("mut", [
    lambda d: d["stations"][0].__setitem__("nw2490_firearms_total", 999),
    lambda d: d["stations"][0].__setitem__("station_key", "wc-not-a-real-station"),
    lambda d: d["stations"].pop(),
    lambda d: d.__setitem__("fleet_scope_note", "omitted"),
    lambda d: d["reconciliation"].__setitem__("satellites_sum", 999),
])
def test_scorecard_mutations_fail_popia_gate(tmp_path, mut):
    d = copy_data(tmp_path)
    edit_json(d, "station_scorecard.json", mut)
    assert run_popia(d) == 1


# ---------------- U11: PoliticianWatch link feed
def test_politician_links_schema_and_privacy():
    doc = load("politician_links.json")
    assert doc["dataset"] == "politician_links"
    assert len(doc["links"]) >= 5
    assert "politician_links.json" in privacy_names.CHECKED_FILES
    assert privacy_names.findings_in_json(doc) == []
    for item in doc["links"]:
        assert item["link_id"].startswith("pw-link-")
        assert item["label"] in ("Proven", "Established", "Alleged", "Disputed", "Not established")
        assert len(item["sources"]) >= 1


@pytest.mark.parametrize("mut", [
    lambda d: d["links"][0].__setitem__("link_id", "bad-id"),
    lambda d: d["links"][0].__setitem__("label", "Unconfirmed"),
    lambda d: d["links"][0]["sources"][0].__setitem__("url", "https://example.org/unlisted"),
    lambda d: d["links"][0]["sources"][0].__setitem__("link_text", "Click here"),
    lambda d: d["links"][0].__setitem__("extra", "nope"),
])
def test_politician_links_mutations_fail_popia_gate(tmp_path, mut):
    d = copy_data(tmp_path)
    edit_json(d, "politician_links.json", mut)
    assert run_popia(d) == 1


def test_politician_links_private_name_fails_popia_gate(tmp_path):
    # Construct the surname at runtime from its character codes so the test
    # file never contains a private person's name in cleartext.
    private_token = "".join(chr(c) for c in (109, 111, 103, 111, 116, 115, 105))
    d = copy_data(tmp_path)
    edit_json(d, "politician_links.json", lambda doc: doc["links"][0].__setitem__(
        "link_summary", f"Association with {private_token} noted."
    ))
    assert run_popia(d) == 1


# ---------------- Built site pages, sitemap, llms, manifest
def test_wave3_site_pages_and_groundwork(tmp_path):
    site = build_site.build(tmp_path / "site")
    assert run_site(site) == 0

    ipid_html = (site / "ipid" / "index.html").read_text(encoding="utf-8")
    assert "5 259" in ipid_html
    assert "2 081" in ipid_html
    assert "noindex, nofollow" in ipid_html
    assert 'class="draft"' in ipid_html

    sc_html = (site / "scorecard" / "index.html").read_text(encoding="utf-8")
    assert "province level only" in sc_html.lower()
    assert "wc-delft" in sc_html
    assert "noindex, nofollow" in sc_html
    assert 'class="draft"' in sc_html

    ov_html = (site / "oversight" / "index.html").read_text(encoding="utf-8")
    assert "data/politician_links.json" in ov_html
    assert "pw-link-01" in ov_html

    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert sitemap.count("<loc>") == 11
    assert "<loc>https://policewatch.grokforum.site/ipid/</loc>" in sitemap
    assert "<loc>https://policewatch.grokforum.site/scorecard/</loc>" in sitemap

    llms = (site / "llms.txt").read_text(encoding="utf-8")
    assert "https://policewatch.grokforum.site/ipid/" in llms
    assert "https://policewatch.grokforum.site/scorecard/" in llms

    manifest = json.loads((site / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["data_as_of"] == "2026-12-27"
    ds_ids = {d["id"] for d in manifest["datasets"]}
    assert {"ipid_oversight", "station_scorecard", "politician_links"}.issubset(ds_ids)
    assert len(manifest["datasets"]) == 11
    for entry in manifest["datasets"]:
        want = hashlib.sha256((DATA_DIR / Path(entry["file"]).name).read_bytes()).hexdigest()
        assert entry["sha256"] == want


@pytest.mark.parametrize("rel", ("ipid/index.html", "scorecard/index.html"))
def test_wave3_missing_page_fails_site_gate(tmp_path, rel):
    site = build_site.build(tmp_path / "site")
    (site / rel).unlink()
    assert run_site(site) == 1


# ---------------- RFC-004 follow-ups
@pytest.mark.parametrize("plate", ("BBD 123 B", "BB 1234 B", "BBD123B", "BC 12345 B"))
def test_lettered_saps_b_series_plates_blocked(tmp_path, plate):
    assert personal_info_findings(f"Vehicle {plate} logged", "sample")
    d = copy_data(tmp_path)
    edit_json(d, "ipid_oversight.json", lambda doc: doc["notes"].append(f"Ref {plate}"))
    assert run_popia(d) == 1

    site = build_site.build(tmp_path / "site")
    p = site / "ipid" / "index.html"
    p.write_text(p.read_text(encoding="utf-8").replace("</body>", f"<p>{plate}</p></body>"), encoding="utf-8")
    assert run_site(site) == 1


def test_rfc004_test_has_no_hardcoded_worktree_folder_name():
    src = (ROOT / "tests" / "test_rfc004_groundwork.py").read_text(encoding="utf-8")
    assert "crimewatch-sa-wt-trends-stations" not in src
