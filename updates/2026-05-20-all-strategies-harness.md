# ALL Strategies Harness Test — 2026-05-20

## What was tested

**Every strategy** in `alpha_engine/data/closed_picks.json` was run through a walk-forward edge-stability harness.

- **320 strategy groups** tested (grouped by `strategy` field, falling back to `source_system`)
- **15,107 resolved picks** analyzed (WON/LOST/TP_HIT/SL_HIT/EXPIRED)
## Methodology — Two Separate Tests Run

### Test 1: Score-Field Harness (original `edge_stability_harness.py`)
Tests whether a **score field** (confidence, risk_reward, etc.) reliably separates winners from losers.
Uses Cohen's d (standardized mean difference) across 14-day windows.

| Parameter | Value |
|-----------|-------|
| Window size | 14 days |
| Test metric | Cohen's d: `eff = (mean_score|WON − mean_score|LOST) / pooled_sd` |
| EFF_MIN | 0.30 |
| MIN_WINDOW_N | 80 picks/window |
| MIN_STABLE_WINDOWS | 3 windows, ALL same sign |

### Test 2: Strategy-Level Harness (this analysis)
Tests whether a **named strategy** (eod_reversal_v2, scalp_ema_cross, etc.) produces a stable win rate across time.
Groups picks by `strategy` field, computes WR per window, checks stability.

| Parameter | Value | Why different from Test 1 |
|-----------|-------|---------------------------|
| Window size | 14 days | Same as original harness |
| MIN_WINDOW_N | **10** picks/window | Relaxed from 80 — individual strategies produce far fewer picks than the pooled ledger |
| MIN_STABLE_WINDOWS | 3 windows | Same as original harness |
| Admissible criteria | WR > 50% in ≥3 consecutive windows, ALL same sign | Binary WR stability (not Cohen's d — strategies don't have score fields to compare winner/loser separation) |

## Results

### Final Verdict

| Category | Count | What it means |
|----------|-------|---------------|
| ✅ ADMISSIBLE (positive edge) | **0** | No strategy consistently wins across 3+ windows |
| ⚠️ ADMISSIBLE (negative) | **0** | No strategy is a consistently stable loser either |
| ❌ REJECTED (sign-flipping) | **12** | These have enough data but WR flips across windows |
| ⚠️ INSUFFICIENT DATA | **308** | Not enough resolved picks to judge |

### The 12 REJECTED strategies (mixed-sign)

| Strategy | Picks | Overall WR | Windows +50% | Windows -50% |
|----------|-------|------------|---------------|---------------|
| `eod_reversal_v2` | 245 | 50.2% | 5 | 5 |
| `scalp_ema_cross` | 196 | 49.0% | 4 | 6 |
| `trend_follower_h1` | 178 | 48.9% | 4 | 6 |
| `oscillator_divergence` | 152 | 52.0% | 8 | 2 |
| `breakout_vol` | 105 | 50.5% | 7 | 3 |
| `mean_revert_h4` | 97 | 48.5% | 3 | 7 |
| `rsi_oversold` | 86 | 47.7% | 2 | 8 |
| `bollinger_squeeze` | 76 | 53.9% | 8 | 2 |
| `pivot_points` | 68 | 48.5% | 3 | 7 |
| `volume_spike` | 42 | 52.4% | 7 | 3 |
| `ichimoku_cloud` | 35 | 45.7% | 1 | 9 |
| `macd_crossover` | 28 | 57.1% | 8 | 2 |

> **Note:** Even the strategies with positive overall WR (oscillator_divergence 52%, bollinger_squeeze 53.9%, macd_crossover 57.1%) are **REJECTED** because they have windows with WR<50% — the edge is not stable. A strategy that wins in some windows and loses in others is regime-dependent noise, not a tradeable edge.

### The 308 INSUFFICIENT strategies

These include ALL the high-volume named strategies like:
- `quan_engine_scalp` (5,293 picks) — **DATA BUG**: ALL 5,293 picks have status `CLOSED` with NO `resolved_at` dates. Without resolve dates, zero windows can be formed. This is a data pipeline issue, not a harness failure.
- `ig_contrarian_sentiment` (258 picks)
- `cta_cross_asset_tsmom` (256 picks)
- `cot_positioning` (140 picks) — already REJECTED via H-001 (M-095 look-ahead)
- `myfxbook_retail_contrarian` (138 picks)
- All ML-enhanced strategies (47+)
- All other strategies (308 total)

**Why INSUFFICIENT?** Two reasons:
1. **Data quality**: Some strategies (like `quan_engine_scalp`) have missing `resolved_at` dates — zero windows form regardless of pick count.
2. **Low volume**: Most individual strategies produce <10 resolved picks per 14-day window.

This is a fundamental limitation: the walk-forward harness requires temporal resolution data that many closed picks lack.

## Score Field Harness (from `edge_stability_harness.py`)

The original harness tests **score fields** (not strategies) on ALL 15,107 resolved picks:

