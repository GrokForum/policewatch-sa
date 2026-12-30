"""Secondary-only domains must be cited beside another source."""
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

CONFIG = "secondary_only_domains.json"
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
CITATION_FIELDS = {
    "sources", "source", "source_urls", "source_url", "source_ids", "source_id",
    "finding_sources", "findings",
}


def validate_config(doc) -> list:
    if not isinstance(doc, dict) or set(doc) != {"description", "domains"}:
        return [f"{CONFIG}: expected fields 'description' and 'domains' (fails closed)"]
    f = []
    if not isinstance(doc["description"], str) or not doc["description"].strip():
        f.append(f"{CONFIG}: description must be a non-empty string")
    domains = doc["domains"]
    if not isinstance(domains, list):
        f.append(f"{CONFIG}: domains must be a list (fails closed)")
    else:
        for i, d in enumerate(domains):
            if not isinstance(d, str) or not DOMAIN_RE.fullmatch(d):
                f.append(f"{CONFIG}.domains[{i}]: invalid domain; use a lowercase domain name")
        if all(isinstance(d, str) for d in domains) and len(set(domains)) != len(domains):
            f.append(f"{CONFIG}: duplicate domain")
    return f


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _parsed(value):
    if not isinstance(value, str) or not value.strip():
        return None, ""
    s = unicodedata.normalize("NFKC", value).strip().replace("\\", "/")
    try:
        p = urlsplit(s if "://" in s or s.startswith("//") else "//" + s)
        h = p.hostname or ""
    except ValueError:
        return None, ""
    h = h.rstrip(".").lower().replace("\u3002", ".")
    try:
        h = h.encode("idna").decode("ascii") if h else ""
    except UnicodeError:
        pass
    return p, h


def is_secondary(url, domains) -> bool:
    _, h = _parsed(url)
    return bool(h) and any(h == d or h.endswith("." + d) for d in domains)


def _is_citation_field(key) -> bool:
    return key in CITATION_FIELDS or (
        isinstance(key, str) and (
            key.endswith("_sources") or key.endswith("_source_ids")
            or key.endswith("_source_urls") or key.endswith("_source_url")
        )
    )


def _urls(entry, register) -> list:
    """Return URLs represented by one citation; unresolved values return nothing."""
    if isinstance(entry, str):
        if entry in register:
            return _urls(register[entry], {}) if register[entry] is not None else []
        return [entry]
    if isinstance(entry, dict):
        out = []
        for k in ("url", "source_url"):
            if isinstance(entry.get(k), str):
                out.append(entry[k])
        for k in ("urls", "extra_urls"):
            if isinstance(entry.get(k), list):
                out.extend(u for u in entry[k] if isinstance(u, str))
        for k in ("source_id", "source_ids"):
            if k in entry:
                v = entry[k]
                for x in (v if isinstance(v, list) else [v]):
                    if isinstance(x, str) and x in register:
                        out.extend(_urls(register[x], {}))
        # Nested finding objects can carry their own sources.
        for k in ("sources",):
            if isinstance(entry.get(k), list):
                for x in entry[k]:
                    out.extend(_urls(x, register))
        return out
    return []


def _usable_companion(entry, register, domains) -> bool:
    if isinstance(entry, str) and entry in register:
        entry = register[entry]
    if isinstance(entry, dict):
        primary = entry.get("url") or entry.get("source_url")
    else:
        primary = entry
    urls = _urls(entry, register)
    if not urls or any(is_secondary(u, domains) for u in urls):
        return False
    # A reference to a registered source may resolve through source_id.
    if primary is None and len(urls) == 1:
        primary = urls[0]
    if not isinstance(primary, str) or not primary.startswith("https://"):
        return False
    p, h = _parsed(primary)
    return bool(p and p.scheme == "https" and h)


def check_document(doc, name: str, domains, register: dict) -> list:
    failures = []

    def walk(value, where):
        if isinstance(value, dict):
            for key, child in value.items():
                w = f"{where}.{key}"
                if _is_citation_field(key) and child is not None:
                    entries = child if isinstance(child, list) else [child]
                    secondary = [
                        (i, e) for i, e in enumerate(entries)
                        if any(is_secondary(u, domains) for u in _urls(e, register))
                    ]
                    if secondary:
                        if not any(_usable_companion(e, register, domains) for e in entries):
                            failures.append(
                                f"{w}: a secondary-only source must sit beside at least one other source in the same sources list"
                            )
                walk(child, w)
        elif isinstance(value, list):
            for i, child in enumerate(value):
                walk(child, f"{where}[{i}]")

    walk(doc, name)
    return failures


def check_file(doc, path: Path) -> list:
    path = Path(path)
    if path.name == CONFIG:
        return validate_config(doc)
    config_path = path.parent / CONFIG
    try:
        config = _read(config_path)
    except (OSError, ValueError):
        return [f"{CONFIG}: missing or unreadable secondary-only domain list (fails closed)"]
    problems = validate_config(config)
    if problems:
        return problems
    register = {}
    reg_path = path.parent / "sources.json"
    try:
        reg = _read(reg_path)
    except (OSError, ValueError):
        # The data gate reports the missing or invalid register separately.
        reg = None
    if isinstance(reg, dict) and isinstance(reg.get("sources"), list):
        for s in reg["sources"]:
            if isinstance(s, dict) and isinstance(s.get("id"), str):
                register[s["id"]] = s
    return check_document(doc, path.name, config["domains"], register)
