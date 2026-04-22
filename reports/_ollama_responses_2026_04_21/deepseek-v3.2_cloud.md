Thinking...
We are given a detailed snapshot of a multi-strategy trading system performance and several specific issues. We need to diagnose root causes and propose fixes. The system has 3,500 closed trades, 31.1% win rate, profit factor 0.72, total PnL -$1,134. Recent windows show mixed performance: 48h window positive, but 7d and 14d windows negative.

We'll answer each question concretely.

### Q1 — Root cause ranking

Top 3 causes for net-negative system:

1. **Poor strategy selection and retention:** Many strategies have extremely low win rates (e.g., `non_crypto_consensus` 0% WR, `st_fear_greed_contrarian` 24.6% WR over 627 trades). The system-wide win rate of 31.1% is far below breakeven after costs. The forensic signature: multiple strategies with WR < 30% and high volume (like st_fear_greed_contrarian) drag down overall PnL. The presence of strategies with 0% WR indicates no filtering of ineffective strategies.

2. **Direction bias mismatch with market regime:** Seven sources are 99-100% LONG-only, and they bleed during red BTC 4h regimes. The system takes LONG signals even when contrary signals (SHORT) from other sources are winning. The forensic signature: LONG-only sources underperform in unfavorable conditions, and there is evidence of conflicting signals (LuxAlgo SHORT signals won, but system took opposing LONGs later). This indicates poor regime adaptation and contradictory execution.

3. **Stop-loss discipline failure:** In the prop-firm simulation, 51.7% of loss trades overshoot SL by >1.5R, indicating stop discipline is broken. This magnifies losses beyond planned risk. Forensic signature: high overshoot percentage and daily drawdown of -7.62% from a cluster of losses. This is critical for risk management.

Prescriptive action: 
- Implement strategy performance review with minimum WR and PF thresholds (e.g., WR > 40%, PF > 1.0 over last 200 trades) and kill underperformers.
- Introduce regime filter that reduces or halts LONG-only sources when BTC 4h is red (using simple trend indicator).
- Audit stop-loss execution: check for slippage, gaps, or logic errors; implement hard stops and monitor fills.

### Q2 — Kill order + replacement

First kill: `non_crypto_consensus` (88 trades, 0% WR) because it is completely dead with no winning trades. Next, `st_fear_greed_contrarian` due to high volume and low WR (24.6%). `cta_commodity_momentum_term` has low volume and very low WR (8.7%) but less impact.

For `st_fear_greed_contrarian`: The strategy is in CRYPTO and has a low WR. Given the direction flip analysis shows some strategies perform better on SHORT (e.g., quan_engine_scalp has SHORT WR 50.4% vs LONG 28.5%), we should test if this strategy has similar asymmetry. However, with 627 trades, the sample is large enough to indicate it's a losing strategy. Given the asset class (CRYPTO) and recent CRYPTO performance (44.8% WR but negative PnL), it's likely a systematic issue. Instead of demoting to SHORT-only, kill entirely and replace with a strategy that has shown edge in CRYPTO, perhaps focusing on SHORT signals during bear regimes.

Replacement methodology: Use a strategy selection process based on recent performance (e.g., rolling 30-day WR > 45%, PF > 1.2) and correlation with regime. For CRYPTO, consider strategies that adapt to market direction, like `quan_engine_scalp` SHORT version if it maintains edge.

Prescriptive action:
...

Given constraints, we need to be concise.

### Q3 — Confidence calibration

The confidence field is anti-correlated with historical WR but predictive on fresh picks because:

The confidence metric is likely computed using a model that is overfitted to past data or based on flawed features. The historical confidence values might be assigned to symbols that have been traded frequently but lost, while fresh picks are based on current market conditions where the model has some edge. Alternatively, confidence might be derived from a signal that deteriorates over time (e.g., mean reversion signals that work initially but then reverse). The forensic signature: top-conviction tier (0.99) points to symbols with 17-23% historical WR, indicating that these symbols have been consistently losing, yet new high-conviction picks have 75% WR.

