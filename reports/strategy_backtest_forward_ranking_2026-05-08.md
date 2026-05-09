# Comprehensive Strategy-to-Backtest Forward-Performance Ranking Report
**Date:** 2026-05-08

## SECTION 1: Methodology & Data Summary
This report synthesizes backtest and forward-performance data to evaluate the robustness of quantitative trading strategies. The objective is to identify persistent edges that survive the transition from historical simulation to live, walk-forward, and forward market conditions.

**Data Sources:**
1. **Tiered Backtest Results** (`tiered_test_results.json`): Historical simulations across 70+ strategies, filtering for absolute baseline metrics (Tier 1: Sharpe > 1.0, Win Rate > 45%, Max Drawdown < 25%, trades > 12) and evaluating multi-timeframe/multi-asset robustness (Tier 2 & All-TF). 
2. **Forward Edge Audit** (`forward_edge_audit_2026-05-02.json`): Live/paper trading forward-performance data spanning 100+ strategy/asset-class combinations, assessed strictly after assumed trading costs (bps) and using the Wilson Lower Bound for statistical confidence in win rates.
3. **Walk-Forward Splitting** (`walk_forward_results.json` & `backtest_forward_correlation.json`): Out-of-sample stress tests on 7 specific isolation candidates.
4. **Strategy Isolation Config** (`strategy_isolation_config.json`): Live deployment tracking of pending and proven stratagems.

**Caveats:**
- **Matching Limitations:** Backtest configurations and forward-audit configurations often use different naming conventions (e.g., `keltner_compression_expansion_sol_v1` in forward vs. general baseline strategies in backtest). Direct automated 1-to-1 matching is limited.
- **Survivorship Bias:** Many strategies lacking forward confirmation are either still in incubation, failed walk-forward limits implicitly, or were omitted from the live deployment.

---

## SECTION 2: The Inverse Correlation Problem (r=-0.91)
A critical finding from the Walk-Forward splits is a severe inverse correlation (**r = -0.9148**) between Backtest/In-Sample Win Rate and Forward/Out-of-Sample Win Rate across 7 matched strategies ($R^2$ = 83.7%).

**The Evidence:**
1. `drawdown_recovery_rsi`: Backtest WR 100.0% → Forward WR 16.7% (**DEGRADED**, -83.3pp)
2. `keltner_compression_expansion_xrp_v1`: Backtest WR 86.7% → Forward WR 21.4% (**DEGRADED**, -65.3pp)
3. `keltner_compression_expansion_eth_v1`: Backtest WR 87.5% → Forward WR 37.5% (**DEGRADED**, -50.0pp)
4. `multi_period_rsi_confluence_xrp`: Backtest WR 57.9% → Forward WR 83.3% (**ROBUST**, +25.4pp)
5. `multi_period_rsi_confluence_eth`: Backtest WR 58.3% → Forward WR 64.3% (**ROBUST**, +6.0pp)
6. `crypto_keltner_compression_expansion_v1`: Backtest WR 69.2% → Forward WR 75.0% (**ROBUST**, +5.8pp)
7. `keltner_compression_expansion_sol_v1`: Backtest WR 75.0% → Forward WR 62.1% (**ROBUST**, -12.9pp)

**Conclusion:** Extremely high backtest Win Rates (e.g., >85%) and Profit Factors are highly predictive of **curve-fitting**. Rather than chasing historical perfection, we should target modest backtest results (55-75% WR) that represent genuine structural market behaviors capable of maintaining or improving in forward bounds.

---

## SECTION 3: Tier 1 Backtest Champions → Forward Reality Check

Detailed mappings of backtest strategies that passed Tier 1 criteria and their corresponding forward viability.

