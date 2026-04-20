# Audit Data Quality Investigation & Emergency Fixes

**Date:** 2026-04-20  
**Branch:** `fix/audit-data-quality-gates`  
**Severity:** HIGH — forward-test performance is catastrophic across all asset classes

---

## Executive Summary

A systematic audit of the findtorontoevents.ca/audit dashboard revealed **severe data quality and scoring flaws** that explain the catastrophic forward-test performance:

- **30.4% win rate** on 546 closed trades (-$8,105 net P&L)
- **High-conviction portfolio: 27.6% WR, -1.43% avg** (the "strictest" preset is among the worst)
- **12 active picks have score <= 0** yet are still visible on the dashboard
- **Duplicate symbols** (5x ETHUSDT, 3x BTCUSDT, 3x DOGEUSDT) creating over-concentration
- **Score safety-net artificially inflates bad scores** from 0 to 20-40
- **Backend fallback bypasses ALL gates** if `quality_gates.py` import fails
- **Score breakdown text uses wrong weights**, misleading users

---

## 1. Data Quality Audit

### 1.1 Blank / Invalid Fields (Active Picks)

| Issue | Count | Impact |
|-------|-------|--------|
| Score <= 0 | 12 / 44 | Picks with no/negative score are treated as valid |
| Duplicate symbols | 18 / 44 | Over-concentration, capital fragmentation |
| Score = `None` on closed trades | ~28 score_leaders | Makes backtesting and leaderboard analysis impossible |

**Duplicate symbol breakdown:**
- ETHUSDT: 5 active picks (scores: 100, 41, 5, 0, 0)
- BTCUSDT: 3 active picks (scores: 100, 0, 0)
- DOGEUSDT: 3 active picks (scores: 51, 0, 0)
- BNBUSDT: 2 active picks (scores: 59, 0)
- SOLUSDT: 2 active picks (scores: 37, 0)
- XRPUSDT: 2 active picks (scores: 100, 0)

### 1.2 Forward-Test Performance by Asset Class

| Asset Class | Total Closed | Win Rate | Avg PnL | Trend (Last 10) | Trend (Last 20) |
|-------------|-------------|----------|---------|-----------------|-----------------|
| CRYPTO | 508 | 31.5% | -0.90% | 20.0% WR, -2.08% | 35.0% WR, -0.40% |
| EQUITY | 21 | 14.3% | -1.40% | 30.0% WR, -0.44% | 15.0% WR, -1.38% |
| FOREX | 17 | 17.6% | -0.16% | 20.0% WR, -0.15% | 17.6% WR, -0.16% |
| COMMODITY | 0 | — | — | — | — |

**Key finding:** Every asset class is losing money. The "high-conviction" portfolio (meant to be the best) has **27.6% WR and -1.43% avg**.

### 1.3 Worst Performing Portfolios

| Portfolio | Trades | WR | Avg PnL | Root Cause |
|-----------|--------|----|---------|------------|
| rr_kings | 17 | 29.4% | **-4.75%** | Insane R:R values (98x, 10x) — all hit SL |
| htf_trend_follow | 13 | 15.4% | -2.81% | Directional bias against regime |
| deep_drawdown_dca | 6 | 33.3% | -2.74% | Catches falling knives |
| basis_carry_only | 10 | 20.0% | -2.09% | Funding rate flip risk |
| prop_aggressive | 26 | 15.4% | -1.73% | Over-leveraged in chop |
| high_conviction | 29 | 27.6% | -1.43% | Forward WR estimates are over-optimistic |
| multi_asset_diversified | 11 | **0.0%** | -1.20% | No verified edge on any leg |
| sentiment_divergence | 3 | **0.0%** | -1.20% | Sentiment signals are contrarian traps |

### 1.4 Exit Analysis

| Exit Reason | Count | % |
|-------------|-------|---|
| SL (Stop Loss) | 412 | **75.5%** |
| TP (Take Profit) | 108 | 19.8% |
| TIME_EXIT | 18 | 3.3% |
| MAX_HOLD | 8 | 1.5% |

**Interpretation:** 3 out of 4 trades hit stop loss. This suggests either:
1. Stop losses are too tight for the volatility regime
2. Entry timing is systematically late (buying highs, selling lows)
3. Directional bias is wrong ~70% of the time

---

## 2. Root Cause Analysis

