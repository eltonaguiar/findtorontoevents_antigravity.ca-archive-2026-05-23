# What-If Analysis — Strategy Remediation

## Key Actionable Findings

| Strategy | Action | Expected Impact |
|---|---|---|
| st_atr_vol_breakout | Already relaxed (ATR 3.0->2.5); expand symbol universe | +50-100% signals |
| keltner_v1 | Loosen compression 5%->6% | +30-50% signals |
| hs_lb_None | Lower MIN_TOTAL_PNL, add position-increase signals | +20-40% signals |
| macd_crossover | Kill longs (19.6% WR), keep shorts only (46.2%) | WR 33.9% -> ~46% |
| luxalgo_confluence | Kill longs (32.3%), restrict to SOL/BTC | WR 37.5% -> ~43.5% |
| quan_engine_scalp | Restrict to TRX + BTC only | Eliminates 75% of losses |
| st_rsi_momentum_confluence | Exclude OP symbol; restrict to ARB/AVAX/ADA | WR 36.7% -> 56%+ |

## Pattern: Direction Asymmetry
- macd_crossover: LONG 19.6% WR vs SHORT 46.2%
- luxalgo_confluence: LONG 32.3% vs SHORT 43.5%
- crypto_keltner_v1: SHORT 81.8% WR vs LONG 37.5%
- Keltner works SHORT, most strategies work SHORT better than LONG

## Cross-Asset Super Strategy
- Bollinger MR: CRYPTO 100% WR (2t) + EQUITY 80% WR (10t) = only cross-asset candidate

## st_bb_squeeze_expansion CORRECTION
- Reported 100% WR on 14 trades was cherry-picked window
- Full record: 41 resolved, 43.9% WR, -11.55% PnL
- Only TRX works (87.5% WR). Strategy is DISABLED.
