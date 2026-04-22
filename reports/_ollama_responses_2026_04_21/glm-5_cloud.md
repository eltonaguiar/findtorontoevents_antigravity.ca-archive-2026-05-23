Thinking...
The user wants a senior quant diagnosis of a trading system that is currently losing money.
The provided data is detailed:
- Overall system: 3,500 trades, 31.1% Win Rate (WR), Profit Factor (PF) 0.72, PnL -$1,134.
- Recent windows: 48h (positive), 7d (negative), 14d (negative).
- Worst strategies: `st_fear_greed_contrarian` (Crypto, low WR), `non_crypto_consensus` (dead), `cta_commodity_momentum_term` (low WR).
- Worst symbols: EURJPY, HG=F, AVAXUSDT.
- Directional flip: `quan_engine_scalp` LONGs losing, SHORTs winning (large spread). `rapid_fire` symbol variance.
- Calibration paradox: High confidence (0.99) correlates with low WR historically, but works on fresh small samples. This suggests "overfitting" or "label leakage" in the confidence calculation, or the model learning bad historical patterns that haven't been updated, but recent market regime shift makes the *current* HC signals (perhaps manual or different logic) good.
- Direction bias: 7 sources are 100% LONG-only. In a red BTC regime, they bleed.
- Risk management: Prop firm sim blew up (-7.62% daily DD). 51.7% of loss trades overshoot SL by >1.5R. This is a critical execution/risk control failure.
- HyroTrader specific: Stop loss discipline is the issue, not direction.
- Pattern: Commodities 0% WR recently. Crypto dragging PnL. Equity bright spot.
- Concentration: `multi_asset_copytrader` is 37% of picks.

I need to answer 5 specific questions with concrete diagnoses, citing numbers, no hedging.
Format must be strictly followed.
Constraint: Under 900 words.

**Drafting the response:**

