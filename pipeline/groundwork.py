"""Shared groundwork (Wave 2): geography-key pin, sitemap, llms.txt and manifest.

Field names follow the shared groundwork plan and the watch-directory
geo-v1.0.0 release (RFC-WD-004, RFC-WD-006, RFC-WD-013).
"""
import json
import re
from pathlib import Path
from xml.etree import ElementTree

SITE_BASE = "https://policewatch.grokforum.site"
SITE_ID = "policewatch-sa"
DATA_AS_OF = "2026-12-27"
# SAPS quarterly crime statistics are released about every three months.
CADENCE_DAYS = 92
LASTMOD = "2026-12-27"

GEO_TAG = "geo-v1.0.0"
GEO_COMMIT = "5174759ec5e18638d671f523521a4ebffddc5503"
MDB_VINTAGE = "2021"
GEO_BASE = "https://watch.grokforum.site/data/v1/geo/"
CROSSWALK_SCHEMA_URL = GEO_BASE + "sa_geo_saps_crosswalk.schema.json"
CANONICAL_PROVINCE_CODES = ["EC", "FS", "GP", "KZN", "LP", "MP", "NC", "NW", "WC"]
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SHA1_RE = re.compile(r"^[0-9a-f]{40}$")

SITEMAP_PATHS = ("/", "/stations/", "/firearms/", "/fleet/", "/performance/", "/scorecard/",
                 "/ipid/", "/oversight/", "/madlanga/", "/leadership/", "/method/", "/privacy/")
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

LLMS_STATUS = "Status: DRAFT (not indexed; robots.txt Disallow: /; noindex, nofollow)"
LLMS_LICENCE = "Software: AGPL-3.0. Data and text: CC BY-SA 4.0."
LLMS_CONTACT = "Contact: privacy@grokforum.site"
LLMS_LINKS = (SITE_BASE + "/method/", SITE_BASE + "/privacy/", SITE_BASE + "/sitemap.xml", SITE_BASE + "/manifest.json")
SUMMARY = ("A fact-first record of the South African Police Service as an institution: leadership and oversight, "
           "stations and satellite stations, official firearms stolen or lost, the vehicle fleet by province, and crime and detection performance.")

MANIFEST_REQUIRED = ("site_id", "data_as_of", "cadence_days", "indexable", "methodology_url",
                     "privacy_url", "sitemap_url", "llms_url", "geo_ref", "datasets")

DATASETS = (
    ("sources", "sources.json", "Source register"),
    ("stations", "stations.json", "Police station master list"),
    ("satellites", "satellites.json", "Designated satellite police stations"),
    ("firearm_losses", "firearm_losses.json", "Official SAPS firearms stolen or lost, by station and financial year"),
    ("fleet_provinces", "fleet_provinces.json", "SAPS vehicle fleet by province"),
    ("performance", "performance.json", "Murders, detection rate and targets"),
    ("oversight_timeline", "oversight_timeline.json", "Madlanga Commission and Parliament ad hoc committee timeline"),
    ("leadership", "leadership.json", "SAPS and police ministry leadership status"),
    ("ipid_oversight", "ipid_oversight.json", "IPID 2025/26 oversight statistics (Annual Report, Vote 24)"),
    ("station_scorecard", "station_scorecard.json", "Station scorecard pilot: top-30 murder stations joined with firearm losses and satellites"),
    ("politician_links", "politician_links.json", "Police-politician link feed for PoliticianWatch SA"),
    ("madlanga", "madlanga.json", "Madlanga Commission session log, highlights, witness board and reporting chains"),
)


def sitemap_xml() -> str:
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', f'<urlset xmlns="{SITEMAP_NS}">']
    for path in SITEMAP_PATHS:
        lines += ["  <url>", f"    <loc>{SITE_BASE}{path}</loc>", f"    <lastmod>{LASTMOD}</lastmod>", "  </url>"]
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def llms_txt() -> str:
    return "\n".join([
        "# PoliceWatch SA",
        "",
        f"> {SUMMARY}",
        "",
        LLMS_STATUS,
        LLMS_LICENCE + " Closed or proprietary use requires a written agreement (see COMMERCIAL.md). Official and third-party source material remains under its own terms.",
        "Static HTML with no JavaScript. Drafts are labelled.",
        LLMS_CONTACT,
        "",
        "## Pages",
        "",
        f"- [Home]({SITE_BASE}/)",
        f"- [Stations]({SITE_BASE}/stations/)",
        f"- [Firearms]({SITE_BASE}/firearms/)",
        f"- [Fleet]({SITE_BASE}/fleet/)",
        f"- [Performance]({SITE_BASE}/performance/)",
        f"- [Station scorecard]({SITE_BASE}/scorecard/)",
        f"- [IPID oversight]({SITE_BASE}/ipid/)",
        f"- [Oversight]({SITE_BASE}/oversight/)",
        f"- [Madlanga Commission]({SITE_BASE}/madlanga/)",
        f"- [Leadership]({SITE_BASE}/leadership/)",
        f"- [Method and labels]({SITE_BASE}/method/)",
        f"- [Privacy notice]({SITE_BASE}/privacy/)",
        "",
        "## Machine-readable",
        "",
        f"- [Sitemap]({SITE_BASE}/sitemap.xml)",
        f"- [Site manifest]({SITE_BASE}/manifest.json)",
        f"- [Shared SA geography key: SAPS crosswalk schema]({CROSSWALK_SCHEMA_URL})",
        "",
    ])


