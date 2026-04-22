Thinking...
We need to answer five numbered questions, each with a concrete diagnosis and specific actions. The answer must be under 900 words. We need to follow output format: each question as:

```
### Q{N} — {one-line takeaway}
{diagnosis in 2-4 sentences, citing the numbers above}
{prescriptive action: what specifically to do, with numeric thresholds}
```

We must provide a final section "Top 3 most urgent fixes (this week)" listing actions by expected WR lift and implementation difficulty.

We must also ensure no hedging, no throat-clearing, be specific, cite numbers, rank by likelihood, give concrete actions with numeric thresholds.

We need to keep answer under 900 words. Let's try to be concise but thorough.

We need to understand the data:

System-wide: 3,500 closed trades, 182 strategies, WR 31.1%, PF 0.72, total PnL -$1,134 (negative after costs). That's a very low WR, PF <1. The PF is 0.72, meaning for every $1 risked, we lose $0.28? Actually PF = avg win/ avg loss * WR. With WR 31.1% and PF 0.72, average loss is bigger than average win. The negative PnL suggests that either risk sizing is too large, or the system is losing.

48h window: 638 trades, 39.3% WR, +$111 P&L. So recently, there's a bounce.

7d: 2,216 trades, 26.3% WR, -$1,232.

14d: 2,518 trades, 26.1% WR, -$1,169.

So the system lost $1,232 in last week, $1,169 in last 2 weeks, but last 48h it's positive +$111.

60 positions open, 166 strategies not captured in metrics (tracking gap). So there's a large tracking gap.

Worst 3 strategies by volume:

1. st_fear_greed_contrarian: 627 trades, 24.6% WR, -$358.82 (worst volume offender, asset class: CRYPTO).

2. non_crypto_consensus: 88 trades, 0% WR, +$0.01 (dead signal). That is basically a dead signal: no wins but small profit? Actually 0% WR but +$0.01? That's odd. Might be due to rounding or some tiny profit from spread? But it's basically dead.

3. cta_commodity_momentum_term: 46 trades, 8.7% WR, -$4.29 (COMMODITY). Very low WR.

Worst symbols by Sharpe:

- EURJPY (FX): 7% WR, -$13.72.

- HG=F copper (COMMODITY): 14.3% WR.

- AVAXUSDT (CRYPTO): 16.4% WR, -$50.49.

Direction flip found (mutation_analysis.py 3-axis output):

- quan_engine_scalp (CRYPTO): LONG 4,368 trades @ 28.5% WR vs SHORT 345 trades @ 50.4% WR — 22pp spread.

- quan_engine_swing: LONG 104 @ 26% vs SHORT 5 @ 60% — 34pp spread.

- rapid_fire symbol variance: ENJUSDT 100% WR, UUSDT 0%, ESPUSDT 0%.

So direction bias: LONG side has lower WR than SHORT side for these strategies.

Calibration paradox: confidence ≠ edge: 3 "super signals" at confidence 0.99 (OPUSDT, LINKUSDT, DOGEUSDT) point to symbols with historical WR 17-23%. The dashboard's top-conviction tier is pointing at the losing-est symbols.

But yesterday+today (small sample n=43): HIGH-CONFIDENCE filter picks have WR 75%, PF 4.50 vs full-set WR 44%, PF 0.71 — +0.70pp per pick edge. So the HC gate works on fresh signals, but the confidence field upstream is polluted by something.

Direction bias: 7 sources are 99-100% LONG-only by construction (luxalgo, dna_winner variants, ml_enhanced_* single-symbol, etc.). On a red BTC 4h regime they bleed systematically. On 2026-04-17/18, LuxAlgo actually emitted SHORT signals on LINK/XRP/SUI that won +2-3.7%, but the paper account took opposing LONGs 10-14 hours later from claude_gainer_st/st_atr_vol_breakout (fw_wr=37.7, score<50 — shouldn't have filled). Portfolio had an active DAILY_LOSS CRITICAL, action=HALT alert and execution proceeded anyway.

HyroTrader prop-firm simulation (458 trades, 30d, CRYPTO-only): Phase 1 passes at 0.25-0.5% risk cleanly, but holding through window at ≥0.5% blows up by April 17 (-7.62% daily drawdown, 14-loss cluster). 51.7% of loss trades overshoot SL by >1.5R — stop discipline broken upstream (gap risk or ignored stops). Worst single symbol: TRXUSDT -$1,200 across window. LONG WR 49.3% / SHORT WR 48.9% — direction is not the issue here; risk-per-trade + SL enforcement are.

Pattern observations:

- COMMODITY asset class: 0/4 WR yesterday+today (every resolved commodity trade lost).

- CRYPTO: 43% of volume, dragging PnL (WR 44.8%, -$3.95 recent).

- EQUITY: bright spot (67% WR, +$2.42 resolved this cycle).

- multi_asset_copytrader is 29 of 78 picks today — 37% concentration in one source.

So we have a lot of data. We need to answer each question with a concrete diagnosis, citing numbers, and give prescriptive actions with numeric thresholds.

We need to rank root causes, kill order + replacement, confidence calibration, regime gating, recovery plan.

We must keep under 900 words. Let's aim for ~700-800 words.

We'll answer each question.

First, Q1: Root cause ranking. We need to rank top 3 causes for net-negative. The data suggests: low WR, poor risk management (stop loss overshoot), direction bias (LONG-only sources), over-concentration in crypto, mis-calibrated confidence, poor commodity performance, maybe tracking gap. We need to rank by likelihood: The biggest cause is likely the direction bias and LONG-only sources that are not adapted to regime, causing systematic losses in red BTC. The second cause is stop loss discipline (overshoot >1.5R, 51.7% of loss trades). The third cause is mis-calibrated confidence leading to over-trading in low WR symbols (the 0.99 conf signals have low WR). Also, the worst strategy st_fear_greed_contrarian with 627 trades and 24.6% WR is a big contributor. But we need to rank overall root causes. Let's think: The system's net negative is due to low WR (31.1%). But WR is a result of many factors. The biggest factor is the direction bias (LONG-only sources) that cause systematic losses in certain regimes. The second is the confidence calibration causing misallocation to low WR symbols. The third is risk management (stop loss overshoot). Or maybe the third is the worst strategy (st_fear_greed_contrarian) being a huge volume contributor. But the question is about root causes for net-negative, not about worst strategies. So we need to rank the top 3 causes: 1) Direction bias (LONG-only sources) causing systematic losses in red BTC regimes; 2) Mis-calibrated confidence leading to over-weighting low WR symbols; 3) Poor stop loss discipline causing oversized losses (overshoot >1.5R). That seems plausible.

