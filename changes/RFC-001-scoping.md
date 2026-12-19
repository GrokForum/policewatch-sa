# RFC-001: PoliceWatch SA repository skeleton and source register (U1 + U2)

- **Date:** 19 Dec 2026
- **Environment:** DEV (local repository only; branch `rfc/001-scoping`)
- **Status:** PENDING REVIEW
- **Pre-change state:** new repository, no earlier commit. Rollback is deleting the local repository.

## Goal

Create the local PoliceWatch SA repository and its first two build units from the project's scoping research (9 Dec 2026):

- **U1 Repo and RFC skeleton:** repository layout following CrimeWatch SA conventions, this RFC, `STATUS.md`, a static draft-site builder, and fail-closed data and site gates with tests.
- **U2 Source register as data:** `data/sources.json`, seeded from section 3 of the scoping research, with schema validation.

## Decisions recorded

- **Home (owner GO t1358u):** PoliceWatch SA is its own repository and draft site (`policewatch.grokforum.site`), alongside CrimeWatch SA, and links to CrimeWatch SA and PoliticianWatch SA.
- **Label set:** the five CrimeWatch SA labels, **Proven / Established / Alleged / Disputed / Not established** (MediaWatch SA methodology), so the sister sites match and rule 9 is met. In the scoping research, "Reported" maps to Alleged and "Unconfirmed" maps to Not established.
- **Privacy:** the ten shared watch-site privacy rules (owner GO 15 Dec 2026) are published word for word on the privacy page. Junior police officers count as private people (rule 3). Contact is privacy@grokforum.site.
- **Directorship disclosure:** no director name, registration number or physical address is published anywhere; contact goes through the published site address. The site gate fails on director or registration wording and on registration-number patterns.
- **Defaults adopted for U1/U2 (for later units):**
  - Mkhwanazi is described neutrally as "the officer whose July 2025 allegations led to the Madlanga Commission", and his Hawks post as an appointment.
  - NW2490 firearm losses are reported as SAPS classifies them (official SAPS firearms stolen or lost, recorded against police stations), with an explicit note that the data does not split firearms taken from station safes from those lost by members on duty, and does not cover exhibits.
  - Vehicle data stays at province level, plus sourced station reports; no PAIA request without a separate GO.
  - The murder comparison uses the SAPS table figure (204 fewer, Jul-Sep 2026 against Jul-Sep 2025), with a note that the minister's speech says "over 1 600 fewer".
  - The Zuurbekom satellite-station lead stays Alleged (Reported in the research wording) until SAPS confirms the refusal.

## What changes (files)

- `README.md`, `LICENSE` (AGPL-3.0), `LICENSE-DATA` (CC BY-SA 4.0), `COMMERCIAL.md`, `.gitignore`, `requirements.txt`, `pytest.ini`
- `changes/RFC-001-scoping.md`, `STATUS.md`
- `data/sources.json`: 14 sources from section 3 of the scoping research. Fields: `id`, `name`, `url`, `extra_urls`, `fetch_method`, `format`, `cadence`, `last_checked`, `status`, `notes`; optional `url_is_prefix` and `scope_items`.
- `pipeline/pw_common.py`: shared constants (labels, the ten privacy rules, sister-site links) and text checks.
- `pipeline/sources_schema.py`: source-register schema validation.
- `pipeline/popia_gate.py`: data gate.
- `pipeline/build_site.py`: static draft-site builder, output `build/site/` (not committed).
- `pipeline/site_gate.py`: generated-site gate.
- `pipeline/banned_terms.sha256`: hashes of internal names, so the names themselves are not committed.
- `tests/`: pytest suite, including negative tests for each gate.

## What stays

Nothing is pushed, merged, deployed or published. Indexing stays off: every page has `noindex, nofollow`, a visible DRAFT banner, and `robots.txt` is `Disallow: /`. `changes/` is kept in the repository and never copied into the site.

## Success

- `python pipeline/popia_gate.py data`, `python pipeline/build_site.py build/site`, `python pipeline/site_gate.py build/site` and `python -m pytest -q` all pass.
- Negative tests show each gate fails when its rule is broken: a `noindex` meta inside an HTML comment, a missing privacy rule, an identity number or email in data, an empty data set, a missing DRAFT banner, and a permissive `robots.txt`.
- Every URL in `data/sources.json` appears in the scoping research.

## Roadmap (later units, each its own RFC)

| Unit | Output |
|---|---|
| U3 Station master list | 1,174 stations + 195 satellites with main station (NW4070 Annexures A/B), including Bekkersdal-Zuurbekom; join key shared with CrimeWatch SA station names |
| U4 Firearm-loss table | NW2490 Annexure A as station x year x stolen/lost; "P COMM" blocks kept separate; reconciled to national totals |
| U5 Fleet table (province) | NW4407/NW4408 province fleet figures; vehicle registration numbers stripped |
| U6 Performance table | Q2 2026/27 murders by province and top-30 stations (reusing CrimeWatch SA data), 9.50% detection rate, targets met |
| U7 Madlanga / ad hoc tracker | Timeline of hearings, rulings, reports and deadlines, with allegation labels; feeds PoliticianWatch SA |
| U8 Leadership tracker | Hawks appointment status and acting appointments; feeds PoliticianWatch SA |
| U9 Daily sweep | Daily draft sweep of commission, committee, parliamentary-reply and station-condition items, each labelled |
| U10 Station scorecard (pilot) | One table per station: murders (CrimeWatch SA), firearm losses, satellite status, condition reports; vehicles at province level only |
| U11 Police-politician link feed | Structured, sourced, labelled links exported for PoliticianWatch SA profiles |
| U12 Draft site | Draft pages: overview, station table, firearms, fleet, commission tracker; build, data-quality, POPIA and site gates |

## Seen, not touched

- The scoping research cites two further parliamentary replies, NW2495 (committee-question 38603) and NW3171 (committee-question 38626). They are not listed in its section 3 register, so they are not in `data/sources.json` yet.
