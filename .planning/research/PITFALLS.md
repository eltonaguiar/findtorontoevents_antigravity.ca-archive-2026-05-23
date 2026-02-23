# Pitfalls Research

**Domain:** Crypto ML Trading Systems
**Researched:** 2026-02-23
**Confidence:** HIGH (multiple independent sources: Bailey & Lopez de Prado academic research, 2024-2025 empirical studies, direct inspection of existing codebase failures)

---

## Critical Pitfalls

### Pitfall 1: Lookahead Bias (Feature Leakage)

**What goes wrong:**
The model is trained on features that encode information about the future being predicted. Backtests look spectacular — Sharpe 4+, 90% win rate — but every single one of those "wins" used data the model couldn't have had in production. Live performance collapses to random or worse.

**Why it happens:**
Developers compute features on the full dataset, then split train/test chronologically. The scaler (StandardScaler, MinMaxScaler) is fit on the entire dataset before the split — this alone contaminates every feature with knowledge of future price levels. Rolling window features computed with `.shift(0)` instead of `.shift(1)` silently include the current bar's close in what should be "previous" information. Target labels computed as `future_return = close[t+N] / close[t]` are correct, but features that contain ANY normalized version of the close price are anchored to future statistics.

**Specific instances in this codebase:**
- `train_model.py` uses `train_test_split` (random, not chronological) — this is textbook lookahead
- SMOTE applied before the train/test split means synthetic examples from the test period bleed into training (confirmed pattern from 2024 MDPI study)
- StandardScaler fit before split is a near-universal mistake in the existing models

**How to avoid:**
1. ALL preprocessing (scaler fit, feature normalization, SMOTE) must happen INSIDE each training fold, never on the full dataset
2. Use sklearn `Pipeline` objects so transforms are always fit only on training data
3. For rolling features: `df['feature'] = df['close'].rolling(N).mean().shift(1)` — the `.shift(1)` is mandatory
4. Use `TimeSeriesSplit` or purged walk-forward, never `train_test_split` with `shuffle=True` (or at all)
5. For SMOTE: wrap in `imblearn.pipeline.Pipeline`, apply only within each fold

**Warning signs:**
- Backtest Sharpe > 3 with standard XGBoost/RF on OHLCV features (genuine edge this strong is extraordinarily rare)
- Win rate > 65% in backtest on directional prediction
- Model trained on 2021 bull data shows same performance on 2022 bear data
- Feature importance shows "close", "open", or raw price features at top (these leak price levels across time)

**Phase to address:** Phase 1 (data pipeline and feature construction). This must be correct before any model training begins. Fixing it later requires complete retraining.

---

### Pitfall 2: Multiple Hypothesis Testing (Backtest Mining)

**What goes wrong:**
The existing system tested 793 models (41 pairs × 5 TFs × 4 variants, per `advanced_validation.py` comments). When you test this many strategies and pick the best performer, you are guaranteed to find one that looks great by pure chance. Bailey & Lopez de Prado (2014) prove mathematically that the true Sharpe of the "winner" is a small fraction of the observed Sharpe — the rest is noise.

**Why it happens:**
Iterative improvement feels like progress. Each new strategy variant that beats the previous one in backtest is reported as an improvement. Nobody tracks that 50 other variants were tried and discarded. The `advanced_validation.py` file in this codebase already documents this: "Without multiple-testing correction, claimed Sharpe 4.84 likely deflates to ~1.2."

**The math:**
If you try N independent strategies, the expected maximum Sharpe by chance alone scales as √(2 ln N). At N=100, the expected maximum spurious Sharpe ≈ 3.0. The Alpha Engine's claimed Sharpe 4.84 from N=100 strategies — a chunk of that is noise.

**How to avoid:**
1. Decide on a strategy's hypothesis BEFORE testing it (hypothesis-driven, not data-mined)
2. Track every strategy variant tested, not just the survivors
3. Apply Deflated Sharpe Ratio (DSR) correction: DSR = (observed_SR - E[max_SR_under_null]) / SE
4. Minimum meaningful backtest length: at least 5 years of daily data, or 3 years of hourly data, before drawing conclusions
5. For a new system: test at most 5-10 architectures, not 100+