Forensic fix: 
- Recalibrate confidence scoring to be based on out-of-sample performance, not in-sample fit. 
- Implement a decay factor for confidence based on time since last signal update.
- Use a rolling window to compute confidence as the predicted win rate from a meta-model trained on recent data.
- Alternatively, separate confidence into two components: one for signal strength and one for historical accuracy, and combine them with a weighting that favors recent accuracy.

Prescriptive action: 
- Build a meta-model that predicts WR of a signal given its features and recent market conditions, using only data prior to the signal. 
- Retrain confidence model weekly.

### Q4 — Regime gating

Trigger signal: BTC 4h trend (e.g., using simple moving average crossover or RSI threshold). When BTC 4h is red (down trend), reduce or eliminate allocation to LONG-only sources.

Concrete allocation:
- Set weight of the 7 LONG-only sources (luxalgo, dna_winner variants, ml_enhanced_* single-symbol, etc.) to 0% when BTC 4h is red.
- When BTC 4h is green (up trend), restore their weights (maybe reduced if they have poor historical performance).
- Keep strategies that are direction-agnostic or have proven SHORT edge (like quan_engine_scalp SHORT) active in both regimes.
- For sizing the switch: Use a smooth transition by adjusting weights over a few hours (e.g., linearly from current to target over 4 bars) to avoid sudden position changes.

Prescriptive action: 
- Implement a regime detector with two states: bullish and bearish based on BTC 4h closing price relative to moving average (e.g., 20-period SMA). 
- When bearish, set allocation multiplier for LONG-only sources to 0. 
- Monitor performance of this gating over 14 days to verify improvement.

### Q5 — Recovery plan

Given the realized losses and low WR, surgical fixes are possible because there are pockets of strength (EQUITY 67% WR, recent high-conviction picks 75% WR). A full rebuild is not necessary if we can isolate and amplify working strategies while fixing or removing broken ones.

30-60-90 day plan:
- **First 30 days:** Kill worst strategies (0% WR, <25% WR with high volume), implement regime gating for LONG-only sources, fix stop-loss execution. Target: system-wide WR > 35%, PF > 0.9.
- **Next 30 days:** Recalibrate confidence model, introduce dynamic strategy weighting based on recent performance (e.g., exponential decay of weights for strategies with rolling WR < 40%). Target: WR > XX%, PF > XX.
- **Final 30 days:** Optimize portfolio allocation across asset classes, reduce concentration in single sources (e.g., multi_asset_copytrader 37% concentration), and introduce correlation-based diversification. Target: WR > XX%, PF > 1.1, Sharpe > 0.5.

If rebuilding, start with these strategy families: 
1. Equity-focused strategies (current bright spot).
2. Crypto strategies with proven SHORT edge (like quan_engine_scalp SHORT).
3. Multi-asset trend following with strict risk management.

But given the plan, we'll go with surgical fixes.

Prescriptive action: 
- Week 1: Kill `non_crypto_consensus`, `st_fear_greed_contrarian`, `cta_commodity_momentum_term`. Implement BTC 4h regime filter.
- Week 2: Audit and fix stop-loss logic.
- Week 3: Recalibrate confidence model.
- Week 4: Review and rebalance strategy weights.

### Top 3 most urgent fixes (this week)

Now, we need to list the top 3 most urgent fixes by expected WR lift and implementation difficulty.

We'll output in the required format.
...done thinking.

### Q1 — Root cause ranking
**Top 3 causes: (1) Multiple low-WR strategies with high volume, (2) Unchecked LONG-only bias during adverse regimes, (3) Stop-loss enforcement failures.**  
The system-wide WR of 31.1% is dragged down by high-volume strategies like `st_fear_greed_contrarian` (24.6% WR over 627 trades) and dead strategies like `non_crypto_consensus` (0% WR). Seven sources are 99-100% LONG-only and bleed during red BTC 4h regimes, evidenced by LuxAlgo’s winning SHORT signals being overridden by losing LONGs. The prop-firm simulation shows 51.7% of loss trades overshoot SL by >1.5R, amplifying losses beyond planned risk.  
**Prescriptive action:** Immediately kill strategies with WR < 25% over >50 trades; implement a BTC 4h regime filter to disable LONG-only sources when BTC closes below its 20-period SMA; audit stop logic for slippage/gaps and enforce hard stops with a maximum overshoot tolerance of 1.2R.

