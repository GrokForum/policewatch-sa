"""Source-register schema for data/sources.json (build unit U2).

The register is seeded from section 3 of the project's scoping research
(9 Dec 2026). Every URL in it must appear in that research; none is invented.
"""
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

TOP_FIELDS = ("schema_version", "register", "last_tested", "sources")
REQUIRED_FIELDS = (
    "id", "name", "url", "extra_urls", "fetch_method", "format",
    "cadence", "last_checked", "status", "notes",
)
OPTIONAL_FIELDS = ("url_is_prefix", "scope_items")
FETCH_METHODS = ("curl", "webfetch", "curl_or_webfetch", "mixed", "not_tested")
STATUSES = ("ok", "partial", "webfetch_only", "untested", "lead_only")
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SCOPE_ITEM_RE = re.compile(r"^[MWVP]\d+$")


class RegisterError(Exception):
    pass


def _date_ok(value) -> bool:
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _url_ok(value) -> bool:
    if not isinstance(value, str) or not value or re.search(r"\s", value):
        return False
    parts = urlsplit(value)
    return parts.scheme == "https" and bool(parts.netloc)


def validate_register(doc) -> list:
    """Return a list of schema failures; empty means valid. Fails closed."""
    f = []
    if not isinstance(doc, dict):
        return ["register: top level must be an object"]
    extra = sorted(set(doc) - set(TOP_FIELDS))
    missing = [k for k in TOP_FIELDS if k not in doc]
    if extra:
        f.append(f"register: unexpected top-level fields {extra}")
    if missing:
        f.append(f"register: missing top-level fields {missing}")
    if doc.get("schema_version") != 1:
        f.append("register: schema_version must be 1")
    if not isinstance(doc.get("register"), str) or not doc.get("register", "").strip():
        f.append("register: 'register' must be a non-empty string")
    if "last_tested" in doc and not _date_ok(doc["last_tested"]):
        f.append("register: last_tested must be a YYYY-MM-DD date")
    sources = doc.get("sources")
    if not isinstance(sources, list):
        f.append("register: 'sources' must be a list")
        return f
    if not sources:
        f.append("register: 'sources' is empty (fails closed)")
        return f
    seen = set()
    for i, s in enumerate(sources):
        where = f"sources[{i}]"
        if not isinstance(s, dict):
            f.append(f"{where}: must be an object")
            continue
        sid = s.get("id")
        if isinstance(sid, str):
            where = f"sources[{sid}]"
        unknown = sorted(set(s) - set(REQUIRED_FIELDS) - set(OPTIONAL_FIELDS))
        absent = [k for k in REQUIRED_FIELDS if k not in s]
        if unknown:
            f.append(f"{where}: fields not on the allowlist {unknown}")
        if absent:
            f.append(f"{where}: required fields missing {absent}")
        if not isinstance(sid, str) or not ID_RE.match(sid):
            f.append(f"{where}: id must be a lower-case slug")
        elif sid in seen:
            f.append(f"{where}: duplicate id")
        else:
            seen.add(sid)
        for k in ("name", "format", "cadence", "notes"):
            if k in s and (not isinstance(s[k], str) or not s[k].strip()):
                f.append(f"{where}: {k} must be a non-empty string")
        if "url" in s and s["url"] is not None and not _url_ok(s["url"]):
            f.append(f"{where}: url must be an https URL or null")
        if s.get("url") is None and not s.get("extra_urls"):
            f.append(f"{where}: a source with no url needs at least one extra_url")
        if "url_is_prefix" in s and not isinstance(s["url_is_prefix"], bool):
            f.append(f"{where}: url_is_prefix must be true or false")
        if "extra_urls" in s:
            if not isinstance(s["extra_urls"], list):
                f.append(f"{where}: extra_urls must be a list")
            else:
                for u in s["extra_urls"]:
                    if not _url_ok(u):
                        f.append(f"{where}: extra_urls entry is not an https URL: {u!r}")
                if len(set(map(str, s["extra_urls"]))) != len(s["extra_urls"]):
                    f.append(f"{where}: duplicate extra_urls")
                if s.get("url") in s["extra_urls"]:
                    f.append(f"{where}: url repeated in extra_urls")
        if "fetch_method" in s and s["fetch_method"] not in FETCH_METHODS:
            f.append(f"{where}: fetch_method not one of {list(FETCH_METHODS)}")
        if "status" in s and s["status"] not in STATUSES:
            f.append(f"{where}: status not one of {list(STATUSES)}")
        if "last_checked" in s:
            lc = s["last_checked"]
            if lc is None:
                if s.get("status") != "untested":
                    f.append(f"{where}: last_checked may be null only when status is untested")
            elif not _date_ok(lc):
                f.append(f"{where}: last_checked must be a YYYY-MM-DD date or null")
        if "scope_items" in s:
            si = s["scope_items"]
            if not isinstance(si, list) or not all(isinstance(x, str) and SCOPE_ITEM_RE.match(x) for x in si):
                f.append(f"{where}: scope_items must be a list of fact ids such as M1 or V6")
    return f


def load_register(path: Path):
    """Load and parse the register; raises RegisterError on unreadable input."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise RegisterError(f"unreadable ({exc.__class__.__name__})")
    if not raw.strip():
        raise RegisterError("empty file")
    try:
        return json.loads(raw)
    except ValueError:
        raise RegisterError("not valid JSON")


def register_urls(doc) -> set:
    urls = set()
    for s in doc.get("sources", []) if isinstance(doc, dict) else []:
        if isinstance(s, dict):
            if isinstance(s.get("url"), str):
                urls.add(s["url"])
            for u in s.get("extra_urls") or []:
                if isinstance(u, str):
                    urls.add(u)
    return urls
