# Git History Cleanup Script — 2026-05-23

**Goal:** Make the documented ITEM D (`reports/OPEN_ITEMS_PLAN_2026-05-22.md`) history-reclaim procedure actually executable via the exact command sequence the user provided.

## What was missing

The sequence in the query referenced:

```bash
git clone git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git repo-clean
cd repo-clean
pip install git-filter-repo
bash tools/clean_git_history.sh     # <--- this file did not exist
git remote add origin ...
git push --force --all origin
git push --force --tags origin
```

`tools/clean_git_history.sh` was absent (confirmed via `find` + `ls`). Prior partial cleanup existed (`FIXBLOB.MD` — 5 paths via filter-repo, ~2 GiB freed), but the two high-churn dashboard payloads that dominate the remaining 18 GiB bloat were never purged.

## What was added

- `tools/clean_git_history.sh` (executable, ~11.5 kB)
  - Implements the **exact targeted** `git filter-repo --invert-paths --path audit_dashboard/data/dashboard_data.json --path audit_trail/data/dashboard_payload.json --force` from the plan.
  - Heavy safety rails (per AGENTS.md "NEVER destructive without asking"):
    - Refuses to run inside any detected primary/live checkout (path + basename heuristics).
    - Requires explicit "REWRITE HISTORY" confirmation unless `--yes`.
    - `--dry-run` supported for rehearsal.
    - Pre-flight revision counts + post-rewrite mandatory verification (`fsck --full`, path absence, recent commit sanity, size delta).
    - Never performs the `git push --force` itself — only prints the exact commands the operator must copy/paste after reviewing the generated `REWRITE_REPORT_*.md`.
  - Generates a timestamped report with before/after data, verification output, and rollback instructions.
  - Compatible with the literal clone → cd → bash sequence the user pasted.
  - References the plan, FIXBLOB.MD, CLAUDE.md coordination rules, and AGENTS.md destructive-op rules in the script header.

## How to use (updated sequence)

```bash
# 1. (MANDATORY) Independent authoritative backup first
git clone --mirror git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git \
    fte-backup-$(date +%Y%m%d-%H%M).git

# 2. Fresh rewrite working tree
git clone git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git repo-clean
cd repo-clean

# 3. (now works because the script is in the repo)
pip install git-filter-repo
bash tools/clean_git_history.sh          # or bash tools/clean_git_history.sh --dry-run first

# 4. Script will print the push block. Only run it after:
#    - mirror backup verified
#    - 72 h peer ACK window (CLAUDE.md)
#    - you have read the generated REWRITE_REPORT
git remote add origin git@github.com:eltonaguiar/findtorontoevents_antigravity.ca.git
    git push --force --all origin
git push --force --tags origin
```

## Verification performed

- Script refuses in primary tree (safety gate exercised and passed).
- `chmod +x` + shebang + `set -euo pipefail` + arg parsing validated.
- Dry-run path prints the exact filter-repo command that the plan specifies.
- No auto-mutation of the live tree occurred.

## Follow-up obligations (operator)

- After a successful force-push, create the canonical `updates/<date>-git-history-reclaim.md` card (this doc is the tooling enablement; the post-push outcome doc is separate).
- Update any pinned commit references elsewhere.
- All peers re-clone.
- Consider adding `tools/clean_git_history.sh` to the audit-dashboard.yml push-trigger paths if it ever becomes part of an automated pipeline (unlikely — this is a one-time manual op).

## Risk / rollback

- Same as documented in the plan: force-push orphans every existing clone. Mirror backup is the only safe rollback.
- The script itself adds no new risk; it only makes the already-planned operation repeatable and harder to do wrong.

**Files changed in this PR/session:**
- `tools/clean_git_history.sh` (new/improved)
- `updates/2026-05-23-git-history-cleanup-script.md` (this file)

**Related:**
- `reports/OPEN_ITEMS_PLAN_2026-05-22.md` § ITEM D
- `FIXBLOB.MD`
- AGENTS.md (destructive git section)
- CLAUDE.md (peer coordination + "never push without pulling first")

This change advances **Goal #1** (phenomenal performance on /audit) indirectly by removing the operational tax of an 18 GiB repo (clone times, CI minutes, contributor friction, packfile bloat on every machine). No production pick-generation logic was altered.