"""Shared constants and text helpers for the PoliceWatch SA pipeline."""
import hashlib
import html as html_lib
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SOURCES_PATH = DATA_DIR / "sources.json"
CHANGES_DIR = ROOT / "changes"
BANNED_HASHES_FILE = Path(__file__).resolve().parent / "banned_terms.sha256"

SITE_NAME = "PoliceWatch SA"
PRIVACY_EMAIL = "privacy@grokforum.site"
ALLOWED_EMAILS = {PRIVACY_EMAIL}

SIBLINGS = (
    ("CrimeWatch SA", "https://crimewatch.grokforum.site/"),
    ("PoliticianWatch SA", "https://politicianwatch.grokforum.site/"),
    ("Watch directory", "https://watch.grokforum.site/"),
)

# The five fact labels used by MediaWatch SA and CrimeWatch SA.
LABELS = {
    "Proven": "Direct primary evidence checked (official text, unedited primary clip, API-verified post, court record, etc.)",
    "Established": "Strong secondary corroboration; reasonable people would treat as settled for practical purposes",
    "Alleged": "Asserted by a source; not independently confirmed",
    "Disputed": "Credible conflicting accounts or interpretations remain",
    "Not established": "Insufficient evidence; includes pure opinion when scored as if it were fact",
}

# The ten shared watch-site privacy rules (owner GO 15 Dec 2026), word for word.
PRIVACY_RULES = (
    "Politicians, officials and very public figures are named in their public role, with sources, even when they're accused or caught up in a scandal over public funds. The same rule applies on every site.",
    "People convicted by a court may be named.",
    "Private people who are accused, arrested or out on bail get initials or a description, like \"a man, 34\". Junior police officers count as private people here.",
    "Children are never named and their school is never given, whether they're a victim, a witness or accused, living or dead. We only link the article.",
    "Dead adults may be named the way the source names them.",
    "Places stay at town or police-station level, with no suburb, village, street, farm name or mall.",
    "Private people are never doxxed. That means no home address, phone, email, ID number, account details or family members.",
    "Source links are always kept and never dropped. If a link's address or headline breaks these rules, only our link text changes, to the outlet and date.",
    "Claims stay marked Alleged until they're proven or a court rules, and every fact has a source.",
    "Anything naming a private person gets a privacy review before it's published. Corrections and removal requests go to privacy@grokforum.site.",
)

# Personal-information patterns.
ID_RE = re.compile(r"(?<!\d)\d{13}(?!\d)")
PHONE_RE = re.compile(
    r"(?:\+27[\s.\-]?(?:\(0\))?[\s.\-]?\d{2}[\s.\-]?\d{3}[\s.\-]?\d{4}(?!\d)"
    r"|(?<!\d)0\d{2}[\s.\-]?\d{3}[\s.\-]?\d{4}(?!\d))"
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+\s*(?:@|\(at\)|\[at\])\s*[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", re.I)
# South African vehicle registration plates: older provincial formats
# (ABC 123 GP, CA 123-456, ND 123-456) and the newer format (AB 12 CD GP, ABC 123 L).
_PROVINCE_SUFFIX = r"(?:GP|ZN|WC|EC|NC|FS|MP|NW|L)"
PLATE_RES = (
    re.compile(r"\b[A-Z]{2,3}\s?\d{3}\s?" + _PROVINCE_SUFFIX + r"\b"),
    re.compile(r"\b[A-Z]{1,3}\s?\d{3}[\s-]?\d{3}\b"),
    re.compile(r"\b[A-Z]{2}\s?\d{2}\s?[A-Z]{2}\s?" + _PROVINCE_SUFFIX + r"\b"),
    re.compile(r"\b[A-Z]{3}\s?\d{3}\s?L\b"),
    # SAPS B-series plates: B followed by digits and a closing B (e.g. B 123456 B),
    # and lettered B-series plates (e.g. BBD 123 B, BB 1234 B).
    re.compile(r"\bB\s?\d{2,7}\s?B\b"),
    re.compile(r"\bB[A-Z]{1,2}\s?\d{2,6}\s?B\b"),
)
# Local file-system paths and file URLs must never appear in data or on pages.
INTERNAL_PATH_RE = re.compile(
    r"(file:(?://|\\\\)|(?<![\w/])/(?:home|workspace|root|tmp|Users)/|[A-Za-z]:\\\\|/cursor/)",
    re.I,
)
# Company registration numbers (for example 1998/123456/07) and director wording.
REG_NUMBER_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}\s?/\s?\d{6}\s?/\s?\d{2}(?!\d)|\b[KBkb]\d{4}\s?/\s?\d{4,6}\b")
DIRECTOR_RE = re.compile(r"\bdirectors?\b|\bregistration\s+(?:number|no\.?)\b|\breg\.?\s*no\.?\b|\bphysical\s+address\b|\bregistered\s+(?:office|address)\b", re.I)


def decode_text(text: str) -> str:
    """Undo HTML entities, percent-encoding and compatibility forms, repeatedly."""
    prev = None
    cur = text
    for _ in range(4):
        if cur == prev:
            break
        prev = cur
        cur = unquote(html_lib.unescape(cur))
        cur = unicodedata.normalize("NFKC", cur)
    return cur


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def load_banned_hashes(path: Path = BANNED_HASHES_FILE) -> set:
    """Load sha256 hashes of internal names. Missing or empty file fails closed."""
    if not path.is_file():
        raise FileNotFoundError("banned-terms list missing")
    hashes = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not re.fullmatch(r"[0-9a-f]{64}", line):
            raise ValueError("banned-terms list malformed")
        hashes.add(line)
    if not hashes:
        raise ValueError("banned-terms list empty")
    return hashes


def banned_hits(text: str, hashes: set) -> int:
    tokens = re.findall(r"[a-z]+", decode_text(text).lower())
    return sum(1 for t in tokens if hashlib.sha256(t.encode()).hexdigest() in hashes)


def personal_info_findings(text: str, where: str, allow_contact: bool = True) -> list:
    """Identity-number, phone, email, plate and internal-path findings in text."""
    out = []
    t = decode_text(text)
    if ID_RE.search(t):
        out.append(f"{where}: identity-number pattern")
    if PHONE_RE.search(t):
        out.append(f"{where}: phone-number pattern")
    for m in EMAIL_RE.finditer(t):
        addr = re.sub(r"\s+", "", m.group(0)).lower()
        if allow_contact and addr == PRIVACY_EMAIL:
            continue
        out.append(f"{where}: email address")
        break
    if any(p.search(t) for p in PLATE_RES):
        out.append(f"{where}: vehicle-registration pattern")
    if INTERNAL_PATH_RE.search(t):
        out.append(f"{where}: local file-system path")
    return out
