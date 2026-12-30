"""POPIA and hygiene gate for committed data files.

Usage: python pipeline/popia_gate.py [data_dir]

Fails closed (exit 1) if:
  - the data directory is missing, or holds no files, or holds a file type or
    file that has no reviewed rule (new data files fail until reviewed);
  - a reviewed JSON file is empty, unreadable, not valid JSON, or fails its
    allowlisted schema (required fields, field allowlist, value sets, key
    formats, cross-file key references, reconciliation to printed totals);
  - a reviewed file is missing;
  - any string anywhere in a data file matches an identity-number, phone,
    email (other than the published privacy contact), vehicle-registration
    or local file-system path pattern, or contains an internal name
    (checked against pipeline/banned_terms.sha256);
  - a string outside a source URL names a private person from the Madlanga
    Commission story who must be referred to by initials (privacy rule 3);
    names inside source URLs are allowed, because source links are kept;
  - a source on a domain listed in data/secondary_only_domains.json has no
    other source beside it in the same sources list;
  - a CSV has no reviewed column allowlist, or a column that is not on it.
"""
import csv
import json
import re
import sys
from pathlib import Path

import data_schemas as ds
import oversight_schemas as ovs
import privacy_names
import groundwork
import sources_schema as ss
import secondary_sources
import wave3_schemas as w3s
from pw_common import (
    DATA_DIR,
    banned_hits,
    load_banned_hashes,
    personal_info_findings,
)

# Reviewed JSON data files and their validators. Anything else fails closed.
JSON_FILES = ("sources.json", "stations.json", "satellites.json", "firearm_losses.json", "fleet_provinces.json",
              "performance.json", "oversight_timeline.json", "leadership.json",
              "ipid_oversight.json", "station_scorecard.json", "politician_links.json",
              "secondary_only_domains.json")
# Reviewed CSV column allowlists (none yet).
CSV_ALLOWLIST: dict = {}
ALLOWED_SUFFIXES = {".json", ".csv"}

# Generic vehicle-registration token: 6-10 letters and digits, starting with a
# letter, mixing both, e.g. the formats in the NW4408 Annexure A workbook.
# Parliamentary question numbers (NW1234, RNW1234) are excluded.
REG_TOKEN_RE = re.compile(r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z][A-Z0-9]{5,9}\b")
QUESTION_NO_RE = re.compile(r"^R?NW\d{4}$")
# Outlet names that look like registration tokens.
NOT_REGISTRATION = frozenset({"NEWS24"})


def registration_tokens(text: str) -> list:
    from pw_common import decode_text
    return [t for t in REG_TOKEN_RE.findall(decode_text(text).upper()) if not QUESTION_NO_RE.match(t) and t not in NOT_REGISTRATION]