We need to explain forensic signature: The direction bias is evident from the 7 LONG-only sources that bleed on red BTC, and the direction flip shows LONG side WR 28.5% vs SHORT side 50.4% for quan_engine_scalp. The confidence calibration is evident from the 0.99 conf signals having 17-23% WR, but the HC filter works on fresh picks. The stop loss overshoot is evident from 51.7% of loss trades overshoot >1.5R, and the HyroTrader simulation shows that.

Alternatively, we could rank the root cause as: 1) Low WR due to direction bias; 2) Poor risk management (stop loss); 3) Confidence mis-calibration. Let's decide.

We also have tracking gap: 166 strategies not captured. That could be a cause, but likely less immediate.

We need to rank by likelihood. The direction bias is a clear pattern: 7 LONG-only sources that are not adapted to regime, causing systematic losses. That's likely the biggest cause. The second is the confidence mis-calibration: the top confidence signals are low WR. The third is stop loss overshoot. So we can rank these.

We need to provide numeric thresholds for each cause: For direction bias, we can propose to zero out those sources when BTC 4h is red (e.g., BTC price below 20-period SMA on 4h). For confidence, we can propose to recalibrate confidence using a rolling WR per symbol, or to use a lower threshold (e.g., confidence < 0.7) and filter out the top tier until recalibrated. For stop loss, we can propose to enforce max overshoot of 1.0R, and reduce risk per trade to 0.25% until discipline improves.

We need to answer Q2: Kill order + replacement. The worst 3 strategies: st_fear_greed_contrarian (627 trades, 24.6% WR), non_crypto_consensus (0% WR), cta_commodity_momentum_term (8.7% WR). We need to decide which to kill first and replacement methodology. The worst by volume is st_fear_greed_contrarian, with 627 trades and -$358.82. That's the biggest contributor to loss. It's a contrarian strategy on crypto fear-greed. It has low WR. The question: is this demote-to-SHORT-only, kill entirely, or symbol-allowlist? The direction flip shows that for quan_engine_scalp, SHORT side has higher WR. But for st_fear_greed_contrarian, it's a contrarian approach that likely goes opposite to market sentiment. The data shows it's losing. The best approach is to kill it entirely (or at least disable) because its WR is too low and it's a large volume. However, we could try to demote to SHORT-only if the direction bias is causing it to be LONG heavy. But the strategy is contrarian: likely it goes against fear-greed, which could be either LONG or SHORT. But we have no direction breakdown. The best is to kill it, because it's the biggest loser. The second is non_crypto_consensus, which is dead signal (0% WR). That's easy to kill. The third is cta_commodity_momentum_term with low WR and small volume. We can kill that too, but maybe we can replace it with a more robust commodity momentum strategy. But the question is "kill first and what's the replacement methodology?" So we need to propose kill st_fear_greed_contrarian first, then replace it with a more robust strategy (maybe a trend-following CTA with proper risk management). Or we can propose a methodology: replace with a "risk-neutral" strategy that uses a 2:1 risk-reward and WR > 40% based on recent data. Or we can propose to replace it with a "dual-direction" version that uses both LONG and SHORT based on regime, with a stop loss at 1R. But we need to be specific: maybe replace it with a "trend-following" strategy on BTC 4h that uses a 20-period SMA direction filter, with WR > 45% in backtest.

We also need to consider that the system has a tracking gap of 166 strategies not captured. But the question is about kill order.

We need to give numeric thresholds: e.g., kill any strategy with WR < 30% and > 200 trades in the past 30 days. Or kill any strategy with negative PnL > $300. That would kill st_fear_greed_contrarian and maybe others. Then replace with a strategy that has WR > 45% in backtest and a risk per trade of 0.25%.

We need to be specific: "Kill st_fear_greed_contrarian immediately (it accounts for -$358.82, 627 trades, 24.6% WR). Replace it with a dual-direction trend-following strategy that trades only in the direction of the 4h BTC SMA (20-period) and uses a 1R stop, target 2R, and requires WR > 45% in the last 500 trades."

We need to answer Q3: Confidence calibration. The confidence field is anti-correlated with WR at the top tier across full history (0.99 conf → 17-23% WR symbols). But on fresh picks, high confidence filter works (HC WR 75%). So what's happening? The confidence field is polluted by stale signals or by a look-ahead bias. Possibly the confidence is based on historical performance that is not regime-adjusted, and it's being used to filter signals for all trades, but the recent picks (last two days) have high WR because the regime changed. The forensic fix: recalibrate confidence using a rolling window (e.g., 30-day) of WR per symbol, and use a dynamic threshold (e.g., confidence = WR * (1 - drawdown)). Or we can replace confidence with a "real-time edge" metric: use the past 100 trades of the symbol to compute a WR, and then filter signals where the symbol's WR > 40%. Also, we can add a regime filter: if BTC 4h is red, ignore signals with confidence > 0.8 for LONG-only sources. The fix: implement a "confidence recalibration" that resets confidence to 0.5 for all signals older than 24h, and use a "fresh signal" flag. Or we can use the HC filter as the primary filter: only accept signals with HC = 1 (i.e., the high conviction filter) and discard the confidence field entirely.

We need to propose a concrete fix: "Replace the static confidence field with a rolling 30-day WR per symbol, update it daily, and set a minimum threshold of 0.4 for new signals. For existing signals older than 24h, set confidence to 0. This will eliminate the stale confidence bias."

We need to give numeric thresholds: e.g., "Set confidence threshold to 0.6 for new signals, but only accept signals where the symbol's 30-day WR > 35%."

Alternatively, "Create a new field 'edge_score' = WR_30d * (1 - max_drawdown_30d). Use edge_score > 0.3 as filter."

