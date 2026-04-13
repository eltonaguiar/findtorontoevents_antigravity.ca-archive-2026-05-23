# Cursor Cloud Agent — Session Summary & Game Plan

**Date:** April 13, 2026  
**Last Updated:** 7:37 PM EDT (23:37 UTC)  
**Agent:** Cursor Cloud (setup + audit review + scoring design + multi-agent review)  
**PRs Created:** #151, #152, #153

---

## Session Timeline

| Time (EDT) | Action |
|------------|--------|
| ~4:00 PM | Dev environment setup: npm install, pip install, Playwright, serve_local.py |
| ~4:15 PM | Verified all sub-apps: FavCreators, Audit Dashboard, Mental Health Resources |
| ~4:30 PM | Ran Playwright tests (mental-health-resources 10/10 pass), hello-world demo |
| ~4:45 PM | PR #151: AGENTS.md cloud instructions update |
| ~5:00 PM | Live audit dashboard review at findtorontoevents.ca/audit/ |
| ~5:30 PM | Codebase analysis: scoring system, dashboard generator, validation metrics |
| ~5:45 PM | GitHub Actions failure analysis (280+ workflows, push contention, Binance 451) |
| ~6:00 PM | PR #152: Adaptive Scoring System design doc |
| ~6:30 PM | PR #153: Setup script + score_calibration.py + dynamic_threshold.py + GH Action |
| ~7:00 PM | PR #153 updated: Full context-aware hierarchical scoring pipeline |
| ~7:15 PM | Multi-agent review: Mercury, Claude, Cursor analysis cross-examination |
| ~7:37 PM | This summary and game plan |

---

## Key Findings

### 1. DATA SOURCE DISCREPANCY (CRITICAL — UNRESOLVED)

Two data sources tell contradictory stories:

| Source | File | Picks | WR | PF |
|--------|------|-------|----|----|
| real_edge_analysis (Claude) | `alpha_engine/data/closed_picks.json` | 2,349 definitive | 32.8% | **0.38** |
| Cursor context ranking | `audit_dashboard/data/dashboard_data.json` | 3,500 | 43.9% | **1.21** |

**This must be reconciled before trusting any downstream analysis.** The gap is likely because `closed_picks.json` contains only picks from certain source systems (mostly `quan_engine`) while `dashboard_data.json` aggregates from 80+ sources including forex (PF=2.57), equity, commodity, and bond picks.

### 2. TIME_EXIT Contamination (29% of closed picks)

- 964 out of 3,325 closed picks in `closed_picks.json` are force-closed by timeout
- These are administrative closures, not market outcomes
- Including them in edge analysis dilutes metrics toward zero
- **Every WR/PF number that doesn't filter on exit_reason is contaminated**
- Exit reason breakdown: SL/SL_HIT: 1,578 (47.6%), TIME_EXIT: 961 (29.0%), TP/TP_HIT: 771 (23.3%)

### 3. Single-Strategy Dominance

- `quan_engine_scalp` = 92% of definitive picks (2,164 of 2,349)
- WR = 33.5%, PF = 0.38 — structurally unprofitable
- The "portfolio" is one strategy wearing a costume
- All other strategies have n < 85 — too small for reliable conclusions

### 4. TP/SL Miscalibration (adaptive_tp_sl.py)

- Current R:R ≈ 1.5 is documented as "sweet spot" based on contaminated data
- At 33% WR, breakeven requires R:R ≥ 2.05 (win/loss ratio)
- Actual win/loss magnitude ratio = 0.77 (avg win +0.37% vs avg loss -0.48%)
- **Tightening TP on a low-WR system is mathematically guaranteed to lose**

### 5. Dashboard Audit Findings

| Metric | Value | Assessment |
|--------|-------|------------|
| Overall PF | 0.97 | Below 1.0 = losing money |
| Overall WR | 42.1% | Below breakeven |
| Total PnL | -90.47% | Catastrophic cumulative loss |
| A-Tier Crypto | PF 2.43 | Best performer |
| C-Tier Crypto | PF 0.77 | Worst — dragging everything down |
| Futures | PF 0.13 | Non-functional |
| ETFs | PF 0.28 | Non-functional |

