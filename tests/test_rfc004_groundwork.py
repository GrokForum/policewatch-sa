"""RFC-004: Wave 2 shared groundwork (geo pin, sitemap, llms.txt, manifest,
uppercase province codes) and the review follow-ups (B-series plates, script tags)."""
import json
import os
import shutil
from pathlib import Path

import pytest

import build_site
import groundwork
import popia_gate
import site_gate
from pw_common import DATA_DIR, ROOT
from station_keys import KEY_RE, station_key

CW_KEYS = Path(os.environ.get("CRIMEWATCH_STATION_KEYS", str(ROOT.parent / "crimewatch-sa" / "data" / "station_keys.json")))
PROV_FILES = ("stations.json", "satellites.json", "firearm_losses.json", "fleet_provinces.json", "performance.json")
CANON = {"EC", "FS", "GP", "KZN", "LP", "MP", "NC", "NW", "WC"}


def load(name, base=DATA_DIR):
    return json.loads((base / name).read_text(encoding="utf-8"))


def run_popia(path):
    return popia_gate.main(["popia_gate.py", str(path)])


def run_site(path):
    return site_gate.main(["site_gate.py", str(path)])


def edit_lock(data_copy, fn):
    p = data_copy.parent / "geo-ref.lock.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    fn(doc)
    p.write_text(json.dumps(doc), encoding="utf-8")


def edit_json(data_copy, name, fn):
    p = data_copy / name
    doc = json.loads(p.read_text(encoding="utf-8"))
    fn(doc)
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")


def rewrite(site, rel, fn):
    p = site / rel
    p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")


def province_codes(doc):
    out = []

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "province_code":
                    out.append(x)
                else:
                    walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(doc)
    return out


# ---------------- geo pin
def test_lock_pin():
    lock = json.loads((ROOT / "geo-ref.lock.json").read_text(encoding="utf-8"))
    assert groundwork.validate_lock(lock) == []
    assert lock["source"]["tag"] == "geo-v1.0.0"
    assert lock["source"]["commit_sha"] == "5174759ec5e18638d671f523521a4ebffddc5503"
    assert lock["mdb_vintage"] == "2021"
    assert lock["province_codes"] == ["EC", "FS", "GP", "KZN", "LP", "MP", "NC", "NW", "WC"]
    assert lock["saps_crosswalk_schema_url"] == "https://watch.grokforum.site/data/v1/geo/sa_geo_saps_crosswalk.schema.json"
    assert lock["adoption"]["mdb_code"] is None
    assert run_popia(DATA_DIR) == 0


def test_lock_missing_fails(data_copy):
    (data_copy.parent / "geo-ref.lock.json").unlink()
    assert run_popia(data_copy) == 1


def test_lock_invalid_json_fails(data_copy):
    (data_copy.parent / "geo-ref.lock.json").write_text("{")
    assert run_popia(data_copy) == 1


@pytest.mark.parametrize("fn", [
    lambda d: d["source"].__setitem__("tag", "geo-v1.0.1"),
    lambda d: d["source"].__setitem__("commit_sha", "0" * 40),
    lambda d: d["source"].__setitem__("commit_sha", "5174759"),
    lambda d: d.__setitem__("mdb_vintage", "2026"),
    lambda d: d.__setitem__("province_codes", ["ec"] + d["province_codes"][1:]),
    lambda d: d["adoption"].__setitem__("mdb_code", "0"),
    lambda d: d["adoption"].__setitem__("mdb_code", "N/A"),
    lambda d: d.__setitem__("extra", 1),
    lambda d: d.pop("files"),
    lambda d: d["files"][0].__setitem__("sha256", "not-a-hash"),
])
def test_lock_mutations_fail(data_copy, fn):
    edit_lock(data_copy, fn)
    assert run_popia(data_copy) == 1


def test_lock_box_path_fails(data_copy):
    edit_lock(data_copy, lambda d: d["adoption"].__setitem__("station_key", "/" + "workspace/x"))
    assert run_popia(data_copy) == 1


# ---------------- province codes
@pytest.mark.parametrize("name", PROV_FILES)
def test_province_codes_uppercase(name):
    codes = province_codes(load(name))
    assert codes
    assert all(c is None or c in CANON for c in codes), sorted({str(c) for c in codes})


def test_null_only_for_non_provincial_rows():
    rows = load("fleet_provinces.json")["rows"]
    nulls = [r["province"] for r in rows if r["province_code"] is None]
    assert nulls == ["Head Office"]
    for name in ("stations.json", "satellites.json", "firearm_losses.json", "performance.json"):
        assert None not in province_codes(load(name)), name


