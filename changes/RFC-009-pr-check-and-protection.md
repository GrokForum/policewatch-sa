# RFC-009: Pull-request check and repository protection

**Status:** PENDING REVIEW.
**Environment:** DEV (branch `rfc/009-pr-check-and-protection`).
**Rollback base:** `2ef0f96592989fb4c0d7c0a6ee45b5579544eead` (`origin/main`).
**Date:** 29 Dec 2026 (Africa/Johannesburg).

## Goal

Check every pull request to `main` from a fresh checkout, and define the repository settings that make this check required and protect `main`.

## Workflow

`.github/workflows/pr-check.yml` runs on every pull request to `main`, without a path filter, and when started manually with `workflow_dispatch`. Its single job is named `pr-check / build-and-test`.

The job:

1. Checks out the code with the pinned `actions/checkout` action, without persisting credentials.
2. Fails if local-only files are present anywhere in the checkout, before installing or building anything.
3. Sets up Python 3.12 with the pinned `actions/setup-python` action and installs the pinned dependencies with `python -m pip install -r requirements.txt`.
4. Runs `python3 pipeline/popia_gate.py data`.
5. Runs `python3 pipeline/build_site.py`, which writes `build/site`.
6. Runs `python3 pipeline/site_gate.py build/site`.
7. Runs the full test suite with `python -m pytest -q -p no:cacheprovider`.

The local-only file check is case-insensitive. It rejects `*.env`, `.env.*`, `*.local.*`, `drafts-local`, files or directories whose names contain `private-evidence`, `private_evidence` or `private evidence`, `*.pem`, `*.key`, `secrets`, and the root directories `raw` and `logs`. It reports file names only, not contents.

Any failing step stops the job. The job stops after 20 minutes. A newer run for the same pull request cancels the earlier run; manual runs are grouped by reference. Workflow and job permissions are `contents: read` only. The workflow does not deploy and uploads no artifacts.

This repository has no deployment workflow. The actions are pinned to `actions/checkout` v4.4.0 and `actions/setup-python` v5.6.0. Dependencies come from the existing pinned `requirements.txt`.

## Files

- `.github/workflows/pr-check.yml`: new workflow.
- `.github/CODEOWNERS`: assigns `/.github/` to `@GrokForum`.
- `tests/test_rfc009_pr_check.py`: tests the workflow configuration, ownership and local-only file check.
- `changes/RFC-009-pr-check-and-protection.md`: this record.
- `STATUS.md`: adds this change.

## What stays

Application code, data and generated site content are unchanged. The DRAFT banner, noindex metadata and indexing restrictions are unchanged. Merging this change does not itself change repository settings.

## Settings to apply after merge

Apply only after this change has been merged, following two passing reviews on the same head commit, and after `pr-check / build-and-test` has passed.

Before this change, `main` had no rulesets and no classic branch protection, and fork pull-request workflow approval was `first_time_contributors`.

1. **Required check:** the active ruleset `main: required pull-request check` requires `pr-check / build-and-test`, reported by GitHub Actions (integration ID `15368`), on `main`. The branch does not need to be up to date with `main` before merging. The repository administrator role (ID `5`) may bypass this ruleset only through a pull request.
2. **Fork and outside-contributor workflows:** set fork pull-request approval to `all_external_contributors`, so approval is required before workflows run for pull requests from forks and outside contributors.
3. **Ownership:** `.github/CODEOWNERS` assigns `.github/` to `@GrokForum`. Administrators retain the bypass described above. No required approving review and no required code-owner review are added, so a normal merge by the single maintaining account is not blocked.
4. **No force pushes or deletion:** the separate active ruleset `main: no force-push or deletion` blocks force pushes and deletion of `main`. It has no bypass actors, so it applies to administrators as well.

