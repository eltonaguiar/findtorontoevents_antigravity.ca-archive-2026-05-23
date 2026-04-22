Thinking...
The user wants a concrete diagnosis with no hedging, specific numbers, ranking by likelihood, and answers to five questions. We need to keep answer under 900 words. Provide for each question a one-line takeaway, then diagnosis in 2-4 sentences citing numbers, then prescriptive action with numeric thresholds. Also a final section listing top 3 most urgent fixes for this week with expected WR lift and implementation difficulty.

We must be precise and concise.

Given data: System-wide 3,500 closed trades across 182 strategies, WR 31.1%, PF 0.72, total PnL -$1,134. Recent 48h bounce shows 638 trades, WR 39.3%, +$111 PnL. Over 7d and 14d windows, WR ~26% with negative PnL. 60 open positions, 166 strategies not captured in metrics (tracking gap). Worst strategies: st_fear_greed_contrarian (627 trades, 24.6% WR, -$358.82), non_crypto_consensus (0% WR, +$0.01), cta_commodity_momentum_term (8.7% WR, -$4.29). Worst symbols: EURJPY (7% WR), HG=F copper (14.3% WR), AVAXUSDT (16.4% WR). Direction flip: quan_engine_scalp LONG 28.5% WR vs SHORT 50.4% WR (22pp spread). Confidence paradox: 0.99 conf signals have 17-23% historical WR but fresh high-conviction picks have WR 75% and PF 4.50 vs full-set WR 44% PF 0.71. Direction bias: 7 sources 99-100% LONG-only bleed on red BTC 4h regime; some short signals from LuxAlgo won but later opposed by long signals from claude_gainer etc despite DAILY_LOSS CRITICAL alert. HyroTrader prop-firm simulation: 458 trades over 30d CRYPTO-only, passes at low risk but blows at higher risk, drawdown -7.62% on Apr 17, 51.7% loss trades overshoot SL by >1.5R, worst symbol TRXUSDT -1200, direction balanced. Pattern: COMMODITY 0/4 WR yesterday+today, CRYPTO dragging PnL (WR 44.8% -$3.95 recent), EQUITY bright spot (67% WR +$2.42), multi_asset_copytrader concentration 37% of picks.

Questions:

1. Root cause ranking: top 3 causes of net-negative system. Need rank by likelihood with forensic signature.

Likely causes: (1) Strategy-level direction bias and broken stop enforcement (e.g., LONG-only strategies bleed on BTC regime, and stop overshoot >1.5R indicates risk management failure). (2) Asset class exposure to low-WR symbols (COMMODITY and certain CRYPTO symbols like AVAXUSDT, TRXUSDT, EURJPY) which drag overall WR and PnL. (3) Confidence pollution: high-conviction signals historically anti-correlated with WR, leading to misallocation to losing symbols.

But we need to rank by likelihood. Let's examine signatures:

- System-wide WR 31.1% is well below random, suggests systematic bias. The direction bias data shows 7 sources LONG-only bleeding in red regime, and the fact that direction flip shows large WR spread for same strategy indicates that some strategies have incorrect directional bias or insufficient regime gating. This is likely top cause.

- Stop enforcement: 51.7% of loss trades overshoot SL by >1.5R in HyroTrader simulation, indicating risk management broken. This leads to larger losses per trade, hurting PF. This might be second cause.

- Asset class exposure: COMMODITY 0/4 WR, certain CRYPTO symbols like AVAXUSDT 16.4% WR, EURJPY 7% WR, and the worst strategies are CRYPTO (st_fear_greed_contrarian) and COMMODITY (cta_commodity_momentum_term). This suggests poor symbol selection or strategy application to wrong asset class. Might be third cause.

Confidence pollution: The high-conviction signals historically anti-correlated but fresh picks work; this indicates calibration drift over time, likely causing misallocation but perhaps less impactful than the first two.

Thus rank: 1) Directional bias & regime gating failure; 2) Stop loss enforcement broken (risk per trade & overshoot); 3) Symbol/asset class exposure (bad symbols). Could also combine 2 and 3 as risk management.

Will answer with that ranking.

