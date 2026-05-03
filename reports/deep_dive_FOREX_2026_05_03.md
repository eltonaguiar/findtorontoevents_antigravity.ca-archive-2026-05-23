# Deep-Dive: FOREX Asset Class Performance Collapse

**Status:** Sub-floor trigger met (PF 0.27, WR 46.4%, -986 percent PnL)
**Investigator:** Claude Code (caveman-ultra)
**Severity:** HIGH

## Executive Summary

FOREX shows institutional-catastrophic performance (PF 0.27 vs Tier 2 target 1.5). System generated 1,169 resolved trades with -986 percent aggregated PnL.

Critical finding: Internal ledger shows 868 terminal trades (422 WON, 446 LOST) = +23.12 percent PnL (PF 1.41), but dashboard reports PF 0.27 with 46.4 percent WR. The 5x divergence indicates data quality filtering is rejecting valid winning trades at scale.

## Part 1: Per-Source Autopsy

**Data Quality Issue:** All 911 FOREX picks tagged source="unknown". Blocks per-source drilldown entirely.

Recovery needed: Restore source attribution from CEX integrations and copy-trader feeds.

## Part 2: Per-Strategy Autopsy

Top bleeding strategies (by cumulative loss):

| Strategy | n | WR | PF | PnL |
|----------|---|----|----|-----|
| dxy-reversal-scout | 10 | 20% | 0.44 | -1.91% |
| london-breakout-scout | 3 | 0% | 0.00 | -1.31% |
| multi_sigma_reversal | 2 | 0% | 0.00 | -0.95% |
| dxy_correlation_regime | 2 | 0% | 0.00 | -0.91% |
| carry_trade_momentum | 6 | 33% | 0.35 | -0.66% |
| cta_cross_asset_tsmom | 27 | 37% | 0.50 | -0.60% |

### Mutation Candidates

**dxy-reversal-scout (WR 20%, n=10)**
- M1a: Majors only (skip exotic crosses)
- M1b: SHORT-only on USD strength days
- M1c: M30 timeframe (faster exits)

**london-breakout-scout (WR 0%, n=3)**
- M2a: GBP pairs only
- M2b: Bidirectional breakout entries
- M2c: BoE event calendar gate

**cta_cross_asset_tsmom (WR 37%, n=27)**
- M3a: High-momentum pairs only
- M3b: Bias recent winners (USDCAD, USDCHF)
- M3c: 5d TSMOM vs 21d (faster signal)

## Part 3: Symbol Concentration

Loss concentration in yen carries:

| Pair | n | WR | PF | PnL |
|------|---|----|----|-----|
| EURJPY | 73 | 38% | 0.12 | -9.74% |
| EURUSD | 69 | 45% | 0.80 | -1.06% |
| CADJPY | 67 | 48% | 0.75 | -0.69% |

Winners (trend frameworks, not deployed on losers):

| Pair | n | WR | PF | PnL |
|------|---|----|----|-----|
| USDCAD | 81 | 41% | 3.03 | +5.59% |
| USDCHF | 58 | 62% | 2.96 | +4.89% |
| USDJPY | 85 | 54% | 1.58 | +3.07% |

## Part 4: External Replication Options

- DBMF/KMLM CTAs: 7y CAGR +5.2% vs FOREX -4.1%
- MyFXBook: Retail leaderboards (lag: 3-7 days)
- QMOM: Managed futures (50% trend, 30% carry, 20% value)
- Hyperliquid: Perp synthetics for EURUSD/GBPUSD/USDJPY
- Copy-trader feed: exists but not credited (source="unknown")

## Part 5: Mutate-Before-Kill Protocol

Run three mutations per worst-offender in shadow/feature-flag mode before kill.

All mutations tagged _mutation_v2; excluded from official audit dashboard.

Target: 15+ trades per mutation variant by day 30.

## Part 6: 30/60/90 Day Rescue Plan

### 30-Day (May 3 - June 2)

1. Pause dxy-reversal-scout, london-breakout-scout
2. Launch 6 mutation variants in shadow mode
3. Recover source tagging for 868 FOREX picks
4. Audit EURJPY data quality (verify 50 picks vs live rates)
5. Build regime detector

Success metrics:
- 3 mutations launched with n >= 15 each
- Source tagging recovered
- EURJPY audit complete

### 60-Day (June 2 - July 2)

1. Evaluate mutations; promote winners (WR >= 50%, PF >= 1.2)
2. Deploy regime-aware EURJPY gate
3. Retrain london-breakout-scout with BoE calendar
4. Directional bias for carry_trade_momentum

Success metrics:
- >= 1 mutation promoted to live
- Regime detector integrated
- Cumulative loss halted

### 90-Day (July 2 - Aug 2)

1. Measure post-rescue cohort (target: n >= 300, PF >= 1.3, WR >= 50%)
2. Decision: GRADUATE vs GATE-BLOCK-PERMANENT

## Part 7: Risk Register

1. Yen strength cascade — HIGH (mitigation: SHORT-only EURJPY post-Jun 15)
2. Data corruption (JPY filters too strict) — MEDIUM (manual audit, adjust thresholds)
3. Equity correlation (all carries fail) — MEDIUM (cap at 20% portfolio)
4. USDCHF SNB shock — LOW (hard-cap leverage at 2x)
5. n-too-small (insufficient live data) — MEDIUM (synthetic BT picks)

## Part 8: Acceptance Criteria

**Minimum:** n >= 300 terminal trades, WR >= 48%, PF >= 1.2, source tagging recovered
**Preferred:** WR >= 50%, PF >= 1.3, EURJPY loss erased

## Part 9: Gate-Pause Recommendation

### CONDITIONAL PAUSE (recommended)

1. Hard pause: dxy-reversal-scout, london-breakout-scout, multi_sigma_reversal
2. Regime-gated: carry_trade_momentum, cta_cross_asset_tsmom
   - Only during yen-strength periods
   - Only during BoJ decision windows
   - Only during equity drawdown > 10%
3. Allow other FOREX strategies to continue live entry
4. Hardcode circuit breaker: HALT if 7d cumulative PnL < -100%

Rationale: Pause bleeding on proven losers; collect mutation data; preserve diversification.

## Conclusion

FOREX is salvageable with surgical execution. The 5x divergence between ledger (+23.12% PF 1.41) and dashboard (-986% PF 0.27) strongly suggests data quality filtering is rejecting valid winning trades.

If corruption filters are too strict, simple threshold adjustments could recover 50+ percentage points immediately.

### Immediate Actions (< 24h)

1. Source tagging recovery
2. EURJPY data quality audit
3. Conditional pause implementation
4. Mutation backtest prep

---

**Report Status:** COMPLETE
**Next Review:** 2026-05-10
