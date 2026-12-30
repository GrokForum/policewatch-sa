"""Standard change SC-001: apply one Madlanga Commission session or status update.

Usage:
  python3 pipeline/madlanga_update.py FRAGMENT.json [--repo ROOT] [--dry-run]
                                     [--timeout SECONDS] [--no-log]

The fragment describes one sitting day (append or correct) or one status change.
The tool validates the fragment, merges it deterministically into
data/madlanga.json, then runs every SC-001 gate:

  1. fragment shape (unknown fields, wrong types and drift are rejected)
  2. schema validation of the merged dataset
  3. popia_gate on data/
  4. privacy_names masking on the merged dataset
  5. label check: testimony is never Proven or Established without a cited
     court or official finding
  6. numbers check: every number in a highlight or witness claim appears in
     its source_note (or quote)
  7. sources check: every source of the changed entries, including findings and
     other nested entries, is https and answers
     HTTP 200; a 403 or timeout passes only with a recorded exception in
     data/madlanga.json "source_exceptions"
  8. internal-dialogue check on the merged dataset
  9. build_site, then site_gate (internal wording, noindex, robots, DRAFT)
 10. full pytest
 11. gitleaks on the repository history and on build/site

On any failure the tool exits non-zero and restores every file it touched, so
the tree is left unchanged. On success it writes the merged dataset and appends
one line to changes/SC-001-log.md. It never commits, pushes or deploys.
"""
import argparse
import copy
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import internal_markers  # noqa: E402
import madlanga_schema as ms  # noqa: E402
import privacy_names  # noqa: E402
import madlanga_names  # noqa: E402

DATA_REL = "data/madlanga.json"
LOG_REL = "changes/SC-001-log.md"
USER_AGENT = "PoliceWatchSA-source-check/1.0"

SESSION_FRAGMENT = ("kind", "mode", "refreshed", "session")
SESSION_FRAGMENT_OPTIONAL = ("sources", "status", "totals", "witnesses", "chains", "milestones",
                             "source_exceptions")
STATUS_FRAGMENT = ("kind", "date", "refreshed", "status")
STATUS_FRAGMENT_OPTIONAL = ("sources", "totals", "milestones", "source_exceptions")


class UpdateError(Exception):
    pass


# ---------------------------------------------------------------- fragment shape

def _is_date(v) -> bool:
    return ms._date(v)


def check_fragment(frag) -> list:
    f = []
    if not isinstance(frag, dict):
        return ["fragment: must be a JSON object"]
    kind = frag.get("kind")
    if kind == "session":
        req, opt = SESSION_FRAGMENT, SESSION_FRAGMENT_OPTIONAL
    elif kind == "status":
        req, opt = STATUS_FRAGMENT, STATUS_FRAGMENT_OPTIONAL
    else:
        return ["fragment: kind must be 'session' or 'status'"]
    extra = sorted(set(frag) - set(req) - set(opt))
    missing = [k for k in req if k not in frag]
    if extra:
        f.append(f"fragment: fields not on the allowlist {extra}")
    if missing:
        f.append(f"fragment: required fields missing {missing}")
        return f
    if not _is_date(frag["refreshed"]):
        f.append("fragment: refreshed must be a valid YYYY-MM-DD date")
    if kind == "session":
        if frag["mode"] not in ("append", "correct"):
            f.append("fragment: mode must be 'append' or 'correct'")
        s = frag["session"]
        if not isinstance(s, dict):
            f.append("fragment: session must be an object")
        else:
            extra_s = sorted(set(s) - set(ms.SESSION))
            if extra_s:
                f.append(f"fragment.session: fields not on the allowlist {extra_s}")
            for h in s.get("highlights", []) if isinstance(s.get("highlights"), list) else []:
                if isinstance(h, dict):
                    extra_h = sorted(set(h) - set(ms.HIGHLIGHT) - set(ms.HIGHLIGHT_OPTIONAL))
                    if extra_h:
                        f.append(f"fragment.session.highlights: fields not on the allowlist {extra_h}")
    else:
        if not _is_date(frag["date"]):
            f.append("fragment: date must be a valid YYYY-MM-DD date")
        if not isinstance(frag["status"], dict):
            f.append("fragment: status must be an object")
    if "sources" in frag and not isinstance(frag["sources"], list):
        f.append("fragment: sources must be a list")
    return f


