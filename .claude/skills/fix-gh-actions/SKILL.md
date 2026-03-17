---
name: fix-gh-actions
description: Use when checking for failed GitHub Actions jobs that have no subsequent successful run, or when user wants to find and rerun stale failures. Aliases - fixGHACTIONS, FIXGH, fixjobs
---

# Fix GitHub Actions — Failed Job Double-Check

Scan all recent GitHub Actions workflow runs, find failures whose workflow has NOT had a subsequent successful run, and offer to rerun them.

## How It Works

1. Use `gh` CLI to list recent workflow runs on `main`
2. Group by workflow name — keep only the LATEST run per workflow
3. Flag any whose latest run is `failure`, `timed_out`, `startup_failure`, or `stale`
4. Show the user a table of unresolved failures
5. Offer to rerun failed jobs via `gh run rerun --failed <run_id>`

## Execution

Run this bash command to get all failed latest-runs:

```bash
gh run list --branch main --limit 200 --json workflowName,status,conclusion,databaseId,createdAt,url \
  --jq '
    [group_by(.workflowName)[] |
     sort_by(.createdAt) | last |
     select(.status == "completed" and (.conclusion == "failure" or .conclusion == "timed_out" or .conclusion == "startup_failure" or .conclusion == "stale"))] |
    sort_by(.createdAt) | reverse |
    .[] | "\(.workflowName)\t\(.conclusion)\t\(.createdAt)\t\(.databaseId)\t\(.url)"
  '
```

### Presenting Results

Show results as a markdown table:

| Workflow | Status | When | Run ID | Link |
|----------|--------|------|--------|------|

If no failures found, say: "All workflows have a successful latest run — no stale failures."

### Rerunning

Ask the user which (or all) to rerun. For each:

```bash
gh run rerun --failed <run_id>
```

Report success/failure for each rerun attempt.

### Notes

- The existing `actions-failure-guardian.yml` workflow does this automatically every hour via the GitHub API and posts to Discord. This command is for **manual double-checks** from the CLI.
- Guardian script: `scripts/actions_failure_guardian.py`
- Guardian max age: 72 hours (older failures are skipped)
- If `gh` auth fails, remind user to run `gh auth login` or check `GIT_PAT_CLASSIC` env var.
