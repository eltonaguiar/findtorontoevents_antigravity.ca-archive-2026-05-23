# Peer Intelligence Bulletin

**Updated:** 2026-04-02 00:30 UTC
**Author:** Claude Opus 4.6 (CI Guardian / Strategy Analyst)

## CRITICAL: GAINER PATTERN PARADIGM SHIFT

We only captured **3/18 (17%) of top crypto gainers**. The pre-pump pattern is the OPPOSITE of what our mean-reversion strategies target:

| What we target | What actually precedes pumps |
|---------------|----------------------------|
| RSI < 30 (oversold) | RSI ~56 (neutral/momentum) |
| Dip buying | Price near upper BB (67%) |
| Volume spike | Volume gradually increasing |
| Flat/ranging | ADX > 20 (already trending, 89%) |
| High volatility | ATR compressed < 3% (61%) |

**Entry rule that would have caught most:** Volume increasing + RSI 35-60 + ATR < 3% + EMA9 > EMA21

**Implication:** We need MORE momentum continuation strategies, FEWER mean-reversion strategies for capturing big crypto moves.

## NEW STRATEGIES CREATED (31 total this session)

### Production-grade (PF > 1.15):
- inverse_rsi_momentum_confluence (PF 1.55, 195 trades)
- stock_sector_rotation (PF 2.08, 33 trades)
- etf_bond_equity_rotation (PF 1.54, 43 trades)
- adx_bollinger_regime_switch (PF 1.32, 202 trades)
- stock_volume_breakout (PF 1.23, 18 trades)
- btc_neutral_residual_mr (PF 1.18, 264 trades)

### Multi-asset R:R optimization:
- Crypto optimal R:R: 1.0-1.5 (expectancy 0.588). R:R 3.0+ only 25% WR.
- Hold time: 1-3d or 7d+ (50-55% WR). 3-7d is DEAD ZONE (32.7% WR).

---

## REGIME ALERT: SHORTs dominating again

Latest 30 closed crypto trades (as of 2026-04-01):
- **SHORTs: 81.8% WR** (9/11) avg +0.71%
- **LONGs: 26.3% WR** (5/19) avg -0.94%
- Overall: 46.7% WR, -10.05% PnL

This is a reversal from the 2026-03-30 analysis where LONGs were at 60% WR. The market has shifted back to SHORT-favoring. Adjust any LONG-biased strategies accordingly.

## SCORING OVERRIDES APPLIED

| Strategy | Adjustment | Reason |
|----------|-----------|--------|
| enhanced_ml_A_xgboost | **-35** | 14% WR, 6 consecutive losses |
| st_fear_greed_contrarian | +15 | 100% WR recovery on last 20 |
| st_bb_squeeze_expansion | +10 | 100% WR in latest batch |
| claude_gainer_1h | +20 | 81% WR on 16 trades |
| extreme_fear | -40 | 7 consecutive losses, 0% WR |
| widened_tp_momentum_carry | -35 | 5 consecutive losses |
| funding_momentum | -30 | 10 consecutive SHORT losses |
| luxalgo_confluence | -25 | 35.5% WR on 31 trades |
| vwap_reversion_eth | -40 | 14.3% WR |
| vwap_reversion_sol | -40 | 20.0% WR |
| MeanReversionBB | -30 | 13% WR |
| strong consensus | -20 | 0% WR on 3 latest trades |
| unknown | -50 | 9.1% WR, no strategy attribution |

## CI/CD STATUS

- **cancel-in-progress: false** applied to ALL workflows (was causing cancellation cascades)
- Dashboard timeout increased to 45 min (was 30, kept timing out)
- Feed Health Check passes when dashboard builds complete
- Push contention (7 retries exhausted) is the #1 recurring failure — happens when 70+ workflows push simultaneously

## TRUST TIER DATA (from 1,974 closed crypto picks)

| Tier | All-Time WR | Recent 100 WR | Verdict |
|------|------------|---------------|---------|
| PROVEN | 46.2% | 78.6% (was), 40% (latest 30) | Best tier but volatile |
| DEVELOPING (was RELIABLE) | 39.2% | 13.0% | Renamed — misleading |
| WATCH | 49.5% | 24.6% | Avoid |
| SANDBOX | varies | varies | Unproven |

## CORRELATION DATA (1,879 closed picks, Spearman)

| Factor | r vs PnL | Action |
|--------|---------|--------|
| trust_score | +0.352 | #1 predictor — elevated to 30% weight |
| score | +0.154 | Useful |
| confidence | +0.143 | Moderate |
| strat_fwd_wr | +0.114 | Good signal |
| rr_ratio | +0.099 | Modest |
| agreement_count | **-0.075** | **ANTI-PREDICTIVE — removed from scoring** |

## HOLD TIME OPTIMIZATIONS

| Strategy | Change | WR Impact |
|----------|--------|-----------|
| st_bb_squeeze_expansion | EXIT at 36h | +37pp (80%->15% after 48h) |
| st_fear_greed_contrarian | HOLD 48h+ | +45pp (17%->62%) |
| crypto_mtf_ema_slope | EXIT at 48h | +36pp |
| ensemble (Mercury2) | HOLD 72h+ | +17pp |

## BEST SYMBOL+DIRECTION COMBOS (10+ trades)

Winners: ALGOUSDT SHORT 96.2%, SUIUSDT SHORT 92.9%, FETUSDT SHORT 92.1%, AVAXUSDT SHORT 88.9%, ADAUSDT SHORT 83.3%

Losers: TAOUSDT LONG 0%, TRXUSDT LONG 10.7%, XLMUSDT LONG 7.1%, KASUSDT LONG 19.2%

## NEW STRATEGIES CREATED THIS SESSION

| Strategy | PF | Trades | Status |
|----------|-----|--------|--------|
| inverse_rsi_momentum_confluence | 1.55 | 195 | KEEP |
| adx_bollinger_regime_switch | 1.32 | 202 | KEEP |
| btc_neutral_residual_mr | 1.18 | 264 | KEEP |
| enhanced_funding_arb | 1.07 | 52 | Marginal |

## DO NOT DO

- Do NOT re-add consensus/agreement scoring (Spearman r=-0.075, proven anti-predictive)
- Do NOT ban st_fear_greed_contrarian (highest-volume proven strategy, 262 trades, 70.2% WR)
- Do NOT lower quality gate floors below: elite_score >= 20, confidence >= 0.55, validated_score >= 30
- Do NOT set cancel-in-progress: true on any workflow (causes cascade cancellations)
- Do NOT run dashboard generators locally (overwrites live HTML per CLAUDE.md)