**Warning signs:**
- The "best" strategy only outperforms by a small margin over many tried alternatives
- Strategy selection happened after seeing results (any form of "we tried X, Y, Z and kept the best")
- No pre-registered hypothesis exists for why a strategy should work

**Phase to address:** Phase 1 (strategy selection and hypothesis definition). Also needs a gating check in Phase 2 (validation) before any strategy graduates to production.

---

### Pitfall 3: Non-Stationarity and Regime Blindness

**What goes wrong:**
A model trained on 2020-2021 (bull market) encodes the statistical relationships of that regime. RSI oversold in a bull market means "buy the dip." RSI oversold in a 2022 bear market means "the knife is still falling." The model produces BUY signals in both cases because it learned the bull-market interpretation. Production picks lose consistently through regime transitions.

**Why it happens:**
Historical backtests typically span multiple regimes, but the model is evaluated on aggregate performance. If the training set has more bull-market bars, the model skews bullish. Regime labels are not included as features. The system doesn't know it's in a bear market.

**Documented evidence (2024 research):**
Springer Nature 2024 study found regime-aware models outperform static models by meaningful margins. A voting ensemble delivered +1.25% annual return through Bitcoin's -54.86% bear year (2022) compared to directional models that took full drawdown.

**How to avoid:**
1. Include an explicit regime label in every training sample (bull/bear/sideways, defined by 200-day SMA slope or HMM)
2. Train separate models per regime OR include regime as a categorical feature
3. Walk-forward validation must span at least one full cycle including a bear market (use 2019-2023 data minimum)
4. During production: if the regime detector flags bear/choppy, gate predictions with higher confidence threshold or skip entirely
5. Track performance broken down by regime — if the model only works in bull markets, that IS the finding

**Warning signs:**
- Model trained only on 2020-2021 or 2023-2024 (all bull data)
- No regime label anywhere in feature set
- Production picks started losing when market turned sideways/bearish

**Phase to address:** Phase 2 (model architecture). Regime detector should be built before the main model, not after.

---

### Pitfall 4: Indicator Stacking Without Predictive Power Evidence

**What goes wrong:**
Each new feature added looks like a potential signal. After 60+ features, the model appears to have rich information. In reality, most technical indicators are derived from the same OHLCV data and are highly correlated. XGBoost/LightGBM learn to rely on whichever combination fit the training data best — not which ones have genuine predictive power. The feature importance scores show 40 "important" features that are all just different transformations of the same RSI/EMA/MACD signal.

**Why it happens:**
Feature engineering feels productive. Adding RSI, then MACD, then Stochastic, then Williams %R gives a feeling of progress. These are all momentum oscillators derived from close prices — they're redundant. The model can't tell the difference between genuine signal and curve-fit noise when it has 70 features to work with.

**The existing system's problem:**
`feature_engine.py` computes 70+ features. `feature_engine_v2.py` adds more. The research behind WHICH features have genuine forward predictive power in crypto is absent — features were added because "they might help."

**How to avoid:**
1. Start with fewer than 20 features; justify each one with a research citation or empirical evidence of forward predictive power
2. Test features in isolation before adding them to an ensemble
3. Use mutual information or Shapley values to verify each feature actually contributes unique signal (not just correlated noise)
4. Strongly prefer features the market cannot arbitrage away: microstructure (bid-ask spread, order flow imbalance), on-chain data, funding rates — NOT price-derived oscillators
5. Apply feature selection via permutation importance on the OOS set, not the training set

**Warning signs:**
- Feature importances are spread evenly across 40+ features (means many are redundant noise)
- Most top features are price-derived (RSI, MACD, Bollinger, ATR) — these are all the same information
- Removing half the features doesn't change backtest performance much