### Q2 — Kill order + replacement
**Kill `non_crypto_consensus` first (0% WR, dead signal), then `st_fear_greed_contrarian` (high volume, 24.6% WR), then `cta_commodity_momentum_term` (low volume but 8.7% WR).**  
`st_fear_greed_contrarian`’s 627 trades in CRYPTO show no edge; given CRYPTO’s recent drag (44.8% WR, -$3.95), killing is better than demoting to SHORT-only.  
**Prescriptive action:** Replace with strategies that pass a rolling 30-day filter: WR > 45%, PF > 1.2, and minimum 30 trades. For CRYPTO, prioritize strategies with proven SHORT edge (e.g., `quan_engine_scalp` SHORT variant) and exclude commodities until WR > 40% over 50 trades.

### Q3 — Confidence calibration
**Confidence is polluted by historical losing symbols but works on fresh picks because the underlying model is overfitted or uses stale features.**  
The top tier (0.99 confidence) points to symbols with 17-23% historical WR, indicating confidence is derived from flawed historical data (e.g., frequency of signals rather than predictive power). Fresh high-conviction picks show 75% WR because they reflect current market conditions where the model has transient edge.  
**Prescriptive action:** Rebuild confidence as a rolling out-of-sample metric: for each signal, compute its predicted WR based on features and recent performance (e.g., last 30 days of similar signals). Retrain the meta-model weekly and cap confidence at 0.8 until it demonstrates a 60% WR over 100 trades.

### Q4 — Regime gating
**Trigger: BTC 4h closes below its 20-period SMA (red regime). Set weights of 7 LONG-only sources to 0%, keep direction-agnostic and SHORT-edge strategies active.**  
The 7 LONG-only sources (luxalgo, dna_winner variants, etc.) bleed systematically in red BTC regimes, as seen on 2026-04-17/18 when they emitted winning SHORTs but were overridden.  
**Prescriptive action:** Implement a regime detector with a 4-bar confirmation filter to avoid thrashing. When red, set allocation multiplier for LONG-only sources to 0; when green, restore to 50% of original weight. Smooth transitions by adjusting weights over 4 bars (linear ramp). Monitor for 14 days to verify WR improvement in red regimes.

### Q5 — Recovery plan
**Apply surgical fixes; pockets of strength (EQUITY 67% WR, recent HC picks 75% WR) indicate salvageability.**  
**30-60-90 day plan:**  
- **30 days:** Kill worst strategies, implement regime gating, fix SL enforcement. Target: system WR > 35%, PF > 0.9, max daily drawdown < 3%.  
- **60 days:** Recalibrate confidence, introduce dynamic strategy weighting (exponential decay for strategies with rolling 30-day WR < 40%). Target: WR > policy, PF > 1.0.  
- **90 days:** Optimize cross-asset allocation, reduce concentration (e.g., cap `multi_asset_copytrader` at 20% of daily picks), add correlation filters. Target: WR > 42%, PF > 1.2, Sharpe > 0.5.

### Top 3 most urgent fixes (this week)
1. **Kill `non_crypto_consensus` and `st_fear_greed_contrarian`** — Expected WR lift: +2-3pp system-wide. Difficulty: Low (remove from strategy pool).  
2. **Implement BTC 4h regime gating for LONG-only sources** — Expected WR lift: +3-5pp in red regimes. Difficulty: Medium (requires integration of regime signal and weight modulation).  
3. **Audit and enforce stop-loss logic** — Expected WR lift: Reduces average loss size by 0.5R, improves PF by ~0.15. Difficulty: Medium (requires trade-fill analysis and order-routing check).