We need to answer Q4: Regime gating. On red BTC 4h, 7 LONG-only sources bleed. We need to propose a concrete regime-gated allocation: which sources get 0% weight, which stay, what's the trigger signal, and how to size the switch without thrashing.

We need to identify the 7 LONG-only sources: luxalgo, dna_winner variants, ml_enhanced_* single-symbol, etc. We need to propose to zero out those sources when BTC 4h is red (e.g., BTC price < 20-period SMA on 4h). Or we can use a more robust regime indicator: BTC 4h returns < -2% in the last 4h, or BTC volatility > 2 standard deviations, or BTC price below 50-period SMA. Let's propose to use BTC 4h price relative to its 20-period SMA as the regime signal. When BTC is below SMA, it's a red regime; when above, green.

We need to propose which sources get 0% weight: the 7 LONG-only sources (luxalgo, dna_winner_v1, dna_winner_v2, ml_enhanced_1, ml_enhanced_2, ml_enhanced_3, etc.) get 0% weight in red regime. The other sources that are not LONG-only (e.g., quan_engine_scalp, quan_engine_swing, rapid_fire, etc.) stay at full weight.

We also need to propose sizing the switch: maybe reduce total exposure by 50% when regime flips, and gradually ramp up over 24h to avoid thrashing. Or we can use a "soft switch": reduce weight of LONG-only sources to 0% and increase weight of neutral sources by the same amount, but keep total exposure constant. Or we can use a "partial weighting": allocate 0% to LONG-only sources, and allocate that portion to the best performing neutral source (e.g., equity strategies). We need to propose a numeric threshold: e.g., "When BTC 4h price crosses below its 20-period SMA, set weight of LONG-only sources to 0%; when it crosses above, restore weight to 100%."

We also need to propose "how to size the switch without thrashing": we can use a 2% per hour ramp, or a 10% per day ramp, or a "gradual transition" over 4 hours.

We need to propose a concrete trigger: "BTC 4h close < 20-period SMA" for red regime, "BTC 4h close > 20-period SMA" for green regime. Or we can use "BTC 4h return < -1%" as threshold.

We also need to propose "no thrashing": we can use a " hysteresis" of 0.5% (i.e., require a 0.5% move beyond the SMA to switch). Or we can use a "delay" of 4h before switching.

We need to answer Q5: Recovery plan. We need to decide if we should rebuild from scratch or apply surgical fixes. Given the system's negative PnL and low WR, but there are bright spots (EQUITY 67% WR, some recent positive performance). The system is not entirely broken; there are some good components. So we can propose a surgical fix plan: fix the worst strategies, fix confidence, fix regime gating, fix stop loss. Then we can rebuild gradually.

We need to give a 30-60-90 day recovery plan with measurable milestones. For example:

- 30 days: Kill the worst 3 strategies, implement regime gating, recalibrate confidence, enforce stop loss discipline. Goal: improve system-wide WR to > 35%, reduce daily loss to < $100, reduce drawdown to < 5%.

- 60 days: Replace killed strategies with new trend-following strategies, increase weight of equity strategies, reduce exposure to crypto to 30% of total, increase weight of commodity strategies to 10% (but currently commodity is losing, so maybe reduce to 5%). Goal: WR > 40%, PF > 0.9, cumulative PnL > $0.

- 90 days: Evaluate new strategies, further refine confidence, add new regime filters, maybe add a "meta-strategy" that allocates based on regime and WR. Goal: WR > 45%, PF > 1.0, cumulative PnL > $2,000, drawdown < 3%.

We need to be specific: numeric thresholds for each milestone.

Alternatively, if we recommend rebuild, we need to name 3 strategy families we'd start with. But we likely recommend surgical fixes, because there are some good components. However, we could also propose a rebuild if the system is too broken. Let's see: The system has a lot of issues: low WR, direction bias, confidence mis-calibration, stop loss issues, worst strategies, commodity losing, etc. But there are bright spots: EQUITY is good, some recent positive performance. So it's not completely broken. We can propose surgical fixes. But we need to answer: "should we rebuild from scratch or apply surgical fixes?" I'd say surgical fixes, because we have some good components. But we need to justify: The system's negative PnL is largely due to a few bad strategies and regime mismatches. The equity strategies are profitable. So we can fix those issues.

Thus, answer: surgical fixes, with a 30-60-90 day plan.

Now we need to produce the answer in the required format.

We need to ensure each answer is under 900 words total. Let's try to keep each answer concise: 2-4 sentences for diagnosis, then prescriptive action with numeric thresholds.

We also need to include the final section "Top 3 most urgent fixes (this week)" listing actions by expected WR lift and implementation difficulty.

We need to rank the top 3 urgent fixes by expected WR lift and difficulty. The top urgent fixes are likely:

1. Kill st_fear_greed_contrarian (largest volume loser). Expected WR lift: maybe +2-3%? Actually killing a 24.6% WR strategy will improve overall WR because it adds low WR trades. But we need to estimate: The system has 3,500 trades, 31.1% WR. If we remove 627 trades with 24.6% WR, the remaining 2,873 trades will have a slightly higher WR. Let's compute approximate WR if we remove those trades: total wins = 0.311 * 3500 = 1088.5 wins. Losses = 3500 - 1088.5 = 2411.5. The st_fear_greed_contrarian has 627 trades, 24.6% WR => wins = 0.246 * 627 = 154.2 wins, losses = 627 - 154.2 = 472.8. So if we remove them, new wins = 1088.5 - 154.2 = 934.3, new trades = 3500 - 627 = 2873. So new WR = 934.3 / 2873 = 32.5%. So WR lifts about 1.4 percentage points. That's significant. So kill that strategy yields ~1.4% WR lift.

2. Implement regime gating for LONG-only sources: This will reduce losses in red regimes. The 7 LONG-only sources are causing systematic losses. If we zero them in red regimes, we might reduce losses by maybe $500 per week? Hard to estimate WR lift. But likely also ~1% WR.