**Phase to address:** Phase 1 (feature selection). This is a research-before-building question: identify which features have empirically documented predictive power BEFORE building the pipeline.

---

### Pitfall 5: Wrong Label Construction

**What goes wrong:**
The model is trained to predict "will this asset gain >3% in the next 24 hours?" That's a regression problem reframed as binary classification with an arbitrary threshold. The threshold (3%, 5%, 10%) is itself an overfitted parameter — picked because it gave a positive-class rate that felt "trainable." The actual signal being learned is not "will this trade be profitable" but "will raw price happen to move >X% regardless of fees, spread, or when I enter/exit."

**Specific observed issue in `train_model.py`:**
The version history shows threshold moving from >10% → >5% → >3% to get enough positive samples. The threshold optimization IS the overfitting. The gain threshold of 3% was chosen because it gave 8-12% positive rate "enough for ML to learn real patterns" — but this is tuning toward backtest solvability, not forward profitability.

**How to avoid:**
1. Use triple-barrier labeling (Lopez de Prado): set a TP level, SL level, and time horizon simultaneously. Label is determined by which barrier is hit first.
2. Or use fractional differentiation of price series to create a stationary target that preserves memory
3. The threshold should be set by minimum viable trade return AFTER fees/slippage, not by achieving a desired class balance
4. Class imbalance is real and should be handled with class weights or cost-sensitive learning, not by lowering thresholds until the imbalance goes away

**Warning signs:**
- Positive-class rate was tuned to achieve a specific percentage ("8-12% positive rate")
- Different thresholds tried and kept the one with best backtest result
- TP/SL labels used in tracking don't match the training labels

**Phase to address:** Phase 1 (target/label design). Label construction is the foundation. Everything built on a wrong label is wrong.

---

### Pitfall 6: Point-in-Time Data Unavailability

**What goes wrong:**
Features are computed using data that exists NOW but wouldn't have existed at the time of prediction. This is the subtler version of lookahead bias. Example: on-chain data from blockchain.info or CryptoQuant is often revised retroactively. Fear & Greed index might be backfilled. CoinGecko market cap rankings change retroactively. When you train on "current" data for a historical bar, you're using the revised version, not what was visible at that moment.

**Why it matters for this project:**
The existing system uses: Fear & Greed index (Alternative.me), on-chain metrics (blockchain.info), CoinGecko market caps. All of these have revisions, delays, or backfill issues. If historical Fear & Greed data was revised after the fact, training on it gives the model information that traders couldn't have acted on.

**How to avoid:**
1. Store all external data as immutable snapshots with timestamps when collected — never re-fetch historical values
2. For any external data source, verify: "Was this value available in real-time on the date of this bar?"
3. On-chain data: use only metrics with documented real-time availability and no retroactive revision
4. Fear & Greed: verify that Alternative.me's API returns the value AS IT WAS on that date, not the revised current value

**Warning signs:**
- External data fetched fresh and used to label historical bars
- No timestamp tracking on when external data was collected
- Fear & Greed or on-chain scores change if you re-fetch the same historical date

**Phase to address:** Phase 1 (data pipeline). Must be enforced before any historical data collection begins.

---

### Pitfall 7: Insufficient Out-of-Sample Period

**What goes wrong:**
Walk-forward validation with a 20% OOS split on 2 years of hourly data gives 5 months of OOS evaluation. A 5-month OOS period can be entirely one market regime (bull, bear, or sideways). A strategy can look good on 5 months of bull-market OOS data and fail completely in the next 5 months. This is why `advanced_validation.py`'s Stage 6 requires 90 days of paper trading — but even 90 days is minimal.

**Why it happens:**
Developers want results quickly. 2 years of data feels like a lot. The math is brutal: to have statistical confidence that a Sharpe > 1 is real and not noise at 95% confidence, you need approximately 4+ years of monthly returns, or 2+ years of weekly returns.

