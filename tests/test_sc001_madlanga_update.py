"""SC-001: the Madlanga session-update tool and its fail-closed gates.

Network checks are mocked, and the slow gates (full pytest and gitleaks) are
skipped inside these tests with skip_slow=True; the tool runs them for real
when it is used.
"""
import copy
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import madlanga_schema  # noqa: E402
import madlanga_update as mu  # noqa: E402

ARCHIVE = "https://madlangacommission.co.za/hearings/day-209"
OK = lambda url, timeout: ("200", "Madlanga Commission hearing archive")  # noqa: E731


def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    for name in ("pipeline", "data", "tests", "changes"):
        shutil.copytree(ROOT / name, repo / name, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    for name in ("geo-ref.lock.json", "README.md", "STATUS.md", "COMMERCIAL.md", "pytest.ini"):
        if (ROOT / name).exists():
            shutil.copy2(ROOT / name, repo / name)
    return repo


def fragment() -> dict:
    return {
        "kind": "session",
        "mode": "append",
        "refreshed": "2027-01-13",
        "sources": [{"name": "Madlanga Commission archive (independent): Day 209", "url": ARCHIVE, "published": "2027-01-13"}],
        "session": {
            "id": "day-209", "day": 209, "date": "2027-01-13",
            "witnesses": [{"name": "A witness", "role": "Public role"}],
            "summary": "Public hearings resumed.",
            "in_camera": False,
            "highlights": [{
                "id": "d209-h1",
                "text": "A witness said 3 dockets were missing.",
                "label": "Alleged",
                "bombshell": True,
                "basis": "testimony",
                "source_note": "The witness said 3 dockets were missing.",
                "sources": [{"link_text": "Madlanga Commission archive (independent), 2027-01-13", "url": ARCHIVE}],
            }],
        },
    }


def apply(repo: Path, frag, fetcher=OK):
    fp = repo.parent / "fragment.json"
    fp.write_text(json.dumps(frag, ensure_ascii=False), encoding="utf-8")
    return mu.run_update(fp, repo, fetcher=fetcher, skip_slow=True)


def snapshot(repo: Path) -> dict:
    out = {}
    for p in sorted(repo.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out[p.relative_to(repo).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def assert_rejected_unchanged(repo, frag, fetcher=OK, needle=None):
    before = snapshot(repo)
    code, report, _ = apply(repo, frag, fetcher)
    text = "\n".join(report)
    assert code != 0, text
    if needle:
        assert needle in text, text
    assert snapshot(repo) == before, "failed update changed the tree"
    log = repo / "changes" / "SC-001-log.md"
    assert "day 209" not in (log.read_text(encoding="utf-8") if log.exists() else "")


def test_valid_session_update_merges_and_logs(tmp_path):
    repo = make_repo(tmp_path)
    code, report, subject = apply(repo, fragment())
    assert code == 0, "\n".join(report)
    assert subject == "madlanga: session 2027-01-13 (day 209)"
    doc = json.loads((repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    assert doc["sessions"][0]["day"] == 209
    assert doc["refreshed"] == "2027-01-13"
    assert madlanga_schema.validate_madlanga(doc) == []
    log = (repo / "changes" / "SC-001-log.md").read_text(encoding="utf-8")
    assert "madlanga: session 2027-01-13 (day 209)" in log
    assert "1 |" in log or "| 1 |" in log
    html = (repo / "build" / "site" / "madlanga" / "index.html").read_text(encoding="utf-8")
    assert 'id="day-209"' in html


def test_status_update_subject(tmp_path):
    repo = make_repo(tmp_path)
    doc = json.loads((repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    status = copy.deepcopy(doc["commission"]["status"])
    status.update({"state": "in_session", "as_of": "2027-01-13"})
    frag = {"kind": "status", "date": "2027-01-13", "refreshed": "2027-01-13", "status": status}
    code, report, subject = apply(repo, frag)
    assert code == 0, "\n".join(report)
    assert subject == "madlanga: status 2027-01-13"


def test_dead_source_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, fragment(), fetcher=lambda u, t: "404", needle="sources check")


def test_403_without_recorded_exception_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, fragment(), fetcher=lambda u, t: "403", needle="403")


def test_timeout_with_recorded_exception_passes(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["source_exceptions"] = [{"url": ARCHIVE, "result": "timeout", "reason": "Source timed out; checked manually.", "recorded": "2027-01-13"}]
    code, report, _ = apply(repo, frag, fetcher=lambda u, t: "timeout")
    assert code == 0, "\n".join(report)


def test_missing_source_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["highlights"][0]["sources"] = []
    assert_rejected_unchanged(repo, frag)


def test_number_not_in_source_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["highlights"][0]["text"] = "A witness said 4 dockets were missing."
    assert_rejected_unchanged(repo, frag, needle="numbers check")


def test_unmasked_private_name_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["highlights"][0]["text"] = "A witness named " + "Mat" + "lala in evidence."
    assert_rejected_unchanged(repo, frag)


def test_testimony_labelled_proven_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["highlights"][0]["label"] = "Proven"
    assert_rejected_unchanged(repo, frag, needle="finding")


def test_internal_marker_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["summary"] = "Public hearings resumed. " + "hand" + "off note."
    assert_rejected_unchanged(repo, frag, needle="internal dialogue")


def test_agent_name_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["summary"] = "Public hearings resumed, approved by " + "Ca" + "vus."
    assert_rejected_unchanged(repo, frag, needle="internal dialogue")


def test_unknown_field_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["highlights"][0]["colour"] = "red"
    assert_rejected_unchanged(repo, frag, needle="allowlist")
    frag = fragment()
    frag["extra"] = 1
    assert_rejected_unchanged(repo, frag, needle="allowlist")


def test_duplicate_day_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["day"] = 208
    frag["session"]["id"] = "day-208"
    frag["session"]["highlights"][0]["id"] = "d208-h9"
    assert_rejected_unchanged(repo, frag, needle="duplicate day")


def test_correction_replaces_existing_day(tmp_path):
    repo = make_repo(tmp_path)
    doc = json.loads((repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    day = copy.deepcopy([s for s in doc["sessions"] if s["day"] == 208][0])
    day["summary"] = day["summary"] + " Corrected."
    frag = {"kind": "session", "mode": "correct", "refreshed": "2026-12-30", "session": day}
    code, report, subject = apply(repo, frag)
    assert code == 0, "\n".join(report)
    assert subject == "madlanga: session 2026-12-15 (day 208)"
    after = json.loads((repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    assert len([s for s in after["sessions"] if s["day"] == 208]) == 1


def test_dry_run_leaves_tree_unchanged(tmp_path):
    repo = make_repo(tmp_path)
    before = snapshot(repo)
    fp = tmp_path / "fragment.json"
    fp.write_text(json.dumps(fragment()), encoding="utf-8")
    code, report, _ = mu.run_update(fp, repo, dry_run=True, fetcher=OK, skip_slow=True)
    assert code == 0, "\n".join(report)
    assert snapshot(repo) == before


# ---------------------------------------------------------------- review follow-up: gates fail closed

PAGE = lambda body: (lambda url, timeout: ("200", body))  # noqa: E731
CONSTABLE = "Const" + "able"


def with_highlight(**changes):
    frag = fragment()
    frag["session"]["highlights"][0].update(changes)
    return frag


@pytest.mark.parametrize("text", [
    "A witness named John Smith gave evidence.",
    "A witness named john smith gave evidence.",
    "A witness named John Smith-Jones gave evidence.",
    "A witness named J. Smith gave evidence.",
    "The witness said \"John Smith was there\".",
    "The witness said 'john smith was there'.",
    CONSTABLE + " John Smith gave evidence.",
    "Sergeant Thabo Nkosi gave evidence.",
    "Warrant Officer Sipho Dlamini gave evidence.",
    CONSTABLE.lower() + " john smith gave evidence.",
])
def test_new_unmasked_person_is_blocked(tmp_path, text):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, with_highlight(text=text), needle="person-name allowlist")


def test_new_name_in_source_note_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, with_highlight(source_note="The witness said 3 dockets were missing, according to John Smith."),
                              needle="person-name allowlist")


def test_new_name_in_summary_and_witness_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["summary"] = "Public hearings resumed with John Smith."
    assert_rejected_unchanged(repo, frag, needle="person-name allowlist")
    frag = fragment()
    frag["session"]["witnesses"] = [{"name": "John Smith", "role": "Witness"}]
    assert_rejected_unchanged(repo, frag, needle="person-name allowlist")


def test_masked_and_public_names_pass(tmp_path):
    repo = make_repo(tmp_path)
    frag = with_highlight(text="B.M. (a businessman) and Lt-Gen Nhlanhla Mkhwanazi said 3 dockets were missing.")
    code, report, _ = apply(repo, frag)
    assert code == 0, "\n".join(report)


def test_fragment_cannot_extend_allowlist(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["public_figures"] = ["John Smith"]
    assert_rejected_unchanged(repo, frag, needle="allowlist")


OFFICIAL = "https://criminaljusticecommission.org.za/media"


def official_finding():
    return {"sources": [{"link_text": "Madlanga Commission (official), 2026-12-15", "url": OFFICIAL}]}


def test_record_basis_proven_without_finding_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = with_highlight(basis="record", label="Proven")
    frag["sources"].append({"name": "Madlanga Commission (official): Media statements, including the 2026 wrap (15 Dec 2026), second interim report submitted (29 May 2026), first interim report delivered (17 Dec 2025) and start of the commission's second hearing phase (17 Nov 2025)", "url": OFFICIAL, "published": None})
    frag["session"]["highlights"][0]["sources"].append({"link_text": "Madlanga Commission (official), 2026-12-15", "url": OFFICIAL})
    assert_rejected_unchanged(repo, frag, needle="finding")


def test_record_basis_on_unofficial_source_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, with_highlight(basis="record", label="Alleged"), needle="official-record")


def test_proven_with_official_finding_passes(tmp_path):
    repo = make_repo(tmp_path)
    frag = with_highlight(label="Proven", finding=official_finding())
    frag["sources"].append({"name": "Madlanga Commission (official): Media statements, including the 2026 wrap (15 Dec 2026), second interim report submitted (29 May 2026), first interim report delivered (17 Dec 2025) and start of the commission's second hearing phase (17 Nov 2025)", "url": OFFICIAL, "published": None})
    code, report, _ = apply(repo, frag)
    assert code == 0, "\n".join(report)


def test_finding_without_date_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    fd = {"sources": [{"link_text": "Madlanga Commission (official), undated", "url": OFFICIAL}]}
    frag = with_highlight(label="Proven", finding=fd)
    frag["sources"].append({"name": "Madlanga Commission (official): Media statements, including the 2026 wrap (15 Dec 2026), second interim report submitted (29 May 2026), first interim report delivered (17 Dec 2025) and start of the commission's second hearing phase (17 Nov 2025)", "url": OFFICIAL, "published": None})
    assert_rejected_unchanged(repo, frag, needle="date")


@pytest.mark.parametrize("text", [
    "The payment was confirmed as established fact.",
    "The witness confirmed that 3 dockets were missing.",
    "It was proved that 3 dockets were missing.",
    "It is a fact that 3 dockets were missing.",
    "The minister was found to have hidden 3 dockets.",
])
def test_fact_wording_under_alleged_is_blocked(tmp_path, text):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, with_highlight(text=text, source_note=text), needle="as fact")


def test_fact_wording_inside_attributed_quote_passes(tmp_path):
    repo = make_repo(tmp_path)
    text = "The witness testified: 'I confirmed that 3 dockets were missing.'"
    code, report, _ = apply(repo, with_highlight(text=text, source_note=text))
    assert code == 0, "\n".join(report)


def test_legacy_record_item_loses_exemption_when_edited(tmp_path):
    repo = make_repo(tmp_path)
    doc = json.loads((repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    day = copy.deepcopy([s for s in doc["sessions"] if s["day"] == 204][0])
    frag = {"kind": "session", "mode": "correct", "refreshed": "2026-12-30", "session": day}
    code, report, _ = apply(repo, frag)
    assert code == 0, "\n".join(report)
    day["highlights"][0]["text"] += " Edited."
    assert_rejected_unchanged(repo, frag, needle="finding")


@pytest.mark.parametrize("text", [
    "Updated under " + "SC" + "-0" + "01" + ".",
    "See " + "CHG" + "-0" + "01" + ".",
    "See " + "INC" + "-0" + "01" + ".",
    "See " + "INC" + "-WN-" + "2026-" + "001" + ".",
    "See " + "PRB" + "-WN-" + "2026-" + "001" + ".",
    "Built in " + "Wa" + "ve " + "3" + ".",
    "Built in " + "Pha" + "se " + "2" + ".",
    "Done per " + "PM" + " deci" + "sion" + ".",
    "Done after the " + "owner" + " deci" + "sion" + ".",
    "Approved: " + "GO" + ".",
])
def test_process_markers_in_update_are_blocked(tmp_path, text):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["summary"] = "Public hearings resumed. " + text
    assert_rejected_unchanged(repo, frag, needle="internal dialogue")


def test_hearing_phase_wording_is_allowed():
    import internal_markers
    assert internal_markers.findings("The commission's second hearing phase began.", "x", public=True) == []
    assert internal_markers.findings("Let it go.", "x", public=True) == []


def test_site_gate_flags_process_markers_in_built_html(tmp_path):
    import site_gate
    repo = make_repo(tmp_path)
    code, report, _ = apply(repo, fragment())
    assert code == 0, "\n".join(report)
    site = repo / "build" / "site"
    p = site / "madlanga" / "index.html"
    p.write_text(p.read_text(encoding="utf-8").replace("Who polices the police?", "Who polices the police? " + "SC" + "-0" + "01" + " " + "Wa" + "ve " + "3"), encoding="utf-8")
    assert any("internal dialogue" in f for f in site_gate.check_site(site))


def test_unsourced_number_in_session_summary_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["session"]["summary"] = "Public hearings resumed with 99 witnesses."
    assert_rejected_unchanged(repo, frag, needle="numbers check")


def test_unsourced_number_in_status_and_notes_is_blocked():
    doc = json.loads((ROOT / "data" / "madlanga.json").read_text(encoding="utf-8"))
    assert mu.numbers_check(doc) == []
    bad = copy.deepcopy(doc)
    bad["commission"]["status"]["summary"] += " 99 witnesses."
    assert any("status summary" in x for x in mu.numbers_check(bad))
    bad = copy.deepcopy(doc)
    bad["commission"]["status"]["next_sitting_note"] += " 99 witnesses."
    assert any("next_sitting_note" in x for x in mu.numbers_check(bad))
    bad = copy.deepcopy(doc)
    bad["notes"].append("There were 99 sittings.")
    assert any("notes[" in x for x in mu.numbers_check(bad))


def test_same_date_with_new_day_number_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    doc = json.loads((repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    last = [s for s in doc["sessions"] if s["day"] == 208][0]
    frag = fragment()
    frag["session"]["date"] = last["date"]
    assert_rejected_unchanged(repo, frag, needle="duplicate date")


def test_unrelated_page_returning_200_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, fragment(), fetcher=PAGE("<html><title>Home</title><body>Welcome to our homepage</body></html>"),
                              needle="does not mention")


def test_relevant_page_passes(tmp_path):
    repo = make_repo(tmp_path)
    code, report, _ = apply(repo, fragment(), fetcher=PAGE("<html><title>Day 209</title><body>The Madlanga Commission sat.</body></html>"))
    assert code == 0, "\n".join(report)


def test_status_only_fetch_result_fails_closed(tmp_path):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, fragment(), fetcher=lambda u, t: "200", needle="relevance")


def test_adversarial_day_209_fragment_is_blocked(tmp_path):
    """New unmasked constable, process wording, record + Proven, homepage URL answering 200."""
    repo = make_repo(tmp_path)
    home = "https://example.org/"
    frag = fragment()
    frag["sources"] = [{"name": "Madlanga Commission archive (independent): homepage", "url": home, "published": "2027-01-13"}]
    h = frag["session"]["highlights"][0]
    h.update({
        "text": CONSTABLE + " John Smith said 3 dockets were missing. Updated under " + "SC" + "-0" + "01" + " per " + "PM" + " deci" + "sion" + ".",
        "basis": "record",
        "label": "Proven",
        "sources": [{"link_text": "Madlanga Commission archive (independent), 2027-01-13", "url": home}],
    })
    fp = repo.parent / "fragment.json"
    fp.write_text(json.dumps(frag), encoding="utf-8")
    before = snapshot(repo)
    code, report, _ = mu.run_update(fp, repo, fetcher=PAGE("<html><title>Home</title></html>"), skip_slow=True)
    assert code != 0, "\n".join(report)
    assert snapshot(repo) == before
    for change in ({"text": CONSTABLE + " John Smith said 3 dockets were missing."},
                   {"text": "A witness said 3 dockets were missing. Updated under " + "SC" + "-0" + "01" + " per " + "PM" + " deci" + "sion" + "."},
                   {"basis": "record", "label": "Proven"}):
        f2 = copy.deepcopy(frag)
        f2["session"]["highlights"][0].update({"text": "A witness said 3 dockets were missing.", "basis": "testimony", "label": "Alleged"})
        f2["session"]["highlights"][0].update(change)
        assert_rejected_unchanged(repo, f2, fetcher=PAGE("<html><title>Home</title></html>"))
    f3 = copy.deepcopy(frag)
    f3["session"]["highlights"][0].update({"text": "A witness said 3 dockets were missing.", "basis": "testimony", "label": "Alleged"})
    assert_rejected_unchanged(repo, f3, fetcher=PAGE("<html><title>Home</title></html>"), needle="does not mention")


@pytest.mark.parametrize("text", [
    "B.M. (John Smith, a businessman) said 3 dockets were missing.",
    "Witness D (John Smith) said 3 dockets were missing.",
    "The witness said pieter van wyk-smith took 3 dockets.",
    "The witness said pieter van wyk took 3 dockets.",
])
def test_name_hidden_in_description_or_lower_case_particles_is_blocked(tmp_path, text):
    repo = make_repo(tmp_path)
    assert_rejected_unchanged(repo, with_highlight(text=text), needle="person-name allowlist")


def test_masked_descriptions_still_pass(tmp_path):
    repo = make_repo(tmp_path)
    frag = with_highlight(text="B.M. (described as a political fixer) and Witness D (protected witness) said 3 dockets were missing.")
    code, report, _ = apply(repo, frag)
    assert code == 0, "\n".join(report)


def test_status_proven_without_official_source_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    doc = json.loads((repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    st = copy.deepcopy(doc["commission"]["status"])
    st["label"] = "Proven"
    st["sources"] = [x for x in st["sources"] if "businesslive" in x["url"]] or st["sources"][:1]
    assert st["sources"], "expected a news source on the status"
    frag = {"kind": "status", "date": "2026-12-30", "refreshed": "2026-12-30", "status": st}
    assert_rejected_unchanged(repo, frag, needle="official-record source")


def test_new_milestone_established_from_news_is_blocked(tmp_path):
    repo = make_repo(tmp_path)
    frag = fragment()
    frag["milestones"] = [{"date": "2027-01-13", "title": "Hearings resumed", "text": "Public hearings resumed.",
                          "kind": "hearings", "label": "Established",
                          "sources": [{"link_text": "News outlet, 2027-01-13", "url": "https://example.org/news"}]}]
    assert_rejected_unchanged(repo, frag)

# ---------------------------------------------------------------- every source of every changed entry

GOV_MISSING = "https://www.gov.za/missing-finding"
ENTRY_TYPES = ("highlight", "status-in-session", "totals", "witness", "chain", "milestone", "finding", "witness-finding")


@pytest.fixture(scope="module")
def source_repo(tmp_path_factory):
    """One copied repository for rejected updates; register the tested URL in advance so
    the fragment itself does not add it to the sources list."""
    repo = make_repo(tmp_path_factory.mktemp("sources"))
    data = repo / "data" / "madlanga.json"
    doc = json.loads(data.read_text(encoding="utf-8"))
    doc["sources"].append({"name": "South African Government", "url": GOV_MISSING, "published": "2027-01-13"})
    doc["sources"].sort(key=lambda s: s["url"])
    data.write_text(mu.dump(doc), encoding="utf-8")
    (repo / "build" / "site").mkdir(parents=True, exist_ok=True)
    (repo / "build" / "site" / "existing.html").write_text("existing build", encoding="utf-8")
    return repo


def with_entry_source(repo, kind):
    doc = json.loads((repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    frag = fragment()
    link = [{"link_text": "South African Government, 2027-01-13", "url": GOV_MISSING}]
    h = frag["session"]["highlights"][0]
    if kind == "highlight":
        h["sources"].append(copy.deepcopy(link[0]))
    elif kind == "status-in-session":
        frag["status"] = copy.deepcopy(doc["commission"]["status"])
        frag["status"].update(label="Proven", sources=link)
    elif kind == "totals":
        frag["totals"] = copy.deepcopy(doc["totals"])
        frag["totals"]["sources"] = link
    elif kind == "witness":
        w = copy.deepcopy(doc["witnesses"][0])
        w["claims"][0]["sources"] = link
        frag["witnesses"] = [w]
    elif kind == "chain":
        frag["chains"] = [{
            "id": doc["chains"][0]["id"],
            "title": doc["chains"][0]["title"],
            "description": doc["chains"][0]["description"],
            "nodes": copy.deepcopy(doc["chains"][0]["nodes"][:2]),
            "edges": [{
                "from": doc["chains"][0]["nodes"][0]["id"],
                "to": doc["chains"][0]["nodes"][1]["id"],
                "text": "reported to",
                "label": "Proven",
                "sources": link,
            }],
        }]
    elif kind == "milestone":
        m = copy.deepcopy(doc["milestones"][-1])
        m.update(label="Proven", sources=link)
        frag["milestones"] = [m]
    elif kind == "finding":
        h.update(label="Proven", finding={"sources": link})
    elif kind == "witness-finding":
        w = copy.deepcopy(doc["witnesses"][0])
        w["claims"][0].update(label="Proven", finding={"sources": link})
        frag["witnesses"] = [w]
    else:
        raise AssertionError(kind)
    return frag


def assert_entry_rejected(repo, kind, response, needle, frag=None):
    frag = with_entry_source(repo, kind) if frag is None else frag
    fetched = []

    def fetcher(url, timeout):
        fetched.append(url)
        return response if url == GOV_MISSING else OK(url, timeout)

    assert_rejected_unchanged(repo, frag, fetcher=fetcher, needle=needle)
    assert GOV_MISSING in fetched
    assert fetched.count(GOV_MISSING) == 1


DEAD = ("404", "")


def test_highlight_dead_source_is_blocked(source_repo):
    assert_entry_rejected(source_repo, "highlight", DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}")


def test_status_in_session_dead_source_is_blocked(source_repo):
    assert_entry_rejected(source_repo, "status-in-session", DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}")


def test_totals_dead_source_is_blocked(source_repo):
    assert_entry_rejected(source_repo, "totals", DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}")


def test_witness_dead_source_is_blocked(source_repo):
    assert_entry_rejected(source_repo, "witness", DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}")


def test_chain_dead_source_is_blocked(source_repo):
    assert_entry_rejected(source_repo, "chain", DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}")


def test_milestone_dead_source_is_blocked(source_repo):
    assert_entry_rejected(source_repo, "milestone", DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}")


def test_proven_claim_with_only_a_dead_gov_finding_is_blocked(source_repo):
    frag = with_entry_source(source_repo, "finding")
    h = frag["session"]["highlights"][0]
    h.update(basis="record")
    assert h["label"] == "Proven"
    assert [x["url"] for x in h["finding"]["sources"]] == [GOV_MISSING]
    assert_entry_rejected(source_repo, "finding", DEAD, f"FAIL sources check\nsource did not answer HTTP 200 (404): {GOV_MISSING}", frag=frag)


def test_witness_claim_finding_dead_source_is_blocked(source_repo):
    assert_entry_rejected(source_repo, "witness-finding", DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}")


@pytest.mark.parametrize("kind", ("totals", "milestones"))
def test_status_update_attached_dead_source_is_blocked(source_repo, kind):
    doc = json.loads((source_repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    if kind == "totals":
        entry = with_entry_source(source_repo, "totals")["totals"]
    else:
        entry = with_entry_source(source_repo, "milestone")["milestones"]
    status = copy.deepcopy(doc["commission"]["status"])
    frag = {"kind": "status", "date": "2027-01-13", "refreshed": "2027-01-13", "status": status, kind: entry}
    assert_entry_rejected(source_repo, kind, DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}", frag=frag)


@pytest.mark.parametrize("kind", ENTRY_TYPES)
@pytest.mark.parametrize("response,needle", [
    (("200", "<html>Welcome to our homepage</html>"), "does not mention"),
    (("403", ""), "source did not answer HTTP 200 (403)"),
    (("timeout", ""), "source did not answer HTTP 200 (timeout)"),
])
def test_relevance_and_exception_rules_apply_to_every_entry(source_repo, kind, response, needle):
    assert_entry_rejected(source_repo, kind, response, needle)


@pytest.mark.parametrize("kind", ("sources", "source_exceptions"))
def test_new_source_list_entry_or_exception_with_dead_url_is_blocked(source_repo, kind):
    frag = fragment()
    if kind == "sources":
        frag["sources"].append({"name": "South African Government", "url": "https://www.gov.za/another-missing-record", "published": None})
        target = "https://www.gov.za/another-missing-record"
    else:
        frag["source_exceptions"] = [{"url": GOV_MISSING, "result": "403", "reason": "Source returned 403; checked manually.", "recorded": "2027-01-13"}]
        target = GOV_MISSING
    fetched = []

    def fetcher(url, timeout):
        fetched.append(url)
        return DEAD if url == target else OK(url, timeout)

    assert_rejected_unchanged(source_repo, frag, fetcher=fetcher, needle=f"source did not answer HTTP 200 (404): {target}")
    assert target in fetched


def test_recorded_exception_does_not_allow_a_dead_finding(source_repo):
    frag = with_entry_source(source_repo, "finding")
    frag["source_exceptions"] = [{"url": GOV_MISSING, "result": "403", "reason": "Source returned 403; checked manually.", "recorded": "2027-01-13"}]
    assert_entry_rejected(source_repo, "finding", DEAD, f"source did not answer HTTP 200 (404): {GOV_MISSING}", frag=frag)


def all_entries_fragment(repo):
    frag = fragment()
    for kind in ENTRY_TYPES:
        part = with_entry_source(repo, kind)
        for key in ("status", "totals", "witnesses", "chains", "milestones"):
            if key in part:
                frag[key] = copy.deepcopy(part[key])
        if kind == "finding":
            frag["session"]["highlights"][0].update(
                label="Proven", finding=copy.deepcopy(part["session"]["highlights"][0]["finding"]))
    frag["witnesses"] = with_entry_source(repo, "witness-finding")["witnesses"]
    return frag


@pytest.mark.parametrize("result", ("200", "403", "timeout"))
def test_all_entry_sources_pass_with_relevant_page_or_recorded_exception(source_repo, result):
    frag = all_entries_fragment(source_repo)
    if result != "200":
        frag["source_exceptions"] = [{"url": GOV_MISSING, "result": result, "reason": "Source unavailable; checked manually.", "recorded": "2027-01-13"}]
    fetched = []

    def fetcher(url, timeout):
        fetched.append(url)
        if url == GOV_MISSING and result != "200":
            return result, ""
        return OK(url, timeout)

    fp = source_repo.parent / "fragment.json"
    fp.write_text(json.dumps(frag, ensure_ascii=False), encoding="utf-8")
    before = snapshot(source_repo)
    code, report, _ = mu.run_update(fp, source_repo, dry_run=True, fetcher=fetcher, skip_slow=True)
    assert code == 0, "\n".join(report)
    assert fetched.count(GOV_MISSING) == 1
    assert snapshot(source_repo) == before


def test_nested_finding_and_witness_sources_use_witness_names_for_relevance(source_repo):
    doc = json.loads((source_repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    w = copy.deepcopy(doc["witnesses"][0])
    w["claims"][0]["sources"] = [{"link_text": "South African Government, 2027-01-13", "url": GOV_MISSING}]
    doc["witnesses"][0] = w
    assert mu.relevant("Firoz Cachalia spoke.", mu.key_terms(doc, GOV_MISSING))

    doc = json.loads((source_repo / "data" / "madlanga.json").read_text(encoding="utf-8"))
    s = doc["sessions"][0]
    s["witnesses"] = [{"name": "Firoz Cachalia", "role": "Acting Minister of Police"}]
    s["highlights"][0]["finding"] = {"sources": [{"link_text": "South African Government, 2027-01-13", "url": GOV_MISSING}]}
    assert mu.relevant("Firoz Cachalia spoke.", mu.key_terms(doc, GOV_MISSING))
