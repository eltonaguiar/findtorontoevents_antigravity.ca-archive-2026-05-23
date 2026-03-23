# World-Class Practices for Crypto Regime Detection

Reference style: closer to an AQR / Bridgewater research memo than indicator marketing.

## Bottom Line

World-class crypto regime detection is not a single bull/bear switch.

The robust version is a state-estimation stack with three layers:

1. **Directional regime**: bull, neutral, bear.
2. **Risk regime**: calm, volatile, stressed, crisis.
3. **Valuation / flow overlay**: cheap vs expensive, accumulation vs distribution, spot-led vs leverage-led.

The production label should usually be a combination such as `bull-calm`, `bull-frothy`, `neutral-chop`, or `bear-panic`.

That separation is a synthesis from the sources below. It is the cleanest way to avoid mixing "price is going up" with "market structure is healthy."

## 1. Core Practices

1. **Separate direction from stress.**  
   A bullish trend with healthy basis and moderate volatility is not the same regime as a bullish squeeze with crowded leverage and rising implied volatility. If one label tries to cover both, it becomes unstable.

2. **Use point-in-time, multi-domain data.**  
   Price-only regime models are too weak for crypto. The research and vendor docs consistently point to using price, volatility, derivatives, on-chain, macro, and attention data together.

3. **Model multiple horizons at once.**  
   Crypto turns faster than most macro assets. Good stacks use short-horizon features for stress detection and slower features for cycle detection instead of forcing one lookback to do both jobs.

4. **Keep a transparent baseline next to the complex model.**  
   Before HMMs, jump models, or XGBoost, build a simple rules baseline from trend, realized vol, funding/basis, and one or two on-chain measures. If the complex model cannot beat the baseline on stability and utility, it is decoration.

5. **Use latent-state models for discovery, then name states economically after the fact.**  
   Hamilton-style regime switching, HMMs, and sparse jump models are useful because they discover persistent states. But the state number itself is not "bull" or "bear" until you map it using state returns, volatility, persistence, and external features.

6. **Treat derivatives as first-class regime inputs.**  
   Funding, basis, open interest, implied volatility, and skew often tell you whether a move is healthy trend-following or crowded and fragile. Crypto is too leverage-driven to ignore this layer.

7. **Treat on-chain metrics as cycle and exhaustion inputs, not magic timing triggers.**  
   MVRV, SOPR, SSR, active addresses, on-chain volume, and hash-rate-related measures help distinguish accumulation, profit-taking, and capitulation. They are best used as a slower overlay, not a tick-by-tick trading trigger.

8. **Force persistence.**  
   World-class detectors do not flip states every few bars. Use posterior probability thresholds, hysteresis, minimum dwell-time rules, or explicit-duration variants so the label behaves like a regime instead of a noisy signal.

9. **Validate with leakage-aware walk-forward methods.**  
   Standard random cross-validation is not acceptable. Use rolling or expanding windows, purging/embargo when labels overlap, and a backtest-overfitting check before trusting any regime-conditioned strategy.

10. **Judge the detector by economic utility and state stability, not headline classification accuracy.**  
   The right questions are: Did it reduce drawdowns? Did it improve allocation timing? Did it avoid leverage blowups? Did state meanings stay stable across windows? Accuracy alone is not enough.

## 2. Signals That Matter Most in Crypto

### Direction and persistence

- Return EMAs and trend filters across multiple horizons
- Momentum and reversal features such as RSI / MACD-type transforms
- State-conditional return means
- Trading activity / volume acceleration

Why it matters: the crypto sparse jump model literature found that first moments of returns, trend/reversal features, market activity, and public attention were the strongest descriptive drivers of bull, neutral, and bear states.

### Volatility and liquidity

- Realized volatility
- Volatility-of-volatility
- Markov-switching GARCH or a dedicated volatility-state model
- Change-point / break detection after shocks
- Spreads, depth, and trade impact where available

Why it matters: stress regimes are often volatility and liquidity events before they become obvious directional events.

### Derivatives and leverage structure

- Perpetual funding rate
- Annualized futures basis and the full term structure
- Open interest
- Options implied volatility
- Put/call skew

Why it matters: these metrics distinguish spot-led trends from leverage-led squeezes and help identify crowded risk.

### On-chain valuation and holder behavior

- MVRV ratio
- SOPR
- SSR (Stablecoin Supply Ratio)
- Active addresses / addresses with balance
- On-chain transfer volume
- Hash rate for mineable assets

Why it matters: these metrics help separate healthy accumulation from late-cycle profit taking or capitulation. They are especially useful for BTC and ETH cycle context.

### Macro and attention

- VIX and equity risk sentiment
- Rates / curve signals
- DXY / FX moves
- Gold / commodities where relevant
- Google Trends or other public-attention proxies

Why it matters: crypto is increasingly linked to broader risk appetite, and public attention is repeatedly found to matter in the academic literature.