**How to avoid:**
1. Use at minimum 4 years of OHLCV data (2020-2024) covering both bull (2020-2021), bear (2022), and recovery (2023-2024)
2. Reserve the final 12 months as a completely untouched test set — not used for ANY parameter selection
3. Walk-forward folds should each be at least 3 months of test data
4. Track OOS performance over time as a curve, not an aggregate — if it degrades over the OOS period, the model is decaying

**Warning signs:**
- OOS period is less than 6 months
- OOS period is entirely within one market regime
- Sharpe calculation done on aggregate OOS performance, not rolling OOS windows

**Phase to address:** Phase 2 (validation framework). Define the held-out test set BEFORE training begins and never touch it.

---

### Pitfall 8: Transaction Costs and Slippage Blindness

**What goes wrong:**
Backtests assume execution at the bar's close price with zero slippage. In reality: Binance spot taker fee is 0.1%, maker fee is 0.075%. A round trip is 0.15-0.2%. For a strategy predicting 3% gains, the fee alone is a 5-7% haircut on the expected return. For altcoins with thin order books, slippage of 0.2-0.5% per side is common. A backtest showing 60% win rate with 3% avg gain per trade may be unprofitable after costs.

**The math:**
If expected gain = 3%, fees = 0.2%, slippage = 0.3% per side × 2 = 0.6%, total friction = 0.8%. Net expected gain = 2.2%. But the model's 60% win rate might have been achieved WITH the fee/slippage costs absorbed into the backtest's apparent win — real win rate on net basis may be 52%.

**How to avoid:**
1. Every backtest must deduct fees: minimum 0.1% per side (0.2% round trip), plus 0.1-0.3% slippage depending on pair liquidity
2. For altcoins outside top-50 by volume: use 0.5% slippage per side minimum
3. Do not generate signals for pairs with less than $5M daily volume — slippage will eat the edge
4. Include a "net of fees" Sharpe as the primary metric, not gross Sharpe

**Warning signs:**
- Backtest assumes execution at close price with zero slippage
- Strategy makes many short-term trades (each trade compounds the fee cost)
- Strategy tested on low-volume altcoins without volume liquidity filter

**Phase to address:** Phase 1 (backtesting framework design). Must be built into the baseline backtest engine, not added later.

---

## Technical Debt Patterns

Shortcuts that seem reasonable but create long-term problems.

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Fit scaler on full dataset | Simple one-liner | All features have lookahead bias, model is invalid | Never |
| Apply SMOTE before train/test split | Balanced classes quickly | Creates duplicates across split boundary, inflates metrics | Never |
| `train_test_split` on time series | Quick prototyping | Shuffled split = massive lookahead, completely wrong | Never in financial ML |
| Add more features "that might help" | Feels like progress | Model learns noise, OOS performance degrades | Only if each feature has a cited reason to work |
| Lower gain threshold to get more positive samples | Easier to train | Threshold is now overfit, model learns to predict noise movements | Never — use class weights instead |
| Use single train/test split for model selection | Fast iteration | Model selection is itself overfitting the test set | Only for very first prototype sanity check |
| Skip slippage in backtest | Simpler code | Unprofitable strategies look profitable | Never in any serious evaluation |
| Test 100 models, keep the best | More chances to find something | Multiple comparison inflation — most of the "edge" is luck | Only if you apply DSR correction |
| Train only on recent bull data | Better metrics quickly | Model cannot survive a bear market | Never — include full cycle |

---

## Integration Gotchas