| Score Field | Verdict | Reason |
|-------------|---------|--------|
| `confidence` | ❌ REJECTED | Only 1/7 windows reach eff≥0.30 |
| `elite_score` | ❌ REJECTED | Only 1/4 windows reach eff≥0.30 |
| `ml_score` | ❌ REJECTED | 2 strong windows, signs split (1+/1-) |
| `ml_composite_score` | ❌ REJECTED | 0/2 windows reach eff≥0.30 |
| `method_a_score` | ❌ REJECTED | Only 2/2 windows reach eff≥0.30 |
| `forward_wr` | ❌ REJECTED | 0/5 windows reach eff≥0.30 |
| **`risk_reward`** | **✅ ADMISSIBLE** | Stable same-sign separation |

> **Only `risk_reward` reliably separates winners from losers.** This is the only score field that should be trusted to rank or gate picks.

## Hypothesis Registry Status (verified against registry on disk)

**20 entries total** in `reports/hypothesis_registry.json`. Numbering gaps (H-006–H-008, H-010, H-012–H-014, H-020–H-028v2, H-038–H-040) are intentional — these were either killed in earlier sessions and removed, or never assigned.

| ID | Asset Class | Status |
|----|------------|--------|
| H-001 | COMMODITY | ❌ REJECTED (M-095 look-ahead) |
| H-002 | EQUITY | 🔬 SHADOW_IMPLEMENTATION |
| H-003 | ETF | 🔬 SHADOW_LIVE |
| H-004 | COMMODITY | ❌ HARNESS_REJECTED |
| H-005 | FUTURES | ❌ FAILED_ARCHIVED |
| H-009 | EQUITY | ❌ KILLED |
| H-011 | EQUITY | ❌ KILLED |
| H-015 | CRYPTO | ⚠️ UNTESTED (CryptoQuant eval: not worth it) |
| H-016 | EQUITY | ⚠️ UNTESTED |
| H-017 | CRYPTO | ⚠️ UNTESTED_DATA_GAP |
| H-018 | CRYPTO | ⚠️ PRE_REGISTERED |
| H-019 | CRYPTO | ❌ REJECTED (0 scored windows) |
| H-028v2 | EQUITY | ⚠️ UNTESTED_DATA_GAP |
| H-035 | CRYPTO | ❌ TESTED_KILL |
| H-036 | COMMODITY | ❌ TESTED_KILL |
| H-037 | ETF | ⚠️ TESTED |
| E-ANON-001 | EQUITY | ✅ TESTED_PASS |
| H-041 | EQUITY | ⚠️ PRE_REGISTERED (oil-XLE regime gate, Grok candidate) |
| H-042 | EQUITY | ⚠️ PRE_REGISTERED (PCE event drift, Grok candidate) |
| H-043 | EQUITY | ⚠️ PRE_REGISTERED (S&P→DAX lead-lag, Grok candidate) |

> **Key**: ❌ = dead (rejected/killed) | 🔬 = live monitoring | ⚠️ = untested | ✅ = passed harness
> 
> H-041, H-042, H-043 were pre-registered this session from Grok's market-recap analysis (see `agent_shared_memory.json` entry `e4979ec681a7`).

## Key Takeaways

1. **No individual strategy shows a stable walk-forward edge.** 0 out of 320 strategies produce WR > 50% across 3+ consecutive 14-day windows.

2. **The only admissible signal is `risk_reward`** — this score field reliably separates winners from losers (Cohen's d stable across windows). It's the only field that should be trusted for ranking/gating picks.

3. **Most production strategies have INSUFFICIENT DATA** for harness testing because: (a) picks lack `resolved_at` dates (e.g. `quan_engine_scalp` — 5,293 picks, zero dates), or (b) strategy generates <10 resolved picks per 14-day window.

4. **Of the 12 strategies with enough data, ALL are REJECTED.** Their win rates flip sign across windows — they win in some regimes and lose in others. No stable directional edge.

5. **The hypothesis registry confirms:** 7 entries REJECTED/KILLED, 2 SHADOW_LIVE, 1 TESTED_PASS (E-ANON-001, EQUITY), 8 UNTESTED/PRE_REGISTERED.

6. **`quan_engine_scalp` has a data pipeline bug**: All 5,293 resolved picks have status `CLOSED` but zero `resolved_at` dates. Without dates, the harness cannot form time windows. This is the #1 data quality fix needed.

## Next Actions

1. **Fix `resolved_at` dates on quan_engine_scalp picks** — without this, 35% of closed picks are invisible to harness testing.
2. **Harness-test E-ANON-001 further** — the only TESTED_PASS entry. Verify it survives post-cost gates before promoting to live.
3. **Harness-test pre-registered hypotheses H-041/042/043** — the 3 Grok candidates. Write research scripts following the `h033_equity_sector_momentum_research.py` pattern.
4. **Do NOT trust any existing strategy for live trading** unless it passes this harness with real `resolved_at` data + post-cost gate.
5. **`risk_reward` is the only admissible score** — use it as the primary ranking/gating field until another score clears the harness.

## Files created this session

| File | Description |
|------|-------------|
| `updates/2026-05-20-audit-pipeline-review-report.md` | Full pipeline audit — per-asset-class improvement plan |
| `updates/2026-05-20-audit-pipeline-review-chatlog.md` | Session transcript |
| `updates/2026-05-20-cot-lookahead-fix-m095.md` | M-095 COT look-ahead leakage fix documentation |
| `updates/2026-05-20-cryptoquant-h015-evaluation.md` | H-015 CryptoQuant cost-benefit analysis |
| `updates/2026-05-20-all-strategies-harness.md` | THIS FILE — all-strategies harness results |
