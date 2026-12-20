"""Shared station-key scheme for PoliceWatch SA and CrimeWatch SA.

Key format: <prov>-<station-slug> where prov is the 2-letter province code and
the slug is the lower-case ASCII SAPS station name with & replaced by and, runs
of non-alphanumeric characters replaced by -, and leading or trailing - trimmed.
Example: wc-khayelitsha.
"""
import re
import unicodedata

PROVINCE_CODES = {
    "Eastern Cape": "ec",
    "Free State": "fs",
    "Gauteng": "gp",
    "KwaZulu-Natal": "kzn",
    "Limpopo": "lp",
    "Mpumalanga": "mp",
    "Northern Cape": "nc",
    "North West": "nw",
    "Western Cape": "wc",
}
CODE_PROVINCES = {v: k for k, v in PROVINCE_CODES.items()}
# Canonical province codes of the shared geography key (watch-directory geo-v1.0.0):
# uppercase. station_key keeps the lowercase prefix.
CANONICAL_PROVINCE_CODES = tuple(c.upper() for c in PROVINCE_CODES.values())
KEY_RE = re.compile(r"^(ec|fs|gp|kzn|lp|mp|nc|nw|wc)-[a-z0-9]+(?:-[a-z0-9]+)*$")
SATELLITE_KEY_RE = re.compile(r"^(ec|fs|gp|kzn|lp|mp|nc|nw|wc)-sat-[a-z0-9]+(?:-[a-z0-9]+)*$")
PROFILE_PATH = "/stations/?station={key}"


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def province_code(province: str) -> str:
    if province not in PROVINCE_CODES:
        raise ValueError(f"unknown province {province!r}")
    return PROVINCE_CODES[province]


def station_key(province: str, station: str) -> str:
    slug = slugify(station)
    if not slug:
        raise ValueError("empty station slug")
    return f"{province_code(province)}-{slug}"


def satellite_key(province: str, satellite: str) -> str:
    slug = slugify(satellite)
    if not slug:
        raise ValueError("empty satellite slug")
    return f"{province_code(province)}-sat-{slug}"


def profile_path(key: str) -> str:
    return PROFILE_PATH.format(key=key)


def canonical_province_code(province: str):
    """Uppercase canonical province code, or None for a non-provincial name."""
    code = PROVINCE_CODES.get(province)
    return code.upper() if code else None


def normalise_name(name: str) -> str:
    """Compare names ignoring case, accents, spaces and punctuation."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]", "", s)
