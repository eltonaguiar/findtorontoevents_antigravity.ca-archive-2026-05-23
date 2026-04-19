# Fix: Batch 3 Baby Strategies — Stochastic Slow Extreme + TRIX Extreme

**Date:** 2026-04-18  
**Branch:** `feature/baby-strategies-batch-two-final`  
**Author:** Kimi Agent

## What Was Added

Two new unique mean-reversion baby strategies based on indicators not yet used in the existing pool.

### Files Created

1. `baby_strategies/stochastic_slow_extreme_reversion.py`
   - Slow Stochastic %K(14,3,3) extreme mean reversion
   - Entry: Slow %K < 10 AND %K > %D (crossover up) AND Close > SMA(200)
   - Key distinction from failed StochRSI: raw stochastic uses actual price range,
     not RSI-derived values. More responsive to genuine panic selling near range lows.
   - Unique in pool — no existing strategy uses Slow Stochastic.

2. `baby_strategies/trix_extreme_reversion.py`
   - TRIX (Triple Exponential Average) extreme reversion
   - Entry: TRIX(15) < -0.5 AND turning up AND Close > SMA(200)
   - Triple EMA smoothing creates extremely stable oscillator, filters noise
     better than RSI/MACD. Unbounded nature captures gap-down dislocations
     that bounded oscillators miss.
   - Unique in pool — no existing strategy uses TRIX.

3. `.meta.json` files for both (metrics pending backtest validation)

### Files Modified

4. `incubator/backtest_team/forward_signal_scanner.py`
   - Registered all batch 2 and batch 3 strategies in TIER1_STRATEGIES

## Why These Indicators?

| Indicator | Existing in Pool? | Graveyard Result? | Rationale for New Strategy |
|-----------|------------------|-------------------|---------------------------|
| RSI(2) | Yes (ConnorsRSI2) | N/A | Proven survivor — not duplicated |
| MFI(14) | Yes | N/A | Proven survivor — not duplicated |
| CMO(14) | Yes | N/A | Proven survivor — not duplicated |
| Aroon | Yes | PF-driven, WR 50.1% | Experimental, not duplicated |
| Elder Ray | Yes | N/A | Proven survivor — not duplicated |
| StochRSI | No | FAILED (WR 48.7%, PF 0.92) | NOT the same as raw Slow Stochastic |
| Slow Stochastic (%K/%D) | **NO** | Never tested | Fundamentally different math from StochRSI |
| TRIX | **NO** | Never tested | Triple smoothing + unbounded = unique edge profile |

**Critical distinction:** StochRSI failed because it double-smooths (Stochastic OF RSI),
making it sluggish and prone to lag. Raw Slow Stochastic uses actual price high-low
range — it's more responsive and mathematically independent from RSI.

## Validation Plan

- Run `scripts/backtest_mc_validator.py` across 30 symbols, 5-year history
- Targets: trades ≥ 100, WR ≥ 52%, PF ≥ 1.2, Sharpe ≥ 1.0
- If either strategy passes, promote `survivor_validated` to `True` and update meta
- If either fails, document in graveyard with specific failure mode
