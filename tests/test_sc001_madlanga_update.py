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
OK = lambda url, timeout: "200"  # noqa: E731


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
