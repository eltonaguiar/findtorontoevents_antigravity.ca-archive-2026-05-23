# Fix: Audit Dashboard Chronic Cancellation — Three Targeted Fixes

**Date:** 2026-04-19  
**Author:** Codebuff (Buffy)  
**Based on:** Claude's investigation (updates/2026-04-16-audit-dashboard-cancellation-investigation.md)  
**Status:** Fixes applied, YAML validated, code reviewed  

---

## Problem

Every audit-dashboard run in the 24 hours prior was cancelled. The `/audit` site was stale for ~23 hours. Root cause: concurrency queue overflow from push storms, rebase-to-migration mid-flight, and workflow self-triggering.

---

## Fix 1 (CRITICAL): Removed self-reference from push path triggers

**File:** `.github/workflows/audit-dashboard.yml` line ~66

```yaml
# REMOVED:
# - '.github/workflows/audit-dashboard.yml'
# REPLACED WITH:
# REMOVED: .github/workflows/audit-dashboard.yml — self-trigger caused
# cascading cancellations (editing the workflow queued a new run that bumped
# the pending scheduled run). Hourly cron + manual dispatch are sufficient.
```

**Why:** Editing the workflow file triggered a new run, which queued behind the running one. When yet another push arrived, the queued run was cancelled per GitHub's concurrency rules (1 running + 1 queued max). This created a cycle where the workflow could never complete.

---

## Fix 2 (HIGH): Removed `2>/dev/null` from git pull merge command

**File:** `.github/workflows/audit-dashboard.yml` lines ~507, ~509

```bash
# Before (hides errors):
git pull --no-rebase ... 2>/dev/null || {
  git merge --abort 2>/dev/null || true

# After (errors visible in logs):
git pull --no-rebase ... || {
  git merge --abort 2>&1 || true
```

**Why:** Debugging the rebase/merge failures was impossible because all error output was suppressed. Merge errors now appear in CI logs.

---

## Fix 3 (MEDIUM): Exponential backoff with jitter, capped at 120s

**File:** `.github/workflows/audit-dashboard.yml` lines ~510, ~535 (the workflow's inline push loop — **not** `.github/scripts/safe_push.sh`, which retains its own doubling-backoff pattern)

```bash
# Before (linear, max ~35s):
delay=$((i * 3 + RANDOM % 5))

# After (exponential with jitter, capped at 120s):
delay=$((2 ** i + RANDOM % 10)); [ $delay -gt 120 ] && delay=$((120 + RANDOM % 10))
```

**Why:** With ~2 commits/min hitting main, linear backoff (3s, 6s, 9s...) was too short for later attempts. Exponential (2s, 4s, 8s, 16s, 32s, 64s...) gives better odds. Capped at 120s to avoid wasting the 115m timeout. Jitter is preserved at the cap (`+ RANDOM % 10`) to prevent synchronized retries from colliding.

**Total worst-case sleep across 10 attempts:** ~4.5 minutes (well within the ~70 min margin after the ~40 min pipeline).

---

## Additional Findings (not fixed yet)

### Workflows lacking `[skip ci]`
~30+ workflows commit to main without `[skip ci]`, causing the push storm that fuels the cancellation cycle. Key offenders:
- `alpha-engine-fast.yml`, `alpha-engine-live.yml`, `alpha-gainer-capture.yml`
- `battle_test.yml`, `breakout-arena.yml`, `2hour_challenge.yml`
- `backfill.yml`, `backfill-features.yml`, `coinglass-scanner.yml`
- `cross-aggregator.yml`, `claude-gainer-ml-live.yml`, `copytrader-tracker.yml`

**Recommendation:** Audit all 30+ workflows and add `[skip ci]` to data-only commits.

### Forward Test Daily fix (separate)
Also fixed `STOCKS/competition/forward_test.py` KeyError: 'ticker' — see updates/2026-04-19-forward-test-keyerror-ticker-fix.md

---

## Verification

- YAML syntax: `python -c "import yaml; yaml.safe_load(open('.github/workflows/audit-dashboard.yml'))"` → OK
- Code reviewer approved (exponential backoff, jitter preservation, YAML structure intact)
- Cleaned up one-time helper scripts (tools/_fix_workflow_indent.py, tools/_fix_indent2.py)

**Note (per Cursor review):** The backoff change applies to the **audit-dashboard.yml inline push loop** only. `safe_push.sh` still uses its own doubling-backoff (`INITIAL_BACKOFF=2`, `MAX_BACKOFF_SLEEP=120`). Aligning them is a follow-up if desired.
