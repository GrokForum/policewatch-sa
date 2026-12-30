# RFC-008: Madlanga Commission section

**Status:** DRAFT PR, DEV. Pending review; merge and publication require the owner's explicit approval.
**Environment:** DEV (branch `rfc/008-madlanga-section`, draft pull request).
**Rollback base:** `2ef0f96592989fb4c0d7c0a6ee45b5579544eead` (RFC-007 on `main`).
**Date:** 29 Dec 2026 (Africa/Johannesburg).

## Goal

Add a Madlanga Commission section, "Who polices the police?", that readers who do not want to listen to hours of audio can use to follow the latest sitting day or catch up on highlights. The page has a status chip and countdown, a live-style thread of the latest sitting day, a highlights reel with an animated "drop" on bombshells, a witness board, diagrams of the reporting and allegation chains drawn from Mermaid source, and a timeline of the commission's life.

## Exact files changed

- `data/madlanga.json` (new): commission basics, status and dates, milestones, session log, witness board, reporting chains, sources and notes.
- `pipeline/madlanga_schema.py` (new): allowlisted, fail-closed schema for `data/madlanga.json`.
- `pipeline/madlanga_page.py` (new): renders `/madlanga/`, including inline SVG diagrams and the page CSS.
- `pipeline/build_site.py`: builds `/madlanga/`; adds it to the navigation and the home page; links it from `/oversight/`; refuses to build if `data/madlanga.json` is invalid.
- `pipeline/popia_gate.py`: validates `data/madlanga.json` (a JSON file with no reviewed rule still fails closed).
- `pipeline/privacy_names.py`: checks `data/madlanga.json` for private people who must be referred to by initials.
- `pipeline/groundwork.py`: adds `/madlanga/` to `sitemap.xml` and `llms.txt`, and the dataset to `manifest.json`.
- `pipeline/internal_markers.py` (new) and `pipeline/site_gate.py`: fail on internal dialogue in built files and in public repository documents (README, STATUS, COMMERCIAL, `changes/*.md`, `docs/`). `/madlanga/` is a required page, and its source links use the `<outlet>, <date>` link text.
- `README.md`, `changes/RFC-001-scoping.md`, `changes/RFC-004-shared-groundwork.md`, the RFC-005 change record, `changes/RFC-006-footer-retraction-wording.md`, `changes/RFC-007-footer-style-continuity.md`: internal approval short-hand and a chat message id replaced with neutral wording.
- `pipeline/madlanga_names.py` (new): person-name allowlist and masking check for `data/madlanga.json`.
- `pipeline/madlanga_update.py` (new), `changes/SC-001-madlanga-session-update.md` (new), `changes/SC-001-log.md` (new), `tests/test_sc001_madlanga_update.py` (new).
- `pipeline/pw_common.py`: internal approval short-hand removed from a comment.
- `tests/test_rfc008_madlanga.py` (new); expected page, sitemap and dataset counts updated in `tests/test_site_gate.py`, the IPID and station scorecard expansion tests and `tests/test_rfc007_footer_style.py`.
- `STATUS.md`: one line added.

## What stays

Footer wording and order, `noindex, nofollow`, `robots.txt` `Disallow: /`, the DRAFT banner, the privacy notice, and the exclusion of `changes/` and `STATUS.md` from the site. The site stays static and script-free: the diagrams are inline SVG generated at build time, and the animation is CSS only. No existing dataset is changed.

## Data and labels

- Day-by-day highlights come mainly from the independent Madlanga Commission archive (madlangacommission.co.za), checked against official commission statements, South African Government statements and news reports where cited.
- Testimony claims are labelled Alleged unless established by an official record. Procedural facts (who testified, adjournments, report dates) are Established or Proven.
- Private people who are accused or arrested, and junior police officers, appear by initials and a description: B.M. (described as a political fixer), V.M. (a businessman), S.C. (a North West businessman), F.N. (a suspended organised-crime detective).
- The session log covers 35 sitting days chosen as key witnesses and turning points, from Day 1 (17 Sep 2025) to Day 208 (15 Dec 2026), not all 208 sitting days.
- Status at 29 Dec 2026: adjourned to 13 Jan 2027 (commission statement of 15 Dec 2026; Business Day, 15 Dec 2026); final report due Mon 25 Jan 2027 (South African Government, 19 Sep 2026).

## Appending a sitting day

Add one object to the `sessions` list in `data/madlanga.json`. No code change is needed: the build sorts sitting days newest first, the "Follow live" thread shows the newest sitting day, bombshell highlights get the animated drop, and the counts in the hero update.

```json
{
  "id": "day-209",
  "day": 209,
  "date": "2027-01-13",
  "witnesses": [
    {"name": "Witness name in their public role", "role": "Public role"}
  ],
  "summary": "One sentence on the day.",
  "in_camera": false,
  "highlights": [
    {
      "id": "d209-h1",
      "text": "Short sourced highlight.",
      "label": "Alleged",
      "bombshell": true,
      "sources": [
        {"link_text": "Outlet, 2027-01-13", "url": "https://example.org/article"}
      ]
    }
  ]
}
```

Each highlight and witness claim also carries `basis` (`testimony` or `record`) and `source_note` (an excerpt or note from the cited source). Testimony labelled Proven or Established also needs `finding`, citing the court or official finding. The dataset also carries `totals` (sitting days and witnesses heard, with sources) and an optional `source_exceptions` list for sources that answer 403 or time out.

Rules the schema enforces: `id` is `day-<day>`; `day` is unique; 1 to 5 highlights; each highlight `id` starts with `d<day>-` and is unique; `label` is one of Proven, Established, Alleged, Disputed, Not established; `bombshell` is true or false; every source URL is listed in the top-level `sources` list (add new sources there first); link text is `<outlet>, <YYYY-MM-DD>` or `<outlet>, undated`.

To change the status, edit `commission.status`: `state` (`in_session`, `adjourned` or `concluded`), `as_of`, `next_sitting` (date or null), `report_due`, and the notes. To add a witness card, add an object to `witnesses` whose `days` are in the session log. To add a link to a diagram, add an edge to a chain in `chains`, adding any new nodes first.

## Standard change SC-001

This change also proposes SC-001 (`changes/SC-001-madlanga-session-update.md`): after approval, session updates to `data/madlanga.json` are applied by `pipeline/madlanga_update.py`, which runs every gate and leaves the tree unchanged on any failure. Updates are logged in `changes/SC-001-log.md`. The tool does not commit, push or deploy.

## Internal wording

Internal approval short-hand and a chat message id were replaced with neutral wording in `README.md`, `changes/RFC-001-scoping.md`, `changes/RFC-004-shared-groundwork.md`, the RFC-005 change record, `changes/RFC-006-footer-retraction-wording.md`, `changes/RFC-007-footer-style-continuity.md` and a comment in `pipeline/pw_common.py`. The site gate now scans public repository documents and `pipeline/*.py` for internal dialogue.

## Success checks

- `python3 pipeline/popia_gate.py data`, `python3 pipeline/build_site.py` and `python3 pipeline/site_gate.py build/site` pass.
- Full pytest passes.
- The built page contains three inline SVG diagrams, bombshell cards and the animation CSS, and no `<script>`.

## Rollback

Forward revert: run `git revert` on the merge commit (the commit created when this change is merged into `main`), through a new pull request. This restores the previous content in a new commit without rewriting history and keeps later changes, including the required pull-request check.

## Seen, not touched

- The body of merged pull request #4 ends with a closing review-status line that names the people who reviewed it. It is not changed here.
- `pipeline/privacy_names.py` checks the narrative datasets only, because a police station shares a surname with one masked person.
