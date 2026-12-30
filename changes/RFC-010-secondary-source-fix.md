# RFC-010: Back secondary archive citations with news sources

**Status:** DRAFT PR, DEV. Pending review; merge and publish require explicit approval.
**Environment:** DEV (branch fix/archive-only-sources).
**Pre-change commit:** a1b3e2fdcd7576cd655ba8961fed0b186c165561 (main).
**Date:** 30 Dec 2026 (Africa/Johannesburg).

## Goal

Every item that cites a secondary-only archive also cites another source that supports the item. The archive remains listed and is labelled "(independent)".

## What changes

1. data/leadership.json: add news sources to the status of Lt-Gen Shadrack Sibiya and correct the July 2025 description to special leave, followed by suspension in September 2025.
2. data/oversight_timeline.json: add news sources and SABC News hearing broadcasts to the entries for 9, 10, 11 and 14 Dec 2026, and align the wording with those sources. On 9 Dec 2026, the description of the hearing room being cleared is replaced by the disruption and halt reported by Daily Maverick.
3. data/politician_links.json: add news sources to pw-link-04 and align its description of the commission with those sources.
4. data/secondary_only_domains.json: new list of domains that may be cited only as secondary sources, starting with madlangacommission.co.za.
5. pipeline/secondary_sources.py and pipeline/popia_gate.py: refuse data in which a secondary-only source does not have another source beside it in the same sources list, including nested entries and references to data/sources.json.
6. tests/test_secondary_sources.py: check that a lone secondary source blocks the build and that paired sources pass.
7. changes/RFC-010-secondary-source-fix.md and STATUS.md: record this change.

No items are removed.

## Unchanged

All existing source links remain. The DRAFT banner, noindex, robots.txt, licences and site design remain unchanged. The published site repository is not changed by this pull request.

## Success criteria

The data gate, site build, site gate and full test suite pass. The lone-source regression test fails on the pre-change code and passes on the changed code.

## Rollback

A forward revert: a new pull request that reverts this change, restoring the content of a1b3e2fdcd7576cd655ba8961fed0b186c165561, then a separate pull request to rebuild the site from that result.

## Regression check

The same test file was run on the pre-change code at a1b3e2fdcd7576cd655ba8961fed0b186c165561. The lone-source test failed there because the build completed successfully (1 failed, 1 passed, exit code 1). Both the lone-source test and the test pairing the archive with an official source pass on the changed code.
