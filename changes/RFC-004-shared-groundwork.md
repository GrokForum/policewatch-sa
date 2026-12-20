# RFC-004: Wave 2 shared groundwork (geography-key pin, sitemap, llms.txt, manifest)

**Status:** DRAFT, DEV. Not pushed, merged, deployed or sent: nothing pushed, merged, deployed or sent. Draft PRs and any merge or deploy need the owner's explicit named GO.
**Environment:** DEV (local repository, branch `rfc/004-shared-groundwork`).
**Rollback base:** `9581d47` (RFC-003).
**Date:** 20 Dec 2026 (Africa/Johannesburg).

## What changes

1. **Geography-key pin.** Adds `geo-ref.lock.json` at the repository root, pinned to `GrokForum/watch-directory` tag `geo-v1.0.0`, commit `5174759ec5e18638d671f523521a4ebffddc5503`, `mdb_vintage: "2021"`. It references `https://watch.grokforum.site/data/v1/geo/sa_geo_saps_crosswalk.schema.json`, lists the canonical uppercase province enum `EC, FS, GP, KZN, LP, MP, NC, NW, WC`, and pins the SHA-256 of each file in `data/v1/geo/` at that tag (checked against the live files on 20 Dec 2026: all six match).
2. **Province codes.** Every `province_code` field in `data/stations.json`, `data/satellites.json`, `data/firearm_losses.json`, `data/fleet_provinces.json` and `data/performance.json` is now uppercase. The Head Office row in `fleet_provinces.json` stays `null`. `station_key`, `satellite_key` and `crimewatch_profile_path` keep the lowercase `<prov>-<station-slug>` scheme shared with CrimeWatch SA. The parsers and the performance builder now write uppercase codes, and the schemas compare against the uppercase code and the lowercase key prefix.
3. **Station-to-municipality mapping.** No SAPS precinct-to-municipality crosswalk has been verified, so no station row carries an `mdb_code`. The lock file records `adoption.mdb_code: null` and `adoption.mdb_vintage: "2021"`, and notes that a later crosswalk follows the shared schema (`primary_mdb_code` is JSON `null` for unmapped stations, never `"0"` or `"N/A"`).
4. **`sitemap.xml`**, written by `pipeline/build_site.py` to the site root: Sitemap 0.9 `urlset`, the nine canonical pages (`/`, `/stations/`, `/firearms/`, `/fleet/`, `/performance/`, `/oversight/`, `/leadership/`, `/method/`, `/privacy/`) with `<lastmod>2026-12-20</lastmod>`. `404.html`, `changes/` and raw data files are not listed.
5. **`llms.txt`**, written by the builder: `# PoliceWatch SA`, a one-line summary, `Status: DRAFT (not indexed; robots.txt Disallow: /; noindex, nofollow)`, the licence line `Software: AGPL-3.0. Data and text: CC BY-SA 4.0.`, `Contact: privacy@grokforum.site`, and links to the method page, privacy notice, sitemap and manifest.
6. **`manifest.json`**, written by the builder: `site_id` `policewatch-sa`, `data_as_of` `2026-12-19`, `cadence_days` 92 (SAPS quarterly crime statistics are released about every three months), `indexable: false`, `methodology_url`, `privacy_url`, `sitemap_url`, `llms_url`, `geo_ref` (tag, commit, vintage, crosswalk schema URL) and one entry per dataset with its file name and SHA-256. Raw data files are not published in the site.
7. **Gates.** `pipeline/popia_gate.py` validates `geo-ref.lock.json` beside the data directory (missing, invalid or altered pins fail closed) and rejects any `province_code` that is not an uppercase canonical code or `null`. `pipeline/site_gate.py` requires and validates `sitemap.xml`, `llms.txt` and `manifest.json`. Shared checks live in `pipeline/groundwork.py`.
8. **Review follow-ups.**
   - SAPS `B`-series plates (for example `B 123456 B`) are added to `PLATE_RES` in `pipeline/pw_common.py`, which both gates use.
   - The weekday in `data/oversight_timeline.json` (event dated 17 Dec 2026) was wrong by one day and is corrected to "Thursday 17 Dec 2026" (17 Dec 2026 was a Thursday).
   - `pipeline/site_gate.py` fails closed if any `<script>` tag appears in built HTML.

## Unchanged guardrails

`robots.txt` (`Disallow: /`), `<meta name="robots" content="noindex, nofollow">` on every page, the visible DRAFT banner, `changes/` kept and excluded from the site, the ten shared privacy rules and the directorship decision all stay as they were. The shared plan suggests a different commit identity; this repository keeps `GrokForum <319833888+GrokForum@users.noreply.github.com>` as instructed.

## Catalogue

The shared dataset catalogue (`https://watch.grokforum.site/data/index.json`) does not list PoliceWatch SA yet. Adding an entry that points to `https://policewatch.grokforum.site/manifest.json` is a change for the directory repository, not this one.

## Tests

`tests/test_rfc004_groundwork.py` covers the pin, uppercase province codes, lowercase station keys, 1,174/1,174 parity with CrimeWatch SA's `station_keys.json`, the three generated files, the guardrails, the follow-ups, and negative or mutation checks for each gate addition.

## Rollback

Git rollback to `9581d47`.