## 3. Defensible Modeling Stack

### Minimum viable institutional stack

1. **Baseline state machine**  
   Build a transparent rules engine:
   - trend up / flat / down
   - realized vol calm / elevated / stressed
   - basis + funding normal / crowded / risk-off
   - on-chain valuation supportive / stretched / weak

2. **Latent-state layer for direction**  
   Use a 3-state HMM or sparse jump model on multi-domain features to infer `bull`, `neutral`, `bear`.

3. **Stress overlay**  
   Run a separate stress model using realized vol, basis, funding, open interest, options IV, and liquidity variables. This is where a Markov-switching GARCH or break detector is most useful.

4. **Decision layer**  
   Combine the two outputs into tradable states:
   - `bull-calm`
   - `bull-frothy`
   - `neutral-chop`
   - `bear-orderly`
   - `bear-panic`

5. **Probability and persistence filter**  
   Only switch live state when posterior confidence clears a threshold and the new state survives for a minimum number of observations.

### Methods and when to use them

| Method | Best use | Strength | Main risk |
|---|---|---|---|
| **3-state HMM / Markov-switching model** | Core bull / neutral / bear discovery | Interpretable, persistent states | State count and emission assumptions can be misspecified |
| **Sparse jump model (SJM)** | High-dimensional feature sets with feature selection | More robust and interpretable than many competing latent-state models in the cited crypto work | Still needs careful tuning and honest walk-forward testing |
| **Markov-switching GARCH** | Stress / volatility regime detection | Handles clustering in conditional variance | Heavier estimation burden; less convenient as a full macro-feature model |
| **Change-point detection** | Structural break overlay | Good at shock segmentation and reset logic | Can over-trigger on noisy data |
| **Supervised classifier** | Final overlay after you already trust the labels | Good for calibration and nonlinear interactions | Dangerous if the labels leak future information |

## 4. Validation Pitfalls That Kill Most Regime Models

1. **Look-ahead leakage from labels or revised data.**  
   If labels depend on future returns, or if vendor history is not truly point-in-time, your live detector will be worse than the research detector.

2. **Optimizing the number of regimes on the same backtest used to sell the model.**  
   Choosing 3 vs 4 vs 5 states after seeing strategy PnL is just another form of overfitting.

3. **Assuming latent state `2` is always "bull" across assets and windows.**  
   The crypto literature explicitly shows that hidden states can be difficult to interpret consistently across coins.

4. **Using one monolithic model for BTC, ETH, and small alts.**  
   Shared market structure exists, but feature relevance and state stability differ by asset class and liquidity bucket.

5. **Ignoring turnover, slippage, and 24/7 market mechanics.**  
   A regime detector that flips too often may look smart in-sample and still be useless in production.

6. **Over-weighting noisy sentiment vendors.**  
   Public attention matters, but vendor methodology drift can wreck stability. Treat attention data as a supporting feature family, not the whole model.

7. **Scoring the model only on classification accuracy.**  
   You also need state persistence, transition sanity, economic usefulness, and robustness across train/test splits.

8. **Skipping a backtest-overfitting check.**  
   Bailey et al. show why standard hold-out logic is not enough in finance. If you tune enough variants, one of them will look great by accident.

## 5. Recommended Build Order

If the goal is a production-grade regime engine, build it in this order:

1. **Baseline labels**
   - Direction from trend and medium-horizon return features
   - Stress from realized vol, basis/funding, and liquidity
   - Slow valuation overlay from MVRV, SOPR, SSR, and network activity

2. **Feature stack**
   - Fast: 1h to 1d stress and leverage signals
   - Medium: 1d to 2w trend and momentum signals
   - Slow: 2w to multi-month on-chain and macro cycle signals

3. **Model stack**
   - 3-state HMM or SJM for direction
   - Separate stress model for volatility/leverage
   - Change-point logic to allow reset after large shocks

4. **Decision rules**
   - Posterior threshold
   - Hysteresis band
   - Minimum dwell time
   - Manual override only for data failure, not for narrative comfort

5. **Evaluation**
   - Rolling or expanding walk-forward
   - Purged / embargoed validation where labels overlap
   - Performance by state, not only aggregate
   - Transition matrix stability
   - Drawdown reduction and gross-to-net degradation

6. **Live monitoring**
   - Log every state decision with full feature snapshot
   - Alert on state flips and on probability collapse
   - Watch feature drift and vendor methodology changes
   - Refit on schedule, but also after documented structural breaks

## 6. Strong Opinions

- **Do not use a moving-average crossover alone and call it regime detection.** That is a trend filter.
- **Do not let the derivatives layer dominate the cycle layer.** Funding can scream "bullish" near exhaustion.
- **Do not let on-chain metrics dominate intraday trading.** They are better at cycle context than short-horizon execution.
- **Do not force one label to do everything.** Direction, stress, and valuation should be separate before they are combined.
- **If the model flickers, the model is not finished.**

## 7. Source Notes

