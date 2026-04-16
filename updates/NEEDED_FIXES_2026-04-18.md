# NEEDED_FIXES — GitHub Actions Failure Diagnosis & Prioritized Fix List

**Date:** 2026-04-18  
**Scope:** Latest GitHub Actions run logs — failures, cancellations, and chronic issues  
**Status:** Diagnosis only — NO FIXES APPLIED (per user instruction)

---

## Executive Summary

Scanned the last 300 workflow runs on `main`. Found **9 failures** across 3 workflows, **10 cancellations** across 6 workflows, and **2 chronic issues**. Root causes fall into 4 categories: (1) test/code drift, (2) transient SSL/network errors, (3) `git pull --rebase` push-loop hangs, and (4) missing import that was partially fixed but test suite not yet synced on CI.

| Category | Count | Severity |
|----------|-------|----------|
| 🔴 Code/Test drift (CI Tests) | 7 failures | Critical — blocks all PRs |
| 🟠 Transient SSL error (pip install) | 1 failure | Medium — self-healed next run |
| 🟡 Import error (dashboard_generator) | 1 failure | Low — self-healed after commit |
| 🟠 git push loop hangs (cancellations) | 10 cancellations | Medium — causes data loss |

---

## Issue #1: CI Tests Failing — Test/Code Drift on `test_asset_class.py` 🔴 CRITICAL

**Affected Workflow:** CI Tests  
**Run IDs:** 24536577458, 24536360244, 24535701090, 24535506996, 24533934407 (5 consecutive failures)  
**Last Failure:** 2026-04-16T22:09:14Z  
**Recovery:** NOT YET — no subsequent success

### Failing Tests

1. **`TestNormalizeAssetClass.test_category_wins_over_source`**
   ```
   AssertionError: assert 'equity' == 'crypto'
   ```
   The test expects `normalize_asset_class({"category": "equity", "source_system": "binance", "symbol": "XYZABC"})` to return `"crypto"`, but the code now correctly returns `"equity"` (category beats source hint). The test name was renamed locally to `test_category_wins_over_source_hint` but that rename hasn't reached CI.

2. **`TestConstants.test_etf_symbols_has_spys`**
   ```
   AssertionError: assert 'TLT' in frozenset({'ARKK', 'DIA', 'EEM', 'EFA', 'GLD', 'IWM', ...})
   ```
   The test checks that TLT is in `ETF_SYMBOLS`, but TLT was moved to `BOND_SYMBOLS` (correct behavior). The test was updated locally to check `BOND_SYMBOLS` instead, but the update hasn't been pushed to CI.

### Root Cause

Commit `8b01deb928` ("fix: add BOND_SYMBOLS to asset_class.py") changed the classification logic and moved TLT/IEF from `ETF_SYMBOLS` to `BOND_SYMBOLS`. The test file was updated locally but the test changes were never committed/pushed to `origin/main`. CI runs the old tests against the new code.

### Fix Required

**Push the updated `tests/test_asset_class.py` to `origin/main`.** The local version already has:
- Renamed `test_category_wins_over_source` → `test_category_wins_over_source_hint` with corrected assertion (`"equity"` not `"crypto"`)
- Replaced `test_etf_symbols_has_spys` TLT assertion with `test_bond_symbols_has_tlt_ief` checking `BOND_SYMBOLS`
- Added `BOND_SYMBOLS` to imports
- Added bond-specific test cases and overlap checks

**Priority:** P0 — this blocks all CI and can't self-heal.

---

## Issue #2: Crypto ML Edge GSD Scanner — SSL Error During `pip install` 🟡 MEDIUM

**Affected Workflow:** Crypto ML Edge GSD Scanner  
**Run ID:** 24534541232  
**Failure Time:** 2026-04-16T21:19:00Z  
**Recovery:** ✅ Self-healed — next run (24536874511) succeeded at 22:17 UTC

### Error

```
ssl.SSLError: [SSL: DECRYPTION_FAILED_OR_BAD_RECORD_MAC]
```

While downloading `scipy-1.17.1-cp312-cp312-manylinux_2_27_x86_64.whl` during `pip install pandas numpy requests lightgbm scikit-learn joblib shap optuna yfinance`.

### Root Cause

Transient PyPI SSL error — a network blip between GitHub Actions runner and PyPI CDN. Not a code issue.

