import json

import pytest

import build_site
import popia_gate

ARCHIVE = {
    "link_text": "Madlanga Commission archive (independent), 2026-12-09",
    "url": "https://madlangacommission.co.za/hearings/day-204",
}
NEWS = {
    "link_text": "Daily Maverick, 2026-12-09",
    "url": "https://www.dailymaverick.co.za/article/2026-12-09-destroy-their-system-man-disrupts-madlanga-commission-forced-out-while-shouting/",
}
OFFICIAL = {
    "link_text": "Madlanga Commission (official), undated",
    "url": "https://criminaljusticecommission.org.za/",
}


def edit(data_dir, name, mutate):
    path = data_dir / name
    doc = json.loads(path.read_text(encoding="utf-8"))
    mutate(doc)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def set_sources(data_dir, sources):
    def mutate(doc):
        doc["events"][4]["sources"] = sources
        known = {s["url"] for s in doc["sources"]}
        for s in sources:
            if s["url"] not in known:
                doc["sources"].append({
                    "name": s["link_text"].split(",")[0],
                    "url": s["url"],
                    "published": None,
                })
                known.add(s["url"])
    edit(data_dir, "oversight_timeline.json", mutate)


def test_lone_archive_source_blocks_build(data_copy, tmp_path):
    set_sources(data_copy, [ARCHIVE])
    with pytest.raises(SystemExit):
        build_site.build(tmp_path / "site", data_copy / "sources.json")


def test_archive_beside_official_source_passes(data_copy, tmp_path):
    set_sources(data_copy, [OFFICIAL, ARCHIVE])
    assert popia_gate.check_tree(data_copy) == []
    out = build_site.build(tmp_path / "site", data_copy / "sources.json")
    html = (out / "oversight" / "index.html").read_text(encoding="utf-8")
    assert OFFICIAL["url"] in html
    assert ARCHIVE["link_text"] in html


@pytest.mark.parametrize("name,key,index", [
    ("leadership.json", "people", 8),
    ("oversight_timeline.json", "events", 4),
    ("oversight_timeline.json", "events", 5),
    ("oversight_timeline.json", "events", 6),
    ("oversight_timeline.json", "events", 9),
    ("politician_links.json", "links", 3),
])
def test_each_corrected_item_requires_another_source(data_copy, name, key, index):
    assert popia_gate.check_tree(data_copy) == []

    def mutate(doc):
        item = doc[key][index]
        item["sources"] = [s for s in item["sources"] if "madlangacommission.co.za" in s["url"]]
    edit(data_copy, name, mutate)
    failures = popia_gate.check_tree(data_copy)
    assert any(f.startswith(f"{name}.{key}[{index}].sources:") for f in failures)


@pytest.mark.parametrize("field,lone,companion", [
    ("sources", [ARCHIVE], OFFICIAL),
    ("source_urls", [ARCHIVE["url"]], OFFICIAL["url"]),
    ("source_ids", ["madlanga-commission-archive"], "madlanga-commission-official"),
    ("source_url", ARCHIVE["url"], None),
    ("source_id", "madlanga-commission-archive", None),
    ("source", ARCHIVE, None),
])
def test_nested_and_referenced_sources(data_copy, field, lone, companion):
    import secondary_sources
    register = {s["id"]: s for s in json.loads((data_copy / "sources.json").read_text())["sources"]}
    domains = ["madlangacommission.co.za"]
    doc = {"outer": [{"inner": {field: lone}}]}
    assert secondary_sources.check_document(doc, "x.json", domains, register)
    if companion is not None:
        doc["outer"][0]["inner"][field] = [companion, *lone]
        assert secondary_sources.check_document(doc, "x.json", domains, register) == []


@pytest.mark.parametrize("companion", [
    {"link_text": "Another archive, undated", "url": "https://www.madlangacommission.co.za/documents"},
    {"link_text": "Empty, undated", "url": ""},
    None,
    "unknown-source-id",
    "javascript:alert(1)",
])
def test_invalid_companion_does_not_satisfy_check(companion):
    import secondary_sources
    doc = {"sources": [ARCHIVE, companion]}
    assert secondary_sources.check_document(doc, "x.json", ["madlangacommission.co.za"], {})


@pytest.mark.parametrize("url", [
    "https://MADLANGACOMMISSION.CO.ZA/hearings/day-204",
    "https://madlangacommission.co.za./hearings/day-204",
    "https://sub.madlangacommission.co.za:443/hearings/day-204",
    "//madlangacommission.co.za/hearings/day-204",
])
def test_archive_domain_variants_are_detected(url):
    import secondary_sources
    assert secondary_sources.is_secondary(url, ["madlangacommission.co.za"])


def test_similar_domain_is_not_treated_as_archive():
    import secondary_sources
    domains = ["madlangacommission.co.za"]
    assert not secondary_sources.is_secondary("https://notmadlangacommission.co.za/", domains)
    assert not secondary_sources.is_secondary("https://www.gov.za/?ref=madlangacommission.co.za", domains)


def test_domains_are_read_from_data_file(data_copy):
    set_sources(data_copy, [NEWS])
    edit(data_copy, "secondary_only_domains.json", lambda d: d["domains"].append("www.dailymaverick.co.za"))
    failures = popia_gate.check_tree(data_copy)
    assert any(f.startswith("oversight_timeline.json.events[4].sources:") for f in failures)


@pytest.mark.parametrize("content", [
    None,
    "{invalid",
    '{"description": "x", "domains": "madlangacommission.co.za"}',
    '{"description": "x", "domains": ["https://madlangacommission.co.za"]}',
])
def test_missing_or_invalid_domain_list_fails_closed(data_copy, content):
    path = data_copy / "secondary_only_domains.json"
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    assert any("secondary_only_domains.json" in f for f in popia_gate.check_tree(data_copy))
