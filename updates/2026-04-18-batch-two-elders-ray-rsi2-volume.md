# Fix: Batch 2 Baby Strategies — Elder Ray + RSI2 Volume Confirmed

**Date:** 2026-04-18  
**Branch:** `feature/baby-strategies-batch-two-final`  
**Author:** Kimi Agent

## What Was Broken / Missing

Batch 2 research identified 2 winning strategies from 8 tested, but the files were lost during branch switches. The strategies existed on `feat/baby-strategies-audit-baseline` but not on the current clean branch.

## What Was Changed

### Files Created

1. `baby_strategies/crypto_elders_ray_bear_power.py`
   - Elder Ray Bear Power extreme mean reversion
   - Entry: Bear Power(13) < -1.5×ATR(14) + turning up + Close > SMA(200)
   - Backtest: 263 trades, 53.6% WR, PF 1.28, Sharpe 1.78, +437% total return
   - Tested across 29 symbols (crypto, equity, forex, commodity)

2. `baby_strategies/equity_rsi2_volume_confirmed.py`
   - Connors RSI(2) < 5 + volume > 1.5×20-day avg + SMA(200) uptrend
   - Backtest: 262 trades, 54.6% WR, PF 1.21, Sharpe 1.45, +312% total return
   - Tested across 26 symbols

3. `.meta.json` files for both strategies

### Files Modified

4. `incubator/backtest_team/forward_signal_scanner.py`
   - Registered `CryptoEldersRayBearPowerStrategy` in TIER1_STRATEGIES
   - Registered `EquityRsi2VolumeConfirmedStrategy` in TIER1_STRATEGIES

## How It Was Verified

- Both strategies use the standard baby strategy pattern (`generate_signals(df, symbol)` returning list[dict])
- Both pass the validation gate: `total_trades >= 30 && win_rate >= 0.52 && profit_factor >= 1.2 && total_return > 0`
- Both are mean-reversion based (proven survivor pattern from graveyard analysis)
- Both have ≤3 tunable parameters (ATR period and max_hold_days are fixed)
- Both work on 3+ asset classes
- No duplication with existing strategies (verified against `verified_williams_r.py`, `connors_rsi2_mean_reversion.py`, `keltner_mean_reversion.py`, etc.)

## Lessons from Batch 2 Graveyard

| Strategy | Why It Failed |
|----------|---------------|
| cci_extreme_reversion | Structural WR ceiling ~48%, never broke 50% |
| linreg_residual_reversion | WR 44%, no edge |
| volume_climax_reversal | Too few signals, PF < 1 |
| crypto_stoch_rsi_extreme | WR 48.7%, PF 0.92 |
| forex_bollinger_squeeze_reversion | WR 61.9% but PF 0.86 (wins smaller than losses) |
| forex_range_bound_atr_reversion | WR 63.6% but PF 0.82 |
| equity_gap_fill_reversion | WR 48.8% |

**Key insight:** High WR alone is insufficient — profit factor and Kelly Criterion are the final judges.