- [Hamilton (1989), "A New Approach to the Economic Analysis of Nonstationary Time Series and the Business Cycle"](https://EconPapers.repec.org/RePEc:ecm:emetrp:v:57:y:1989:i:2:p:357-84)  
  Foundational Markov-switching regime framework.

- [Bauwens, Preminger, Rombouts (2010), "Theory and inference for a Markov switching GARCH model"](https://academic.oup.com/ectj/article/13/2/218/5059511)  
  Formal basis for using regime-switching GARCH when stress detection is mostly a volatility problem.

- [Cortese, Kolm, Lindstrom (2024), "What drives cryptocurrency returns? A sparse statistical jump model approach"](https://link.springer.com/article/10.1007/s42521-023-00085-x)  
  Crypto-specific evidence that a 3-state bull/neutral/bear structure is useful, with trend/reversal, market activity, and public attention as key features.

- [Glassnode Docs: MVRV Ratio](https://docs.glassnode.com/guides-and-tutorials/metric-guides/mvrv/mvrv-ratio)  
  Official explanation of a core crypto valuation / cycle metric.

- [Glassnode Docs: SOPR](https://docs.glassnode.com/guides-and-tutorials/metric-guides/sopr/sopr-spent-output-profit-ratio)  
  Official explanation of realized profit-taking / capitulation behavior.

- [Glassnode Docs: SSR (Stablecoin Supply Ratio)](https://docs.glassnode.com/guides-and-tutorials/metric-guides/stablecoin/ssr-stablecoin-supply-ratio)  
  Official explanation of stablecoin "buying power" relative to BTC.

- [Deribit DVOL Futures deck](https://insights.deribit.com/downloads/DVOL-deck.pdf)  
  Defines DVOL as a 30-day implied volatility gauge and motivates volatility as a tradable state variable.

- [CME Group education: What is open interest?](https://www.cmegroup.com/education/courses/introduction-to-futures/open-interest.html)  
  Canonical futures-market definition for open interest as a positioning / participation measure.

- [CME Group education: Contango vs backwardation](https://www.cmegroup.com/education/courses/introduction-to-ferrous-metals/what-is-contango-and-backwardation.html)  
  Canonical term-structure framework for reading basis shape and stress.

- [CME OpenMarkets: Spot ETFs Give Rise to Crypto Basis Trading](https://www.cmegroup.com/openmarkets/equity-index/2025/Spot-ETFs-Give-Rise-to-Crypto-Basis-Trading.html)  
  Concrete explanation of positive vs negative basis in a live crypto context.

- [mlfinlab docs: Purged and Embargo Cross Validation](https://random-docs.readthedocs.io/en/latest/implementations/cross_validation.html)  
  Practical implementation reference for leakage-aware validation in finance.

- [Bailey, Borwein, Lopez de Prado, Zhu (2015), "The Probability of Backtest Overfitting"](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253)  
  Why standard hold-out logic is insufficient and why overfitting checks matter in financial research.

## Final Recommendation

If you only build one version, build this:

- a transparent baseline state machine
- a 3-state HMM or SJM for direction
- a separate stress model for leverage and volatility
- a slow on-chain valuation overlay
- a leakage-aware walk-forward validation harness

That is the closest thing in this research set to a world-class default.

### LOW-SCORE TRACKER SNAPSHOT (auto-updated)
**Last scan:** 2026-03-23 16:30:12 UTC
**Low-score winners:** 204 picks with score <50 and PnL > 0
**Total missed PnL:** +524.45%

| Strategy Family | Winners | Total PnL% | Avg Score | Recommended Boost |
|-----------------|---------|------------|-----------|-------------------|
| copy_trader_highscore | 101 | +204.6% | 30 | +25 |
| rapid_fire | 45 | +168.0% | 35 | +19 |
| kimi_signal_tracking | 52 | +148.7% | 26 | +28 |
| super_signals | 5 | +2.9% | 31 | - |
| alpha_engine | 1 | +0.2% | 30 | - |

**Top 10 hidden winners:**

| Symbol | PnL% | Score | Family |
|--------|-------|-------|--------|
| SIGNUSDT | +16.69% | 49 (boosted) | rapid_fire |
| SIGNUSDT | +12.65% | 45 (boosted) | rapid_fire |
| BANANAS31USDT | +10.49% | 42 (boosted) | rapid_fire |
| BANANAS31USDT | +10.49% | 48 (boosted) | rapid_fire |
| DASHUSDT | +9.93% | 27 (boosted) | rapid_fire |
| BANANAS31USDT | +8.32% | 45 (boosted) | rapid_fire |
| TAOUSDT | +8.15% | 32 (boosted) | rapid_fire |
| AVAX-USD | +7.75% | 20 | kimi_signal_tracking |
| SOLUSDT | +7.70% | 16 | copy_trader_highscore |
| LINK-USD | +7.55% | 20 | kimi_signal_tracking |