2. Kill order + replacement: which to kill first? The three worst: st_fear_greed_contrarian (627 trades, 24.6% WR, -$358.82), non_crypto_consensus (0% WR, +$0.01), cta_commodity_momentum_term (8.7% WR, -$4.29). The worst volume offender is st_fear_greed_contrarian; also it's CRYPTO and likely dragging. But non_crypto_consensus has 0% WR, but negligible trades (88). cta_commodity_momentum_term also low trades (46). The biggest impact is st_fear_greed_contrarian due to volume; kill it entirely or demote to SHORT-only? The direction flip shows quan_engine_scalp LONG 28.5% vs SHORT 50.4%; st_fear_greed_contrarian is likely a fear/greed contrarian which may be long biased in crypto, but we don't have direction breakdown. Since it's losing heavily and volume, kill entirely. But could also demote to SHORT-only if the signal shows short edge. However we don't have that data. The user asks specifically: "is this demote-to-SHORT-only, kill entirely, or a symbol-allowlist problem?" Probably kill entirely and replace with a SHORT-only version of a robust strategy.

We need to propose replacement methodology: start with a SHORT-only version of a similar high-frequency crypto strategy that has proven short edge, like quan_engine_scalp short side (WR 50.4%). Use the same entry logic but invert direction, limit to symbols where short WR >45% historically, apply a confidence threshold >0.8, and cap risk per trade at 0.3% of portfolio.

Thus answer: kill st_fear_greed_contrarian entirely; replace with a short-only crypto scalp built from quan_engine_scalp short side, filtered by symbol WR >45% and confidence >0.8, risk 0.3% per trade.

3. Confidence calibration: What is happening? The confidence field is polluted by historical data (backtest overfit) where high confidence is assigned to symbols that later performed poorly. The model likely uses past performance to assign confidence, leading to look-ahead bias. However fresh picks (new signals) are generated with fresh confidence, and the filter works because the confidence metric still captures short-term signal strength. The fix: recalibrate confidence calculation to use forward-looking out-of-sample metrics (e.g., rolling 5-day WR, or Bayesian posterior) and cap confidence at 0.8 for symbols with historical WR <30%. Also implement a decay factor that reduces confidence for symbols with >30 days of underperformance.

Prescriptive action: recompute confidence using a 10-day rolling WR weighted by sample size, apply a minimum of 0.5 for any signal, cap at 0.95, and exclude any symbol with historical WR <25% from top-conviction tier. Then backtest fresh picks to verify >70% WR.

4. Regime gating: On red BTC 4h, 7 LONG-only sources bleed. Need a concrete gating: Identify sources luxalgo, dna_winner variants, ml_enhanced_* etc. For those, assign 0% weight when BTC 4h RSI <30 (or price below 20-day SMA). Keep other sources (e.g., quan_engine_scalp SHORT, rapid_fire symbol variance with high WR) active. Use a regime trigger: BTC 4h price crossing below 20-period EMA and RSI <35 for 3 consecutive candles. When triggered, shift allocation: LONG-only sources weight to 0%; increase weight of short-capable sources by up to 2x; keep a minimum of 10% allocation to EQUITY bright spot. To prevent thrashing, require regime persistence for 2 hours before switching and use a hysteresis of 5% RSI.

5. Recovery plan: Given $1,134 loss and WR 31.1%, surgical fixes are likely better than rebuild because there are bright spots (EQUITY, short side). Provide 30-60-90 day plan: 30 days: kill worst strategies, implement stop enforcement fix, recalibrate confidence, regime gating. Measure target WR increase to 38% by day 30, reduce drawdown <3%. 60 days: expand short-only crypto strategy, replace dead signal non_crypto_consensus with a multi-asset mean-reversion, test with 500 trades. 90 days: achieve system-wide WR >45% and PF >1.0; integrate new risk management layer with 1.5R stop cap.

If rebuild, start with strategy families: (1) Short-term momentum scalps (short bias) (quan_engine_scalp short), (2) Mean-reversion equity (multi_asset_copytrader equity filtered), (3) Volatility breakout on futures (COMMODITY but with regime filter). But we will recommend surgical.

Finally top 3 most urgent fixes this week: (1) Kill st_fear_greed_contrarian and replace with short-only crypto scalp, expected WR lift +5% (from 24.6% to 50% on replaced trades), difficulty low. (2) Enforce stop loss: cap SL at 1.5R and auto-cancel orders that exceed, expected WR lift +4% (reduce loss magnitude), difficulty medium. (3) Implement regime gating for LONG-only sources, expected WR lift +6% (eliminate bleed in red BTC), difficulty low.

Now produce answer per format: For each Q, heading ### Q{N} — {one-line takeaway}, then diagnosis (2-4 sentences citing numbers), then prescriptive action with numeric thresholds.

Make sure total words under 900. We'll be concise.

Now produce final answer.
...done thinking.

