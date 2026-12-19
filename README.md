# PoliceWatch SA

A fact-first record of the South African Police Service as an institution: who leads it, how it is overseen (the Madlanga Commission and Parliament's ad hoc committee, including links between police and politicians), whether members and stations have working vehicles, equipment and buildings, how many official firearms are stolen or lost and from where, and what the crime and detection figures say about performance.

Every published fact carries a source and a label. PoliceWatch SA reuses CrimeWatch SA's station-level crime data rather than duplicating it, and feeds sourced, labelled police-politician links to PoliticianWatch SA. It does not republish incident stories or build politician profiles.

Sister sites: [CrimeWatch SA](https://crimewatch.grokforum.site/) · [PoliticianWatch SA](https://politicianwatch.grokforum.site/) · [Watch directory](https://watch.grokforum.site/)

## Status

**DRAFT.** This is a draft project. The generated site carries a visible DRAFT banner and a robots `noindex, nofollow` meta on every page, and `robots.txt` disallows all crawling. Nothing is pushed, merged, deployed or published without the owner's named GO, and indexing stays off.

## Fact labels

Fact labels follow the MediaWatch SA methodology, the same five labels CrimeWatch SA uses:

| Label | Meaning |
|---|---|
| **Proven** | Direct primary evidence checked (official text, unedited primary clip, API-verified post, court record, etc.) |
| **Established** | Strong secondary corroboration; reasonable people would treat as settled for practical purposes |
| **Alleged** | Asserted by a source; not independently confirmed |
| **Disputed** | Credible conflicting accounts or interpretations remain |
| **Not established** | Insufficient evidence; includes pure opinion when scored as if it were fact |

Claims stay marked Alleged until they are proven or a court rules. The scoping research used an earlier three-label set (Proven / Reported / Unconfirmed); on this site "Reported" maps to **Alleged** and "Unconfirmed" maps to **Not established**.

## Build, checks and tests

Standard-library Python 3.11+ for the build and gates; `pytest` for the tests. Rebuilding the datasets from the source documents needs `pdftotext` (poppler-utils), and `openpyxl` for the NW4408 workbook.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python pipeline/popia_gate.py data
.venv/bin/python pipeline/build_site.py build/site
.venv/bin/python pipeline/site_gate.py build/site
.venv/bin/python -m pytest -q
```

- `pipeline/build_site.py` writes a static draft site into `build/site/` (not committed): a home page with the source-register summary, a privacy notice, a method page, and pages for stations, firearms and fleet, plus `robots.txt`.
- `pipeline/popia_gate.py` checks the committed data files (`data/sources.json`, `data/stations.json`, `data/satellites.json`, `data/firearm_losses.json`, `data/fleet_provinces.json`): field allowlists, required fields, schema, and identity-number, phone, email, vehicle-registration, internal-path and internal-name checks. It fails closed on empty, unreadable or unexpected input.
- `pipeline/site_gate.py` parses the generated HTML and fails closed if a page lacks an effective `noindex, nofollow` meta in the document head or the visible DRAFT banner, if the privacy notice does not carry all ten shared privacy rules word for word, if `robots.txt` does not disallow everything, if director or registration details appear, if a local path or internal name leaks, if a required page is missing, or if `changes/` is missing or has been copied into the site.

## Data

| Path | What |
|---|---|
| `data/stations.json` | Station master list: RNW4070 Annexure A joined to CrimeWatch SA stations, with the shared station key and reconciliation. |
| `data/satellites.json` | Designated satellite stations from RNW4070 Annexure B, linked to their main station key. |
| `data/firearm_losses.json` | Official SAPS firearms stolen or lost by station and financial year, from NW2490 Annexure A, with P COMM rows kept separate. |
| `data/fleet_provinces.json` | SAPS vehicle fleet by province from NW4408, with national NW4407 figures. No vehicle registration numbers. |
| `data/sources.json` | Source register: each source's name, URL, extra URLs, fetch method, format, update cadence, last-checked date, fetch status and notes, taken from the project's scoping research of 9 Dec 2026. |

## Change process

Changes are recorded in `changes/` as RFCs, with a line in `STATUS.md`. DEV work happens on a branch. Rollback is git. Publishing stays off until the owner gives a named GO.

## Privacy and contact

The privacy notice (`/privacy/` on the draft site) publishes the ten shared watch-site privacy rules word for word. Corrections and removal requests go to privacy@grokforum.site.

## Licence

Copyright (c) 2026 grokforum.site

This is a not-for-profit project.

- **Software** (`pipeline/`, `tests/`, `pytest.ini`, `requirements.txt`, and the HTML/CSS the build generates) is licensed under the [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0).
- **Project editorial material** (this project's editorial text, methodology and commentary, and the arrangement and presentation of the site) is licensed under [CC BY-SA 4.0](LICENSE-DATA). Attribution: Credit: grokforum.site (https://grokforum.site).
- Official and third-party source material remains under its own terms and is not relicensed by this repository. Official-source figures, including derived aggregates and extracts, stay under the source's terms.
- Anyone who wants closed or proprietary use outside the AGPL-3.0 and CC BY-SA terms can ask for a separate written licence. See [COMMERCIAL.md](COMMERCIAL.md). Contact: privacy@grokforum.site.

This is not legal advice.