### 6. Bugs Found

| Bug | Location | Impact |
|-----|----------|--------|
| Transaction costs never applied | `audit_dashboard/validation_metrics.js:81` | `{ cost }` destructures from object with `{ total }` — `cost` is always `undefined` |
| Permutation zero-PnL counted as loss | `audit_trail/dashboard_generator.py:9208` | Uses `pnl > 0` instead of `_outcome_bucket_from_pnl()` — deflates permutation WR |
| BUY/SELL direction labels not normalized | Pick writer pipeline | BUY (n=2256) and LONG (n=73) are the same; leaks into all analysis |
| 99.7% of closed_picks.json missing asset_class | Pick writer pipeline | `asset_class.py` normalizer exists but isn't called at write time |

### 7. GitHub Actions Issues

| Issue | Severity |
|-------|----------|
| Unified Audit Dashboard: `resolve_active_picks` timeout (Binance 451) | High — 3 of last 4 runs failed |
| Enhanced ML Crypto / Live Spike Trading: git push contention | Medium — 280+ workflows pushing to main simultaneously |
| Alpha Engine ML Ranker: stale 48h+ | Medium — predictions outdated |
| Cancelled workflows (GSD Scanner, Baby Strat, etc.) | Info — concurrency limits, normal |

### 8. Mercury Assessment

- **Do not use Mercury for this codebase.** Every review fabricates file paths (`src/strategy/`, `src/models/`, etc.) that don't exist.
- Proposes SQLite when the system uses MySQL, suggests infrastructure that already exists
- Claims credit for `tools/real_edge_analysis.py` which was written by Claude
- The 73.7% "crypto SHORT edge" was debunked: n=19, CI [25.8%, 65.8%] after cleaning

---

## What Was Built This Session

### Delivered (PR #153)

| File | Purpose |
|------|---------|
| `analysis/score_calibration.py` | Context-aware hierarchical calibration (global → asset_class → setup_type → symbol) with Bayesian shrinkage and time decay |
| `analysis/walkforward_optimizer.py` | Rolling train/test walk-forward validation engine |
| `engine/context_ranking.py` | Live pick decision engine (emit_live / suppress / paper_trade_only) |
| `engine/dynamic_threshold.py` | Per-asset-class thresholds with PF circuit breaker |
| `scripts/setup_dev_env.sh` | One-command dev environment setup |
| `scripts/verify_dev_env.sh` | 24-check environment health verification |
| `docs/dev_onboarding.md` | Complete developer onboarding guide |
| `.github/workflows/optimize-score-thresholds.yml` | Daily pipeline: calibration → walk-forward → thresholds → ranking |

### Design Doc (PR #152)

| File | Purpose |
|------|---------|
| `docs/ADAPTIVE_SCORING_SYSTEM.md` | Bayesian Adaptive Weight Optimizer design — per-cohort Thompson Sampling |

### AGENTS.md Update (PR #151)

Added "Reliable local tests" section documenting which Playwright tests pass/fail locally.

---

## Game Plan — Priority Order

### P0: Reconcile the Two Data Sources (BLOCKS EVERYTHING)

**Why:** PF=0.38 vs PF=1.21 on overlapping data. Every recommendation depends on which is real.

**Action:**
1. For each pick in `dashboard_data.json → recent_closed`, check if it exists in `closed_picks.json` (match on symbol + entry_price + timestamp)
2. Identify the 1,151 extra picks in the dashboard — which source systems are they from?
3. Determine if the discrepancy is population difference (different sources), exit handling (TIME_EXIT treatment), or PnL calculation logic

**Expected outcome:** Clear answer on whether the system is "one losing strategy dragging down a profitable portfolio" vs "everything is losing."

### P1: Add exit_reason Filtering to All Analysis Tools

**Why:** 29% of closed picks are TIME_EXITs. No metric is trustworthy without filtering them.

