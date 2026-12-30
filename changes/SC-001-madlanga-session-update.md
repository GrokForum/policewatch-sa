# SC-001: Madlanga Commission session update (standard change)

**Type:** Standard change (pre-approved routine content update).
**Status:** Proposed with the Madlanga Commission section change. It takes effect only after the Madlanga Commission section change and this standard change are approved through the change advisory board (CAB).
**Date:** 29 Dec 2026 (Africa/Johannesburg).
**Related change:** the Madlanga Commission section change (Madlanga Commission section).

## Purpose

Keep the Madlanga Commission page (`/madlanga/`) current while the commission is sitting. Once this standard change is approved, a session update is published by `pipeline/madlanga_update.py` after every automated gate passes. It does not need a separate approval for each update. Each gate below stops the update when its own check fails or cannot run. The "Known limits" section lists what the gates cannot guarantee.

## What may change

Only entries in `data/madlanga.json`:

- append or correct sitting days in `sessions`, including their highlights and bombshell flags;
- witness board entries in `witnesses`;
- reporting links (chains, nodes and edges) in `chains`;
- the commission `status`, including the next-sitting date and the report-due date;
- milestones, the sitting-day and witness totals, the `refreshed` date, new entries in the `sources` list, and recorded source exceptions.

The update log `changes/SC-001-log.md` gains one line per update.

Any change to code, schema, method, the label set, privacy rules or page templates is not a standard change. It goes through CAB as a normal change.

## Gates (all must pass)

`pipeline/madlanga_update.py` runs these gates in order and stops at the first failure. On any failure it exits non-zero and restores every file it touched.

1. **Fragment shape:** the input fragment matches the documented shape; unknown fields are rejected.
2. **Schema validation:** `pipeline/madlanga_schema.py` rejects unknown fields, missing fields, bad labels, dangling references, duplicate day numbers, a sitting date that already belongs to another day, and the label rules in gate 5.
3. **POPIA gate:** `python3 pipeline/popia_gate.py data`, which also runs the person-name allowlist on `data/madlanga.json`.
4. **Privacy masking and person-name allowlist:** `pipeline/privacy_names.py` finds no known unmasked private person. `pipeline/madlanga_names.py` then checks the fragment and the merged dataset: every person-like name must be a public figure on the allowlist in `pipeline/madlanga_names.py`, or a masked form (initials such as "B.M.", initials with a description, a commissioned rank with initials, or a protected-witness label). Places, organisations and outlets are accepted only from the non-person list in the same file. Both lists are kept in code, so a fragment cannot add to them. Anything unknown is rejected.
5. **Label check:** an item labelled Proven or Established, whatever its basis, must carry a `finding` that cites a court or official record by https URL on an official-record domain, with a dated link text. An item with `basis` "record" must cite an official-record source (gov.za, parliament.gov.za, criminaljusticecommission.org.za, judiciary.org.za or saflii.org, including subdomains) or a finding. Status, milestone, report and reporting-link entries labelled Proven or Established must cite an official-record source. Under Alleged or Disputed, fact-asserting wording ("confirmed", "established fact", "proved", "it is a fact", "was found to") is rejected unless it sits inside a direct quote attributed to testimony. Fourteen record-based highlights already on the page before these rules were added are exempt only while their content is unchanged; the exemption is a list of content hashes in `pipeline/madlanga_schema.py`.
6. **Numbers check:** every number in a highlight or witness claim appears in its `source_note` (or `quote`); every number in a session summary appears in that day's highlights, dates or day number, or the totals; every number in the status summary, the status notes and the dataset notes appears in the status sources, dates, totals or source notes.
7. **Sources check:** every source of the changed entries — sitting days and highlights, findings, status (in a session or status update), totals, witnesses, reporting links and milestones, including anything nested in them, plus newly added sources and new or changed source exceptions — is an https link that answers HTTP 200, and the fetched page must mention "Madlanga", "commission" or a witness name from the citing sitting day or witness card. The same response, relevance and exception rules apply to each of these sources. A 403 response or a timeout passes only when `source_exceptions` in `data/madlanga.json` records that URL, that result, a reason and the date recorded; a recorded exception has no page content, so relevance is not checked for it. Any other failure (for example 404) blocks the update.
8. **Internal-wording check:** the merged dataset carries no internal dialogue, including change, incident and problem ids, build stage words, decision wording and the approval short-hand.
9. **Build and site gate:** `python3 pipeline/build_site.py`, then `python3 pipeline/site_gate.py build/site`, which includes the same internal-wording check on built files and confirms `noindex, nofollow`, `robots.txt` `Disallow: /` and the DRAFT banner.
10. **Full pytest.**
11. **gitleaks** on the repository history and on `build/site`.

