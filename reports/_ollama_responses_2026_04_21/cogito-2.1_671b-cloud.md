Thinking...
Okay, let's tackle this trading system diagnosis step by step. I need to be thorough and specific, using the data provided. Let's start by breaking down each question and the relevant data points.

**Q1: Root cause ranking**
The system has a WR of 31.1% and a PF of 0.72 over 3,500 trades, which is bad. The recent 48h window shows a slight improvement (39.3% WR, +$111), but the 7d and 14d windows are terrible (~26% WR, -$1,200ish). 

First, looking at the worst strategies: `st_fear_greed_contrarian` has a 24.6% WR over 627 trades, which is a huge drag. Then there's `non_crypto_consensus` with 0% WR (dead), and `cta_commodity_momentum_term` at 8.7% WR. These are clear underperformers.

Also, the direction flip analysis shows that some strategies perform much better in SHORT than LONG (e.g., `quan_engine_scalp` has 28.5% WR LONG vs 50.4% SHORT). This suggests a directional bias issue, especially since 7 sources are 99-100% LONG-only, which bleeds during red BTC regimes.

Additionally, the HyroTrader simulation shows that 51.7% of loss trades overshoot SL by >1.5R, indicating stop-loss discipline failure. The system is taking bigger losses than intended, which kills the PF.

So the top three root causes are:
1. Underperforming strategies dragging down the system (especially crypto and commodity).
2. Directional bias in a bearish market (LONG-only strategies bleeding).
3. Stop-loss failures leading to larger-than-expected losses.

**Q2: Kill order + replacement**
The worst by volume is `st_fear_greed_contrarian` (627 trades, 24.6% WR). Given that it's crypto and the recent crypto performance is bad (44.8% WR, -$3.95), but the direction flip shows SHORT works better, maybe we should switch it to SHORT-only. However, the volume is high, and WR is terrible, so killing it might be better. 

`non_crypto_consensus` is dead (0% WR), so kill it immediately. `cta_commodity_momentum_term` has only 46 trades but 8.7% WR, which is also terrible. Commodity is 0/4 WR recently, so kill this too.

For replacement, since crypto SHORT works better, maybe deploy a SHORT-only version of the fear_greed strategy or use the `quan_engine_scalp` SHORT signals which have 50.4% WR.

**Q3: Confidence calibration**
The confidence field is anti-correlated with WR historically (0.99 conf → 17-23% WR) but works on fresh data (75% WR). This suggests that the confidence metric is either overfitted or based on outdated data. The "calibration paradox" indicates that the model's confidence is not aligned with actual performance, possibly due to regime shifts or data leakage.

The fix would be to retrain the confidence model using recent data, excluding the polluted historical periods. Also, implement a rolling window for confidence calibration to adapt to changing market conditions.

**Q4: Regime gating**
During red BTC 4h, LONG-only strategies bleed. We need to gate these strategies based on BTC trend. The trigger could be a simple SMA crossover (e.g., 50/200 on 4h BTC). 

Sources to deactivate: LuxAlgo, dna_winner variants, ml_enhanced_* (all LONG-only). Reduce their allocation to 0% during bearish regimes. For sizing the switch, use a step function: if BTC is below SMA, set weight to 0; else, normal weight. To avoid thrashing, add a confirmation filter (e.g., require 2-3 consecutive 4h closes below SMA).

**Q5: Recovery plan**
The system has a 31.1% WR and -$1,134 PnL. Surgical fixes might not be enough because multiple issues are present (directional bias, stop-loss failures, bad strategies). A rebuild might be better, but given the recent improvement in 48h (39.3% WR, +$111), maybe a hybrid approach.

30 days: Kill worst strategies, implement regime gating, fix stop-loss execution. Target WR 40% and PF >1.0.
60 days: Retrain confidence model, deploy SHORT variants. Target WR 45%, PF >1.2.
90 days: Full rebuild if targets not met, focusing on crypto SHORT, equity, and multi-asset strategies.

**Top 3 urgent fixes:**
1. Kill `st_fear_greed_contrarian`, `non_crypto_consensus`, `cta_commodity_momentum_term` (high impact, easy).
2. Implement regime gating for LONG-only strategies (high impact, medium difficulty).
3. Fix stop-loss execution to prevent >1.5R overshoots (critical, high impact).