**Action:**
1. Update `analysis/score_calibration.py` to filter `exit_reason ∈ {TP, TP_HIT, SL, SL_HIT}` before computing stats
2. Update `engine/context_ranking.py` with the same filter
3. Update `audit_trail/dashboard_generator.py` summary PF calculation to separate definitive from timeout outcomes
4. Re-run the full pipeline and compare results

### P2: quan_engine_scalp Sub-Slice Analysis

**Why:** 2,164 trades — enough to find profitable pockets if they exist.

**Action:**
1. WR/PF by symbol (top 15 by count)
2. WR/PF by hour-of-day (UTC)
3. WR/PF by day-of-week
4. Cross-tab: symbol × hour for top 5 symbols
5. If any cell shows PF > 1.5 with n > 50 → restrict strategy to those contexts
6. If no profitable pocket exists → pause `quan_engine_scalp`

### P3: Characterize TIME_EXIT Behavior

**Why:** Determines whether timeouts are mercy kills or winner killers.

**Action:**
1. For each TIME_EXIT pick, compute `unrealized_pnl = (exit_price - entry_price) / entry_price`
2. Histogram the distribution
3. If median is negative → timeouts are saving the system from worse losses → real PF is even worse than 0.38
4. If median is near zero or positive → hold-time budget is too short → extend it

### P4: Fix adaptive_tp_sl.py R:R Logic

**Why:** The structural root cause. R:R=1.5 on 33% WR is guaranteed to lose.

**Action:**
1. Widen default R:R to 2.5+ for `quan_engine_scalp`
2. Make R:R a function of recent realized win/loss ratio per strategy (not a static number)
3. Evaluate after 200 trades under new regime
4. Also fix the direction split — no LONG/SHORT percentile separation currently

### P5: Fix Known Bugs

| Bug | Fix | Effort |
|-----|-----|--------|
| `validation_metrics.js` transaction cost | Change `{ cost }` to `{ total: cost }` on line 81 | 1 min |
| Permutation zero-PnL logic | Use `_outcome_bucket_from_pnl()` in `collect_cross_strategy_permutations` | 5 min |
| BUY/SELL label normalization | Call direction normalizer at write time in pick pipeline | 15 min |
| Missing asset_class on 99.7% of closed_picks | Wire `asset_class.normalize_asset_class()` at write time | 15 min |

### P6: Bootstrap CI on quan_engine_swing

**Why:** Only strategy with PF > 1.0 (1.32 on n=85). Is it real or noise?

**Action:** Block bootstrap on PF. If 95% CI is entirely above 1.0, increase allocation. If it straddles, it's inconclusive.

### P7: Disable Losing Asset Classes

**Why:** Futures (PF=0.13) and ETFs (PF=0.28) are pure drain.

**Action:** Add PF circuit breaker to quality gates — auto-quarantine any asset class with PF < 0.5 over 30+ trades.

---

## What NOT to Do

- **Do not act on Mercury's recommendations.** File paths are fabricated, data is contaminated, infrastructure proposals duplicate what exists.
- **Do not trust any WR/PF number that includes TIME_EXITs.** This includes the dashboard's reported PF=0.97, Mercury's 73.7% short edge, and the adaptive_tp_sl calibration comments.
- **Do not build new scoring/ranking systems until the data is clean.** Context rankings, adaptive weights, and ML meta-models are all downstream of trustworthy data. Fix the inputs first.
- **Do not pause quan_engine_scalp without sub-slice analysis.** With 2,164 trades there may be profitable pockets worth preserving.

---

## Agent Comparison (for reference)

| Agent | Grounded in Code? | Key Contribution | Reliability |
|-------|-------------------|------------------|-------------|
| **Claude** (real_edge_analysis) | Yes — reads actual files | TIME_EXIT discovery, PF=0.38 finding, adaptive_tp_sl contradiction | **High** — verified against real data |
| **Cursor** (this agent) | Yes — reads actual files | Context-aware scoring pipeline, dashboard review, bug identification, setup tooling | **High** — but context rankings need exit_reason filtering |
| **Mercury** | No — fabricates paths | Hedge-fund metrics list (boilerplate) | **Do not use** — hallucinated repo structure |