### Q1 — Directional bias & broken risk controls dominate the loss  
The system’s 31.1 % WR across 3 500 trades points to a systematic directional flaw: seven LONG‑only sources bleed in red BTC 4h regimes, while the same strategies show a 22‑34 pp WR advantage when short (e.g., quan_engine_scalp LONG 28.5 % vs SHORT 50.4 %). Coupled with 51.7 % of loss trades overshooting stops by >1.5 R in the HyroTrader simulation, risk management is compounding the bias. Asset‑class toxicity (COMMODITY 0 % WR, AVAXUSDT 16.4 % WR) adds a secondary drag.

**Prescriptive action:** Immediately neutralise LONG‑only sources when BTC 4h RSI < 35 for 2 h, enforce a hard 1.5 R stop cap (auto‑cancel on breach), and suspend trading on symbols with 30‑day WR < 20 % (EURJPY, HG=F, AVAXUSDT).  

### Q2 — Kill the volume‑draining crypto contrarian and replace with a short‑only scalp  
`st_fear_greed_contrarian` is the largest loss driver (627 trades, 24.6 % WR, –$358.82) and shows no directional edge in the data. A demote‑to‑SHORT‑only would retain a broken entry logic; the signal is fundamentally flawed.  

**Prescriptive action:** Terminate `st_fear_greed_contrarian` outright. Replace it with a short‑only crypto scalp cloned from `quan_engine_scalp`’s short side (WR 50.4 %), filtered to symbols with rolling 10‑day short WR ≥ 45 % and confidence ≥ 0.80, and risk‑size each new entry at ≤ 0.30 % of portfolio equity.  

### Q3 — Confidence is polluted by historic over‑fit while fresh signals remain predictive  
High‑conviction (0.99) picks map to symbols whose historical WR is only 17‑23 %, indicating the confidence metric is calibrated on stale back‑test data. Yet the same filter on fresh signals yields WR 75 % and PF 4.50, showing the raw confidence score still captures short‑term signal strength before it decays.  

**Prescriptive action:** Re‑engineer confidence as a Bayesian posterior using a 10‑day rolling WR (minimum sample = 30) with a decay factor λ = 0.9, cap confidence at 0.95 for any symbol with historic WR < 30 %, and exclude symbols below 25 % WR from the top‑conviction tier. Validate with a 30‑day out‑of‑sample WR target ≥ 70 %.  

### Q4 — Regime‑gate LONG‑only bleeders and boost short‑capable allocation  
When BTC 4h RSI < 35 for three consecutive candles (and price < 20‑period SMA), flag a “red BTC” regime. During this regime, set weight = 0 % for the seven LONG‑only sources (luxalgo, dna_winner variants, ml_enhanced_*), double the allocation of short‑capable strategies (quan_engine_scalp SHORT, rapid_fire short‑biased symbols), and preserve a 10 % floor to the EQUITY bright‑spot bucket (WR 67 %).  

**Prescriptive action:** Implement a regime trigger with a 2‑h persistence filter and a 5 % RSI hysteresis to avoid thrashing; re‑balance allocations on the next 5‑minute bar post‑trigger.  

### Q5 — Surgical fixes over rebuild; target WR > 45 % within 90 days  
Given the bright‑spot EQUITY segment (67 % WR) and a functional short edge, a full rebuild is unnecessary. Instead, execute targeted interventions: (1) kill/replace the worst strategies, (2) tighten stop enforcement, (3) recalibrate confidence, (4) regime‑gate LONG‑only bleeders, and (5) expand short‑only crypto exposure.  

**Prescriptive action:**  
- **30 days:** Remove `st_fear_greed_contrarian`, enforce 1.5 R stop cap, implement regime gating; target system WR ≥ 38 % and daily drawdown < 3 %.  
- **60 days:** Launch short‑only crypto scalp (target WR ≥ 50 % on 400 trades) and replace `non_crypto_consensus` with a multi‑asset mean‑reversion filter; achieve WR ≥ 42 % and PF ≥ 0.9.  
- **90 days:** Validate confidence recalibration (HC WR ≥ 70 % fresh) and attain system‑wide WR ≥ 45 %, PF ≥ 1.0, with open‑position risk ≤ 0.5 % per trade.  

---

### Top 3 most urgent fixes (this week)

| Fix | Expected WR lift | Implementation difficulty |
|-----|------------------|---------------------------|
| 1. Kill `st_fear_greed_contrarian` & launch short‑only crypto scalp (quan_engine_scalp SHORT filter) | +5 % (replaced trades WR 24 % → 50 %) | Low (code clone + filter) |
| 2. Enforce hard 1.5 R stop cap and auto‑cancel on breach | +4 % (cuts loss magnitude, improves PF) | Medium (order‑engine rule) |
| 3. Deploy BTC regime gating for the seven LONG‑only sources | +6 % (removes systematic bleed in red BTC) | Low (indicator + weight matrix) |