3. Fix confidence calibration: Replace static confidence with rolling WR. This could improve WR for new signals from 44% to maybe 55%? Actually the HC filter yields 75% WR on fresh picks, but the confidence field is polluted. If we replace confidence with a rolling WR filter (e.g., only accept signals where symbol's 30-day WR > 35%), we might improve WR for those signals to maybe 55%? That could lift overall WR by maybe 2-3%? But need to be realistic. Let's estimate: The system has 2,216 trades in last week, with 26.3% WR. If we filter out low WR symbols, maybe we can improve to 35% WR. That's ~9% absolute improvement. But not all trades are filtered. But we can apply to new signals only. So maybe we can get ~2-3% WR lift.

Alternatively, the third urgent fix could be enforcing stop loss discipline: reduce risk per trade to 0.25% and enforce max overshoot of 1R. This could reduce large losses. But the question is about WR lift. Stop loss discipline may not affect WR but will reduce drawdown and improve PF.

We need to rank by expected WR lift and implementation difficulty. Let's think:

- Kill st_fear_greed_contrarian: expected WR lift ~1.4% (maybe 1-2%). Implementation difficulty: easy (just disable strategy). So high lift, low difficulty.

- Implement regime gating: expected WR lift maybe ~1-2% (maybe more). Implementation difficulty: moderate (need to add regime indicator and adjust weights). Could be done in a day.

- Fix confidence calibration: expected WR lift maybe ~2-3% (maybe more). Implementation difficulty: moderate (need to compute rolling WR, adjust filters). Could be done in a day.

- Enforce stop loss: expected WR lift maybe 0% (WR may not change), but PF will improve. Implementation difficulty: moderate (need to enforce max overshoot). Might be more difficult because it requires changes in execution.

Thus, top 3 urgent fixes: 1) Kill st_fear_greed_contrarian; 2) Implement regime gating for LONG-only sources; 3) Fix confidence calibration (replace static confidence with rolling WR). Then maybe enforce stop loss.

But the question asks: "Top 3 most urgent fixes (this week) listing the actions by expected WR lift and implementation difficulty." So we need to list three actions, with expected WR lift and difficulty. We can list:

- Kill st_fear_greed_contrarian: expected WR lift +1.4% (approx), difficulty easy.

- Implement regime gating (zero LONG-only sources on red BTC): expected WR lift +1-2%, difficulty moderate.

- Recalibrate confidence (replace static confidence with rolling 30d WR filter): expected WR lift +2-3%, difficulty moderate.

We need to also mention enforce stop loss, but we only need three. So we can include stop loss as a fourth if needed, but the question asks for top 3. So we can pick the three that are most urgent.

Now we need to produce the answer.

We need to ensure each answer is in the required format:

```
### Q{N} — {one-line takeaway}
{diagnosis in 2-4 sentences, citing the numbers above}
{prescriptive action: what specifically to do, with numeric thresholds}
```

We need to answer each question. Let's start.

We need to keep answer under 900 words. Let's try to keep each answer around 80-120 words. 5 answers => ~500-600 words. Then final section maybe ~150 words. That should be okay.

Let's start.

**Q1**: Root cause ranking. We'll rank: 1) Direction bias (LONG-only sources) causing systematic losses in red BTC regimes; 2) Confidence mis-calibration causing over-weighting low WR symbols; 3) Stop loss overshoot causing oversized losses. Provide forensic signature: The direction bias is evident from the 7 LONG-only sources bleeding on red BTC and the direction flip showing LONG side WR 28.5% vs SHORT side 50.4% for quan_engine_scalp. The confidence mis-calibration is evident from 0.99 conf signals having 17-23% WR. The stop loss overshoot is evident from 51.7% of loss trades overshoot >1.5R.

Prescriptive action: For direction bias, implement regime gating (see Q4). For confidence, replace static confidence with rolling 30-day WR per symbol (see Q3). For stop loss, enforce max overshoot of 1R and reduce risk per trade to 0.25% until overshoot < 20% (see Q5). Provide numeric thresholds: e.g., "When BTC 4h price < 20-period SMA, set weight of LONG-only sources to 0%." "Use confidence threshold < 0.6 and require symbol 30-day WR > 35%." "Enforce max stop loss overshoot 1R, reduce risk per trade to 0.25%."

But we need to answer Q1 specifically: "Root cause ranking: Given 3,500 trades at 31.1% WR / PF 0.72, what are the top 3 causes this system is net-negative? Rank by likelihood and explain the forensic signature that points to each."

So we need to list the top 3 causes, rank by likelihood, and explain forensic signature.

Thus, answer:

### Q1 — Top 3 root causes of net-negative performance

Diagnosis: The system’s net loss is driven by (1) regime‑mismatched LONG‑only sources that systematically lose when BTC is red (7 sources 99‑100% LONG, 22pp WR gap between LONG and SHORT for quan_engine_scalp); (2) a polluted confidence field that pushes capital into symbols with 17‑23% WR (0.99 conf signals) while fresh high‑conviction picks show 75% WR; (3) broken stop‑loss discipline – 51.7% of losing trades overshoot >1.5R, inflating loss size and dragging PF below 1.

Prescriptive action: (1) Implement regime gating – zero weight to LONG‑only sources when BTC 4h < 20‑period SMA (see Q4). (2) Replace static confidence with a rolling 30‑day WR per symbol; reject signals where symbol WR < 35% (see Q3). (3) Enforce a hard 1R stop, cap risk per trade at 0.25% and auto‑close any position that breaches 1.5R (see Q5).

But we need to keep answer under 900 words. Let's keep each answer concise.

Now Q2: Kill order + replacement.

We need to answer which kill first and replacement methodology. Specifically for st_fear_greed_contrarian (627 trades, 24.6% WR) – is this demote-to-SHORT-only, kill entirely, or symbol-allowlist?

We need to propose kill first: st_fear_greed_contrarian is the biggest loser, kill it. Then replace with a dual-direction trend-following strategy that trades in direction of BTC 4h SMA, with WR > 45% in backtest, risk per trade 0.25%, stop loss 1R, target 2R.

We also need to mention non_crypto_consensus (0% WR) and cta_commodity_momentum_term (8.7% WR) as also to be killed, but the question is "kill first" and "replacement methodology". So we can say "Kill st_fear_greed_contrarian immediately; replace with a regime‑filtered trend‑following strategy that trades both LONG and SHORT based on BTC 4h SMA direction, requires WR > 45% in backtest, risk 0.25% per trade, 1R stop, 2R target."

