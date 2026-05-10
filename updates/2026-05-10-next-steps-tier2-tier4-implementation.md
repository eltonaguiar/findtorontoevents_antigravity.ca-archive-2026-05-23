# Next Steps Implementation — 2026-05-10
> **Session:** Tier 2.2 + Tier 4.1 from NEXT_STEPS_PLAN_2026-05-09.md
> **Status:** Core changes complete, verified

---

## Summary of Changes

### Tier 1.2: HC Edge Re-Validation ✅
- Ran `audit_trail/hc_edge_revalidation.py` successfully
- Results (N=3500 picks):
  - CRYPTO: 53.8% WR (N=173), -2.5pp from baseline — stable
  - EQUITY: 71.9% WR (N=32), +3.1pp from baseline — stable
  - FOREX: 61.0% WR (N=159), -9.6pp from baseline — stable (was N=34, now N≥50 ✓)
  - COMMODITY/BOND/ETF: Still 0 HC-pass picks
- Saved to `audit_trail/data/hc_edge_latest.json` (timestamp 2026-05-10)

### Tier 2.2a: Unblock st_rsi_vol_bounce ✅
- **Finding:** `claude_gainer_st::st_rsi_vol_bounce` (93.8% WR, PF 12.92) was in `kill_list` at index 225 in `alpha_engine/data/core_whitelist.json`
- **Action:** Removed from kill_list — strategy now eligible to generate picks again
- **Verification:** Confirmed not in kill_list after edit

### Tier 2.2b: st_fear_greed_contrarian Assessment ✅
- **Finding:** NOT in kill_list (in `protected_strategies`), but has 0 active picks because F&G=47 (neutral) — strategy only fires when F&G ≤ 20
- **Decision:** NO threshold relaxation. Strategy was re-banned in `smart_picks_engine.py` on 2026-05-05 (WR 34.2%/n=652/-182 PnL). Recent performance degradation confirmed. The F&G ≤ 20 constraint is appropriate — loosening would likely worsen performance.
- **Note:** `st_fear_greed_contrarian_regime_filtered` variant at 75% WR remains unaffected.

### Tier 4.1: Regime-Strategy Score Multiplier ✅
- **File:** `cross_aggregation/regime_router.py`
- **Added functions:**
  - `classify_strategy_family(strategy_name)` → 'breakout' | 'mean_reversion' | 'neutral'
  - `get_strategy_regime_multiplier(strategy_name, adx, regime)` → float
- **Keyword classification:**
  - Breakout: breakout, squeeze, expansion, compression, keltner, bollinger, ignition, donchian, momentum, trend, spike, accel, impulse, continuation, gap, tsmom
  - Mean-reversion: mean_reversion, meanrev, reversal, bounce, contrarian, reversion, oversold, overbought, divergence, extreme, fear_greed, rsi, williams, stoch, vwap
- **Multiplier logic:**
  - Breakout + ADX < 20 → 0.5x (penalized, not blocked)
  - Breakout + ADX ≥ 25 + trending → 1.2x (favored)
  - Mean-rev + ADX ≥ 25 + trending → 0.8x (slightly penalized)
  - Mean-rev + ADX < 20 → 1.1x (slightly favored)
  - Neutral + trending + high ADX → 1.05x, neutral + low ADX → 0.95x
- **Backward compatible:** Existing `should_generate_signal()` and `filter_picks()` unchanged
- **Tested:** All 7 classification tests and 7 multiplier tests pass

---

## What Was Already Done (from git diff)

### Tier 1.1: Demote Weak Consensus Systems ✅
- `battleground` and `crypto_ml_edge` added to `CONFIRMER_ONLY_SYSTEMS` in `cross_aggregation/aggregator.py`
- These systems still produce signals but are excluded from consensus voting (weight=0)
- `kimi` was already in CONFIRMER_ONLY_SYSTEMS since 2026-03-15

### Tier 2.1: Derive trust_tier in Dashboard ✅
- Trust tier fallback added in `dashboard_generator.py` generate() function
- Uses `elite_score`, `forward_wr`, and `forward_trades` to derive `trust_tier` (PROVEN/SANDBOX/PROBATION)
- Applies to both active and recent_closed picks

### Tier 2.3: Fix Dashboard Score Display ✅
- Two fallback mechanisms added in `dashboard_generator.py`:
  1. If `score` < 1 and `elite_score` exists → copy `elite_score` → `score`
  2. If no `elite_score` → use `confidence * 60 + PnL bonus`

---

## Score Field Provenance (Tier 4.2 Audit)

| Field | Source | Notes |
|-------|--------|-------|
| `elite_score` | Pipeline (alpha_engine) | 6,398/7,867 populated — THE real scoring field |
| `score` | Dashboard-derived | Fallback from elite_score or confidence+PnL (Tier 2.3) |
| `trust_tier` | Pipeline (`stamp_pick_quality.py`) OR Dashboard fallback | PROVEN/SANDBOX/PROBATION; dashboard fallback added Tier 2.1 |
| `trust_score` | Dashboard-derived | Numeric companion to trust_tier |
| `elite_grade` | Dashboard-derived | A/B/C/D/F from elite_score (Tier 2.3 fallback #1) |
| `confidence` | Pipeline (aggregator) | Always populated |
| `forward_wr` / `strat_fwd_wr` | Pipeline (strategy_performance) | Win rate from forward testing |
| `forward_trades` / `strat_fwd_trades` | Pipeline | Trade count from forward testing |

**Key insight:** Only `elite_score`, `confidence`, `forward_wr`, and `forward_trades` come from the pipeline. All other score fields are dashboard-derived or use dashboard fallbacks.

---

## Remaining Tasks (NOT yet done)

| # | Task | Priority | Notes |
|---|------|----------|-------|
| 3 | Observe risk engine impact (48-72h) | HIGH | Passive — timeline dependent |
| 4 | SL root cause analysis | HIGH | After observation period |
| 7 | Bitget scraper fix/deprecation | LOW | 403 error since April 4 |
| 8 | DB consolidation | LATER | Too risky now |

---

*Changes tested: regime_router.py compiles cleanly, classify_strategy_family and get_strategy_regime_multiplier all test cases pass. core_whitelist.json edit verified.*
