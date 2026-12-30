# RFC-006: Footer retraction wording

**Status:** DRAFT PR, DEV. Pending review; merge and publish require the owner's explicit approval.
**Environment:** DEV (branch `rfc/006-footer-retraction-wording`).
**Rollback base:** `ce332f8bd07d5f8151d5f79fbaec61b4bcc3557e` (RFC-005 on `main`).
**Date:** 29 Dec 2026 (Africa/Johannesburg).

## What changes

1. `pipeline/build_site.py`: the footer sentence changes from "Report errors to privacy@grokforum.site; confirmed errors will be corrected." to "Report errors to privacy@grokforum.site; confirmed errors will be retracted.", matching the footer wording used by DIRCO Watch and LawWatch.
2. `tests/test_rfc006_footer.py`: checks the footer notice on every generated HTML page.
3. `changes/RFC-006-footer-retraction-wording.md` and a line in `STATUS.md`: record this change.

## Unchanged guardrails

`robots.txt` (`Disallow: /`), `<meta name="robots" content="noindex, nofollow">` on every HTML page, the visible DRAFT banner, the privacy notice body, the ten shared watch-site privacy rules, the ECT directorship masking decision, and existing change records remain unchanged. The published site repository is not changed by this pull request.

## Success criteria

The POPIA gate, site build, site gate and full test suite pass, and the generated site differs from the base only in the footer wording.

## Rollback

Git revert of the merge/squash commit (base `ce332f8bd07d5f8151d5f79fbaec61b4bcc3557e`).