# ---------------------------------------------------------------- merge

def _add_sources(doc, new):
    known = {s["url"] for s in doc["sources"] if isinstance(s, dict) and "url" in s}
    for s in new or []:
        if isinstance(s, dict) and s.get("url") in known:
            same = [k for k in doc["sources"] if k.get("url") == s.get("url")][0]
            if same != s:
                raise UpdateError(f"source already listed with different details: {s.get('url')}")
            continue
        doc["sources"].append(s)
        if isinstance(s, dict) and "url" in s:
            known.add(s["url"])
    doc["sources"].sort(key=lambda s: s.get("url", "") if isinstance(s, dict) else "")


def _upsert(lst, items, key):
    for item in items or []:
        if not isinstance(item, dict) or key not in item:
            lst.append(item)
            continue
        for i, old in enumerate(lst):
            if isinstance(old, dict) and old.get(key) == item.get(key):
                lst[i] = item
                break
        else:
            lst.append(item)


def collect_source_urls(value) -> list:
    """Every source URL in a value, at any depth, including findings."""
    found = []
    if isinstance(value, dict):
        for k, child in value.items():
            if k == "url":
                if isinstance(child, str):
                    found.append(child)
            else:
                found.extend(collect_source_urls(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(collect_source_urls(child))
    return found


def merge(doc: dict, frag: dict) -> tuple:
    """Return (merged_doc, subject, changed_urls). Raises UpdateError on duplicates."""
    before = doc
    doc = copy.deepcopy(doc)
    _add_sources(doc, frag.get("sources"))
    if "source_exceptions" in frag:
        doc["source_exceptions"] = frag["source_exceptions"]
    if "totals" in frag:
        doc["totals"] = frag["totals"]
    if "status" in frag:
        doc["commission"]["status"] = frag["status"]
    _upsert(doc["milestones"], frag.get("milestones"), "date")
    doc["milestones"].sort(key=lambda m: m.get("date", "") if isinstance(m, dict) else "")
    if frag["kind"] == "session":
        s = frag["session"]
        day = s.get("day") if isinstance(s, dict) else None
        existing = [i for i, x in enumerate(doc["sessions"]) if isinstance(x, dict) and x.get("day") == day]
        if frag["mode"] == "append" and existing:
            raise UpdateError(f"duplicate day {day}: already in the session log (use mode 'correct')")
        if frag["mode"] == "correct" and not existing:
            raise UpdateError(f"day {day} is not in the session log, so it cannot be corrected")
        if existing:
            doc["sessions"][existing[0]] = s
        else:
            doc["sessions"].append(s)
        doc["sessions"].sort(key=lambda x: x.get("day", 0) if isinstance(x, dict) and isinstance(x.get("day"), int) else 0,
                             reverse=True)
        _upsert(doc["witnesses"], frag.get("witnesses"), "id")
        _upsert(doc["chains"], frag.get("chains"), "id")
        subject = f"madlanga: session {s.get('date')} (day {day})"
    else:
        subject = f"madlanga: status {frag['date']}"
    changed = []
    for key, value in frag.items():
        if key not in ("sources", "source_exceptions"):
            changed += collect_source_urls(value)
    # New catalogue entries and new or changed exceptions are changed entries too.
    known = set(collect_source_urls(before.get("sources", [])))
    changed += [u for u in collect_source_urls(frag.get("sources", [])) if u not in known]
    old_exceptions = before.get("source_exceptions", [])
    new_exceptions = frag.get("source_exceptions", [])
    if isinstance(new_exceptions, list):
        for exc in new_exceptions:
            if not isinstance(old_exceptions, list) or exc not in old_exceptions:
                changed += collect_source_urls(exc)
    doc["refreshed"] = frag["refreshed"]
    return doc, subject, sorted(set(changed))


def dump(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=False) + "\n"


# ---------------------------------------------------------------- content gates

NUM_RE = re.compile(r"\d+(?:[ ,.]\d+)*")


def _numbers(text: str) -> list:
    out = []
    for m in NUM_RE.finditer(text or ""):
        n = re.sub(r"[ ,]", "", m.group(0)).rstrip(".")
        if n:
            out.append(n)
    return out


def _norm(text: str) -> str:
    return re.sub(r"(?<=\d)[ ,](?=\d)", "", text or "")


def _support_numbers(*texts) -> str:
    return _norm(" | ".join(str(t) for t in texts if t is not None))


def _missing_numbers(text, support) -> list:
    return [n for n in _numbers(str(text or ""))
            if not re.search(r"(?<!\d)" + re.escape(n) + r"(?!\d)", support)]


def numbers_check(doc: dict) -> list:
    """Every number in a highlight, witness claim, session summary, status text or note
    must appear in supporting text (its source_note, or for summaries the day's own
    highlights, dates, day number and totals)."""
    f = []
    all_notes = []
    for s in doc.get("sessions", []):
        if not isinstance(s, dict):
            continue
        hs = [h for h in s.get("highlights", []) if isinstance(h, dict)] if isinstance(s.get("highlights"), list) else []
        for h in hs:
            all_notes.append(str(h.get("source_note", "")))
            support = _support_numbers(h.get("source_note", ""), h.get("quote", ""))
            for n in _missing_numbers(h.get("text", ""), support):
                f.append(f"{h.get('id', '?')}: number {n} does not appear in its source_note or quote")
        day_support = _support_numbers(
            s.get("date", ""), s.get("day", ""),
            *[h.get("source_note", "") for h in hs], *[h.get("text", "") for h in hs],
            json.dumps(doc.get("totals", {}), ensure_ascii=False))
        for n in _missing_numbers(s.get("summary", ""), day_support):
            f.append(f"day {s.get('day', '?')} summary: number {n} does not appear in the day's sources or dates")
    for w in doc.get("witnesses", []):
        if not isinstance(w, dict):
            continue
        for i, c in enumerate(w.get("claims", []) if isinstance(w.get("claims"), list) else []):
            if not isinstance(c, dict):
                continue
            all_notes.append(str(c.get("source_note", "")))
            support = _support_numbers(c.get("source_note", ""), c.get("quote", ""))
            for n in _missing_numbers(c.get("text", ""), support):
                f.append(f"{w.get('id', '?')}.claims[{i}]: number {n} does not appear in its source_note or quote")
        if isinstance(w.get("response"), str):
            pass
    status = doc.get("commission", {}).get("status", {}) if isinstance(doc.get("commission"), dict) else {}
    totals = doc.get("totals", {}) if isinstance(doc.get("totals"), dict) else {}
    base = [json.dumps(totals, ensure_ascii=False), doc.get("refreshed", "")]
    if isinstance(status, dict):
        base += [status.get(k, "") for k in ("as_of", "next_sitting", "report_due")]
        base += [x.get("link_text", "") + " " + x.get("url", "") for x in status.get("sources", []) if isinstance(x, dict)]
    base += all_notes
    for s in doc.get("sessions", []):
        if isinstance(s, dict):
            base += [s.get("date", ""), s.get("day", "")]
    for m in doc.get("milestones", []) if isinstance(doc.get("milestones"), list) else []:
        if isinstance(m, dict):
            base.append(m.get("date", ""))
    support = _support_numbers(*base)
    if isinstance(status, dict):
        for k in ("summary", "next_sitting_note", "report_due_note"):
            for n in _missing_numbers(status.get(k, ""), support):
                f.append(f"status {k}: number {n} does not appear in the status sources, dates or totals")
    for i, note in enumerate(doc.get("notes", []) if isinstance(doc.get("notes"), list) else []):
        for n in _missing_numbers(note, support):
            f.append(f"notes[{i}]: number {n} does not appear in the dataset's sources, dates or totals")
    return f


def label_check(doc: dict) -> list:
    """Proven or Established, whatever the basis, needs a cited court or official finding."""
    f = []
    items = []
    for s in doc.get("sessions", []):
        for h in s.get("highlights", []) if isinstance(s, dict) else []:
            items.append((h.get("id", "?"), h))
    for w in doc.get("witnesses", []):
        for i, c in enumerate(w.get("claims", []) if isinstance(w, dict) else []):
            items.append((f"{w.get('id', '?')}.claims[{i}]", c))
    for hid, h in items:
        if not isinstance(h, dict) or h.get("label") not in ms.ABOVE_ALLEGED:
            continue
        if ms.is_legacy_record(h):
            continue
        fd = h.get("finding")
        if not (isinstance(fd, dict) and isinstance(fd.get("sources"), list) and fd["sources"]):
            f.append(f"{hid}: {h.get('label')} without a cited court or official finding")
    return f


MAX_BODY = 2_000_000


def fetch_status(url: str, timeout: float):
    """Return (status, body). status is '200', an HTTP status such as '403' or '404',
    'timeout' or 'error'. body is the decoded page text for a 200 response."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_BODY)
            charset = resp.headers.get_content_charset() or "utf-8"
            return str(resp.status), raw.decode(charset, errors="replace")
    except urllib.error.HTTPError as exc:
        return str(exc.code), ""
    except (TimeoutError, urllib.error.URLError) as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError) or "timed out" in str(reason):
            return "timeout", ""
        return "error", ""
    except Exception:
        return "error", ""


def _split_fetch(result):
    if isinstance(result, tuple):
        return str(result[0]), str(result[1] or "")
    return str(result), None


GENERIC_TERMS = ("madlanga", "commission")
TERM_STOP = frozenset({"the", "and", "witness", "protected", "commission", "madlanga", "public", "role",
                       "businessman", "described", "political", "fixer", "suspended", "organised-crime",
                       "detective", "officer", "retired", "hawks", "colonel", "second", "construction",
                       "testified", "procedural", "sitting", "north", "west"})


def key_terms(doc: dict, url: str) -> set:
    """Terms a cited page should contain: 'madlanga', 'commission', plus name words of the
    witnesses of every changed item that cites the URL."""
    terms = set(GENERIC_TERMS)
    names = []
    for s in doc.get("sessions", []):
        if isinstance(s, dict) and url in collect_source_urls(s):
            names += [w.get("name", "") for w in s.get("witnesses", []) if isinstance(w, dict)]
    for w in doc.get("witnesses", []):
        if isinstance(w, dict) and url in collect_source_urls(w):
            names.append(w.get("name", ""))
    for name in names:
        for word in re.findall(r"[^\W\d_]+", str(name)):
            if len(word) > 3 and word.lower() not in TERM_STOP:
                terms.add(word.lower())
    return terms


def relevant(body: str, terms: set) -> bool:
    text = re.sub(r"<[^>]+>", " ", body or "").lower()
    return any(t in text for t in terms)


def sources_check(doc: dict, urls: list, timeout: float, fetcher=fetch_status) -> tuple:
    f = []
    exceptions = {x.get("url"): x for x in doc.get("source_exceptions", []) if isinstance(x, dict)}
    checked = 0
    for url in urls:
        checked += 1
        if not url.startswith("https://"):
            f.append(f"source is not https: {url}")
            continue
        result, body = _split_fetch(fetcher(url, timeout))
        if result == "200":
            if body is None:
                f.append(f"source check returned no page content, so relevance cannot be checked: {url}")
            elif not relevant(body, key_terms(doc, url)):
                f.append(f"source page does not mention the commission or the day's witnesses: {url}")
            continue
        exc = exceptions.get(url)
        if result in ("403", "timeout") and exc and exc.get("result") == result:
            continue
        f.append(f"source did not answer HTTP 200 ({result}): {url}")
    return f, checked


# ---------------------------------------------------------------- running gates

def _run(cmd, cwd, timeout=1800):
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, f"{exc.__class__.__name__}"
    return p.returncode, (p.stdout + p.stderr)[-2000:]


class Snapshot:
    """Remember the files the tool may touch so a failed run leaves the tree unchanged."""

    def __init__(self, repo: Path):
        self.repo = repo
        self.tmp = Path(tempfile.mkdtemp(prefix="madlanga-update-"))
        self.files = {}
        for rel in (DATA_REL, LOG_REL):
            p = repo / rel
            self.files[rel] = p.read_bytes() if p.is_file() else None
        self.build = repo / "build"
        self.had_build = self.build.exists()
        if self.had_build:
            shutil.copytree(self.build, self.tmp / "build", symlinks=True)

    def restore(self):
        for rel, data in self.files.items():
            p = self.repo / rel
            if data is None:
                if p.exists():
                    p.unlink()
            else:
                p.write_bytes(data)
        if self.build.exists():
            shutil.rmtree(self.build)
        if self.had_build:
            shutil.copytree(self.tmp / "build", self.build, symlinks=True)

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def run_update(fragment_path: Path, repo: Path, dry_run=False, timeout=20.0, write_log=True,
               fetcher=fetch_status, skip_slow=False) -> tuple:
    """Return (exit_code, report_lines, subject)."""
    repo = Path(repo)
    report = []
    snap = Snapshot(repo)
    ok = False
    subject = None
    try:
        try:
            frag = json.loads(Path(fragment_path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise UpdateError(f"fragment unreadable ({exc.__class__.__name__})")
        errs = check_fragment(frag)
        if errs:
            raise UpdateError("\n".join(errs))
        report.append("PASS fragment shape")
        data_path = repo / DATA_REL
        doc = json.loads(data_path.read_text(encoding="utf-8"))
        merged, subject, urls = merge(doc, frag)
        data_path.write_text(dump(merged), encoding="utf-8")

        gates = [
            ("schema", lambda: ms.validate_madlanga(merged)),
            ("internal dialogue", lambda: internal_markers.findings(dump(merged), DATA_REL, public=True)),
            ("person-name allowlist", lambda: madlanga_names.findings_in_json(frag) + madlanga_names.findings_in_json(merged)),
            ("privacy_names", lambda: privacy_names.findings_in_json(merged)),
            ("label check", lambda: label_check(merged)),
            ("numbers check", lambda: numbers_check(merged)),
        ]
        for name, fn in gates:
            fails = fn()
            if fails:
                raise UpdateError(f"FAIL {name}\n" + "\n".join(fails))
            report.append(f"PASS {name}")
        code, out = _run([sys.executable, "pipeline/popia_gate.py", "data"], repo)
        if code != 0:
            raise UpdateError("FAIL popia_gate\n" + out)
        report.append("PASS popia_gate")
        fails, checked = sources_check(merged, urls, timeout, fetcher)
        if fails:
            raise UpdateError("FAIL sources check\n" + "\n".join(fails))
        report.append(f"PASS sources check ({checked} sources)")
        code, out = _run([sys.executable, "pipeline/build_site.py"], repo)
        if code != 0:
            raise UpdateError("FAIL build_site\n" + out)
        code, out = _run([sys.executable, "pipeline/site_gate.py", "build/site"], repo)
        if code != 0:
            raise UpdateError("FAIL site_gate\n" + out)
        report.append("PASS build_site and site_gate")
        if not skip_slow:
            code, out = _run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], repo)
            if code != 0:
                raise UpdateError("FAIL pytest\n" + out)
            report.append("PASS pytest")
            gitleaks = shutil.which("gitleaks")
            if not gitleaks:
                raise UpdateError("FAIL gitleaks not available (fails closed)")
            for args in (["git", "."], ["dir", "build/site"]):
                code, out = _run([gitleaks, *args, "--no-banner", "--redact"], repo)
                if code != 0:
                    raise UpdateError(f"FAIL gitleaks {args[0]}\n" + out)
            report.append("PASS gitleaks (history and build/site)")
        if dry_run:
            report.append("DRY RUN: all gates passed; tree restored")
        else:
            if write_log:
                log = repo / LOG_REL
                if not log.exists():
                    log.write_text("# SC-001 log: Madlanga Commission session updates\n\n"
                                   "| Date | Commit subject | Gate results | Sources checked |\n"
                                   "|---|---|---|---|\n", encoding="utf-8")
                with log.open("a", encoding="utf-8") as fh:
                    fh.write(f"| {frag['refreshed']} | {subject} | all gates passed | {checked} |\n")
            ok = True
            report.append(f"OK merged; commit subject: {subject}")
        return 0, report, subject
    except UpdateError as exc:
        report.append(str(exc))
        return 1, report, subject
    except Exception as exc:  # unexpected errors also fail closed
        report.append(f"FAIL unexpected error ({exc.__class__.__name__})")
        return 1, report, subject
    finally:
        if not ok:
            snap.restore()
        snap.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Apply one SC-001 Madlanga session or status update.")
    ap.add_argument("fragment")
    ap.add_argument("--repo", default=str(HERE.parent))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args(argv)
    code, report, _ = run_update(Path(a.fragment), Path(a.repo), a.dry_run, a.timeout, not a.no_log)
    print("\n".join(report))
    return code


if __name__ == "__main__":
    sys.exit(main())