If a gate cannot run (for example gitleaks is missing), the update fails.

## Known limits

- The person-name check is pattern-based. A lower-case name whose words are all ordinary vocabulary words, with no naming cue before it, may not be recognised as a name. A private person who shares a surname with a listed public figure is not distinguished from that public figure. A new place, organisation or outlet that is not yet on the non-person list blocks the update until that list is changed through CAB.
- The label check reads fields and wording. It cannot tell whether a cited official record actually supports the claim, and it cannot catch every way of stating an allegation as fact.
- The relevance check is heuristic: a page that mentions "commission" for an unrelated reason passes, and a relevant page that uses other wording is blocked.
- There is no automated second pass yet: the gates run when `pipeline/madlanga_update.py` applies the update, and they are not automatically re-run on the committed update before deployment.
- A source page can change or be removed after the check. The check records only what the page showed at the time.
- The numbers check confirms that a number appears in the supporting text; it does not confirm that the number is used correctly.
- The legacy exemption keeps fourteen earlier record-based highlights valid only while they are unchanged.
- Three earlier reporting links labelled Established from the hearing archive or news are kept valid the same way, only while they are unchanged.
- Status, milestone, report and reporting-link entries have no `finding` field, so for them an official-record source stands in for a cited finding.

## Review

The process matures toward fully automated publishing as the gates prove reliable. Updates are not held for a person to read each one.

## Incidents

A bad auto-published update is handled as an incident, with a problem record against the gate that missed it. It is contained with the smallest reversible step (see Rollback), and automatic publishing is paused. The fix is made to the tooling or gates through CAB, with a regression test that reproduces the miss. Automatic publishing resumes when that fix is approved. The response is a fix to the gates, not a return to per-update human review.

## Rollback

Each update is exactly one commit, with the subject `madlanga: session YYYY-MM-DD (day N)` or `madlanga: status YYYY-MM-DD`. To roll back, run `git revert` on that single update commit and redeploy the previous site build.

## Log

`changes/SC-001-log.md` records, for each update, the date, the commit subject, the gate results and the number of sources checked.

## Publish step

1. Run `python3 pipeline/madlanga_update.py FRAGMENT.json`. On success it writes the merged `data/madlanga.json`, rebuilds the site and appends the log line.
2. Commit `data/madlanga.json` and `changes/SC-001-log.md` as one commit with the subject above.
3. Deploy the built site (`build/site`) to the site repository `GrokForum/policewatch-site`.

This change documents the publish step only. It does not deploy, and it does not automate committing or pushing.

## Fragment shape

A sitting day:

```json
{
  "kind": "session",
  "mode": "append",
  "refreshed": "2027-01-13",
  "sources": [
    {"name": "Outlet: title", "url": "https://example.org/article", "published": "2027-01-13"}
  ],
  "session": {
    "id": "day-209",
    "day": 209,
    "date": "2027-01-13",
    "witnesses": [{"name": "Witness name in their public role", "role": "Public role"}],
    "summary": "One sentence on the day.",
    "in_camera": false,
    "highlights": [
      {
        "id": "d209-h1",
        "text": "Short sourced highlight.",
        "label": "Alleged",
        "bombshell": false,
        "basis": "testimony",
        "source_note": "Excerpt from the cited source that supports the highlight, including any numbers.",
        "sources": [{"link_text": "Outlet, 2027-01-13", "url": "https://example.org/article"}]
      }
    ]
  },
  "status": {},
  "totals": {},
  "witnesses": [],
  "chains": [],
  "milestones": [],
  "source_exceptions": []
}
```

`mode` is `append` (the day must be new) or `correct` (the day must already be in the log; the stored day is replaced). `sources`, `status`, `totals`, `witnesses`, `chains`, `milestones` and `source_exceptions` are optional. `status` and `totals` replace the stored objects; `witnesses`, `chains` and `milestones` are added or replaced by `id` (milestones by `date`); new sources are added to the sources list.

A status change:

```json
{
  "kind": "status",
  "date": "2027-01-13",
  "refreshed": "2027-01-13",
  "status": {
    "state": "in_session",
    "as_of": "2027-01-13",
    "next_sitting": null,
    "next_sitting_note": "Note on the next sitting.",
    "report_due": "2027-01-25",
    "report_due_note": "The final report is due to the President by Monday 25 January 2027.",
    "summary": "One sentence on the status.",
    "label": "Proven",
    "sources": [{"link_text": "Outlet, 2027-01-13", "url": "https://example.org/article"}]
  }
}
```

Optional fields: `sources`, `totals`, `milestones`, `source_exceptions`.

Options: `--dry-run` runs every gate and then restores the tree; `--repo` sets the repository root; `--timeout` sets the source timeout in seconds; `--no-log` skips the log line.
