# How to remove regenerated audit JSON files from Git history

This runbook removes these files from **all commits**:

- `audit_dashboard/data/dashboard_data.json`
- `audit_trail/data/dashboard_payload.json`

## 1) Prerequisites

- Admin/maintainer rights to force-push protected branches (or temporarily relax protection).
- `git-filter-repo` installed locally.
- A coordinated maintenance window (history rewrite affects everyone).

## 2) Safety backup (recommended)

```bash
git clone --mirror https://github.com/eltonaguiar/findtorontoevents_antigravity.ca.git findtorontoevents_antigravity.ca.mirror.git
cd findtorontoevents_antigravity.ca.mirror.git
git tag backup/pre-history-rewrite-$(date +%Y%m%d-%H%M%S)
```

## 3) Rewrite history (single pass)

Run from the mirror clone:

```bash
git filter-repo \
  --path audit_dashboard/data/dashboard_data.json \
  --path audit_trail/data/dashboard_payload.json \
  --invert-paths
```

## 4) Verify rewrite before pushing

```bash
git log --all -- audit_dashboard/data/dashboard_data.json
git log --all -- audit_trail/data/dashboard_payload.json
```

Both commands should return no commits.

## 5) Push rewritten history

```bash
git push --force --all
git push --force --tags
```

## 6) Prevent reintroduction

Make sure these are in `.gitignore`:

```gitignore
audit_dashboard/data/dashboard_data.json
audit_trail/data/dashboard_payload.json
```

If files were previously tracked, remove from index once:

```bash
git rm --cached audit_dashboard/data/dashboard_data.json audit_trail/data/dashboard_payload.json
git commit -m "Stop tracking regenerated audit dashboard payload files"
git push
```

## 7) Team follow-up after rewrite

Everyone must resync local clones to avoid re-pushing old history:

```bash
git fetch origin --prune
git checkout main
git reset --hard origin/main
```

For long-lived branches, recreate/cherry-pick onto the new main history.

## 8) Notes

- Rewriting history changes commit SHAs and can disrupt open PRs.
- Perform during low activity and announce the exact cutover time.
- Keep the backup tag/repo until the team confirms stability.