Let me structure the answers as per the format.
...done thinking.

### Q1 — Root cause ranking
1. **Directional bias in bear market**: 7 LONG-only strategies (including LuxAlgo, dna_winner variants) bled during red BTC 4h regime, while SHORT signals showed 22-34pp higher WR. Signature: `quan_engine_scalp` SHORT at 50.4% WR vs LONG at 28.5%.

2. **Stop-loss discipline failure**: 51.7% of loss trades in HyroTrader sim overshoot SL by >1.5R, indicating execution gaps. Signature: -7.62% daily drawdown from 14-loss cluster with poor SL adherence.

3. **Toxic strategy drag**: `st_fear_greed_contrarian` (24.6% WR, 627 trades) and commodity strategies (0/4 WR recently) systematically underperform. Signature: COMMODITY asset class at 14.3% WR (HG=F) and 8.7% WR for `cta_commodity_momentum_term`.

### Q2 — Kill order + replacement
Kill `non_crypto_consensus` (0% WR) immediately - it's a dead signal. For `st_fear_greed_contrarian`, replace with SHORT-only variant given the 22pp SHORT edge in crypto strategies. Kill `cta_commodity_momentum_term` - commodity strategies are 0/4 WR and underperforming system-wide.

**Action**: 
- Deactivate `non_crypto_consensus` and `cta_commodity_momentum_term` today.
- Retool `st_fear_greed_contrarian` to SHORT-only with symbol filter excluding AVAXUSDT (16.4% WR).
- Replace commodity allocation with `quan_engine_scalp` SHORT signals (50.4% WR).

### Q3 — Confidence calibration
The confidence field is contaminated by historical regime shifts where high-confidence signals pointed to structural losers (17-23% WR). Fresh signals show the metric works (75% WR, PF 4.50), but historical data is poisoning the model.

**Action**: 
- Rebuild confidence model using only 2026 data (post-January).
- Implement dynamic confidence scoring with 30-day rolling calibration.
- Add regime filter: disable confidence scoring when BTC 4h is below 50-SMA.

### Q4 — Regime gating
During red BTC 4h (close < 50-SMA), set LuxAlgo, dna_winner variants, and ml_enhanced_* allocations to 0%. Keep `quan_engine_scalp` SHORT and `rapid_fire` (if symbol-filtered) active. Use 3x 4h closes below SMA as confirmation to prevent whipsaws. Size transition: reduce allocations by 33% per confirmed 4h candle below SMA.

**Trigger**: 
- BTCUSDT 4h close < 50-SMA for 3 consecutive candles.
- Re-enter when above 50-SMA for 2 consecutive candles.

### Q5 — Recovery plan
Surgical fixes first: system shows life in 48h window (39.3% WR, +$111) and EQUITY strategies work (67% WR). Full rebuild too disruptive given recent improvement.

**Plan**:
- Days 1-30: Kill bottom 5% of strategies by WR, implement stop-loss fixes, deploy regime gating. Target: WR 38%, PF 0.95.
- Days 31-60: Retrain confidence model, expand SHORT-only variants. Target: WR 42%, PF 1.15.
- Days 61-90: If WR <45%, rebuild around `quan_engine_scalp` SHORT, EQUITY strategies, and `multi_asset_copytrader` (37% of picks).

### Top 3 most urgent fixes (this week)
1. **Kill toxic strategies** (Expected WR lift: +2-3pp, Difficulty: Easy)
   - Deactivate `non_crypto_consensus`, `cta_commodity_momentum_term`
   - Convert `st_fear_greed_contrarian` to SHORT-only

2. **Fix stop-loss execution** (Expected WR lift: +3-4pp, Difficulty: Medium)
   - Audit execution logs for SL overruns
   - Implement hard circuit-breaker for >1.5R losses

3. **Deploy BTC regime filter** (Expected WR lift: +4-5pp, Difficulty: Medium)
   - Code 50-SMA 4h filter for LONG-only strategies
   - Test on paper account for 48h before live deployment

