# RFC-007: Shared watch-site footer style continuity

**Status:** PENDING REVIEW. Merge and publish require the owner's explicit named GO.
**Environment:** DEV (branch `style/footer-licence-lines`, draft pull request).
**Rollback base:** `c4828c8437372b42b996a47f17f78629a1dce31c` (RFC-006 on `main`).
**Date:** 29 Dec 2026 (Africa/Johannesburg).

## Goal

Align the PoliceWatch SA footer with the shared Watch network style spec (reference pattern: LawWatch SA).

## Exact files changed

1. `pipeline/build_site.py`: add the Watch network directory link and the licence line "Software: AGPL-3.0. Data and text: CC BY-SA 4.0." after the sister sites line, and complete the final E&OE notice with "Our methodology is published on the Method page." on every generated page. The wording "confirmed errors will be retracted." stays. Change the first footer paragraph's link label from "Method and labels" to "Method".
2. `pipeline/site_gate.py`: enforce the visible footer lines, links and order on every generated HTML page.
3. `tests/test_rfc006_footer.py`: update the expected notice to include the methodology sentence, keeping the retraction checks.
4. `tests/test_rfc007_footer_style.py`: check every page and verify that the site gate rejects missing, hidden, changed or reordered footer lines.
5. `changes/RFC-007-footer-style-continuity.md` and `STATUS.md`: record this change.

The rebuilt output is proposed separately as a draft pull request to `GrokForum/policewatch-site`.

## What stays

All datasets, pages, URLs, headers, navigation, the existing privacy contact and sister sites footer paragraphs, and the fact-label summary, `<meta name="robots" content="noindex, nofollow">`, the DRAFT banner, `robots.txt` (`Disallow: /`), the `changes/` exclusion, privacy rules and CNAME stay unchanged. PoliceWatch SA remains out of the Watch directory.

## Proof of success

The POPIA gate, site build, site gate, full test suite and review kit pass. The generated site differs from the base only in the footer, and disabling the new footer check causes tests to fail.

## Seen, not touched

The navigation still places Method and labels and Privacy at the end, as on the other watch sites.

## Rollback

Git revert of the merge/squash commit on `main` (base `c4828c8437372b42b996a47f17f78629a1dce31c`), and revert the corresponding `policewatch-site` commit.