### Fix Required

**Add pip install retry logic** to the workflow. Current pattern:
```yaml
- run: pip install --upgrade pip && pip install pandas numpy requests ...
```

Recommended pattern:
```yaml
- run: |
    for i in 1 2 3; do
      pip install --upgrade pip && pip install pandas numpy requests lightgbm scikit-learn joblib shap optuna yfinance && break
      echo "pip install attempt $i failed, retrying in 10s..."
      sleep 10
    done
```

**Priority:** P2 — transient, self-heals, but retry logic prevents future occurrences.

---

## Issue #3: Unified Audit Dashboard — Missing `BOND_SYMBOLS` Import 🟢 LOW

**Affected Workflow:** Unified Audit Dashboard  
**Run ID:** 24532340159  
**Failure Time:** 2026-04-16T20:28:00Z  
**Recovery:** ✅ Self-healed — commit `8b01deb928` added `BOND_SYMBOLS` to `asset_class.py`; next run (24534898187) succeeded at 21:27 UTC

### Error

```python
ImportError: cannot import name 'BOND_SYMBOLS' from 'alpha_engine.asset_class'
```

`audit_trail/dashboard_generator.py` line 3103:
```python
from alpha_engine.asset_class import ETF_SYMBOLS as _AC_ETF, BOND_SYMBOLS as _AC_BOND
```

### Root Cause

`dashboard_generator.py` was updated to import `BOND_SYMBOLS` before `BOND_SYMBOLS` was actually added to `asset_class.py`. The import failed until commit `8b01deb928` added the constant.

### Fix Required

**No fix needed — already resolved.** However, note a residual code smell: `BOND_SYMBOLS` is defined **twice** in `alpha_engine/asset_class.py` (lines 26-28 and 30-32 — identical duplicate). Should remove the duplicate.

**Priority:** P3 — cosmetic, no functional impact.

---

## Issue #4: Git Push Loop Hangs — `git pull --rebase` Pattern 🟠 MEDIUM

**Affected Workflows:**
| Workflow | Cancellations | Last Cancelled |
|----------|:------------:|----------------|
| Consensus Outcome Tracker | 3 | 2026-04-16T21:46:17Z |
| Quick Guess ML Agent | 2 | 2026-04-16T21:26:57Z |
| Copy Trader Forward Test | 2 | 2026-04-16T21:31:46Z |
| Deploy Vetted Master-Picks | 1 | 2026-04-16T20:32:50Z |
| ALPHA ENGINE - Live Autonomous Scanner | 1 | 2026-04-16T21:21:21Z |
| ALPHA ENGINE - Dynamic Runner | 1 | 2026-04-16T21:05:51Z |

### Pattern

All cancelled workflows follow the same pattern:
1. Data processing completes successfully
2. "Commit and push" step runs `git pull --rebase origin main`
3. Rebase hits conflicts or hangs in a retry loop
4. Workflow times out or is cancelled by concurrency group

Example (Consensus Outcome Tracker):
```
git pull --rebase --no-recurse-submodules -X theirs origin main
# hangs for ~7 minutes until cancelled
```

### Root Cause

The `git pull --rebase` pattern is fragile when multiple scheduled workflows push to `main` concurrently. The rebase replays the workflow's commit on top of a moving target (other workflows' commits land mid-rebase). This causes:
- Rebase conflicts even with `-X theirs` (conflict markers in files, not just content)
- Retry loops that never converge
- Concurrency cancellation when the next scheduled run starts

The audit-dashboard workflow was already fixed to use `--no-rebase` (merge strategy) in commit `b79cbc8` and confirmed working in run 24527547568.

### Fix Required

**Migrate all `git pull --rebase` workflows to `git pull --no-rebase`** (merge strategy), following the pattern already proven in `audit-dashboard.yml`:

```yaml
# BEFORE (fragile):
git pull --rebase origin main || true

# AFTER (robust):
git pull --no-rebase --no-recurse-submodules -X ours --no-edit origin main || {
  echo "⚠️ Merge failed, attempting reset..."
  git merge --abort 2>/dev/null
  git reset --hard origin/main
  exit 1
}
```

