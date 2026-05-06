# PR: Prioritized Audit Fixes — From Swarm Analysis

> **Created by:** Hermes Agent (3-agent swarm, 2026-05-05)
> **Status:** PROPOSAL — Ready for review and implementation
> **Based on:** Multiple swarm analyses (2026-05-04 through 2026-05-05)

---

## Overview

Consolidated prioritized fixes from recent swarm analyses, organized by priority with clear file targets and implementation guidance. These fixes address the most impactful issues identified across audit performance, data integrity, and strategy management.

---

## P0 — CRITICAL (Fix Immediately)

### P0-A: Forward Resolution Tracker Fix
**Symptom:** All `forward_wr=0.5` regardless of actual performance. 7,645 closed picks have no score fields.

**Root cause:** `alpha_engine/elite_scorer.py` line 1448-1451 returns 0.5 when `fw_trades < 3`. The annotation order is also wrong — `annotate_picks_with_forward_gate()` runs AFTER `save_active_picks()`.

**Fix:**
1. `alpha_engine/elite_scorer.py:1448` — Change `return 0.5` to `return 0.0` for `fw_trades < 3`
2. `alpha_engine/elite_scorer.py:1546` — Zero `fwr_pts_raw` when fwr is None/0
3. `forward_validator.py` — Move `annotate_picks_with_forward_gate()` BEFORE `save_active_picks()`

**Impact:** Correct forward WR display. Enables accurate strategy kill/keep decisions.

---

### P0-B: Non-Crypto Elite Score Starvation
**Symptom:** 1,232 of 1,293 non-crypto picks have `elite_score < 0.5`. Chicken-and-egg: strategies can't reach elite without score, can't get score without being elite.

**Root cause:** Elite scorer only loads forward stats from `closed_picks.json`. Non-crypto strategies have fewer total picks, so they rarely accumulate enough closed picks to escape the starvation cycle.

**Fix:**
1. `alpha_engine/elite_scorer.py` — Load `strategy_performance.json` for non-crypto picks (it has more data)
2. Lower minimum forward trades threshold for non-crypto (2 instead of 3)
3. Add per-asset-class elite thresholds in `alpha_engine/config.py`

**Impact:** Unblocks non-crypto strategy performance evaluation.

---

## P1 — HIGH (Fix This Week)

### P1-A: Deploy Regime Gate
**Symptom:** Regime gate logic written in `regime_flip_detector.py` but never activated in production scanner.

**Fix:**
1. `alpha_engine/production_scanner.py` — Add `regime_gate_enabled=True` flag
2. `alpha_engine/regime_flip_detector.py` — Ensure it runs before scoring
3. Test: verify regime gate reduces picks during high-volatility regimes

**Impact:** 5-10% WR improvement by filtering picks during unfavorable regimes.

---

### P1-B: Transaction Cost Modeling
**Symptom:** PnL calculations don't account for trading fees, spread, or slippage. This inflates apparent performance.

**Fix:**
1. `alpha_engine/scanner.py` — Centralize `cost_model` initialization
2. Enforce `transaction_cost_pct` application for all picks
3. Add sanity check to prevent missing cost model
4. Reference: `alpha_engine/backtest/costs.py` (already has cost logic)

**Impact:** ~0.1-0.5% per trade deducted from PnL. More realistic PnL reporting.

---

### P1-C: Inverse Trade Backtests
**Symptom:** Inversion findings prove flipping direction of failing strategies converts PF 0.003 → 291.5. No systematic inverse backtest infrastructure.

**Fix:**
1. Create `audit_trail/inverse_trade_backtest.py`
2. For strategies with WR < 40% over 50+ trades, auto-generate inverse simulation
3. If inverse PF > 2.0, flag as inversion candidate
4. Schedule via GitHub Actions weekly

**Impact:** Identifies failing strategies that are profitable when inverted.

---

## P2 — MEDIUM (Fix This Month)

### P2-A: Strategy Staleness Purge
**Symptom:** 196 stale strategies (no picks in 7+ days). Some haven't emitted since March 2026.

**Fix:**
1. Add staleness check in `alpha_engine/production_scanner.py`
2. Strategies with no picks in 14+ days: auto-archive to retired registry
3. Strategies with no picks in 7+ days: flag with warning in dashboard
4. Add `last_pick_date` field to strategy registry

**Impact:** Cleaner dashboard, reduced noise, fewer ghost strategies.

---

### P2-B: ML Gatekeeper Integration
**Symptom:** `ml_gatekeeper/gatekeeper.py` and `ml_consensus/consensus.py` exist but aren't integrated into the main scanner pipeline.

**Fix:**
1. `alpha_engine/scanner.py` — Add ML gatekeeper as optional quality filter
2. Picks below ML quality threshold: label as `ml_rejected` (still visible, but flagged)
3. `ml_consensus/consensus.py` — Multi-system consensus for conflicting signals

**Impact:** ML-driven quality filtering for picks.

---

### P2-C: Per-Asset-Class Forward WR
**Symptom:** `compute_all_strategy_stats()` doesn't compute per-asset-class forward WR. All strategies are lumped together.

**Fix:**
1. `audit_trail/dashboard_generator.py` — Add per-asset-class forward WR calculation
2. Display on dashboard as separate columns
3. Enable asset-class-aware strategy evaluation

**Impact:** Better visibility into which asset classes are performing.

---

## P3 — LOW (Nice to Have)

### P3-A: Data Integrity — Deduplicate Corrupted FOREX Rows
3 corrupted FOREX outcome rows inflating aggregate metrics. Run deduplication query.

### P3-B: MySQL Score Field Population
0 of 7,645 closed picks have populated score fields. Backfill from JSON data.

### P3-C: Clean Retired Workflows
12 retired/disabled workflows in `.github/workflows/`. Archive or delete.

### P3-D: Misplaced Markdown in Workflow Dir
Markdown notes misplaced in `.github/workflows/` (FIXES_2026-03-08.md, etc.). Move to `updates/`.

---

## Summary by Asset Class

| Asset Class | Key Issue | Priority | Fix |
|-------------|-----------|----------|-----|
| CRYPTO | alpha_engine is capital destroyer (-51.64% cumulative) | P1-C | Inverse backtest |
| CRYPTO | 78 strategies with forward_wr < 0.55 | P0-A | Fix resolution tracker |
| FOREX | 3 corrupted outcome rows inflating aggregate | P3-A | Deduplicate |
| FOREX | JPY-cross bleeders | P1-A | Regime gate |
| NON-CRYPTO | Elite score starvation (1232/1293 < 0.5) | P0-B | Fix elite scorer |
| ALL | 196 stale strategies | P2-A | Staleness purge |
| ALL | Transaction costs not modeled | P1-B | Cost modeling |

---

## Testing Strategy

1. **P0 fixes:** Run `forward_validator.py` and verify forward_wr varies (not all 0.5)
2. **P1 fixes:** Run `production_scanner.py` with regime gate enabled, compare picks
3. **P2 fixes:** Verify stale strategies are flagged, ML gatekeeper rejects low-quality picks
4. **Regression:** Run full audit pipeline (`dashboard_generator.py`) after all fixes

---

## Related

- `prs/PR-ruflo-intelligence-enhancements.md` — Intelligence/learning enhancements
- `prs/PR-github-actions-monitoring.md` — GitHub Actions monitoring
- `updates/further-enhancements-2026-05-05.md` — Further enhancement ideas
- `swarm_runs/ruflo-insights/COMPILED_latest.json` — Latest swarm findings
