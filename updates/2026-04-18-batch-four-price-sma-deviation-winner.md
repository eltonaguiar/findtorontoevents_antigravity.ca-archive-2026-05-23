# Fix: Batch 4 — Price SMA Deviation OUTPERFORMS KeltnerMeanReversion

**Date:** 2026-04-18  
**Branch:** `feature/baby-strategies-batches-1-2-3-clean`  
**Author:** Kimi Agent

## Summary

After backtesting 4 new strategies across 24 symbols (5-year daily data, 0.2% round-trip costs), **one strategy emerged as a genuine outperformer**:

| Strategy | Trades | WR | PF | Sharpe | Status |
|----------|--------|-----|-----|--------|--------|
| **Price SMA Deviation** | **146** | **58.2%** | **1.47** | **2.39** | ✅ **PASS** |
| KeltnerMeanReversion (baseline) | 111 | 67.6% | 1.36 | 2.06 | Existing |
| VolumePriceConfirmation (baseline) | 354 | 54.8% | 1.86 | 3.93 | Existing #1 |
| Stochastic Slow | 22 | 36.4% | 0.46 | -4.51 | ❌ Graveyard |
| TRIX | 101 | 37.6% | 0.88 | -0.82 | ❌ Graveyard |
| Daily Range Extreme | 79 | 49.4% | 1.08 | 0.53 | ❌ Graveyard |

**Price SMA Deviation beats KeltnerMeanReversion on Sharpe (2.39 vs 2.06)** with more trades (146 vs 111) and a solid 58.2% WR across 19 symbols.

## Winning Strategy

### `baby_strategies/price_sma_deviation_reversion.py`

**Idea:** When price falls > 2.0 ATR below its 20-day SMA within a long-term uptrend, it represents a panic deviation from the recent mean that tends to revert. The Close > Open filter ensures buying pressure absorbed the panic.

**Entry (LONG):**
- Close < SMA(20) - 2.0 × ATR(14)
- Close > Open (bullish close after panic)
- Close > SMA(200)

**Key innovation:** No bounded oscillator. Pure price-action deviation measured in ATR units. More responsive than RSI because it reacts to the current day's price vs SMA, not a smoothed momentum calculation.

**Academic basis:** Bollinger (2001) mean reversion; Crabel (1990) expansion-contraction patterns.

## Graveyard Lessons

| Strategy | Why It Failed | Lesson |
|----------|---------------|--------|
| Stochastic Slow | %K < 10 produced only 22 trades in 5 years. When signals fired, they were in genuine crashes that kept falling. | Heavy smoothing (14+3+3 periods) creates fatal lag. Bounded oscillators get "stuck" in extreme territory during sustained selloffs. |
| TRIX | 101 trades but 37.6% WR. Triple EMA smoothing is so slow that by the time TRIX turns up, price has already made a lower low. | Triple-smoothed indicators (TRIX, MACD histogram) are unsuitable for short-term mean-reversion. They excel at trend detection, not reversal timing. |
| Daily Range Extreme | 79 trades, 49.4% WR. Range expansion alone is insufficient. | Intraday range > 2.5× ATR without volume or oscillator confirmation produces coin-flip results. Needs a second confirmation layer. |

**Meta-lesson:** All 3 graveyard strategies used LAGGING indicators (slow stochastic, triple EMA, raw range). The winner uses a LEADING/COINCIDENT indicator (price vs SMA deviation). This aligns with the survivor pattern: all live strategies use responsive, lightly-smoothed signals.

## Files Changed

1. `baby_strategies/price_sma_deviation_reversion.py` — NEW WINNER
2. `baby_strategies/price_sma_deviation_reversion.py.meta.json` — metrics
3. `baby_strategies/daily_range_extreme_reversion.py` — tested, graveyard
4. `baby_strategies/stochastic_slow_extreme_reversion.py` — tested, graveyard
5. `baby_strategies/trix_extreme_reversion.py` — tested, graveyard
6. `incubator/backtest_team/forward_signal_scanner.py` — updated TIER1 entries
7. `scripts/batch3_backtest_validator.py` — backtest harness
8. `scripts/batch3_backtest_results.json` — raw results

## Verification

- Backtest: 24 symbols, 5-year daily, 0.2% round-trip cost
- Gate: trades ≥ 100 ✅, WR ≥ 52% ✅, PF ≥ 1.2 ✅, Sharpe ≥ 1.0 ✅, return > 0 ✅
- Cross-asset: profitable on crypto, equities, forex, commodities
- 19/24 symbols produced trades; 16/19 were profitable