Common mistakes when connecting to external data sources.

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Binance OHLCV API | Fetching data without checking for gaps/missing bars | Validate bar count, fill or flag gaps before feature computation |
| CoinGecko market data | Using current market cap rank for historical bars | Market cap ranking changes over time; store snapshots, don't re-fetch |
| Alternative.me Fear & Greed | Fetching historical F&G and treating as point-in-time | Verify API returns the value AS OF that date, not current; log collection timestamps |
| CryptoQuant on-chain data | Using retroactively revised on-chain metrics | Store on collection; flag any metrics known to be revised post-hoc |
| Binance funding rate data | Funding rate only exists for perpetual futures, not spot | Verify the pair has a perp contract; spot pairs have no funding rate |
| Binance order book | Current order book snapshot used as historical feature | Order book state is not retrievable for past timestamps — cannot use as historical feature |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Training 30 models × 5 TFs on each GitHub Actions run | CI times out, models trained on less data than needed | Pre-train models locally, CI only runs inference | At ~10+ model variants in one run |
| Storing 60+ joblib model files in git | Repo bloat, slow CI checkout, binary merge conflicts | Use DVC or external model storage; only store model metadata in git | At ~50MB of model files |
| Retraining every CI run | Model randomly gets worse after a retrain on less data | Separate training pipeline (scheduled weekly) from inference pipeline (runs every 15 min) | Immediately — current pattern |
| Pandas apply() for feature computation on large datasets | Hours of runtime for feature engineering | Vectorize all operations; no row-wise apply | At >50k rows |
| Loading all models into memory for every scan | OOM on GitHub Actions free runners (7GB RAM) | Load models on demand; one pair at a time | At >20 loaded simultaneously |

---

## The "Looks Done But Isn't" Checklist

Things that appear complete but are missing critical pieces.

- [ ] **Walk-forward validation:** Often missing the PURGE WINDOW between train and test folds — without a gap, the last training bar and first test bar share information through slow-decaying features like EMA-200. Verify: `assert test_start >= train_end + embargo_period`
- [ ] **Feature computation:** Often missing `.shift(1)` on rolling features — verify every feature is lag-1 minimum. Run test: feature value at bar T should only use data up to bar T-1.
- [ ] **Scaler application:** Often fit on full dataset. Verify: scaler fit only on training fold, transform applied to test fold using training-fold statistics.
- [ ] **SMOTE / class balancing:** Often applied before split. Verify: SMOTE only within the pipeline, after fold boundary is established.
- [ ] **Transaction costs:** Often zero. Verify: backtest engine subtracts fees AND slippage on every trade.
- [ ] **Regime coverage:** Often trained on data that's 70%+ bull market. Verify: training set includes 2022 bear market period.
- [ ] **OOS contamination:** Often the "held out" test set was used to tune a hyperparameter at some point. Verify: define held-out set FIRST, touch it exactly ONCE at final evaluation.
- [ ] **Label consistency:** Often the TP/SL tracking in production doesn't match how labels were constructed for training. Verify: production TP/SL logic is byte-for-byte identical to training label construction logic.

---

## Recovery Strategies

When pitfalls occur despite prevention, how to recover.

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Lookahead bias discovered | HIGH | Rebuild feature pipeline from scratch with correct lag; retrain all models; all previous backtest results are invalid |
| Multiple testing inflation | MEDIUM | Run DSR correction on all claimed Sharpe ratios; expect most to halve; only keep strategies where DSR probability > 0.95 |
| Wrong label construction | HIGH | Redesign label logic; relabel all historical data; retrain all models; previous backtest results are invalid |
| Regime blindness exposed (production loses in bear) | MEDIUM | Add regime detector; retrain with regime as feature; paper trade through next regime transition before going live |
| Slippage blindness discovered | LOW | Rerun backtests with realistic costs; strategies that fail the cost-adjusted test should be discarded |
| Concept drift (model decays over weeks) | MEDIUM | Implement rolling retrain schedule (monthly minimum); add model performance monitoring; gate production signals on recent accuracy |
| SMOTE data leakage discovered | MEDIUM | Move SMOTE inside pipeline; retrain; any inflated metrics from prior runs are discarded |

---

## Pitfall-to-Phase Mapping