def geo_ref() -> dict:
    return {
        "tag": GEO_TAG,
        "commit_sha": GEO_COMMIT,
        "mdb_vintage": MDB_VINTAGE,
        "saps_crosswalk_schema_url": CROSSWALK_SCHEMA_URL,
        "lock_file": "geo-ref.lock.json",
    }


def manifest(data_dir: Path) -> dict:
    import hashlib
    datasets = []
    for ds_id, fname, title in DATASETS:
        p = Path(data_dir) / fname
        datasets.append({
            "id": ds_id,
            "title": title,
            "file": "data/" + fname,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "published_in_site": False,
        })
    return {
        "schema": "policewatch.manifest/v1",
        "site_id": SITE_ID,
        "name": "PoliceWatch SA",
        "status": "DRAFT",
        "data_as_of": DATA_AS_OF,
        "cadence_days": CADENCE_DAYS,
        "indexable": False,
        "methodology_url": SITE_BASE + "/method/",
        "privacy_url": SITE_BASE + "/privacy/",
        "sitemap_url": SITE_BASE + "/sitemap.xml",
        "llms_url": SITE_BASE + "/llms.txt",
        "licence_code": "AGPL-3.0",
        "licence_data": "CC BY-SA 4.0",
        "contact": "privacy@grokforum.site",
        "geo_ref": geo_ref(),
        "datasets": datasets,
        "notes": [
            "Raw data files stay in the repository and are not published in the draft site.",
            "Station-level crime counts are reused from CrimeWatch SA.",
        ],
    }


