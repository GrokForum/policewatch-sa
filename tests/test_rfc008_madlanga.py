"""Madlanga Commission section: Madlanga Commission section (/madlanga/), schema, diagrams, animation and internal-dialogue gate."""
import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import build_site  # noqa: E402
import internal_markers  # noqa: E402
import madlanga_page  # noqa: E402
import madlanga_schema  # noqa: E402
import popia_gate  # noqa: E402
import privacy_names  # noqa: E402
import site_gate  # noqa: E402

DATA = ROOT / "data" / "madlanga.json"


def load():
    return json.loads(DATA.read_text(encoding="utf-8"))


def page_html(site):
    return (site / "madlanga" / "index.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------- schema

def test_dataset_passes_schema_and_gates():
    assert madlanga_schema.validate_madlanga(load()) == []
    assert popia_gate.check_tree(ROOT / "data") == []


@pytest.mark.parametrize("mutate", [
    lambda d: d.update({"unexpected": 1}),
    lambda d: d["sessions"][0]["highlights"][0].update({"label": "Reported"}),
    lambda d: d["sessions"][0]["highlights"][0].update({"sources": []}),
    lambda d: d["sessions"][0]["highlights"][0]["sources"][0].update({"link_text": "Some headline"}),
    lambda d: d["sessions"][0]["highlights"][0]["sources"][0].update({"url": "https://example.org/not-listed"}),
    lambda d: d["sessions"][0].update({"highlights": d["sessions"][0]["highlights"] * 2}),
    lambda d: d["sessions"][0]["highlights"][0].update({"bombshell": "yes"}),
    lambda d: d["sessions"].append(copy.deepcopy(d["sessions"][0])),
    lambda d: d["sessions"][0].update({"date": "2026-02-30"}),
    lambda d: d["commission"]["status"].update({"state": "paused"}),
    lambda d: d["commission"]["status"].update({"next_sitting": None}),
    lambda d: d["witnesses"][0].update({"days": [999]}),
    lambda d: d["chains"][0]["edges"][0].update({"to": "nobody"}),
    lambda d: d.pop("chains"),
])
def test_schema_fails_closed(mutate):
    d = load()
    mutate(d)
    assert madlanga_schema.validate_madlanga(d), "invalid data was accepted"


def test_missing_or_broken_file_fails_build(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(ROOT / "data", d)
    shutil.copy2(ROOT / "geo-ref.lock.json", tmp_path / "geo-ref.lock.json")
    (d / "madlanga.json").write_text("{not json", encoding="utf-8")
    assert popia_gate.check_tree(d)
    with pytest.raises(SystemExit):
        build_site.build(tmp_path / "site", d / "sources.json")


def test_private_people_masked_in_dataset_and_page(site):
    assert "madlanga.json" in privacy_names.CHECKED_FILES
    assert privacy_names.findings_in_json(load()) == []
    assert privacy_names.hits(site_gate.parse_page(page_html(site)).text_parts and "\n".join(site_gate.parse_page(page_html(site)).text_parts)) == 0
    html = page_html(site)
    assert "B.M. (described as a political fixer)" in html
    assert "V.M. (a businessman)" in html


# ---------------------------------------------------------------- page

def test_page_sections_and_links(site):
    html = page_html(site)
    for needle in ("Who polices the police?", "Follow live", "Highlights reel", "Witness board",
                   "Reporting and allegation chains", "The commission's life so far", "How to read this page",
                   'id="sources"', "Adjourned until 13 Jan 2027", "Report due 25 Jan 2027"):
        assert needle in html, needle
    assert '<meta name="robots" content="noindex, nofollow">' in html
    assert "<script" not in html.lower()
    assert 'href="/madlanga/"' in (site / "index.html").read_text(encoding="utf-8")
    assert 'href="/madlanga/"' in (site / "oversight" / "index.html").read_text(encoding="utf-8")
    assert "https://policewatch.grokforum.site/madlanga/" in (site / "sitemap.xml").read_text(encoding="utf-8")
    assert "https://policewatch.grokforum.site/madlanga/" in (site / "llms.txt").read_text(encoding="utf-8")
    manifest = json.loads((site / "manifest.json").read_text(encoding="utf-8"))
    assert any(d["id"] == "madlanga" and d["file"] == "data/madlanga.json" for d in manifest["datasets"])
    assert site_gate.check_site(site) == []


def test_sessions_render_newest_first(site):
    html = page_html(site)
    doc = load()
    order = [s["day"] for s in madlanga_page.sessions_newest_first(doc)]
    assert order == sorted(order, reverse=True)
    positions = [html.index(f'id="day-{d}"') for d in order]
    assert positions == sorted(positions)


def test_ticker_shows_latest_sitting_day(site):
    html = page_html(site)
    latest = madlanga_page.sessions_newest_first(load())[0]
    thread = html[html.index('<ol class="thread">'):html.index("</ol>", html.index('<ol class="thread">'))]
    for h in latest["highlights"]:
        assert f'id="{h["id"]}"' in thread
    assert f"Day {latest['day']}" in thread


def test_bombshells_flagged_and_animated(site):
    html = page_html(site)
    doc = load()
    bombs = [h for s in doc["sessions"] for h in s["highlights"] if h["bombshell"]]
    assert bombs
    reel = html[html.index('<ol class="reel">'):]
    assert reel.count('class="hl bombshell"') == len(bombs)
    css = (site / "assets" / "site.css").read_text(encoding="utf-8")
    assert "@keyframes bomb-drop" in css
    assert "@keyframes bomb-ring" in css
    assert "prefers-reduced-motion: reduce" in css
    assert "prefers-reduced-motion: no-preference" in css
    assert "animation-timeline:view()" in css


def test_diagrams_render_as_inline_svg(site):
    html = page_html(site)
    doc = load()
    assert html.count('<svg class="chain-svg"') == len(doc["chains"])
    assert html.count('<svg class="timeline-svg"') == 1
    for ch in doc["chains"]:
        src = madlanga_page.mermaid_source(ch)
        assert src.startswith("flowchart LR")
        for ed in ch["edges"]:
            assert f'{ed["from"]} -->' in src
        svg = madlanga_page.chain_svg(ch)
        from xml.etree import ElementTree
        ElementTree.fromstring(svg)
        assert svg.count("<line ") == len(ch["edges"])
    ElementTree.fromstring(madlanga_page.timeline_svg(doc))


def test_countdown_counts_from_refresh_date():
    assert "15" in madlanga_page._countdown("2026-12-29", "2027-01-13", "Next sitting")
    assert "27" in madlanga_page._countdown("2026-12-29", "2027-01-25", "Final report due")
    assert "Today" in madlanga_page._countdown("2027-01-13", "2027-01-13", "Next sitting")
    assert "Passed" in madlanga_page._countdown("2027-01-14", "2027-01-13", "Next sitting")


def test_status_chip_states():
    assert madlanga_page.status_chip({"state": "in_session"}) == "In session"
    assert madlanga_page.status_chip({"state": "adjourned", "next_sitting": "2027-01-13"}) == "Adjourned until 13 Jan 2027"
    assert madlanga_page.status_chip({"state": "concluded"}) == "Concluded"


# ---------------------------------------------------------------- appending a sitting day

def test_appended_sitting_day_is_picked_up_without_code_changes(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(ROOT / "data", d)
    shutil.copy2(ROOT / "geo-ref.lock.json", tmp_path / "geo-ref.lock.json")
    doc = load()
    src = doc["sessions"][0]["highlights"][0]["sources"][0]
    doc["sessions"].append({
        "id": "day-209", "day": 209, "date": "2027-01-13",
        "witnesses": [{"name": "A witness", "role": "Role"}],
        "summary": "A new sitting day.", "in_camera": False,
        "highlights": [{"id": "d209-h1", "text": "A new bombshell.", "label": "Alleged", "bombshell": True,
                        "basis": "testimony", "source_note": "A new bombshell.", "sources": [src]}],
    })
    doc["commission"]["status"].update({"state": "in_session"})
    (d / "madlanga.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert popia_gate.check_tree(d) == []
    out = build_site.build(tmp_path / "site", d / "sources.json")
    html = (out / "madlanga" / "index.html").read_text(encoding="utf-8")
    assert html.index('id="day-209"') < html.index('id="day-208"')
    thread = html[html.index('<ol class="thread">'):html.index("</ol>", html.index('<ol class="thread">'))]
    assert "A new bombshell." in thread
    assert 'class="hl bombshell tick"' in thread
    assert "In session" in html
    assert site_gate.check_site(out) == []


# ---------------------------------------------------------------- internal dialogue

@pytest.mark.parametrize("text", [
    "HANDOFF from the lead",
    "hand-off notes",
    "replying_to " + "ask-" + "abc123",
    "see t1358u for the decision",
    "needs the owner" + "'s named " + "GO",
    "owner " + "GO 15 Dec",
    "merge GO",
    "TODO: check this",
])
def test_internal_markers_detected(text):
    assert internal_markers.findings(text, "x")


@pytest.mark.parametrize("text", [
    "Station-level crime counts are reused from CrimeWatch SA.",
    "Readable by bots",
    "User-agent: *",
    "The task team was disbanded.",
    "Let it go.",
    "Maskandi music",
])
def test_internal_markers_allow_ordinary_text(text):
    assert internal_markers.findings(text, "x") == []


def test_agent_name_detected_by_hash():
    import hashlib
    h = hashlib.sha256(("ca" + "vus").encode()).hexdigest()
    assert h in internal_markers.AGENT_NAME_HASHES
    assert internal_markers.findings("approved by " + "Ca" + "vus" + "", "x")


def test_site_gate_flags_internal_dialogue_in_page_and_docs(site, tmp_path):
    p = site / "madlanga" / "index.html"
    p.write_text(p.read_text(encoding="utf-8").replace("Who polices the police?", "Who polices the police? handoff"), encoding="utf-8")
    assert any("internal dialogue" in f for f in site_gate.check_site(site))
    repo = tmp_path / "repo"
    (repo / "changes").mkdir(parents=True)
    (repo / "README.md").write_text("Clean text.\n", encoding="utf-8")
    (repo / "changes" / "RFC-X.md").write_text("Decision (t42u).\n", encoding="utf-8")
    found = site_gate.check_repo_docs(repo)
    assert found == ["changes/RFC-X.md: internal dialogue (chat message id)"]


def test_repo_docs_are_clean():
    assert site_gate.check_repo_docs(ROOT) == []
