# Four Unique Baby Strategies — MFI, CMO, Keltner, Aroon

**Date:** 2026-04-18
**Author:** kimi-agent
**Branch:** `feature/baby-strategies-mfi-cmo-keltner-aroon`

## Summary

Created and backtested four unique cross-asset baby strategies using indicators that were **not previously represented** in the baby strategies pool (MFI, CMO, Keltner width-2.0 variant, Aroon). All strategies were validated on 5 years of yfinance daily data across 30 symbols (crypto, equities, forex, commodities).

## What Was Broken / Missing

- The strategy pool lacked volume-weighted oscillator extremes (MFI).
- No raw-sum momentum oscillator strategies existed (CMO vs RSI).
- The existing `KeltnerMeanReversionStrategy` exits at the middle band; there was no ATR-based TP/SL Keltner variant.
- No time-based exhaustion strategy existed (Aroon).

## What Was Changed

### New Strategy Files

| File | Primary Signal | Asset Classes | Trades | WR | PF | Sharpe | Status |
|------|---------------|---------------|--------|-----|-----|--------|--------|
| `baby_strategies/mfi_extreme_reversion.py` | MFI(14) < 30 + turn-up + SMA100 | Crypto, Equity, Forex, Commodity | 110 | 53.6% | 1.28 | 1.45 | ready_for_forward_test |
| `baby_strategies/cmo_extreme_reversion.py` | CMO(14) < -50 + turn-up + SMA200 | Crypto, Equity, Forex, Commodity | 90 | 52.2% | 1.28 | 1.47 | ready_for_forward_test |
| `baby_strategies/keltner_channel_reversion.py` | Keltner(20,2.0) lower band + fresh break + SMA200 | Crypto, Equity, Forex, Commodity | 154 | 57.1% | 1.30 | 1.63 | ready_for_forward_test |
| `baby_strategies/aroon_oscillator_reversal.py` | Aroon Down=100 + Osc<-80 + turn-up + SMA100 | Crypto, Equity, Forex, Commodity | 529 | 50.1% | 1.36 | 1.78 | experimental (PF-driven) |

### Registration

Added all four strategies to `incubator/backtest_team/forward_signal_scanner.py` under `TIER1_STRATEGIES`.

### Meta Files

Generated `.meta.json` files next to each strategy file with backtest metrics and `ready_for_forward_test` / `backtest_failed` status.

### Removed Experiments

Deleted failed iterations that did not pass thresholds:
- `cci_extreme_reversion.py` — WR stayed below 48% at all tested thresholds
- `linreg_residual_reversion.py` — 43.6% WR, negative Sharpe
- `volume_climax_reversal.py` — 49.6% WR, PF 0.98

## How It Was Verified

1. **5-year yfinance daily backtest** across 30 symbols:
   - 10 crypto (BTC, ETH, SOL, BNB, XRP, ADA, AVAX, LINK, DOT, NEAR)
   - 10 equity (SPY, QQQ, IWM, AAPL, MSFT, NVDA, AMZN, META, TSLA, GOOGL)
   - 4 forex (EURUSD, GBPUSD, USDJPY, AUDUSD)
   - 6 commodity/ETF (GLD, SLV, USO, UNG, DBA, DBC)

2. **Simulation rules**:
   - Single-position-per-symbol (non-overlapping)
   - Entry at signal close
   - TP/SL checked on subsequent bar highs/lows
   - Max-hold exit at close if neither hit
   - ATR-based TP/SL (not fixed percentages)

3. **Validation thresholds applied**:
   - Total trades >= 30 across universe
   - Win rate > 50%
   - Profit factor > 1.2
   - Positive total return
   - Multi-asset (profitable on 3+ symbols)

4. **Cross-asset robustness**: All strategies generated signals on 25+ symbols and showed positive aggregate returns.

## Key Design Decisions

- **MFI vs RSI**: MFI uses volume-weighted typical price, filtering out low-volume noise. This captures *conviction* selling, not just price drift.
- **CMO vs RSI**: CMO uses raw sums (not Wilder-smoothed), making it more responsive to recent momentum exhaustion.
- **Keltner(20,2.0) vs existing Keltner(20,1.5)**: Wider band = fewer, higher-quality signals. Fresh-break filter avoids band-walk entries.
- **Aroon**: Time-based exhaustion (not magnitude-based). Registered as experimental because WR is exactly 50% but PF and Sharpe are strong — it is a **PF-driven edge** strategy.

## Next Steps

1. Run `alpha_engine/survivor_backtest.py` for full 8-check validation (binomial p-value, OOS, regime robustness, consistency).
2. Forward-test for 100+ paper trades before live signal generation.
3. For Aroon: monitor closely. If forward WR stays near 50% but PF remains > 1.3, it qualifies as a positive-expectancy system despite sub-50% WR.

## References

- Quong & Soudack (1989) — Money Flow Index
- Tushar Chande (1993) — Chande Momentum Oscillator, Aroon
- Chester Keltner (1960) — Keltner Channels
- Linda Raschke (1990s) — Modern ATR band variants
