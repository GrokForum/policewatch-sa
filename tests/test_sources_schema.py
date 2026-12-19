import copy
import json
import re
from pathlib import Path

import sources_schema as ss
from pw_common import ROOT, SOURCES_PATH

SECTION3_IDS = [
    "saps-quarterly-crime-stats", "saps-annual-reports", "pmg-portfolio-committee-police",
    "pmg-questions-minister-police", "parliament-questions-written-reply", "ipid",
    "madlanga-commission-official", "madlanga-commission-archive", "auditor-general",
    "civilian-secretariat-police", "parliament-ad-hoc-committee", "presidency-govza",
    "media", "social-media-leads",
]


def load():
    return json.loads(SOURCES_PATH.read_text(encoding="utf-8"))


def test_committed_register_is_valid():
    assert ss.validate_register(load()) == []


def test_register_has_the_fourteen_section3_sources():
    assert [s["id"] for s in load()["sources"]] == SECTION3_IDS


def test_every_source_has_the_required_fields():
    for s in load()["sources"]:
        for k in ss.REQUIRED_FIELDS:
            assert k in s, (s["id"], k)


def test_all_urls_are_https_and_unique_across_register():
    urls = []
    for s in load()["sources"]:
        if s["url"]:
            urls.append(s["url"])
        urls.extend(s["extra_urls"])
    assert urls and all(u.startswith("https://") for u in urls)
    assert len(urls) == len(set(urls))


def test_last_checked_dates_not_after_register_test_date():
    doc = load()
    for s in doc["sources"]:
        if s["last_checked"] is not None:
            assert s["last_checked"] <= doc["last_tested"], s["id"]


def test_untested_source_has_null_last_checked():
    by_id = {s["id"]: s for s in load()["sources"]}
    assert by_id["parliament-ad-hoc-committee"]["last_checked"] is None
    assert by_id["parliament-ad-hoc-committee"]["status"] == "untested"


def test_nw2490_custody_split_gap_is_recorded():
    by_id = {s["id"]: s for s in load()["sources"]}
    note = by_id["pmg-questions-minister-police"]["notes"]
    assert "does not split" in note and "station safes" in note


# ---- negative schema cases
def mutate(fn):
    doc = copy.deepcopy(load())
    fn(doc)
    return ss.validate_register(doc)


def test_empty_sources_fails():
    assert mutate(lambda d: d.__setitem__("sources", []))


def test_sources_not_a_list_fails():
    assert mutate(lambda d: d.__setitem__("sources", {}))


def test_unexpected_top_level_field_fails():
    assert mutate(lambda d: d.__setitem__("owner", "x"))


def test_unexpected_source_field_fails():
    assert mutate(lambda d: d["sources"][0].__setitem__("contact_person", "x"))


def test_missing_required_field_fails():
    assert mutate(lambda d: d["sources"][0].pop("cadence"))


def test_duplicate_id_fails():
    assert mutate(lambda d: d["sources"][1].__setitem__("id", d["sources"][0]["id"]))


def test_bad_id_fails():
    assert mutate(lambda d: d["sources"][0].__setitem__("id", "Bad ID"))


def test_http_url_fails():
    assert mutate(lambda d: d["sources"][0].__setitem__("url", "http://www.saps.gov.za/"))


def test_bad_extra_url_fails():
    assert mutate(lambda d: d["sources"][0]["extra_urls"].append("not a url"))


def test_unknown_status_fails():
    assert mutate(lambda d: d["sources"][0].__setitem__("status", "maybe"))


def test_unknown_fetch_method_fails():
    assert mutate(lambda d: d["sources"][0].__setitem__("fetch_method", "wget"))


def test_bad_date_fails():
    assert mutate(lambda d: d["sources"][0].__setitem__("last_checked", "9 Dec 2026"))
    assert mutate(lambda d: d["sources"][0].__setitem__("last_checked", "2026-02-30"))


def test_null_last_checked_only_when_untested():
    assert mutate(lambda d: d["sources"][0].__setitem__("last_checked", None))


def test_null_url_without_extra_urls_fails():
    def f(d):
        d["sources"][1]["url"] = None
    assert mutate(f)


def test_top_level_list_fails():
    assert ss.validate_register([])


def test_load_register_errors(tmp_path):
    import pytest
    empty = tmp_path / "sources.json"
    empty.write_text("")
    with pytest.raises(ss.RegisterError):
        ss.load_register(empty)
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(ss.RegisterError):
        ss.load_register(bad)
    with pytest.raises(ss.RegisterError):
        ss.load_register(tmp_path / "missing.json")