**Q1: Root cause ranking**
The system-wide 31.1% WR and PF 0.72 are abysmal.
Cause 1: **Broken Risk Execution (SL Ignorance)**. The HyroTrader data shows 51.7% of loss trades overshoot SL by >1.5R. If you lose 1.5R on losses and take 1R on wins (or less), the math destroys the account even if the signal edge was neutral. A 31% WR is only viable with massive payoff ratios (which aren't evident in PF 0.72). The overshoot explains the massive drag.
Cause 2: **Regime-Blind Long Bias**. 7 sources are 99-100% Long-only. In a red BTC regime (presumably the recent context given the 7d losses), these sources "bleed systematically." The `quan_engine_scalp` data (Long 28.5% WR vs Short 50.4%) confirms the short side is where the edge is, but the system is pumping longs.
Cause 3: **Garbage Strategy Concentration**. `st_fear_greed_contrarian` is 627 trades (18% of volume) at 24.6% WR. It's dragging the denominator significantly.

**Q2: Kill order**
First Kill: `st_fear_greed_contrarian`. It has volume (627 trades) and a sub-random WR (24.6%). Contrarian strategies often fail in momentum crashes or get chopped up in ranges. The WR is too low to fix with sizing; the signal is noise. Kill immediately.
Second Kill: `non_crypto_consensus`. 0% WR, 88 trades. It's dead code. Waste of compute/fees.
Third Kill/Demote: `cta_commodity_momentum_term`. 8.7% WR. Commodities are currently 0% WR in the recent window. This asset class is toxic right now.
Methodology: For `st_fear_greed_contrarian`, don't just flip to short—randomness doesn't invert well. Kill it. Replace volume with the `quan_engine_scalp` SHORT side (50.4% WR) or increase allocation to EQUITY strategies (67% WR).

**Q3: Confidence calibration**
The paradox: 0.99 confidence maps to 17-23% WR historically, but HC works on fresh picks (75% WR).
Diagnosis: **Label Leakage / Overfitting on Noise**. The confidence metric is likely calculated on training data where "certainty" was derived from high volatility moves that actually resulted in reversals (hence the low WR on high confidence). The model is confident about losing patterns (e.g., "This looks exactly like a breakout!" -> fails).
However, the *fresh* HC signals working suggests a recent manual adjustment or a specific sub-model is actually accurate, while the legacy backfilled confidence scores are junk. The "upstream pollution" is likely using "signal age" or "frequency" as a proxy for confidence, where stale signals (high confidence due to persistence?) are losers.
Fix: Re-calibrate confidence only on rolling 14d performance. If a source/sub-strategy has <40% WR, its confidence score must be hardcoded to 0.0 regardless of model output.

**Q4: Regime gating**
7 sources are Long-only. BTC is red.
Action: Implement a BTC 4h trend filter (e.g., price < 200EMA or similar standard).
Trigger: If BTC 4h closes below Trend Line -> **Halt** the 7 Long-only sources. Zero weight.
Stay: EQUITY strategies (67% WR bright spot) and `quan_engine_scalp` SHORT side.
Sizing: Hard switch. No ramp down. These Long-only sources are bleeding cash (negative skew). Thrashing is better than bleeding. The `st_fear_greed_contrarian` should already be dead, but for the remaining Longs, they must be gated.

**Q5: Recovery plan**
The realized loss is small ($1,134), but the Sharpe/WR is unacceptable.
Verdict: **Surgical Fixes**, not full rebuild. The data shows pockets of alpha (Shorts, Equities, specific symbols like ENJUSDT).
Plan:
- 30 Days: Implement Risk Logic (fix SL overshoot). Kill `st_fear_greed_contrarian` and `non_crypto_consensus`. Implement BTC Regime Gate for Long-onlys. Target: Bring WR > 40%.
- 60 Days: Re-calibrate Confidence field. Shift volume from Crypto to Equities (current bright spot). Target: PF > 1.0.
- 90 Days: Re-activate killed strategies only if logic is re-written for Short-bias.
Recovery families: Focus on `quan_engine_scalp` (Short), EQUITY momentum, and fix the SL execution logic.

**Top 3 Urgent Fixes:**
1. Fix SL Execution (Overshoot 1.5R -> catastrophic loss).
2. Kill `st_fear_greed_contrarian` (Volume drag).
3. Gate Long-only strategies (Regime bias).

Refining the confidence answer:
The user mentions "confidence field upstream is polluted".
Why would high confidence correlate with low WR?
Maybe confidence is based on "number of confluent indicators" but the indicators are all correlated and wrong in this regime?
Or, confidence is derived from "move magnitude potential" where it chases large green candles that immediately reverse (classic 'pump and dump' victim).
The "fresh picks" working suggests the *real-time* generation is okay, but the historical labeling is wrong.
Actually, the prompt says: "The dashboard's top-conviction tier is pointing at the losing-est symbols." This implies the model is assigning high confidence to volatile, losing assets (like AVAXUSDT, OPUSDT).
The fix: Invert the confidence logic for volatile crypto assets or cap confidence on assets with <35% rolling WR.

Let's write the response within the constraints.
Word count check:
Q1: ~100 words.
Q2: ~100 words.
Q3: ~100 words.
Q4: ~100 words.
Q5: ~100 words.
Summary: ~50 words.
Total ~550 words. Safe.

Specifics to cite:
- 31.1% WR, PF 0.72.
- 51.7% overshoot on SL.
- 627 trades in `st_fear_greed_contrarian`.
- 7 long-only sources.
- 0.99 conf vs 17-23% WR.

Diagnosis Q1:
1. **Execution Risk Failure (SL Ignorance)**: The HyroTrader data shows 51.7% of losses overshoot SL by >1.5R. A 31.1% WR implies an average winner needs to be >2.2x average loser to break even (PF 0.72 shows it isn't). The massive SL slippage destroys the R-multiple distribution.
2. **Toxic Strategy Concentration**: `st_fear_greed_contrarian` (627 trades, 24.6% WR) is 18% of total volume. It functions as a drag anchor.
3. **Regime-Blind Long Bias**: 7 sources are 100% Long in a red BTC environment. `quan_engine_scalp` LONGs win 28.5% vs SHORTs 50.4%. The system is swimming upstream.

Diagnosis Q2:
- Kill `st_fear_greed_contrarian` immediately. 24.6% WR is statistically significant failure over 627 trades. Replacing it with the inverse (Short) is risky; better to allocate capital to EQUITY (67% WR) or the `quan_engine_scalp` SHORT side (50.4% WR).
- Kill `non_crypto_consensus` (dead signal).
- Kill `cta_commodity_momentum_term` (8.7% WR).
Methodology: Hard cut. No "paper trading" these specific losers. The edge is negative.

Diagnosis Q3:
- The confidence metric is overfitted to "confluence of breakout signals" on assets that exhibit "fakeout" behavior (low WR symbols like OPUSDT).
- The fact that fresh HC signals work (75% WR) suggests the *live* logic differs from the *historical scoring*, OR the market regime flipped where old "confident" setups now fail (breakout fail), but new ones haven't accumulated enough stats to drag down the score yet.
- Forensic fix: Apply a **Penalty Decay** on confidence for any symbol with <40% rolling 30d WR. If historical WR < 40%, Confidence cap = 0.5. This forces the system to ignore "confident" signals on proven losers.

Diagnosis Q4:
- Gating: BTC 4h Regime Filter.
- When BTC < 200 EMA (or similar bear trigger): Weight = 0 for the 7 Long-only sources.
- Allocation shift: Move that 60% Long exposure to `quan_engine_scalp` SHORT side or EQUITY strategies.
- Trigger: Daily close below key support or 4h trend flip.
- No half-measures. The "HALT" alert on April 17 was ignored ("execution proceeded anyway"). The automation must honor the HALT flag programmatically.

Diagnosis Q5:
- Surgical fixes. The -$1,134 is recoverable; the system has alpha in Shorts/Equities.
- 30 Days: Fix SL execution (cap overshoot at 1.1R via hard limits). Kill 3 worst strategies. Target WR > 38%.
- 60 Days: Rebalance Asset Class (reduce Crypto/Comm, raise Equity). Target PF > 1.0.
- 90 Days: Revisit Confidence scoring with penalty decay. Target PnL recovery to +$500.

Final check on "HyroTrader prop-firm simulation":
51.7% overshoot > 1.5R. This is massive.
If a trade is 1R risk, and loses 1.5R, you lose 50% more.
With 31% WR (69% loss rate), that 1.5x penalty is devastating.
(0.31 * W) - (0.69 * 1.5L) ... definitely negative.

Final check on "Top 3 fixes".
1. SL Enforcement.
2. Strategy Culling.
3. Long-bias Gating.

Formatting check:
Response format strictly followed.
Under 900 words.
No hedging.

Drafting content now.
...done thinking.

### Q1 — Root cause ranking
**1. Execution/Risk Management Failure (SL Ignorance).** The HyroTrader data shows **51.7% of loss trades overshoot SL by >1.5R**. A 31.1% WR requires a strict risk profile to survive; instead, the system takes full-sized losses (or worse) on 70% of trades. This is the primary driver of the negative PF (0.72). The stop-loss discipline is broken upstream—likely gap risk on Crypto or ignored execution logic.
**2. Toxic Strategy Concentration.** `st_fear_greed_contrarian` alone is 18% of volume (627 trades) with a **24.6% WR**. This single strategy acts as a black hole, dragging system-wide win rate below random. One high-volume garbage strategy renders the portfolio mathematically impossible to profit.
**3. Regime-Blind Long Bias.** With 7 sources at **99-100% LONG-only** and `quan_engine_scalp` LONGs winning only **28.5%** vs SHORTs at **50.4%**, the system is structurally misaligned with the current market regime. You are paying to be long in a short-favored environment.

### Q2 — Kill order + replacement
**Kill Immediately:** `st_fear_greed_contrarian`. 627 trades at 24.6% WR is statistically significant negative edge. Do not demote to SHORT-only; the signal is likely noise-based and inversion will not yield the inverse WR. Kill it now.
**Kill Immediately:** `non_crypto_consensus` (0% WR, dead signal) and `cta_commodity_momentum_term` (8.7% WR). They add clutter and drawdown.
**Replacement Methodology:** Re-allocate the 18% volume from `st_fear_greed_contrarian` to **EQUITY strategies** (67% WR bright spot) and the **SHORT side of `quan_engine_scalp`** (50.4% WR). Shift risk exposure from low-WR Crypto to high-WR Equity until Crypto WR > 45%.

### Q3 — Confidence calibration
**Diagnosis:** The confidence field is **inversely correlated with edge** because it is overfitting to "confluence" on historically volatile assets (OPUSDT, LINKUSDT). The model assigns 0.99 confidence to assets that move significantly (high volatility), but those moves (17-23% WR) are actually noise/fakeouts. High confidence is currently a proxy for "High Volatility/Chop," not "High Probability."
**Forensic Fix:** Force a **Confidence Cap** on any symbol with <35% rolling 7-day WR. If `OPUSDT` WR is 17%, max confidence allowed is 0.35. This prevents the system from taking "high conviction" bets on proven losers. The fresh HC signals work (75% WR) because they haven't been polluted by the historical backtest bias yet—apply the cap to fix the upstream pollution.

### Q4 — Regime gating
**Proposal:** Implement a **BTC 4h Trend Filter**.
- **Trigger:** If BTC 4h closes below the 200 EMA (or similar "Red Regime" proxy), trigger `DAILY_LOSS HALT` on all 7 LONG-only sources (luxalgo, dna_winner, etc.).
- **Weighting:** Set allocation to 0% for Long-only sources in Red Regime. Maintain 100% allocation to `quan_engine_scalp` SHORT side and EQUITY strategies.
- **Sizing:** Hard switch, no ramping. The April 17 `HALT` alert was ignored ("execution proceeded anyway"); this must be hardcoded into the execution engine. The 34pp spread on `quan_engine_swing` (Long 26% vs Short 60%) confirms the short side is the only viable play in this regime.

### Q5 — Recovery plan
**Verdict:** Surgical fixes. The bright spots (Equity 67% WR, Short-side edge) prove the infrastructure works; the losses are localized to bad strategy selection and risk controls.
**30-Day:** Fix SL Execution (cap overshoot to <1.1R via hard limits). Kill 3 worst strategies. Enforce Regime Gate on Longs. **Target: WR > 40%, PF > 1.0.**
**60-Day:** Re-calibrate Confidence scoring with WR-based capping. Reduce Crypto allocation by 50%. **Target: System PnL positive.**
**90-Day:** Re-deploy capital into `multi_asset_copytrader` only after concentration limits (<15% per source) are enforced. **Target: Recover -$1,134 drawdown.**

### Top 3 most urgent fixes (this week)
1. **Hard Stop-Loss Enforcement (Fix the 1.5R Overshoot).** Expected WR Lift: +5-8%. Difficulty: Medium (requires execution engine update). *This stops the bleeding on the HyroTrader prop account immediately.*
2. **Kill `st_fear_greed_contrarian`.** Expected WR Lift: +3-4% (volume weighted). Difficulty: Low (one-line config change). *Removes the single largest drag on performance.*
3. **Implement BTC Regime Gate (Long-only HALT).** Expected WR Lift: +2-3%. Difficulty: Low. *Aligns the 7 bleeding sources with market reality.*