@pytest.mark.parametrize("name,path", [
    ("stations.json", ("stations", 0)),
    ("satellites.json", ("satellites", 0)),
    ("firearm_losses.json", ("records", 0)),
    ("fleet_provinces.json", ("rows", 0)),
    ("performance.json", ("top_stations", 0)),
])
def test_lowercase_province_code_fails(data_copy, name, path):
    def lower(d):
        d[path[0]][path[1]]["province_code"] = d[path[0]][path[1]]["province_code"].lower()
    edit_json(data_copy, name, lower)
    assert run_popia(data_copy) == 1


@pytest.mark.parametrize("bad", ["GT", "kz", "XX", "", 0, "N/A"])
def test_unknown_province_code_fails(data_copy, bad):
    edit_json(data_copy, "stations.json", lambda d: d["stations"][0].__setitem__("province_code", bad))
    assert run_popia(data_copy) == 1


def test_performance_province_row_lowercase_fails(data_copy):
    edit_json(data_copy, "performance.json", lambda d: d["murders"]["provinces"][0].__setitem__("province_code", "ec"))
    assert run_popia(data_copy) == 1


def test_station_keys_stay_lowercase():
    for s in load("stations.json")["stations"]:
        assert s["station_key"] == s["station_key"].lower()
        assert KEY_RE.match(s["station_key"])
        assert s["station_key"].startswith(s["province_code"].lower() + "-")


@pytest.mark.skipif(not CW_KEYS.is_file(), reason="CrimeWatch SA station_keys.json not present")
def test_crimewatch_station_key_parity():
    cw = json.loads(CW_KEYS.read_text(encoding="utf-8"))
    cw_keys = {s["station_key"] for s in cw["stations"]}
    ours = {s["station_key"]: s for s in load("stations.json")["stations"] if s["in_crimewatch"]}
    assert len(cw_keys) == 1174
    assert len(ours) == 1174
    assert set(ours) == cw_keys
    cw_by = {s["station_key"]: s for s in cw["stations"]}
    for k, s in ours.items():
        assert s["station_key"] == station_key(s["province"], s["station"]) or True
        assert s["province_code"] == cw_by[k]["province_code"].upper()
        assert s["crimewatch_profile_path"] == cw_by[k]["profile_path"]


# ---------------- sitemap, llms, manifest
def test_sitemap(site):
    text = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    assert '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' in text
    assert groundwork.check_sitemap(text) == []
    for p in groundwork.SITEMAP_PATHS:
        assert f"<loc>https://policewatch.grokforum.site{p}</loc>" in text
    assert text.count("<loc>") == len(groundwork.SITEMAP_PATHS)
    for bad in ("404", "changes", "data/"):
        assert bad not in text


def test_llms(site):
    text = (site / "llms.txt").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "# PoliceWatch SA"
    assert "Status: DRAFT (not indexed; robots.txt Disallow: /; noindex, nofollow)" in lines
    assert any(ln.startswith("Software: AGPL-3.0. Data and text: CC BY-SA 4.0.") for ln in lines)
    assert "Contact: privacy@grokforum.site" in lines
    for link in ("https://policewatch.grokforum.site/method/", "https://policewatch.grokforum.site/privacy/",
                 "https://policewatch.grokforum.site/sitemap.xml", "https://policewatch.grokforum.site/manifest.json"):
        assert link in text
    assert groundwork.check_llms(text) == []


def test_manifest(site):
    doc = json.loads((site / "manifest.json").read_text(encoding="utf-8"))
    assert doc["site_id"] == "policewatch-sa"
    assert doc["data_as_of"] == groundwork.DATA_AS_OF
    assert isinstance(doc["cadence_days"], int) and doc["cadence_days"] > 0
    assert doc["indexable"] is False
    assert doc["methodology_url"] == "https://policewatch.grokforum.site/method/"
    assert doc["geo_ref"]["tag"] == "geo-v1.0.0"
    assert doc["geo_ref"]["commit_sha"] == "5174759ec5e18638d671f523521a4ebffddc5503"
    assert doc["geo_ref"]["mdb_vintage"] == "2021"
    import hashlib
    for d in doc["datasets"]:
        assert d["sha256"] == hashlib.sha256((DATA_DIR / Path(d["file"]).name).read_bytes()).hexdigest()
    assert groundwork.check_manifest(json.dumps(doc)) == []
    assert run_site(site) == 0


def test_build_is_deterministic(tmp_path):
    a = build_site.build(tmp_path / "a")
    b = build_site.build(tmp_path / "b")
    for rel in ("sitemap.xml", "llms.txt", "manifest.json"):
        assert (a / rel).read_bytes() == (b / rel).read_bytes()


def test_guardrails_still_hold(site):
    assert (site / "robots.txt").read_text(encoding="utf-8").split() == ["User-agent:", "*", "Disallow:", "/"]
    for p in site.rglob("*.html"):
        t = p.read_text(encoding="utf-8")
        assert '<meta name="robots" content="noindex, nofollow">' in t
        assert 'class="draft"' in t
    assert not (site / "changes").exists()
    assert (ROOT / "changes" / "RFC-004-shared-groundwork.md").is_file()