def _walk_strings(value, where):
    if isinstance(value, str):
        yield where, value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield f"{where}.{k}", str(k)
            yield from _walk_strings(v, f"{where}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _walk_strings(v, f"{where}[{i}]")
    elif value is not None and not isinstance(value, (int, float, bool)):
        yield where, str(value)


def scan_strings(pairs, banned: set) -> list:
    failures = []
    for where, text in pairs:
        failures.extend(personal_info_findings(text, where))
        if registration_tokens(text):
            failures.append(f"{where}: vehicle-registration token")
        if banned_hits(text, banned):
            failures.append(f"{where}: internal name")
    return failures


def _load_json(path: Path):
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"{path.name}: unreadable ({exc.__class__.__name__}) (fails closed)"
    if not raw.strip():
        return None, f"{path.name}: empty file (fails closed)"
    try:
        return json.loads(raw), None
    except ValueError:
        return None, f"{path.name}: not valid JSON (fails closed)"


def check_json(path: Path, banned: set, stations_doc=None) -> tuple:
    doc, err = _load_json(path)
    if err:
        return [err], None
    name = path.name
    if name == "sources.json":
        failures = [f"{name}: {x}" for x in ss.validate_register(doc)]
    elif name == "stations.json":
        failures = ds.validate_stations(doc)
    elif name == "satellites.json":
        failures = ds.validate_satellites(doc, stations_doc)
    elif name == "firearm_losses.json":
        failures = ds.validate_firearms(doc, stations_doc)
    elif name == "fleet_provinces.json":
        failures = ds.validate_fleet(doc)
    elif name == "performance.json":
        failures = ovs.validate_performance(doc, stations_doc)
    elif name == "oversight_timeline.json":
        failures = ovs.validate_oversight(doc)
    elif name == "leadership.json":
        failures = ovs.validate_leadership(doc)
    elif name == "ipid_oversight.json":
        failures = w3s.validate_ipid(doc)
    elif name == "station_scorecard.json":
        failures = w3s.validate_scorecard(doc, stations_doc)
    elif name == "politician_links.json":
        failures = w3s.validate_politician_links(doc)
    elif name == secondary_sources.CONFIG:
        failures = secondary_sources.validate_config(doc)
    else:
        failures = [f"{name}: JSON file has no reviewed rule (fails closed)"]
    failures = list(failures) + scan_strings(_walk_strings(doc, name), banned)
    if name != secondary_sources.CONFIG:
        failures += secondary_sources.check_file(doc, path)
    if doc is not None:
        failures += groundwork.province_code_findings(doc, name)
    if name in privacy_names.CHECKED_FILES:
        failures += [f"{name}: {x}" for x in privacy_names.findings_in_json(doc)]
    return failures, doc


def check_csv(path: Path, banned: set) -> list:
    if path.name not in CSV_ALLOWLIST:
        return [f"{path.name}: no reviewed column allowlist (fails closed until reviewed)"]
    failures = []
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return [f"{path.name}: empty CSV (fails closed)"]
    header = rows[0]
    allowed = set(CSV_ALLOWLIST[path.name])
    extra = [c for c in header if c not in allowed]
    if extra:
        failures.append(f"{path.name}: columns not on the allowlist: {extra}")
    if len(rows) < 2:
        failures.append(f"{path.name}: no data rows (fails closed)")
    pairs = ((f"{path.name}:{i}", cell) for i, row in enumerate(rows) for cell in row)
    failures.extend(scan_strings(pairs, banned))
    return failures


def check_tree(data_dir: Path = DATA_DIR) -> list:
    data_dir = Path(data_dir)
    if not data_dir.is_dir():
        return ["data directory missing (fails closed)"]
    files = sorted(p for p in data_dir.rglob("*") if p.is_file())
    if not files:
        return ["no data files (fails closed)"]
    try:
        banned = load_banned_hashes()
    except (OSError, ValueError) as exc:
        return [f"banned-terms list unusable: {exc} (fails closed)"]
    failures = []
    present = {p.relative_to(data_dir).as_posix() for p in files}
    for req in JSON_FILES:
        if req not in present:
            failures.append(f"{req} missing (fails closed)")
    stations_doc = None
    if (data_dir / "stations.json").is_file():
        stations_doc, _ = _load_json(data_dir / "stations.json")
    # stations.json first so cross-file checks have it
    ordered = sorted(files, key=lambda p: (p.name != "stations.json", p.name))
    for path in ordered:
        rel = path.relative_to(data_dir).as_posix()
        if path.suffix not in ALLOWED_SUFFIXES:
            failures.append(f"{rel}: file type has no reviewed rule (fails closed)")
        elif path.suffix == ".json":
            if rel not in JSON_FILES:
                failures.append(f"{rel}: JSON file has no reviewed rule (fails closed)")
                continue
            f, _ = check_json(path, banned, stations_doc)
            failures.extend(f)
        else:
            failures.extend(check_csv(path, banned))
    # RFC-004: geography-key pin lives beside the data directory.
    lock_path = data_dir.parent / "geo-ref.lock.json"
    if not lock_path.is_file():
        failures.append("geo-ref.lock.json missing (fails closed)")
    else:
        try:
            lock_doc = json.loads(lock_path.read_text(encoding="utf-8") or "null")
        except ValueError:
            failures.append("geo-ref.lock.json: not valid JSON (fails closed)")
        else:
            failures.extend(groundwork.validate_lock(lock_doc))
            if lock_doc is not None:
                # A 64-hex SHA-256 digest can contain letter-digit runs that look
                # like a vehicle registration; digests are checked by format instead.
                pairs = [(w, s) for w, s in _walk_strings(lock_doc, "geo-ref.lock.json")
                         if not (w.endswith(".sha256") and (s == "sha256" or groundwork.SHA256_RE.match(s)))]
                failures.extend(scan_strings(pairs, banned))
    return failures


def main(argv) -> int:
    target = Path(argv[1]) if len(argv) > 1 else DATA_DIR
    if target.is_file():
        try:
            banned = load_banned_hashes()
        except (OSError, ValueError) as exc:
            print("FAIL", f"banned-terms list unusable: {exc} (fails closed)")
            return 1
        if target.suffix == ".json":
            stations_doc = None
            sp = target.parent / "stations.json"
            if sp.is_file():
                stations_doc, _ = _load_json(sp)
            failures, _ = check_json(target, banned, stations_doc)
        elif target.suffix == ".csv":
            failures = check_csv(target, banned)
        else:
            failures = [f"{target.name}: file type has no reviewed rule (fails closed)"]
    else:
        failures = check_tree(target)
    if failures:
        for item in failures:
            print("FAIL", item)
        return 1
    print("PASS POPIA gate")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