def manifest_json(data_dir: Path) -> str:
    return json.dumps(manifest(data_dir), indent=2, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------- validators

def validate_lock(doc) -> list:
    f = []
    name = "geo-ref.lock.json"
    if not isinstance(doc, dict):
        return [f"{name}: must be an object"]
    allowed = {"schema", "source", "mdb_vintage", "saps_crosswalk_schema_url", "province_codes", "files", "adoption"}
    extra = sorted(set(doc) - allowed)
    if extra:
        f.append(f"{name}: fields not on the allowlist {extra}")
    missing = sorted(allowed - set(doc))
    if missing:
        f.append(f"{name}: required fields missing {missing}")
        return f
    src = doc["source"]
    if not isinstance(src, dict) or set(src) != {"repository", "tag", "commit_sha", "base_url"}:
        f.append(f"{name}: source must have repository, tag, commit_sha and base_url")
    else:
        if src["tag"] != GEO_TAG:
            f.append(f"{name}: tag must be {GEO_TAG}")
        if not (isinstance(src["commit_sha"], str) and SHA1_RE.match(src["commit_sha"])) or src["commit_sha"] != GEO_COMMIT:
            f.append(f"{name}: commit_sha must be the 40-hex commit of {GEO_TAG}")
        if src["base_url"] != GEO_BASE:
            f.append(f"{name}: base_url unexpected")
    if doc["mdb_vintage"] != MDB_VINTAGE:
        f.append(f"{name}: mdb_vintage must be \"{MDB_VINTAGE}\"")
    if doc["saps_crosswalk_schema_url"] != CROSSWALK_SCHEMA_URL:
        f.append(f"{name}: saps_crosswalk_schema_url unexpected")
    if doc["province_codes"] != CANONICAL_PROVINCE_CODES:
        f.append(f"{name}: province_codes must be the canonical uppercase 9-code enum")
    files = doc["files"]
    if not isinstance(files, list) or not files:
        f.append(f"{name}: files must be a non-empty list")
    else:
        for i, x in enumerate(files):
            if not isinstance(x, dict) or set(x) != {"name", "sha256"} or not SHA256_RE.match(str(x.get("sha256", ""))):
                f.append(f"{name}.files[{i}]: must have name and a sha256 hex digest")
    ad = doc["adoption"]
    if not isinstance(ad, dict) or set(ad) != {"province_code_field", "station_key", "mdb_mapping", "mdb_code", "mdb_vintage"}:
        f.append(f"{name}: adoption block unexpected")
    else:
        if ad["mdb_code"] is not None:
            f.append(f"{name}: adoption.mdb_code must be null until a crosswalk is verified")
        if ad["mdb_vintage"] != MDB_VINTAGE:
            f.append(f"{name}: adoption.mdb_vintage must be \"{MDB_VINTAGE}\"")
    return f


def province_code_findings(doc, name) -> list:
    """Every province_code field must be an uppercase canonical code, or null."""
    f = []

    def walk(v, where):
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "province_code" and not (x is None or (isinstance(x, str) and x in CANONICAL_PROVINCE_CODES)):
                    f.append(f"{name}: {where}.{k} is not an uppercase canonical province code or null")
                walk(x, f"{where}.{k}")
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{where}[{i}]")

    walk(doc, "")
    return f


def check_sitemap(text: str) -> list:
    f = []
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        return [f"sitemap.xml: not valid XML ({exc})"]
    if root.tag != f"{{{SITEMAP_NS}}}urlset":
        f.append("sitemap.xml: root must be urlset in the Sitemap 0.9 namespace")
    locs = []
    for url in root:
        if url.tag != f"{{{SITEMAP_NS}}}url":
            f.append("sitemap.xml: unexpected element in urlset")
            continue
        loc = url.find(f"{{{SITEMAP_NS}}}loc")
        lastmod = url.find(f"{{{SITEMAP_NS}}}lastmod")
        if loc is None or not (loc.text or "").strip():
            f.append("sitemap.xml: url without loc")
            continue
        if lastmod is None or not re.match(r"^\d{4}-\d{2}-\d{2}$", (lastmod.text or "").strip()):
            f.append(f"sitemap.xml: {loc.text}: lastmod missing or not YYYY-MM-DD")
        locs.append(loc.text.strip())
    want = [SITE_BASE + p for p in SITEMAP_PATHS]
    if locs != want:
        f.append(f"sitemap.xml: must list exactly the {len(want)} canonical pages in order")
    for bad in ("404", "changes", "/data/", ".json"):
        if any(bad in loc for loc in locs):
            f.append(f"sitemap.xml: must not list {bad}")
    return f


def check_llms(text: str) -> list:
    f = []
    lines = text.splitlines()
    if not lines or lines[0] != "# PoliceWatch SA":
        f.append("llms.txt: first line must be '# PoliceWatch SA'")
    for req in (LLMS_STATUS, LLMS_CONTACT):
        if req not in lines:
            f.append(f"llms.txt: missing line '{req}'")
    if not any(ln.startswith(LLMS_LICENCE) for ln in lines):
        f.append(f"llms.txt: missing licence line '{LLMS_LICENCE}'")
    for link in LLMS_LINKS:
        if link not in text:
            f.append(f"llms.txt: missing link {link}")
    if re.search(r"\bindex,\s*follow\b", text) and "noindex" not in text:
        f.append("llms.txt: claims indexing")
    return f


def check_manifest(text: str) -> list:
    f = []
    try:
        doc = json.loads(text)
    except ValueError:
        return ["manifest.json: not valid JSON (fails closed)"]
    if not isinstance(doc, dict):
        return ["manifest.json: must be an object"]
    for k in MANIFEST_REQUIRED:
        if k not in doc:
            f.append(f"manifest.json: required key {k} missing")
    if f:
        return f
    if doc["site_id"] != SITE_ID:
        f.append("manifest.json: site_id must be policewatch-sa")
    if not (isinstance(doc["data_as_of"], str) and re.match(r"^\d{4}-\d{2}-\d{2}$", doc["data_as_of"])):
        f.append("manifest.json: data_as_of must be a date")
    c = doc["cadence_days"]
    if not (isinstance(c, int) and not isinstance(c, bool) and c > 0):
        f.append("manifest.json: cadence_days must be a positive integer")
    if doc["indexable"] is not False:
        f.append("manifest.json: indexable must be false")
    if doc["methodology_url"] != SITE_BASE + "/method/":
        f.append("manifest.json: methodology_url unexpected")
    g = doc["geo_ref"]
    if not isinstance(g, dict) or g.get("tag") != GEO_TAG or g.get("commit_sha") != GEO_COMMIT or g.get("mdb_vintage") != MDB_VINTAGE:
        f.append("manifest.json: geo_ref must pin geo-v1.0.0, its commit and mdb_vintage 2021")
    ds = doc["datasets"]
    if not isinstance(ds, list) or not ds:
        f.append("manifest.json: datasets must be a non-empty list")
    else:
        for i, d in enumerate(ds):
            if not isinstance(d, dict) or not {"id", "title", "file", "sha256", "published_in_site"} <= set(d):
                f.append(f"manifest.json: datasets[{i}] missing fields")
            elif not SHA256_RE.match(str(d["sha256"])):
                f.append(f"manifest.json: datasets[{i}] sha256 invalid")
    return f