How roadmap phases should address these pitfalls.

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Lookahead bias in features | Phase 1: Data pipeline | Unit test: for each feature, assert value at T only uses data up to T-1 |
| SMOTE leakage | Phase 1: Data pipeline | Code review: SMOTE only inside sklearn Pipeline |
| Scaler on full dataset | Phase 1: Data pipeline | Code review: no scaler.fit() outside of a fold |
| Multiple hypothesis testing | Phase 1: Strategy selection + Phase 2: Validation | Max 10 model variants tested; DSR applied to any claimed Sharpe |
| Non-stationarity / regime blindness | Phase 2: Model architecture | Training data must include 2022 bear year; regime feature required |
| Wrong label construction | Phase 1: Target design | Triple-barrier or clearly justified threshold with fee floor |
| Point-in-time data unavailability | Phase 1: Data pipeline | Each external data source audited for revision/backfill issues |
| Insufficient OOS period | Phase 2: Validation framework | Held-out test set = final 12 months; defined before training starts |
| Slippage blindness | Phase 1: Backtesting framework | Mandatory fee deduction in every backtest; configurable slippage floor |
| Model decay / concept drift | Phase 3: Production pipeline | Rolling retrain schedule; production Sharpe monitored weekly; alerts on decay |
| Indicator stacking without evidence | Phase 1: Feature selection | Each feature justified with citation or empirical test; target <= 20 features |

---

## Sources

- Bailey & Lopez de Prado (2014): Deflated Sharpe Ratio — https://www.smallake.kr/wp-content/uploads/2018/07/SSRN-id3104847.pdf
- Bailey et al. (2017): Probability of Backtest Overfitting — https://www.sciencedirect.com/science/article/abs/pii/S0950705124011110
- Lopez de Prado (2018): Advances in Financial Machine Learning (Purged CV, Meta-Labeling, Triple Barrier) — https://www.wiley.com/en-us/Advances+in+Financial+Machine+Learning-p-9781119482086
- Purged cross-validation (Wikipedia) — https://en.wikipedia.org/wiki/Purged_cross-validation
- Regime switching forecasting for cryptocurrencies (2024, Springer) — https://link.springer.com/article/10.1007/s42521-024-00123-2
- Backtest overfitting in the ML era (2024, ScienceDirect) — https://www.sciencedirect.com/science/article/abs/pii/S0950705124011110
- SMOTE data leakage in cross-validation — https://arxiv.org/html/2412.07437v1
- Avoiding data leakage with SMOTE — https://yijiew.medium.com/avoiding-leakage-in-cross-validation-when-using-smote-b63fdd3d159d
- Interpretable Hypothesis-Driven Trading: Walk-Forward Validation (arxiv 2024) — https://arxiv.org/html/2512.12924v1
- Transaction cost analysis in crypto (Anboto Labs) — https://medium.com/@anboto_labs/slippage-benchmarks-and-beyond-transaction-cost-analysis-tca-in-crypto-trading-2f0b0186980e
- Why perfect backtests fail in live trading — https://www.fxreplay.com/learn/why-a-perfect-backtest-often-means-a-flawed-strategy
- LLM financial agent information leakage Sharpe decay study (2024) — https://arxiv.org/html/2510.07920v1
- Comprehensive analysis of ML models for Bitcoin trading (arxiv 2024) — https://arxiv.org/html/2407.18334v1
- Machine learning crypto trading optimization (Springer 2025) — https://link.springer.com/article/10.1007/s44163-025-00519-y
- Forecasting and trading under changing market conditions (Springer 2025) — https://link.springer.com/chapter/10.1007/978-981-96-6839-7_10
- Backtesting dangers (Portfolio Optimization book) — https://bookdown.org/palomar/portfoliooptimizationbook/8.3-dangers-backtesting.html

---

*Pitfalls research for: Crypto ML Edge Engine*
*Researched: 2026-02-23*
*Key finding: The existing systems (KIMI, Alpha Engine, ML Predictor v1.5) all exhibit multiple critical pitfalls simultaneously — primarily SMOTE pre-split leakage, scaler fit on full dataset, train_test_split on time series, and indicator stacking without evidence of predictive power. The "mostly losing" forward picks are the expected result of these compounding errors. A clean rebuild with these pitfalls prevented from day 1 is the correct approach.*