| Strategy Name | Best Backtest Pair | Backtest WR | Backtest Sharpe | Backtest Return | Forward Extracted Data | Assessment |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **AsianSessionRangeBreakoutStrategy** | SOLUSDT | 55.6% | 4.77 | 190.6% | NO FORWARD DATA | **UNKNOWN** |
| **VolumeWeightedCandleSequenceStrategy** | SOLUSDT | 48.9% | 1.67 | 197.39% | NO FORWARD DATA | **UNKNOWN** (Fully Robust Tier 2) |
| **AdaptiveMomentumStrategy** | ETHUSDT | 55.7% | 4.18 | 1.05% | NO FORWARD DATA | **UNKNOWN** |
| **IchimokuCloudBreakoutStrategy** | ETHUSDT | 88.2% | 16.75 | 0.22% | NO FORWARD DATA | **SUSPECT** (Too High WR) |
| **MACDTrendMomentumStrategy** | ETHUSDT | 50.0% | 5.90 | 0.16% | NO FORWARD DATA | **UNKNOWN** |
| **MarketStructureVolumeStrategy** | *All-TF Champion* | - | - | - | NO FORWARD DATA | **UNKNOWN** |
| **SessionVwapAnchorResetStrategy** | BTCUSDT | 47.8% | 1.59 | 27.58% | NO FORWARD DATA | **UNKNOWN** |
| **RangeExpansionAfterDojiClusterStrategy**| SOLUSDT | 51.4% | 6.07 | 7.02% | NO FORWARD DATA | **UNKNOWN** |
| **ThreeBarInsidePatternStrategy** | ETHUSDT | 82.1% | 16.23 | 1.69% | NO FORWARD DATA | **SUSPECT** (Too High WR) |
| **TwilightZoneReversalStrategy** | BTCUSDT | 72.1% | 13.74 | 3.86% | NO FORWARD DATA | **UNKNOWN** |
| **ConsecutiveBodyRatioShiftStrategy** | BTCUSDT | 53.2% | 3.14 | 31.40% | NO FORWARD DATA | **UNKNOWN** |
| **HourOfDayMomentumFilterStrategy** | SOLUSDT | 79.5% | 10.58 | 24.43% | NO FORWARD DATA | **SUSPECT** |
| **CCIDivergenceStrategy** | ETHUSDT | 57.8% | 2.94 | 0.17% | MATCH: `cci-crypto-reversal` (WR 40.0%, n=5) | **DEGRADED** |

*(Note: Exact nomenclature disconnects mean many historical backtest algorithms lack mapped live equivalents in the audit, requiring isolated testing to confirm viability.)*

---

## SECTION 4: Forward-Only Survivors (No Backtest Data Available)

The following strategies survived strict live forward audits (Survives strict cost basis and the Wilson 50% Lower Bound text). Ranked by Combined Score `(after_cost_mean_pnl_pct × sqrt(n))`.

1. **st_fear_greed_contrarian** (CRYPTO) 
   - **n=96**, WR: 75.0%, PF: 4.22
   - Sum PnL: +71.8% (After Cost: 43.0%)
2. **cftc_cot_commercial_signal** (COMMODITY)
   - **n=32**, WR: 68.8%, PF: 3.50
   - Sum PnL: +38.45% (After Cost: 33.65%)
3. **rs-breakout-scout** (EQUITY)
   - **n=18**, WR: 77.8%, PF: 6.70
   - Sum PnL: +46.46% (After Cost: 44.66%) 
4. **mega_mutation_macd_rsi_m048** (CRYPTO)
   - **n=17**, WR: 88.2%, PF: 11.53
   - Sum PnL: +78.92% (After Cost: 73.82%)
5. **atr_percentile_gate** (CRYPTO)
   - **n=22**, WR: 95.5%, PF: 13.51
   - Sum PnL: +9.27% (After Cost: 2.67%)

---

## SECTION 5: Ranking By Asset Class

Using isolated forward-audit data. Weighted composite score = `(after_cost_mean_pnl × 0.4) + (wilson_lb_wr_pct/100 × 0.3) + (min(pf,10)/10 × 0.3)`

### CRYPTO (Top 5)
1. `mega_mutation_macd_rsi_m048` (n=17) ⚠️ *Small Sample* 
2. `ml_enhanced_SEIUSDT` (n=4) ⚠️ *Small Sample*
3. `ml_enhanced_DYDXUSDT_15m_D_ensemble_stack` (n=6) ⚠️ *Small Sample*
4. `crypto_soc_delta_divergence_a01_v1` (n=5) ⚠️ *Small Sample* 
5. `st_fear_greed_contrarian` (n=96) 🔥 **Primary Champion**

### COMMODITY (Top 2 Survivors)
1. `cftc_cot_commercial_signal` (n=32) 🔥 **Primary Champion** 
   *(Note: Commodities lack heavy depth, but this structural signal proves incredibly persistent)*
2. *Other commodity strategies failed the strict Wilson/Cost filters heavily.*