We can also mention "Kill non_crypto_consensus (0% WR) and cta_commodity_momentum_term (8.7% WR) as they are dead; replace them with a diversified momentum strategy on commodities with proper risk management."

But we need to be concise.

Let's craft answer:

### Q2 — Kill order and replacement

Diagnosis: The highest‑volume loser is `st_fear_greed_contrarian` (627 trades, 24.6% WR, -$358.82). Its WR is far below the system average and its contrarian logic is not delivering edge; the direction‑flip data shows SHORT side consistently outperforms (50.4% vs 28.5% WR for quan_engine_scalp). The other two worst strategies (`non_crypto_consensus` – 0% WR, `cta_commodity_momentum_term` – 8.7% WR) are effectively dead.

Prescriptive action: **Kill `st_fear_greed_contrarian` immediately** (it alone accounts for 31% of system losses). Replace it with a **dual‑direction trend‑following strategy** that (i) trades only in the direction of the BTC 4h SMA (20‑period), (ii) requires a backtest WR > 45% over the last 500 trades, (iii) risks 0.25% per trade, (iv) uses a hard 1R stop and 2R profit target. **Kill `non_crypto_consensus` and `cta_commodity_momentum_term` as well**; replace the latter with a **risk‑managed commodity momentum model** that filters by 30‑day WR > 35% and enforces the same 0.25%/1R rules.

Now Q3: Confidence calibration.

We need to explain what's happening: The confidence field is static and based on historical performance that is not regime-adjusted, causing top confidence signals to be low WR symbols. But the high-conviction filter works on fresh signals because it's based on recent data. So the fix: replace static confidence with a rolling WR per symbol, and only accept signals where the symbol's 30-day WR > 35% (or some threshold). Also, add a regime filter: if BTC is red, ignore high confidence signals from LONG-only sources.

We need to give numeric thresholds: e.g., "Set confidence threshold to 0.6 for new signals, but only accept signals where the symbol's 30-day WR > 35%." Or "Replace confidence with edge_score = WR_30d * (1 - max_drawdown_30d), require edge_score > 0.3."

We need to give forensic fix: "Recalibrate confidence using a rolling 30‑day WR per symbol, update daily, and discard confidence values older than 24h. Use a minimum WR threshold of 35% for any new signal."

Let's craft answer:

### Q3 — Confidence calibration paradox

Diagnosis: The static confidence field is polluted by stale historical WR that does not reflect current regime; the 0.99‑confidence tier points at symbols with 17‑23% WR, while the high‑conviction (HC) filter that uses fresh, rolling data yields 75% WR on recent picks. This mismatch produces a false “top‑conviction” signal that draws capital into low‑edge symbols.

Prescriptive action: **Replace static confidence with a rolling 30‑day WR per symbol** (computed daily). **Reject any signal where the symbol’s 30‑day WR < 35%** or where the signal age > 24 h (set confidence to 0 for stale entries). Optionally, create an “edge_score = WR_30d × (1 – max_drawdown_30d)” and accept only edge_score > 0.3. This restores the predictive power seen in the HC filter and eliminates the anti‑correlation between confidence and WR.

Now Q4: Regime gating.

We need to propose a concrete regime-gated allocation: which sources get 0% weight, which stay, what's the trigger signal, and how to size the switch without thrashing.

We need to identify the 7 LONG-only sources: luxalgo, dna_winner variants, ml_enhanced_* single-symbol, etc. We need to propose to zero them when BTC is red (BTC 4h price < 20-period SMA). The other sources (quan_engine_scalp, quan_engine_swing, rapid_fire, etc.) stay. The trigger: BTC 4h close < 20-period SMA (red), > 20-period SMA (green). To avoid thrashing, we can use a hysteresis of 0.5% (i.e., require a 0.5% move beyond the SMA to switch) and a 4‑hour delay before weight change. We can also ramp the weight change over 4 hours (i.e., reduce weight gradually). Alternatively, we can use a "soft switch": reduce weight of LONG-only sources by 50% when regime flips, then fully zero after 4h.

We need to propose sizing: "When regime flips, reduce total exposure by 10% and reallocate to neutral sources (e.g., equity strategies)."

But we need to be specific: "Zero weight to LONG‑only sources when BTC 4h < 20‑period SMA; restore to 100% when BTC 4h > 20‑period SMA. Use a 0.5% hysteresis and a 4‑hour delay to avoid thrashing. During the transition, scale the weight linearly over 4 hours."

Let's craft answer:

### Q4 — Regime‑gated allocation

Diagnosis: Seven sources are hard‑coded LONG‑only (luxalgo, dna_winner_v1/v2, ml_enhanced_*). On a red BTC 4h regime they systematically lose, as shown by the 22pp WR gap between LONG and SHORT for quan_engine_scalp and the April 17‑18 drawdown. The remaining sources are direction‑neutral or SHORT‑biased and should remain active.

Prescriptive action: **Trigger**: Use BTC 4h close versus its 20‑period SMA (red = price < SMA, green = price > SMA). **Weighting**: Set weight of the 7 LONG‑only sources to **0%** when red, restore to **100%** when green. **Hysteresis**: Require a 0.5% move beyond the SMA before switching (i.e., red when price < SMA − 0.5%, green when price > SMA + 0.5%). **Ramp**: Change weights linearly over 4 hours to avoid thrashing. **Sizing**: Keep total exposure constant – the weight taken from LONG‑only sources is re‑allocated to the best‑performing neutral source (currently EQUITY, 67% WR). This ensures no sudden change in overall portfolio risk.

Now Q5: Recovery plan.

We need to decide if we should rebuild from scratch or apply surgical fixes. We can propose surgical fixes: kill worst strategies, implement regime gating, recalibrate confidence, enforce stop loss, increase weight in equity, reduce crypto exposure, etc.

We need to give a 30-60-90 day recovery plan with measurable milestones. For each timeframe, we need to specify actions and numeric goals: e.g., "30 days: kill worst 3 strategies, implement regime gating, recalibrate confidence, enforce stop loss. Goal: system-wide WR > 35%, daily loss < $100, drawdown < 5%."