```bash
set -euo pipefail
existing=$(gh api repos/GrokForum/policewatch-sa/rulesets --paginate --jq '.[].name')
if [ -n "$existing" ]; then
  echo "Existing rulesets found; compare them with this record before changing settings." >&2
  exit 1
fi

gh api --method POST repos/GrokForum/policewatch-sa/rulesets --input - <<'JSON'
{
  "name": "main: no force-push or deletion",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": {
      "include": [
        "refs/heads/main"
      ],
      "exclude": []
    }
  },
  "bypass_actors": [],
  "rules": [
    {
      "type": "non_fast_forward"
    },
    {
      "type": "deletion"
    }
  ]
}
JSON

gh api --method POST repos/GrokForum/policewatch-sa/rulesets --input - <<'JSON'
{
  "name": "main: required pull-request check",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": {
      "include": [
        "refs/heads/main"
      ],
      "exclude": []
    }
  },
  "bypass_actors": [
    {
      "actor_id": 5,
      "actor_type": "RepositoryRole",
      "bypass_mode": "pull_request"
    }
  ],
  "rules": [
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": false,
        "do_not_enforce_on_create": false,
        "required_status_checks": [
          {
            "context": "pr-check / build-and-test",
            "integration_id": 15368
          }
        ]
      }
    }
  ]
}
JSON

gh api --method PUT repos/GrokForum/policewatch-sa/actions/permissions/fork-pr-contributor-approval -f approval_policy=all_external_contributors
```

## Verification through the API

```bash
set -euo pipefail
gh api repos/GrokForum/policewatch-sa/branches/main --jq '{protected: .protected, commit: .commit.sha}'
gh api repos/GrokForum/policewatch-sa/rules/branches/main
gh api repos/GrokForum/policewatch-sa/rulesets --paginate --jq '.[].id' | while read -r id; do
  gh api repos/GrokForum/policewatch-sa/rulesets/"$id" --jq '{id,name,enforcement,conditions,bypass_actors,rules}'
done
gh api repos/GrokForum/policewatch-sa/actions/permissions/fork-pr-contributor-approval
gh api repos/GrokForum/policewatch-sa/actions/permissions/workflow
gh api repos/GrokForum/policewatch-sa/contents/.github/CODEOWNERS -H 'Accept: application/vnd.github.raw'
gh api "repos/GrokForum/policewatch-sa/codeowners/errors?ref=main"
gh api repos/GrokForum/policewatch-sa/actions/workflows/pr-check.yml --jq '{name,path,state}'
```

Expected results:

- `main` is protected.
- The active rules on `main` are exactly `deletion`, `non_fast_forward` and `required_status_checks`, with the required context `pr-check / build-and-test` from integration `15368`. There is no `pull_request` rule.
- Both rulesets are active and match the configuration above.
- Fork pull-request approval reports `all_external_contributors`.
- Default workflow permissions remain `read`.
- `CODEOWNERS` contains `/.github/ @GrokForum` and has no errors.
- `Pull request check` is active.

After the settings are applied, check the next normal pull request and verify that it merges without an administrator bypass:

```bash
set -euo pipefail
# Set PULL_NUMBER to the number of that pull request.
test -n "$PULL_NUMBER"
HEAD_SHA=$(gh api repos/GrokForum/policewatch-sa/pulls/"$PULL_NUMBER" --jq .head.sha)
gh api repos/GrokForum/policewatch-sa/commits/"$HEAD_SHA"/check-runs --jq '.check_runs[] | select(.name == "pr-check / build-and-test") | {name,status,conclusion}'
gh api repos/GrokForum/policewatch-sa/pulls/"$PULL_NUMBER" --jq '{merged,mergeable,mergeable_state,merged_at,merge_commit_sha}'
```

Record the applied settings and verification results in a new entry in `changes/`.

## Rollback

Disable the rulesets added by this change and restore the previous fork approval setting:

```bash
set -euo pipefail
gh api repos/GrokForum/policewatch-sa/rulesets --paginate --jq '.[] | select(.name == "main: required pull-request check" or .name == "main: no force-push or deletion") | .id' |
while read -r id; do
  gh api --method PUT repos/GrokForum/policewatch-sa/rulesets/"$id" -f enforcement=disabled
done
gh api --method PUT repos/GrokForum/policewatch-sa/actions/permissions/fork-pr-contributor-approval -f approval_policy=first_time_contributors
```

Then revert the squash commit with a forward commit through a pull request. If the block on force pushes and deletion should remain, disable only `main: required pull-request check`. No data migration is involved.