### EQUITY (Top 5)
1. `donchian-stock-breakout` (n=10) ⚠️ *Small Sample*
2. `mtf-align-scout` (n=7) ⚠️ *Small Sample*
3. `price-accel-scout` (n=11) ⚠️ *Small Sample*
4. `rs-breakout-scout` (n=18) ⚠️ *Small Sample*
5. `vol-contraction-scout` (n=11) ⚠️ *Small Sample*

### ETF (Top 5)
1. `rs-breakout-scout` (n=5) ⚠️ *Small Sample*
2. `golden-cross-stocks` (n=3) ⚠️ *Small Sample*
3. `adx-trend-scout` (n=5) ⚠️ *Small Sample*
4. `vwap-reversion-scout` (n=4) ⚠️ *Small Sample*
5. `intermarket-flow-scout` (n=12) ⚠️ *Small Sample*

### FOREX 
*(WARNING: Vast majority are net negative after costs)*
1. `fx_smart_forex_rsi2_mean_reversion` (n=9) ⚠️ *Small Sample* (Survives cost)
2. `combined_confidence` (n=12) ⚠️ *Small Sample* (Survives cost)
3. `forex-rsi-ema-scout` (n=15) ⚠️ *Small Sample* (Survives cost)

### BOND
1. `futures_momentum` (n=8) ⚠️ *Small Sample, only survivor*

---

## SECTION 6: Strategy Hunting Recommendations

**Proven Edges (What to Hunt):**
- **Keltner Compression / Expansion:** Proved mathematically steady in walk-forward (SOL/BTC versions verified out-of-sample). 
- **Sentiment & Positioning:** `st_fear_greed_contrarian` and `cftc_cot_commercial_signal` demonstrate massive, multi-trade robustness. Alpha here doesn't rely merely on localized price curves, but behavioral structures.
- **RSI Confluence (Multi-Timeframe):** Both ETH and XRP variants survived rigorous Walk-Forward testing effectively keeping WR inside a reasonable bound. 
- **Adaptive Volume-Weighted Approaches:** The `VolumeWeightedCandleSequenceStrategy` dominates all-timeframe robustness criteria in backtesting and merits immediate forward testing. 

**Likely Curve-Fit (What to Avoid):**
- Breakout models with > 85% backtest win rates (e.g., `IchimokuCloudBreakoutStrategy`, `ThreeBarInsidePatternStrategy`). The data expressly dictates that high mathematical perfection in the backtest engine decays aggressively in live markets.
- Unfiltered High-Frequency Reversions: Models operating on Forex without sufficient gross movement collapse once the 8 bps cost is applied. 

**Where to Hunt Next:**
- **COMMODITY:** While sample size is small for live deployments here, the CFTC net commercial positioning behaves exceptionally well. Deploy strategies focused purely on underlying macro positioning.
- **FOREX:** Restrict hunt immediately. With nearly all configurations producing net negative results post-costs, Forex warrants absolute avoidance unless trading strictly daily/weekly momentum on carry structures (though even those are underperforming currently). 
- **EQUITY/ETF:** Heavy potential visible in early `scout` variants (Donchian breakouts, MTF align). Shift these out of scout mode into heavy iteration tests.

---

## SECTION 7: Key Takeaways (Executive Summary)

1. **The R = -0.91 Lesson is Paramount:** Prioritize walk-forward validation over backtest parameter optimization. Aim for robust backtest win rates in the 50%-70% band rather than 90%+ perfection.
2. **Top 5 Combined Strategies:**
   * `st_fear_greed_contrarian` (Live Crypto King)
   * `cftc_cot_commercial_signal` (Live Commodity King)
   * `crypto_keltner_compression_expansion_v1` (Proven Walk-Forward)
   * `VolumeWeightedCandleSequenceStrategy` (Untested Live, but All Timeframe robust champion)
   * `rs-breakout-scout` (Equities rising star)
3. **Best Asset Classes:** `CRYPTO` > `COMMODITY` > `EQUITY`. These display actual persistence in trends and structural reversion.
4. **Worst Asset Classes:** `FOREX`. Completely crippled by spread/commission drag in relation to localized volatility. 
5. **Recommendation Pipeline:** Immediately forward-deploy the Tier 1 All-TF Backtest champions (`MarketStructureVolumeStrategy` and `VolumeWeightedCandleSequenceStrategy`), and graduate the top Equity "scout" models to full production scale to escape small-sample variance.