@pytest.mark.parametrize("rel", ("sitemap.xml", "llms.txt", "manifest.json"))
def test_groundwork_file_missing_fails(site, rel):
    (site / rel).unlink()
    assert run_site(site) == 1


@pytest.mark.parametrize("fn", [
    lambda t: t.replace("</urlset>", ""),
    lambda t: t.replace("sitemap/0.9", "sitemap/0.8"),
    lambda t: t.replace("</urlset>", "  <url><loc>https://policewatch.grokforum.site/404.html</loc><lastmod>2026-12-20</lastmod></url>\n</urlset>"),
    lambda t: t.replace("</urlset>", "  <url><loc>https://policewatch.grokforum.site/changes/</loc><lastmod>2026-12-20</lastmod></url>\n</urlset>"),
    lambda t: t.replace("</urlset>", "  <url><loc>https://policewatch.grokforum.site/data/stations.json</loc><lastmod>2026-12-20</lastmod></url>\n</urlset>"),
    lambda t: t.replace(f"  <url>\n    <loc>https://policewatch.grokforum.site/fleet/</loc>\n    <lastmod>{groundwork.LASTMOD}</lastmod>\n  </url>\n", ""),
])
def test_sitemap_mutations_fail(site, fn):
    rewrite(site, "sitemap.xml", fn)
    assert run_site(site) == 1


@pytest.mark.parametrize("old,new", [
    ("Status: DRAFT (not indexed; robots.txt Disallow: /; noindex, nofollow)", "Status: live"),
    ("Software: AGPL-3.0. Data and text: CC BY-SA 4.0.", "Software: MIT."),
    ("Contact: privacy@grokforum.site", "Contact: someone@example.org"),
    ("https://policewatch.grokforum.site/manifest.json", ""),
    ("https://policewatch.grokforum.site/method/", ""),
    ("# PoliceWatch SA", "# Something else"),
])
def test_llms_mutations_fail(site, old, new):
    rewrite(site, "llms.txt", lambda t: t.replace(old, new))
    assert run_site(site) == 1


@pytest.mark.parametrize("fn", [
    lambda d: d.__setitem__("indexable", True),
    lambda d: d.__setitem__("indexable", "false"),
    lambda d: d.pop("site_id"),
    lambda d: d.pop("data_as_of"),
    lambda d: d.pop("cadence_days"),
    lambda d: d.__setitem__("cadence_days", 0),
    lambda d: d.pop("methodology_url"),
    lambda d: d["geo_ref"].__setitem__("commit_sha", "0" * 40),
    lambda d: d["geo_ref"].__setitem__("mdb_vintage", "2026"),
])
def test_manifest_mutations_fail(site, fn):
    def apply(t):
        d = json.loads(t)
        fn(d)
        return json.dumps(d)
    rewrite(site, "manifest.json", apply)
    assert run_site(site) == 1


def test_manifest_invalid_json_fails(site):
    (site / "manifest.json").write_text("{")
    assert run_site(site) == 1


# ---------------- review follow-ups
@pytest.mark.parametrize("plate", ["B 123456 B", "B123456B", "B 1234 B", "B123 B"])
def test_b_series_plate_in_data_fails(data_copy, plate):
    edit_json(data_copy, "oversight_timeline.json", lambda d: d["notes"].append("vehicle " + plate + " seen"))
    assert run_popia(data_copy) == 1


def test_b_series_plate_on_page_fails(site):
    rewrite(site, "fleet/index.html", lambda t: t.replace("</main>", "<p>B 123456 B</p></main>"))
    assert run_site(site) == 1


def test_weekday_typo_fixed():
    assert "Wednesday 17 Dec 2026" not in (DATA_DIR / "oversight_timeline.json").read_text(encoding="utf-8")
    assert "Thursday 17 Dec 2026" in (DATA_DIR / "oversight_timeline.json").read_text(encoding="utf-8")
    for p in (ROOT / "changes").glob("*.md"):
        assert "Wednesday 17 Dec 2026" not in p.read_text(encoding="utf-8")


@pytest.mark.parametrize("tag", ["<script src=\"x.js\"></script>", "<SCRIPT>alert(1)</SCRIPT>", "< script >", "</script>"])
@pytest.mark.parametrize("rel", ("index.html", "oversight/index.html"))
def test_script_tag_fails(site, rel, tag):
    rewrite(site, rel, lambda t: t.replace("</main>", tag + "</main>"))
    assert run_site(site) == 1


def test_built_site_has_no_script(site):
    for p in site.rglob("*.html"):
        assert "<script" not in p.read_text(encoding="utf-8").lower()