**Affected files** (90+ occurrences across 60+ workflows):
- `.github/workflows/consensus-outcome-tracker.yml`
- `.github/workflows/quick-guess-ml.yml`
- `.github/workflows/copy-trader-forward-test.yml`
- `.github/workflows/alpha-engine-live.yml`
- `.github/workflows/dynamic-alpha-engine.yml`
- `.github/workflows/deploy-vetted-master-picks.yml` (if exists)
- All other workflows using `git pull --rebase`

**Priority:** P1 — this causes data loss and chronic cancellations across many workflows. The fix is already proven.

---

## Issue #5: Duplicate `BOND_SYMBOLS` Definition in `asset_class.py` 🟢 LOW

**File:** `alpha_engine/asset_class.py`  
**Lines:** 26-28 and 30-32

```python
# First definition (line 26):
BOND_SYMBOLS: frozenset[str] = frozenset({
    "TLT", "IEF", "SHY", "LQD", "HYG", "AGG", "BND", "EMB",
})

# Duplicate definition (line 30):
BOND_SYMBOLS: frozenset[str] = frozenset({
    "TLT", "IEF", "SHY", "LQD", "HYG", "AGG", "BND", "EMB",
})
```

### Root Cause

Likely a copy-paste error when adding `BOND_SYMBOLS` in commit `8b01deb928`.

### Fix Required

Remove the duplicate definition (lines 30-32).

**Priority:** P3 — cosmetic, no functional impact (Python just overwrites with identical value).

---

## Priority Summary

| Priority | Issue | Impact | Effort |
|----------|-------|--------|--------|
| **P0** 🔴 | #1: Push updated `test_asset_class.py` to main | Blocks all CI | Trivial — just push the existing local file |
| **P1** 🟠 | #4: Migrate `git pull --rebase` → `--no-rebase` | 10+ cancelled runs, data loss | Medium — 60+ workflow files, but mechanical search-replace |
| **P2** 🟡 | #2: Add pip install retry logic | Prevents future SSL failures | Low — 1 workflow, add retry loop |
| **P3** 🟢 | #5: Remove duplicate `BOND_SYMBOLS` definition | Code cleanliness | Trivial — delete 3 lines |
| **P3** 🟢 | #3: Audit dashboard import error | Already self-healed | No action needed |

---

## Recommended Execution Order

1. **Immediately** push the updated `tests/test_asset_class.py` to clear CI blockage (P0)
2. **Batch-migrate** all `git pull --rebase` → `git pull --no-rebase` across workflows (P1) — this is the highest-ROI fix, eliminating the majority of cancellations
3. **Add pip retry logic** to Crypto ML Edge GSD Scanner workflow (P2)
4. **Remove duplicate BOND_SYMBOLS** definition (P3)

---

## Appendix: Full Failure/Cancel Log

### Failed Runs (Last 300)

| Workflow | Conclusion | Time (UTC) | Run ID |
|----------|-----------|------------|--------|
| CI Tests | failure | 2026-04-16T22:09:14Z | 24536577458 |
| CI Tests | failure | 2026-04-16T22:03:37Z | 24536360244 |
| CI Tests | failure | 2026-04-16T21:47:05Z | 24535701090 |
| CI Tests | failure | 2026-04-16T21:42:17Z | 24535506996 |
| CI Tests | failure | 2026-04-16T21:04:24Z | 24533934407 |
| Crypto ML Edge GSD Scanner | failure | 2026-04-16T21:19:00Z | 24534541232 |
| CI Tests | failure | 2026-04-16T22:09:14Z | 24536577458 |
| Unified Audit Dashboard | failure | 2026-04-16T20:28:00Z | 24532340159 |

### Cancelled Runs (Last 300)

| Workflow | Cancellations | Last Cancel Time |
|----------|:------------:|------------------|
| Consensus Outcome Tracker | 3 | 2026-04-16T21:46:17Z |
| Quick Guess ML Agent | 2 | 2026-04-16T21:26:57Z |
| Copy Trader Forward Test | 2 | 2026-04-16T21:31:46Z |
| Deploy Vetted Master-Picks | 1 | 2026-04-16T20:32:50Z |
| ALPHA ENGINE - Live Autonomous Scanner | 1 | 2026-04-16T21:21:21Z |
| ALPHA ENGINE - Dynamic Runner | 1 | 2026-04-16T21:05:51Z |