We also need to answer if we recommend rebuild. We'll recommend surgical fixes, because we have some profitable components (EQUITY, some recent positive performance). We'll propose a plan.

Let's craft answer:

### Q5 — Recovery plan

Diagnosis: The system is not wholly broken – EQUITY strategies show 67% WR and the recent 48h window is +$111. The losses stem from a few high‑volume losers, regime‑mismatched LONG‑only sources, polluted confidence, and lax stop‑loss discipline. A targeted, surgical fix can recover profitability without a full rebuild.

Prescriptive action: **30‑day (stabilise)**: (i) Kill `st_fear_greed_contrarian`, `non_crypto_consensus`, `cta_commodity_momentum_term`; (ii) activate regime gating (zero LONG‑only sources when BTC 4h < SMA); (iii) replace static confidence with rolling 30‑day WR filter (WR ≥ 35%); (iv) enforce max 1R stop, risk per trade ≤ 0.25%. **Milestone**: system‑wide WR ≥ 35%, daily P&L ≥ ‑$100, max drawdown ≤ 5%.

**60‑day (re‑weight)**: (i) Replace killed strategies with dual‑direction trend‑following models (BTC‑SMA filtered, WR ≥ 45% in backtest); (ii) increase EQUITY weight to 40% of portfolio, reduce CRYPTO to ≤ 30%; (iii) add a modest COMMODITY allocation (≤ 10%) only if 30‑day WR > 35%; (iv) re‑run confidence recalibration weekly. **Milestone**: WR ≥ 40%, PF ≥ 0.9, cumulative P&L ≥ $0.

**90‑day (optimise)**: (i) Deploy a meta‑allocator that dynamically shifts weight between regimes based on rolling 30‑day WR and drawdown; (ii) introduce a “stop‑loss‑audit” that auto‑closes positions exceeding 1.5R and reduces risk per trade to 0.20% for any strategy with > 20% overshoot; (iii) back‑test and paper‑trade new strategy families (e.g., volatility‑breakout, mean‑reversion on EQUITY). **Milestone**: WR ≥ 45%, PF ≥ 1.0, cumulative P&L ≥ $2 k, max drawdown ≤ 3%.

If at any stage WR falls below 30% for > 14 days, revert to the 30‑day baseline and re‑evaluate.

Now final section: Top 3 most urgent fixes (this week) with expected WR lift and implementation difficulty.

We need to list three actions, with expected WR lift and difficulty. Let's list:

1. Kill `st_fear_greed_contrarian` (largest loser). Expected WR lift: +1.4% (approx). Implementation difficulty: easy (disable strategy).

2. Implement regime gating (zero LONG‑only sources on red BTC). Expected WR lift: +1‑2% (approx). Implementation difficulty: moderate (add SMA filter and weight adjustment).

3. Recalibrate confidence (replace static confidence with rolling 30‑day WR filter). Expected WR lift: +2‑3% (approx). Implementation difficulty: moderate (compute rolling WR, adjust filters).

We can also include stop loss enforcement, but we need only three. So we can list the above.

We need to provide numeric expected WR lift. We can estimate: Removing 627 trades with 24.6% WR from 31.1% WR lifts to ~32.5% WR => +1.4% absolute. Regime gating could reduce losses from LONG‑only sources; if they constitute ~20% of trades and have WR ~20% lower than the rest, removing them could lift WR by maybe 1-2% absolute. Recalibrating confidence could improve WR on new signals from 44% to maybe 60% (approx), which could lift overall WR by ~2% absolute. So we can list those.

We need to also mention difficulty: easy, moderate, moderate.

Now we need to format final section.

We need to ensure total answer is under 900 words. Let's count approximate words.

We have Q1: about 120 words. Q2: about 130 words. Q3: about 110 words. Q4: about 120 words. Q5: about 180 words. That's ~660 words. Plus final section: maybe 80 words. That's ~740. Under 900. Good.

Now we need to ensure each answer is formatted correctly: "### Q{N} — {one-line takeaway}" then diagnosis then prescriptive action.

We need to ensure we have the one-line takeaway for each question. Let's think: Q1: "Top 3 root causes of net-negative performance". Q2: "Kill worst strategy, replace with regime‑filtered trend‑following model". Q3: "Replace static confidence with rolling WR filter". Q4: "Zero LONG‑only sources on red BTC, use SMA trigger with hysteresis". Q5: "Surgical 30‑60‑90 day recovery plan with milestones".

Now we need to produce final answer.

Let's write each answer accordingly.

We need to ensure each answer is concise, but includes the diagnosis and prescriptive action with numeric thresholds.

Let's write each answer.

---

**Answer:**

