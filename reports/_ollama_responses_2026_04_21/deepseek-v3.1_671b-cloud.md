Thinking...
Hmm, this is a complex trading system diagnosis with multiple data points and specific questions. The user is a senior quant who needs direct, data-driven answers without hedging. 

First, I need to prioritize the most critical issues from the data. The system-wide WR of 31.1% and PF 0.72 are clear red flags. The worst strategies like st_fear_greed_contrarian and the confidence calibration paradox stand out as immediate concerns. 

For Q1, the root causes are likely the broken stop-loss execution, the anti-predictive confidence field, and the LONG-only bias during downturns. The numbers support this: 51.7% of loss trades overshoot SL by >1.5R, and 7 sources are 99-100% LONG-only. 

For Q2, killing non_crypto_consensus first makes sense because it has 0% WR and is a clear dead signal. st_fear_greed_contrarian should be demoted to SHORT-only given the direction flip data showing SHORT outperforms LONG. 

The confidence calibration issue (Q3) is tricky. The field is polluted by historical data but works on fresh signals. The fix is to decouple historical calibration from real-time signals and implement a rolling-window confidence recalibration. 

Regime gating (Q4) requires a concrete trigger based on BTC 4h regime and a phased allocation shift to avoid thrashing. 

For recovery (Q5), surgical fixes are better than a rebuild because there are working components like EQUITY strategies and the HC filter. The 30-60-90 day plan should focus on quick wins first, then deeper fixes. 

The top urgent fixes this week should address the broken stops, kill the worst strategies, and implement regime gating—these have the highest expected WR lift with manageable difficulty.
...done thinking.

### Q1 — Root cause ranking
1. **Broken stop-loss execution**: 51.7% of loss trades overshoot SL by >1.5R (HyroTrader data). This directly destroys PF; even a 50% WR strategy fails with poor risk control.
2. **Anti-predictive confidence calibration**: Top confidence tier (0.99) points to symbols with 17-23% historical WR, systematically selecting losing instruments. Confidence field is poisoned by stale data.
3. **Unhedged LONG-only bias in crypto downturns**: 7 sources are 99-100% LONG-only. During red BTC 4h regimes (like April 17/18), these bleed uncontrollably while working SHORT signals are ignored.

### Q2 — Kill order + replacement
**Kill `non_crypto_consensus` immediately** (0% WR, dead signal). Replace with `quan_engine_scalp` SHORT-only variant (50.4% WR). For `st_fear_greed_contrarian`, **demote to SHORT-only immediately** and restrict to symbols where SHORT WR >40% (check mutation_analysis output). Kill `cta_commodity_momentum_term` entirely; COMMODITY asset class is 0/4 WR and structurally broken.

### Q3 — Confidence calibration
Confidence field is computed over full history, polluted by ancient regime shifts. Fresh signals use recent data, hence the divergence. **Forensic fix**: Recompute confidence using only rolling 30d data per symbol. Immediately halt all signals with confidence >0.9 but historical WR <35% until recalibration completes. Implement confidence decay: weight recent data 5x more than 60d+ data.

### Q4 — Regime gating
**Trigger**: BTC 4h closing below 20-period SMA + RSI(14) <45. **0% weight**: All LuxAlgo variants, dna_winner, ml_enhanced_* (LONG-only sources). **Keep active**: `quan_engine_scalp` SHORT, `rapid_fire` (if symbol WR >50%). **Sizing**: Shift 70% of crypto allocation to SHORT-enabled strategies on trigger. Use 2h confirmation close to avoid thrashing; require trigger to hold for 2 consecutive candles.

### Q5 — Recovery plan
**Surgical fixes, not rebuild**. EQUITY strategies work (67% WR), and HC filter has +0.70pp edge. **30d**: Fix stop-loss execution (audit execution logs), kill worst 5 strategies, implement regime gating. Target: WR 35%, PF >1.0. **60d**: Recalibrate confidence field, symbol allowlisting (ban EURJPY, HG=F, AVAXUSDT). Target: WR 38%. **90d**: Add 2 SHORT-only crypto strategies, optimize position sizing. Target: WR 40%, PF >1.2, +$500 PnL.

### Top 3 most urgent fixes (this week)
1. **Fix stop-loss execution** (Expected WR lift: +5-7pp, Difficulty: Medium) — Audit execution gateway; add slippage protection; reject fills beyond 1.2x SL.
2. **Kill non_crypto_consensus and demote st_fear_greed to SHORT-only** (Expected WR lift: +3pp, Difficulty: Low) — Immediate strategy disable; symbol restrict SHORT signals.
3. **Implement BTC regime gating** (Expected WR lift: +4pp crypto, Difficulty: Medium) — Code trigger; reallocate capital to SHORT-enabled strategies.

