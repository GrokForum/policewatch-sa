"""POPIA and hygiene gate for committed data files.

Usage: python pipeline/popia_gate.py [data_dir]

Fails closed (exit 1) if:
  - the data directory is missing, or holds no files, or holds a file type or
    file that has no reviewed rule (new data files fail until reviewed);
  - data/sources.json is empty, unreadable, not valid JSON, or fails the
    source-register schema (required fields, field allowlist, value sets);
  - any string anywhere in a data file matches an identity-number, phone,
    email (other than the published privacy contact), vehicle-registration
    or local file-system path pattern, or contains an internal name
    (checked against pipeline/banned_terms.sha256);
  - a CSV has no reviewed column allowlist, or a column that is not on it.
"""
import csv
import json
import sys
from pathlib import Path

import sources_schema as ss
from pw_common import (
    DATA_DIR,
    banned_hits,
    load_banned_hashes,
    personal_info_findings,
)

# Reviewed data files. Anything else under data/ fails closed.
JSON_FILES = {"sources.json"}
# Reviewed CSV column allowlists (none yet; station, firearm and fleet tables
# arrive in later build units and need a reviewed entry here first).
CSV_ALLOWLIST: dict = {}
ALLOWED_SUFFIXES = {".json", ".csv"}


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
        if banned_hits(text, banned):
            failures.append(f"{where}: internal name")
    return failures


def check_sources(path: Path, banned: set) -> list:
    try:
        doc = ss.load_register(path)
    except ss.RegisterError as exc:
        return [f"{path.name}: {exc} (fails closed)"]
    failures = [f"{path.name}: {x}" for x in ss.validate_register(doc)]
    failures.extend(scan_strings(_walk_strings(doc, path.name), banned))
    return failures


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
    seen_sources = False
    for path in files:
        rel = path.relative_to(data_dir).as_posix()
        if path.suffix not in ALLOWED_SUFFIXES:
            failures.append(f"{rel}: file type has no reviewed rule (fails closed)")
        elif path.suffix == ".json":
            if rel != "sources.json":
                failures.append(f"{rel}: JSON file has no reviewed rule (fails closed)")
                continue
            seen_sources = True
            failures.extend(check_sources(path, banned))
        else:
            failures.extend(check_csv(path, banned))
    if not seen_sources and not failures:
        failures.append("sources.json missing (fails closed)")
    return failures


def main(argv) -> int:
    target = Path(argv[1]) if len(argv) > 1 else DATA_DIR
    if target.is_file():
        try:
            banned = load_banned_hashes()
        except (OSError, ValueError) as exc:
            print("FAIL", f"banned-terms list unusable: {exc} (fails closed)")
            return 1
        if target.name == "sources.json":
            failures = check_sources(target, banned)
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