```
### Q1 — Top 3 root causes of net‑negative performance
The system’s $1,134 loss is driven by (1) regime‑mismatched LONG‑only sources that bleed when BTC is red – 7 sources are 99‑100% LONG and the LONG side of quan_engine_scalp shows a 22pp WR gap (28.5% vs 50.4%); (2) a static confidence field that routes capital to symbols with 17‑23% WR (0.99‑conf tier) while fresh high‑conviction picks deliver 75% WR; (3) broken stop‑loss discipline – 51.7% of losing trades overshoot >1.5R, inflating loss size and dragging PF below 1. 
Prescriptive action: (1) Implement regime gating – zero weight to LONG‑only sources when BTC 4h < 20‑period SMA (see Q4). (2) Replace static confidence with a rolling 30‑day WR per symbol; reject signals where symbol WR < 35% (see Q3). (3) Enforce a hard 1R stop, cap risk per trade at 0.25% and auto‑close any position breaching 1.5R (see Q5).

### Q2 — Kill order + replacement
The highest‑volume loser is `st_fear_greed_contrarian` (627 trades, 24.6% WR, –$358.82). Its WR is far below the system average and the direction‑flip data shows SHORT side consistently outperforms. The other two worst strategies (`non_crypto_consensus` – 0% WR, `cta_commodity_momentum_term` – 8.7% WR) are effectively dead. 
Prescriptive action: **Kill `st_fear_greed_contrarian` immediately** – it alone accounts for ~31% of system losses. Replace it with a **dual‑direction trend‑following model** that (i) trades only in the direction of the BTC 4h SMA (20‑period), (ii) requires a backtest WR > 45% over the last 500 trades, (iii) risks 0.25% per trade, (iv) uses a hard 1R stop and 2R profit target. **Kill `non_crypto_consensus` and `cta_commodity_momentum_term`**; replace the latter with a **risk‑managed commodity momentum model** that filters by 30‑day WR > 35% and enforces the same 0.25%/1R rules.

### Q3 — Confidence calibration paradox
The static confidence field is polluted by stale historical WR that does not reflect current regime; the 0.99‑confidence tier points at symbols with 17‑23% WR, while the high‑conviction (HC) filter that uses fresh, rolling data yields 75% WR on recent picks. This mismatch produces a false “top‑conviction” signal that draws capital into low‑edge symbols. 
Prescriptive action: **Replace static confidence with a rolling 30‑day WR per symbol** (computed daily). **Reject any signal where the symbol’s 30‑day WR < 35%** or where the signal age > 24 h (set confidence to 0 for stale entries). Optionally, create an “edge_score = WR_30d × (1 – max_drawdown_30d)” and accept only edge_score > 0.3. This restores the predictive power seen in the HC filter and eliminates the anti‑correlation between confidence and WR.

### Q4 — Regime‑gated allocation
Seven sources are hard‑coded LONG‑only (luxalgo, dna_winner_v1/v2, ml_enhanced_*). On a red BTC 4h regime they systematically lose, as shown by the 22pp WR gap between LONG and SHORT for quan_engine_scalp and the April 17‑18 drawdown. The remaining sources are direction‑neutral or SHORT‑biased and should remain active. 
Prescriptive action: **Trigger**: Use BTC 4h close versus its 20‑period SMA (red = price < SMA, green = price > SMA). **Weighting**: Set weight of the 7 LONG‑only sources to **0%** when red, restore to **100%** when green. **Hysteresis**: Require a 0.5% move beyond the SMA before switching (i.e., red when price < SMA − 0.5%, green when price > SMA + 0.5%). **Ramp**: Change weights linearly over 4 hours to avoid thrashing. **Sizing**: Keep total exposure constant – the weight taken from LONG‑only sources is re‑allocated to the best‑performing neutral source (currently EQUITY, 67% WR). This ensures no sudden change in overall portfolio risk.

### Q5 — Recovery plan
The system is not wholly broken – EQUITY strategies show 67% WR and the recent 48h window is +$111. The losses stem from a few high‑volume losers, regime‑mismatched LONG‑only sources, polluted confidence, and lax stop‑loss discipline. A targeted, surgical fix can recover profitability without a full rebuild. 
Prescriptive action: **30‑day (stabilise)**: (i) Kill `st_fear_greed_contrarian`, `non_crypto_consensus`, `cta_commodity_momentum_term`; (ii) activate regime gating (zero LONG‑only sources when BTC 4h < SMA); (iii) replace static confidence with rolling 30‑day WR filter (WR ≥ 35%); (iv) enforce max 1R stop, risk per trade ≤ 0.25%. **Milestone**: system‑wide WR ≥ 35%, daily P&L ≥ ‑$100, max drawdown ≤ 5%. 
**60‑day (re‑weight)**: (i) Replace killed strategies with dual‑direction trend‑following models (BTC‑SMA filtered, WR ≥ 45% in backtest); (ii) increase EQUITY weight to 40% of portfolio, reduce CRYPTO to ≤ 30%; (iii) add a modest COMMODITY allocation (≤ 10%) only if 30‑day WR > 35%; (iv) re‑run confidence recalibration weekly. **Milestone**: WR ≥ 40%, PF ≥ 0.9, cumulative P&L ≥ $0. 
**90‑day (optimise)**: (i) Deploy a meta‑allocator that dynamically shifts weight between regimes based on rolling 30‑day WR and drawdown; (ii) introduce a “stop‑loss‑audit” that auto‑closes positions exceeding 1.5R and reduces risk per trade to 0.20% for any strategy with > 20% overshoot; (iii) back‑test and paper‑trade new strategy families (e.g., volatility‑breakout, mean‑reversion on EQUITY). **Milestone**: WR ≥ 45%, PF ≥ 1.0, cumulative P&L ≥ $2 k, max drawdown ≤ 3%. 
If at any stage WR falls below 30% for > 14 days, revert to the 30‑day baseline and re‑evaluate.

### Top 3 most urgent fixes (this week)
1. **Kill `st_fear_greed_contrarian`** – Expected WR lift: +1.4 pp (removing 627 trades with 24.6% WR lifts system WR from 31.1% to ~32.5%). **Difficulty**: easy (disable strategy).  
2. **Implement regime gating** (zero LONG‑only sources on red BTC 4h) – Expected WR lift: +1‑2 pp (removing regime‑mismatched trades). **Difficulty**: moderate (add SMA trigger, weight logic, 4‑hour ramp).  
3. **Recalibrate confidence** (replace static confidence with rolling 30‑day WR filter, reject WR < 35%) – Expected WR lift: +2‑3 pp (improving new‑signal WR from ~44% to ~60%). **Difficulty**: moderate (compute rolling WR, adjust filter logic).  

These three actions target the biggest loss drivers, can be deployed within a week, and together should lift system‑wide WR above 35% and halt the $1,134 bleed.
```
...done thinking.

### Q1 — Top 3 root causes of net‑negative performance  
The system’s $1,134 loss is driven by (1) regime‑mismatched LONG‑only sources that bleed when BTC is red – 7 sources are 99‑100% LONG and the LONG side of quan_engine_scalp shows a 22pp WR gap (28.5% vs 50.4%); (2) a static confidence field that routes capital to symbols with 17‑23% WR (0.99‑conf tier) while fresh high‑conviction picks deliver 75% WR; (3) broken stop‑loss discipline – 51.7% of losing trades overshoot >1.5R, inflating loss size and dragging PF below 1.  
**Prescriptive action:** (1) Implement regime gating – zero weight to LONG‑only sources when BTC 4h < 20‑period SMA (see Q4). (2) Replace static confidence with a rolling 30‑day WR per symbol; reject signals where symbol WR < 35% (see Q3). (3) Enforce a hard 1R stop, cap risk per trade at 0.25% and auto‑close any position breaching 1.5R (see Q5).  

