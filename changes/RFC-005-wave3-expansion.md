# RFC-005: Wave 3 expansion (IPID 2025/26, station scorecard pilot, PoliticianWatch link feed)

**Status:** DRAFT PR, DEV. Pending review; merge and publish require the owner's explicit approval.
**Environment:** DEV (branch `rfc/005-wave3-expansion`).
**Rollback base:** `e1b7af933fcc9fc9904441fc411a236ef1dfa2f5` (RFC-004 on `main`).
**Date:** 27 Dec 2026 (Africa/Johannesburg).

## What changes

1. **IPID 2025/26 oversight dataset (`data/ipid_oversight.json` + `/ipid/index.html`).**
   - Extracted directly from the IPID Annual Report for 2025/26 Financial Year (Vote 24, PMG PDF copy, signed 21 August 2026 by the Acting Accounting Officer).
   - Records statutory Section 28 / Section 29 intake across all 11 classifications (5,259 cases in 2025/26 vs 5,497 in 2024/25; 4,992 SAPS, 104 MPS, 163 custody/police-action deaths/rapes under inmates/civilians, self-inflicted or natural causes; Tables 1(a)-(c)), provincial intake across all 9 provinces using canonical uppercase `province_code` (Table 15(b), reconciling exactly to 5,259 and 5,497, with notes documenting print discrepancies in Tables 2(a) and 15(a) of the source PDF), SAPS disciplinary recommendations and Section 30 feedback (2,336 total: 1,509 positive, 827 negative; 277 disciplinary convictions; 85 disciplinary acquittals; Tables 22(a), 22(e), 23, 25), and criminal referrals to the NPA and outcomes (2,081 referrals; 1,196 awaiting decision, 799 declined, 74 prosecute, 11 withdrawn, 1 mediation; 84 criminal convictions; 72 criminal acquittals; Tables 27(a)-(b), 28, 30).
   - Labelled `Proven` for direct primary-report figures.
2. **Station scorecard pilot (U10: `pipeline/build_scorecard.py` -> `data/station_scorecard.json` + `/scorecard/index.html`).**
   - Deterministic builder joining `data/performance.json` (top-30 murder stations, Q2 2026/27), `data/firearm_losses.json` (NW2490 Annexure A station firearm losses, 2022/23 to 2026/27 YTD), and `data/satellites.json` (RNW4070 Annexure B designated satellites) onto `data/stations.json` via canonical `<prov>-<station-slug>` keys.
   - Explicitly records that vehicle fleet data (NW4408/NW4407) is province-level only and not available at station level.
3. **Police-politician link feed (U11: `data/politician_links.json`, listed in `manifest.json` and rendered on `/oversight/index.html`).**
   - Structured, sourced, labelled feed for PoliticianWatch SA profiles (`link_id`, `person`, `role`, `link_summary`, `response`, `label`, `event_date`, `sources`), drawn from verified entries in `data/oversight_timeline.json` and `data/leadership.json`.
   - Enforces Privacy Rule 1 (public officials named in role with sources), Rule 3 (private individuals masked as `B.M.` / `V.M.`; added to `privacy_names.CHECKED_FILES`), Rule 8 (source URLs kept, link text `<outlet>, <YYYY-MM-DD>`), and Rule 9 (disputed/unproven claims labelled `Disputed` / `Alleged`).
4. **RFC-004 review follow-ups.**
   - Adds lettered SAPS `B`-series vehicle registration plates (e.g. `BBD 123 B`, `BB 1234 B`) to `PLATE_RES` in `pipeline/pw_common.py`, enforced by both `popia_gate.py` and `site_gate.py`.
   - Replaces the hard-coded sibling worktree folder name in `tests/test_rfc004_groundwork.py` with a standard path / environment override that skips cleanly when absent.
5. **Site build, groundwork and gates.**
   - `pipeline/build_site.py` renders `/ipid/index.html`, `/scorecard/index.html`, and the PoliticianWatch link feed section on `/oversight/index.html`, and links the two new pages in navigation and on `/`.
   - `pipeline/groundwork.py` updates `DATA_AS_OF` and `LASTMOD` to `2026-12-27`, expands `sitemap.xml` to 11 canonical pages, updates `llms.txt`, and registers all 11 datasets with SHA-256 digests in `manifest.json`.
   - `pipeline/wave3_schemas.py`, `pipeline/popia_gate.py`, and `pipeline/site_gate.py` enforce fail-closed schemas, reconciliation sums, cross-file key checks, and page presence.

## Unchanged guardrails

`robots.txt` (`Disallow: /`), `<meta name="robots" content="noindex, nofollow">` on every HTML page, visible DRAFT banner, `changes/` intact and excluded from `build/site/`, the ten shared watch-site privacy rules, and the ECT directorship masking decision remain unchanged.

## Tests

`tests/test_rfc005_wave3.py` tests all verified IPID primary totals, deterministic scorecard rebuilding, PoliticianWatch link-feed schema and private-name blocking, all new site pages and groundwork files, lettered SAPS B-series plate rejection in both gates, removal of the hard-coded worktree folder name, and negative/mutation checks for every new gate rule.

## Rollback

Git revert of the merge/squash commit (or rollback to `e1b7af933fcc9fc9904441fc411a236ef1dfa2f5`).
