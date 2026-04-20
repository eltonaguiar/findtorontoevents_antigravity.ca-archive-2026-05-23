# Audit Dashboard Scoring Fixes & Optimizations

**Date:** 2026-04-20  
**Branch:** `fix/audit-scoring-optimizations`  
**Files Modified:**
- `audit_dashboard/ml_pick_scorer.py`
- `audit_dashboard/index.html`
- `audit_dashboard/claudes_test.html`

---

## 1. Bug: Non-Deterministic ML Scoring (`ml_pick_scorer.py`)

### Problem
`simulate_hindsight_win_prob()` and `simulate_skyrocket_potential()` used `np.random.randn()` to inject noise into ML-derived scores. This caused:
- **Non-reproducible scores** on every run
- **Invalid backtests** — same pick would receive different scores across runs
- **Broken CI/CD** — dashboard payload diffed on every generation

### Fix
Replaced `np.random.randn()` with deterministic hash-based jitter:
- Jitter is derived from `hash(symbol + strategy)` and `hash(symbol + direction)`
- Range tightened to ±0.05 and ±0.025 respectively (was ±0.1 / ±0.05)
- Scores are now 100% reproducible for identical inputs

### Verification
Run `python audit_dashboard/ml_pick_scorer.py` twice on the same input — enhanced scores must be identical.

---

## 2. Bug: Scoring Breakdown Misleading Users (`index.html`)

### Problem
`_buildScoreBreakdown()` displayed weights that did **not match** the actual composite score calculation:

| Component | Actual Weight | Breakdown Text |
|-----------|--------------|----------------|
| Strategy | 15% | 20% |
| Forward | 10% | 20% |
| Consensus | 20% | 15% |
| Live PnL | 20% | 15% |
| Timeframe | 5% | **missing entirely** |

This misled users trying to understand why a pick scored high or low.

### Fix
Synced `_buildScoreBreakdown()` weights and text to match the real formula. Added the missing `timeframe` component (5%) to the breakdown output.

---

## 3. Optimization: Freshness Underweighted (`index.html`)

### Problem
Freshness was weighted at **10%** in the composite score. Per `best_picks_scoring_issue.md`, this caused:
- Older proven picks (high strategy perf, decayed freshness) to outrank fresh picks
- Users missing time-sensitive opportunities from newer strategies
- Stale picks bubbling to the top of "Best Picks"

### Fix
- **Freshness weight: 10% → 15%**
- **Live PnL weight: 20% → 15%** (compensates, avoiding over-reliance on noisy current PnL)
- All other weights unchanged
- Updated comment block from `v98.1` to `v99.1`

### Rationale
Live PnL has r=0.62 correlation with outcome, but it is noisy in the first few hours. Freshness captures signal decay which is more reliable early in a pick's life. The 5-point shift rewards timely signals without sacrificing track-record importance.

---

## 4. Bug: Missing Exit Price Rendering (`claudes_test.html`)

### Problem
Closed trades with missing or stale `exit_price` rendered as `$0.00` because `fmt(p.exit_price||0, 2)` coerced null/undefined to `0`.

This made closed trades appear to exit at exactly $0.00, destroying trust in PnL reporting.

### Fix
- Added `fmtPrice(n)` helper: returns formatted price if `n > 0`, otherwise returns em-dash (`—`)
- Updated exit price table cell to use `fmtPrice(p.exit_price)`

### Verification
Open `audit_dashboard/claudes_test.html` in a browser; closed trades with missing exit prices should show `—` instead of `$0.00`.

---

## Testing Checklist

- [ ] `ml_pick_scorer.py` produces identical scores across multiple runs
- [ ] Dashboard score breakdown tooltip matches actual weights
- [ ] Best Picks preset surfaces fresher signals (≤4h) higher than before
- [ ] `claudes_test.html` handles missing exit prices gracefully

---

*Prepared by Kimi Code CLI*