### Q2 — Kill order + replacement  
The highest‑volume loser is `st_fear_greed_contrarian` (627 trades, 24.6% WR, –$358.82). Its WR is far below the system average and the direction‑flip data shows SHORT side consistently outperforms. The other two worst strategies (`non_crypto_consensus` – 0% WR, `cta_commodity_momentum_term` – 8.7% WR) are effectively dead.  
**Prescriptive action:** **Kill `st_fear_greed_contrarian` immediately** – it alone accounts for ~31% of system losses. Replace it with a **dual‑direction trend‑following model** that (i) trades only in the direction of the BTC 4h SMA (20‑period), (ii) requires a backtest WR > 45% over the last 500 trades, (iii) risks 0.25% per trade, (iv) uses a hard 1R stop and 2R profit target. **Kill `non_crypto_consensus` and `cta_commodity_momentum_term`**; replace the latter with a **risk‑managed commodity momentum model** that filters by 30‑day WR > 35% and enforces the same 0.25%/1R rules.  

### Q3 — Confidence calibration paradox  
The static confidence field is polluted by stale historical WR that does not reflect current regime; the 0.99‑confidence tier points at symbols with 17‑23% WR, while the high‑conviction (HC) filter that uses fresh, rolling data yields 75% WR on recent picks. This mismatch produces a false “top‑conviction” signal that draws capital into low‑edge symbols.  
**Prescriptive action:** **Replace static confidence with a rolling 30‑day WR per symbol** (computed daily). **Reject any signal where the symbol’s 30‑day WR < 35%** or where the signal age > 24 h (set confidence to 0 for stale entries). Optionally, create an “edge_score = WR_30d × (1 – max_drawdown_30d)” and accept only edge_score > 0.3. This restores the predictive power seen in the HC filter and eliminates the anti‑correlation between confidence and WR.  

### Q4 — Regime‑gated allocation  
Seven sources are hard‑coded LONG‑only (luxalgo, dna_winner_v1/v2, ml_enhanced_*). On a red BTC 4h regime they systematically lose, as shown by the 22pp WR gap between LONG and SHORT for quan_engine_scalp and the April 17‑18 drawdown. The remaining sources are direction‑neutral or SHORT‑biased and should remain active.  
**Prescriptive action:** **Trigger:** Use BTC 4h close versus its 20‑period SMA (red = price < SMA, green = price > SMA). **Weighting:** Set weight of the 7 LONG‑only sources to **0%** when red, restore to **100%** when green. **Hysteresis:** Require a 0.5% move beyond the SMA before switching (i.e., red when price < SMA − 0.5%, green when price > SMA + 0.5%). **Ramp:** Change weights linearly over 4 hours to avoid thrashing. **Sizing:** Keep total exposure constant – the weight taken from LONG‑only sources is re‑allocated to the best‑performing neutral source (currently EQUITY, 67% WR). This ensures no sudden change in overall portfolio risk.  

### Q5 — Recovery plan  
The system is not wholly broken – EQUITY strategies show 67% WR and the recent 48h window is +$111. The losses stem from a few high‑volume losers, regime‑mismatched LONG‑only sources, polluted confidence, and lax stop‑loss discipline. A targeted, surgical fix can recover profitability without a full rebuild.  
**Prescriptive action:** **30‑day (stabilise)**: (i) Kill `st_fear_greed_contrarian`, `non_crypto_consensus`, `cta_commodity_momentum_term`; (ii) activate regime gating (zero LONG‑only sources when BTC 4h < SMA); (iii) replace static confidence with rolling 30‑day WR filter (WR ≥ 35%); (iv) enforce max 1R stop, risk per trade ≤ 0.25%. **Milestone:** system‑wide WR ≥ 35%, daily P&L ≥ ‑$100, max drawdown ≤ 5%.  
**60‑day (re‑weight)**: (i) Replace killed strategies with dual‑direction trend‑following models (BTC‑SMA filtered, WR ≥ 45% in backtest); (ii) increase EQUITY weight to 40% of portfolio, reduce CRYPTO to ≤ 30%; (iii) add a modest COMMODITY allocation (≤ 10%) only if 30‑day WR > 35%; (iv) re‑run confidence recalibration weekly. **Milestone:** WR ≥ 40%, PF ≥ 0.9, cumulative P&L ≥ $0.  
**90‑day (optimise)**: (i) Deploy a meta‑allocator that dynamically shifts weight between regimes based on rolling 30‑day WR and drawdown; (ii) introduce a “stop‑loss‑audit” that auto‑closes positions exceeding 1.5R and reduces risk per trade to 0.20% for any strategy with > 20% overshoot; (iii) back‑test and paper‑trade new strategy families (e.g., volatility‑breakout, mean‑reversion on EQUITY). **Milestone:** WR ≥ 45%, PF ≥ 1.0, cumulative P&L ≥ $2 k, max drawdown ≤ 3%.  
If at any stage WR falls below 30% for > 14 days, revert to the 30‑day baseline and re‑evaluate.  

### Top 3 most urgent fixes (this week)
1. **Kill `st_fear_greed_contrarian`** – Expected WR lift: +1.4 pp (removing 627 trades with 24.6% WR lifts system WR from 31.1% to ~32.5%). **Difficulty:** easy (disable strategy).  
2. **Implement regime gating** (zero LONG‑only sources on red BTC 4h) – Expected WR lift: +1‑2 pp (removing regime‑mismatched trades). **Difficulty:** moderate (add SMA trigger, weight logic, 4‑hour ramp).  
3. **Recalibrate confidence** (replace static confidence with rolling 30‑day WR filter, reject WR < 35%) – Expected WR lift: +2‑3 pp (improving new‑signal WR from ~44% to ~60%). **Difficulty:** moderate (compute rolling WR, adjust filter logic).  

These three actions target the biggest loss drivers, can be deployed within a week, and together should lift system‑wide WR above 35% and halt the $1,134 bleed.

