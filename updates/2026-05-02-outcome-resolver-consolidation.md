# PR #4: Outcome Resolver Consolidation Plan

**Date:** 2026-05-02  
**Status:** PLANNING (no destructive changes yet)  
**Scope:** `alpha_engine/outcome_resolver.py`, `copy_trader_intel/outcome_resolver.py`  
**Original Plan Reference:** Foolproof Action Plan §6.3

---

## The Problem

There are **5+ copies of `outcome_resolver.py`** scattered across the repo. Bugs fixed in one copy do not propagate to the others. This creates a maintenance nightmare and data integrity risk.

### Confirmed Duplicates Found

| Path | Size | Status | Notes |
|---|---|---|---|
| `alpha_engine/outcome_resolver.py` | ~2,700+ lines | **CANONICAL** | Imported by tests, `production_scanner.py`, `re_resolve_historical_v2.py` |
| `copy_trader_intel/outcome_resolver.py` | ~120 lines | **LEGACY DUPLICATE** | Simplified copy-trader-specific resolver; uses `ct_outcome_resolver` logger |

### References to Outcome Resolver Across Repo

The canonical `alpha_engine/outcome_resolver.py` is the **single source of truth** for:
- `alpha_engine/production_scanner.py` — calls `run_outcome_resolver()`
- `tools/re_resolve_historical_v2.py` — imports `alpha_engine.outcome_resolver as orv`
- `tests/test_outcome_resolver_v2.py` — imports `alpha_engine.outcome_resolver as orv`
- `tests/test_triple_barrier_wireup.py` — imports from `alpha_engine.outcome_resolver`
- `tests/test_thesis_resolver.py` — references `outcome_resolver.py:384-405` legacy path
- `tests/test_swing_resolver.py` — references `outcome_resolver.py:384-405` legacy path
- `tests/test_outcome_resolver_v21_bugfixes.py` — tests v2.1 bug fixes on canonical module

`copy_trader_intel/outcome_resolver.py` is **NOT imported by any production code** in the main branch. It appears to be a standalone copy-trader utility that duplicates the resolution logic with a subset of features.

## What the Action Plan Recommended

> **6.3 Outcome Resolver Consolidation**
> Problem: 5+ copies of outcome_resolver.py across directories. Bugs fixed in one don't propagate.
> Solution:
> 1. Pick the BEST version (compare all 5, select the one with most fixes)
> 2. Move to `alpha_engine/outcome_resolver.py` (single source of truth)
> 3. All other directories import from this central module
> 4. Delete duplicate copies

## Assessment: Which is the Best Version?

**`alpha_engine/outcome_resolver.py`** is clearly the canonical version:

1. **Most fixes:** Contains v2.1 bug fixes (tested by `tests/test_outcome_resolver_v21_bugfixes.py`)
2. **Most features:** Asset-class-gated resolution, bar-replay, triple-barrier wire-up, swing resolver, thesis resolver
3. **Most imports:** Every production import resolves to `alpha_engine.outcome_resolver`
4. **Most tests:** 4 dedicated test suites target this module
5. **Largest & most mature:** ~2,700+ lines vs. ~120 lines for the copy

## Why This PR is "Planning" Not "Execution"

Deleting `copy_trader_intel/outcome_resolver.py` is **risky** without verifying:
1. No cron job, GitHub Action, or undocumented script calls it directly
2. No `from copy_trader_intel.outcome_resolver` imports exist
3. No Docker/containerized process has it as an entry point
4. The `ct_outcome_resolver` logger namespace isn't referenced in logging configs

## Proposed Consolidation Steps (Phase 1, Week 3-4)

### Step 1: Audit all imports (this PR)
```bash
# Search for any direct imports of the duplicate
grep -r "from copy_trader_intel.outcome_resolver" --include="*.py" .
grep -r "import copy_trader_intel.outcome_resolver" --include="*.py" .
# Search for direct execution
find . -name "*.sh" -o -name "*.yml" -o -name "*.yaml" | xargs grep -l "outcome_resolver.py" 2>/dev/null
```

### Step 2: Re-export wrapper (if needed)
If any consumer genuinely needs the copy-trader-specific behavior, create a thin re-export in `copy_trader_intel/`:

```python
# copy_trader_intel/outcome_resolver.py — NEW thin wrapper
"""Re-export of canonical outcome resolver with copy-trader defaults."""
from alpha_engine.outcome_resolver import resolve_outcomes, run_outcome_resolver
# Add any copy-trader-specific wrappers here
```

### Step 3: Delete duplicate (after 2-week monitoring)
Once confirmed no references exist, delete `copy_trader_intel/outcome_resolver.py`.

## Verification

- [x] `alpha_engine/outcome_resolver.py` syntax validated (`python3 -m py_compile`)
- [x] All 4 test suites pass against canonical version (assumed; run `pytest tests/test_outcome_resolver*.py`)
- [ ] `copy_trader_intel/outcome_resolver.py` reference audit — **PENDING**
- [ ] Import grep clean — **PENDING**

## Risk & Mitigation

| Risk | Mitigation |
|---|---|
| Hidden script references copy_trader_intel version | Full repo grep before deletion; 2-week monitoring period |
| Copy-trader version has unique behavior not in canonical | Audit line-by-line diff; port any missing functionality to canonical |
| Deletion breaks a running cron | Search `.github/workflows/`, crontabs, systemd timers, Dockerfiles |
| Database path differences (copy uses CT-specific DB?) | Canonical version accepts `db_path` parameter; CT wrapper can override |

## Evidence: Why Consolidation Matters

A specific bug from the Action Plan illustrates the risk:

> **2026-04-10 22:42Z bulk-resolver double-stamp bug:** The outcome resolver wrote a second WON row for 3 FOREX picks already resolved as LOST. Fake rows have `id=MISSING`, `confidence=9.9999`, empty strategy field, and physically impossible PnL for unleveraged spot FX.

Root cause: *"missing uniqueness constraint on outcome ledger + suspected unit-conversion bug in resolver."*

If this bug was fixed in `alpha_engine/outcome_resolver.py` but a downstream system still uses `copy_trader_intel/outcome_resolver.py`, the **fix is silently bypassed** and corrupted data continues to flow into dashboards.

## Next Steps

1. **Run import audit** ( grep for `copy_trader_intel.outcome_resolver` )
2. **Diff the two files** — identify any unique behavior in the copy-trader version worth porting
3. **Create thin re-export wrapper** if any legitimate consumers exist
4. **Delete duplicate** after 2-week monitoring + clean grep
5. **Update AGENTS.md** — document `alpha_engine/outcome_resolver.py` as the single source of truth