### 2.1 Score <= 0 Picks Are Allowed Through (CRITICAL)

**Location:** `audit_trail/quality_gates.py:3948`

```python
# OLD CODE
if raw_active_score > 0 and raw_active_score < _raw_floor:
    return False
```

This explicitly **skipped** the floor check for score=0 picks, treating them as "unscored" rather than "failed". A score of 0 is a **valid, computed score** from `_apply_score_penalties()` when a pick has no confidence, no forward track record, and no consensus. It should be rejected.

**Fix:** Changed to reject `raw_active_score <= 0` before checking the floor.

### 2.2 Backend Fallback Bypasses All Gates (CRITICAL)

**Location:** `audit_trail/dashboard_generator.py:73-74`

```python
def passes_active_gate(p):
    return True
```

If `quality_gates.py` fails to import (circular dependency, missing module, path issue), **every single pick passes through unfiltered**. This is a catastrophic fail-open design.

**Fix:** Replaced with a safe fallback that enforces minimum validation: valid symbol, valid entry price, score > 0, open status.

### 2.3 Score Safety-Net Masks Data Quality Issues (HIGH)

**Location:** `audit_trail/dashboard_generator.py:13005-13033`

The safety net takes picks with score < 10 and inflates them to 20-40 based on confidence alone. This **hides the fact that 70% of external-source picks have no scoring fields**.

**Fix:**
- Tightened floor from 20-40 to **15-25**
- Only rescues if **confidence >= 0.5**
- **Zero-confidence orphans are dropped**, not masked
- Added `_score_from_safety_net` flag for audit transparency

### 2.4 Duplicate Symbols Not Deduplicated (HIGH)

**Location:** `audit_trail/dashboard_generator.py`

Multiple active picks on the same symbol fragment capital and create conflicting exposure. The existing `_tag_duplicate_picks()` only adds UI labels — it does **not remove** duplicates.

**Fix:** Added deduplication step that keeps only the **highest-scored pick per (symbol, direction)** pair.

### 2.5 Insane R:R Values Not Rejected (MEDIUM)

**Location:** `rr_kings` portfolio shows R:R values of 98x, 10x, 6x. These are mathematically absurd for practical trading.

**Fix:** Added R:R sanity check in `passes_active_gate`: reject if R:R > 20 or < 0.1.

### 2.6 Scoring Breakdown Uses Wrong Weights (MEDIUM)

**Location:** `audit_dashboard/index.html:12549`

The `_buildScoreBreakdown()` text displayed weights that did not match the actual composite formula, and omitted the `timeframe` component entirely.

**Fix:** Synced breakdown weights with actual formula (separate PR `fix/audit-scoring-optimizations`).

---

## 3. Files Modified

| File | Change |
|------|--------|
| `audit_trail/quality_gates.py` | Reject score <= 0; add R:R sanity check (>20 or <0.1) |
| `audit_trail/dashboard_generator.py` | Safe fallback for `passes_active_gate`; tighten safety net; deduplicate symbols; drop zero-confidence orphans |
| `audit_dashboard/index.html` | Frontend filter: reject score <= 0 in default view |

---

## 4. Expected Impact

| Metric | Before | After (Expected) |
|--------|--------|------------------|
| Active picks with score <= 0 | 12 / 44 | **0** |
| Duplicate symbols in active | 18 / 44 | **0** (best pick kept) |
| Safety-net inflated scores | 20-40 | **15-25** (or rejected) |
| R:R > 20 allowed | Yes | **No** |
| Backend fail-open | Yes | **No** (safe fallback) |

---

## 5. Follow-Up Actions Required

1. **Investigate forward WR inflation** — The `strat_fwd_wr` values used for gating appear systematically over-optimistic vs realized WR (30% actual vs 45-55% gate). Run a calibration regression.
2. **Fix missing `score` on closed trades** — 28/28 score_leaders closed trades have `score=None`. This breaks all post-hoc analysis.
3. **Re-evaluate high-conviction preset** — With these fixes, the preset may return <5 picks. This is acceptable if they are actually high-quality.
4. **Add symbol-track-record gating** — `sym_track_wr` exists but is only used for hard-reject at <20%. Consider using it for score weighting.
5. **Forex/equity pipeline audit** — Both asset classes have <20% WR. Consider pausing non-crypto until edge is proven.

---

*Investigation & fixes by Kimi Code CLI*
