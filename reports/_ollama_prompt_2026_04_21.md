# Trading System Performance Diagnosis — 2026-04-21

You are a senior quant. I have real production numbers from a multi-strategy trading system and need your diagnosis + fix methodology. Be specific, cite numbers, rank by likelihood. No hedging, no throat-clearing. Keep the answer under 900 words.

## System snapshot (system-wide unless labeled)

- 3,500 closed trades across 182 strategies, **system-wide WR 31.1%, PF 0.72, total PnL -$1,134** — below breakeven after costs
- 48h window: 638 trades, 39.3% WR, **+$111 P&L** (recent bounce)
- 7d window: 2,216 trades, 26.3% WR, **-$1,232**
- 14d window: 2,518 trades, 26.1% WR, **-$1,169**
- Currently 60 positions open, 166 strategies in system not captured in metrics (tracking gap)

## Worst 3 strategies by volume (kill candidates)

1. `st_fear_greed_contrarian` — 627 trades, **24.6% WR**, -$358.82 (worst volume offender, asset class: CRYPTO)
2. `non_crypto_consensus` — 88 trades, **0% WR**, +$0.01 (dead signal)
3. `cta_commodity_momentum_term` — 46 trades, **8.7% WR**, -$4.29 (COMMODITY)

## Worst symbols by Sharpe

- EURJPY (FX): 7% WR, -$13.72
- HG=F copper (COMMODITY): 14.3% WR
- AVAXUSDT (CRYPTO): 16.4% WR, -$50.49

## Direction flip found (mutation_analysis.py 3-axis output)

- `quan_engine_scalp` (CRYPTO): LONG 4,368 trades @ **28.5% WR** vs SHORT 345 trades @ **50.4% WR** — 22pp spread
- `quan_engine_swing`: LONG 104 @ 26% vs SHORT 5 @ 60% — 34pp spread
- `rapid_fire` symbol variance: ENJUSDT 100% WR, UUSDT 0%, ESPUSDT 0%

## The calibration paradox

**System-wide, confidence ≠ edge**: 3 "super signals" at confidence 0.99 (OPUSDT, LINKUSDT, DOGEUSDT) all point to symbols with **17-23% historical WR**. The dashboard's top-conviction tier is pointing at the losing-est symbols.

**But yesterday+today (small sample n=43)**: HIGH-CONVICTION filter picks are WR 75%, PF 4.50 vs full-set WR 44%, PF 0.71 — **+0.70pp per pick edge**. So the HC gate works on fresh signals, but the confidence field upstream is polluted by something.

## Direction bias (per internal memory note)

7 sources are **99-100% LONG-only** by construction (luxalgo, dna_winner variants, ml_enhanced_* single-symbol, etc.). On a red BTC 4h regime they bleed systematically. On 2026-04-17/18, LuxAlgo actually emitted SHORT signals on LINK/XRP/SUI that won +2-3.7%, but the paper account took opposing LONGs 10-14 hours later from `claude_gainer_st/st_atr_vol_breakout` (fw_wr=37.7, score<50 — shouldn't have filled). Portfolio had an active `DAILY_LOSS CRITICAL, action=HALT` alert and execution proceeded anyway.

## HyroTrader prop-firm simulation (458 trades, 30d, CRYPTO-only)

- Phase 1 passes at 0.25-0.5% risk cleanly, but **holding through window at ≥0.5% blows up by April 17** (-7.62% daily drawdown, 14-loss cluster)
- **51.7% of loss trades overshoot SL by >1.5R** — stop discipline is broken upstream (gap risk or ignored stops)
- Worst single symbol: TRXUSDT -$1,200 across window
- LONG WR 49.3% / SHORT WR 48.9% — direction is not the issue here; risk-per-trade + SL enforcement are

## Pattern observations

- COMMODITY asset class: 0/4 WR yesterday+today (every resolved commodity trade lost)
- CRYPTO: 43% of volume, dragging PnL (WR 44.8%, -$3.95 recent)
- EQUITY: bright spot (67% WR, +$2.42 resolved this cycle)
- `multi_asset_copytrader` is 29 of 78 picks today — 37% concentration in one source

## Questions

Answer each numbered question with a concrete diagnosis. No generic advice.

1. **Root cause ranking**: Given 3,500 trades at 31.1% WR / PF 0.72, what are the top 3 causes this system is net-negative? Rank by likelihood and explain the forensic signature that points to each.

2. **Kill order + replacement**: Of the 3 worst strategies above, which kill first and what's the replacement methodology? Specifically for `st_fear_greed_contrarian` (627 trades, 24.6% WR) — is this demote-to-SHORT-only, kill entirely, or a symbol-allowlist problem?

3. **Confidence calibration**: The confidence field is simultaneously (a) anti-correlated with WR at the top tier across the full history (0.99 conf → 17-23% WR symbols) and (b) correctly predictive on fresh picks (HC WR 75%). What's happening? What's the forensic fix?

4. **Regime gating**: On red BTC 4h, 7 LONG-only sources bleed. Propose a concrete regime-gated allocation: which sources get 0% weight, which stay, what's the trigger signal, and how do you size the switch without thrashing?

5. **Recovery plan**: Given $1,134 in realized losses and a 31.1% system-wide WR, should we rebuild from scratch or apply surgical fixes? Give a 30-60-90 day recovery plan with measurable milestones. If you recommend rebuild, name the 3 strategy families you'd start with.

## Output format

For each question, respond as:

```
### Q{N} — {one-line takeaway}
{diagnosis in 2-4 sentences, citing the numbers above}
{prescriptive action: what specifically to do, with numeric thresholds}
```

End with a final section `### Top 3 most urgent fixes (this week)` listing the actions by expected WR lift and implementation difficulty.
