# Machine Learning Blueprint — March 16, 2026

> **Purpose:** Complete technical specification of every ML system in the Antigravity trading platform.
> Each section includes an ELI5 explanation, detailed architecture, training data audit,
> parameter review, known flaws, and concrete case studies of mistakes vs improvements.
>
> **For review by:** Other AI systems (Claude, Grok, Gemini, Mercury) to identify flaws and suggest improvements.
> **Goal:** Beat the market — generate winning crypto/forex/futures signals that improve over time.

---

## Table of Contents

1. [ML Concepts Glossary](#glossary)
2. [System A: Alpha Engine ML Ranker](#alpha-engine-ml-ranker)
3. [System B: KIMI ML Signal Ranker](#kimi-ml-signal-ranker)
4. [System C: Claude Gainer ML](#claude-gainer-ml)
5. [System D: ML Crypto Predictor](#ml-crypto-predictor)
6. [System E: Genome Evolution (Genetic Algorithm)](#genome-evolution)
7. [Cross-System Comparison](#cross-system-comparison)
8. [Case Studies: Mistakes & Learning](#case-studies)
9. [Recommended Improvements](#recommendations)

---

## Glossary

Before diving into each system, here are the ML terms explained in plain English:

### Random Forest (RF)
**ELI5:** Imagine you ask 200 different "experts" (decision trees) to vote on whether a trade will win or lose. Each expert only sees a random subset of the clues (features). The final answer is whatever the majority votes for. Because each expert sees different clues, they make different mistakes — but the crowd's average is usually better than any single expert.

**Technical:** An ensemble of decision trees trained on bootstrap samples (random subsets with replacement) of the training data. Each tree also uses a random subset of features at each split (feature bagging). Predictions are averaged (regression) or majority-voted (classification). Key hyperparameters: `n_estimators` (number of trees), `max_depth` (how complex each tree can be), `min_samples_leaf` (minimum data points in a leaf node).

**Why it works for trading:** It handles non-linear relationships (e.g., "RSI < 30 AND volume > 2x AND BTC is trending up" → likely winner). It's resistant to overfitting because no single tree dominates. It naturally ranks feature importance.

**Why it can fail:** It can't extrapolate beyond training data range. If BTC was never at $74,000 during training, the model has no basis for predictions at that price. It also assumes the future looks like the past — market regime changes break this assumption.

---

### XGBoost / LightGBM / Gradient Boosting (GBT)
**ELI5:** Instead of asking 200 experts simultaneously (like Random Forest), Gradient Boosting asks them one at a time. Expert #1 makes predictions. Expert #2 focuses on correcting Expert #1's mistakes. Expert #3 corrects Expert #2's remaining mistakes. And so on. Each new expert gets better at the hardest cases.

**Technical:** Sequential ensemble where each tree is trained on the residuals (errors) of the previous trees. Uses gradient descent to minimize a loss function. XGBoost adds L1/L2 regularization to prevent overfitting. LightGBM uses leaf-wise growth (faster) instead of XGBoost's level-wise growth. Key hyperparameters: `learning_rate` (how much each tree contributes), `n_estimators` (number of boosting rounds), `max_depth`, `subsample` (fraction of data used per tree).

**Why it works for trading:** Often the most accurate model for tabular data (like price/volume features). The sequential correction means it catches subtle patterns that Random Forest misses. It handles missing values natively.

**Why it can fail:** More prone to overfitting than Random Forest (each tree builds on previous errors, so noise can compound). Requires careful tuning of learning_rate vs n_estimators trade-off. Very sensitive to the training/test split — a bad split gives misleading results.

---

### AUC (Area Under the ROC Curve)
**ELI5:** If the model scores every trade from 0 (definitely a loser) to 1 (definitely a winner), AUC measures: "If I pick one random winner and one random loser, what's the probability the model scored the winner higher?" AUC = 0.50 means coin flip (no skill). AUC = 1.00 means perfect prediction. AUC = 0.70 means the model correctly ranks winners above losers 70% of the time.

**In our systems:**
- KIMI RF: AUC = 0.689 (best — ranks correctly 69% of the time)
- Claude Gainer: AUC = 0.537 (barely above random coin flip)
- Alpha Engine: WR = 47.3% (below coin flip)

---

### Win Rate (WR)
**ELI5:** Out of all trades taken, what percentage made money? 50% = coin flip. 55%+ with good risk:reward = profitable. Our target is 60%+ WR.

**Reality check:** Even a 55% WR with 2:1 risk-reward (win $2 for every $1 risked) is very profitable. The best hedge funds in the world average 55-60% WR. Claiming >70% WR on a large sample usually indicates overfitting or survivorship bias.

---

### Overfitting
**ELI5:** The model memorized the training data instead of learning real patterns. Like a student who memorizes exam answers instead of understanding the subject — they ace the practice test but fail the real exam. Our Genome v1 had this problem: 98.6% WR in backtesting, collapsed to ~0% on live data.

**Signs of overfitting:** Training accuracy much higher than validation accuracy. Perfect or near-perfect WR on small samples. Model performance degrades rapidly on new data.

---

### Walk-Forward Validation
**ELI5:** Instead of testing the model on data it has already "seen," we train on January data and test on February. Then train on Jan-Feb and test on March. This mimics real trading — you always predict the future using only past data.

**Why it matters:** Standard train/test splits can leak future information into the model (look-ahead bias). Walk-forward prevents this. The "purge gap" (e.g., 48 bars) between training and testing prevents information leakage from overlapping periods.

---

### Feature Engineering
**ELI5:** Raw data (price, volume) isn't very useful to a model. Feature engineering transforms it into meaningful signals: "How fast is the price rising?" (momentum), "Is volume unusually high?" (volume ratio), "Is the price stretched too far from average?" (z-score). The quality of features determines 80% of model performance.

---

### Meta-Labeling
**ELI5:** Instead of asking "Will this trade win?", meta-labeling asks "Should I take this trade at all?" A first model generates signals (BUY/SELL). A second model filters those signals, only keeping the ones most likely to succeed. This reduces false positives at the cost of missing some winners.

---

### Probability Calibration
**ELI5:** When a model says "80% confident this will win," calibration ensures that prediction is honest — meaning 80 out of 100 such trades actually win. Uncalibrated models often say "90% confident" when the real probability is only 60%. Calibration methods (Platt Scaling, Isotonic Regression) fix this dishonesty.

---

### Sharpe Ratio
**ELI5:** How much return you get per unit of risk. A Sharpe of 1.0 means you earn 1% for every 1% of risk. A Sharpe of 2.0+ is excellent (hedge fund territory). Negative Sharpe means you're losing money on a risk-adjusted basis.

---

### Kelly Fraction
**ELI5:** The mathematically optimal percentage of your bankroll to bet on each trade, given your win rate and average win/loss sizes. Too large = risk of ruin. Too small = leaving money on the table. Most professional traders use "half Kelly" (bet half the optimal amount) for safety.

---

*[Sections 2-9 will be populated with detailed case studies from the research agents]*

---

## Current ML System Status (Live as of 2026-03-16 08:00 UTC)

| System | Model Type | AUC/WR | Trained On | Last Train | Status | Beats Random? |
|--------|-----------|--------|------------|------------|--------|---------------|
| **KIMI RF** | RandomForest (200 trees) | AUC 0.689 | 275 closed picks | Today | **FIXED** — RF now active (was heuristic) | LIKELY (best AUC) |
| **Alpha Engine** | XGBoost (44 features) | WR 47.3% | 273 closed picks | Today | Active but below coin-flip | NO |
| **Claude Gainer** | RF + XGBoost ensemble | AUC 0.537 | 32 picks | Feb 20 (24d ago) | **FIXED** — retraining now works | NO (near random) |
| **ML Predictor** | RF + GBT + XGB stack | F1 0.00-0.36 | 14 pairs | Feb 22 | **FIXED** — model persistence | NO (disabled) |
| **Genome GA** | Genetic algorithm | Fitness improving | Backtests | Mar 10 | Learning but unproven OOS | UNKNOWN |

### The Hard Truth
**No ML system in this project has statistically proven it beats random.** The best signal in the entire platform is the consensus system (3+ systems agreeing → 87% WR), which is NOT ML at all — it's simple vote counting. Our ML models are currently adding noise, not alpha.

### Why ML Hasn't Worked Yet
1. **Training data too small** — 32-275 picks is tiny. Most ML needs 1000+ samples for reliable patterns.
2. **Features not predictive enough** — Technical indicators alone (RSI, MACD, EMA) are well-known and arbitraged away. Need alternative data (on-chain, sentiment, order flow).
3. **Market regime changes** — Models trained in January break in March. No drift detection means silent degradation.
4. **No continuous learning loop** — Models train once and go stale. The self-improver was broken for 24 days.
5. **Overfitting on small samples** — Genome v1 showed 98.6% WR in backtest, collapsed to ~0% live.

### What DOES Work (Non-ML)
- **Consensus voting** (3+ systems agree): 87% WR on 23 trades
- **Fear & Greed contrarian** (F&G < 25, buy): 100% WR on 3 trades (small sample)
- **Volume spike detection** (NEO 22.4x volume): Caught yesterday's +15% move
- **Heuristic rules** (RSI extremes, EMA alignment): More reliable than ML predictions

---

---

## Academic Evidence: Does ML Actually Work for Trading?

Before analyzing our systems, here's what the research literature says:

| Study | Market | ML Technique | Reported Edge |
|-------|--------|-------------|---------------|
| Gu, Kelly & Xiu (2020) | US equities, daily | XGBoost on ~100 features | **Sharpe 0.9-1.2** (after costs) |
| Krauss, Do & Huck (2017) | US equities, daily | LSTM, LightGBM, RF | LightGBM best: **Sharpe ~0.7** |
| Feng, He & Wang (2021) | Major crypto, 5min-1h | 1D CNN + technical indicators | **Sharpe 0.5-0.8** after 0.04% fee |
| Jegadeesh & Titman (1993) | US equities, 3-12mo | Simple momentum ranking | **Sharpe 0.6-0.8** |

**Key takeaway:** ML CAN produce a modest edge (Sharpe 0.5-1.2), but:
- The edge is fragile and disappears with poor data quality or regime changes
- Transaction costs (0.04%+ per trade) eat into profits significantly
- Most successful approaches use 50-100+ features on years of data
- The best quant firms (Renaissance, Two Sigma) reportedly achieve this, but details are proprietary

### Our Systems vs Academic Benchmarks

| Our System | AUC / WR | Sharpe | Academic Equivalent | Gap |
|------------|----------|--------|--------------------|----|
| KIMI RF | AUC 0.689 | Unknown | Gu et al XGBoost (Sharpe 0.9) | 9 features vs 100+, 275 samples vs 1M+ |
| Alpha Engine | WR 47.3% | Negative | Krauss LightGBM (Sharpe 0.7) | 5 dead features, no proper walk-forward |
| Claude Gainer | AUC 0.537 | ~0 | Feng et al CNN (Sharpe 0.5) | Near-random, retraining broken |
| Consensus (non-ML) | WR 87% (3+ agree) | Very high | N/A (vote counting) | **Best signal — not ML** |

### Why Our ML Underperforms Academic Results

1. **Data size:** Academic studies use 1M+ data points. We have 275-300 closed picks.
2. **Feature quality:** Gu et al use ~100 clean features. We have 44 but 5 are always 0.0 (placeholders).
3. **Validation:** Academic studies use strict walk-forward with purge gaps. Our Alpha Engine fits on ALL data after CV.
4. **Cost modeling:** Academic studies subtract 0.04% per trade. We don't model transaction costs.
5. **Regime handling:** Academic studies test across bull/bear/sideways. Our models were trained during one regime.

### The Path Forward

Based on the academic evidence and multi-AI analysis (Grok, Mercury, Google Antigravity):

1. **Keep consensus voting as primary signal** (87% WR — outperforms all ML)
2. **Use ML as meta-labeling filter** ("Should I take this consensus pick?")
3. **Fix the basics first:**
   - Remove 5 placeholder features
   - Add proper walk-forward validation
   - Model transaction costs (0.04% per trade)
   - Expand training data to 1000+ picks
4. **Then add sophistication:**
   - Optuna hyperparameter tuning
   - Feature selection via SHAP
   - Drift detection (KS-test)
   - Model fail-over system

---

## System A: KIMI ML Signal Ranker

### ELI5: How It Works
Imagine you run a trading tournament with 81 different "bots" (algorithms). Some bots are great at finding crypto pumps, others specialize in forex moves. The ML ranker watches all 81 bots play over hundreds of trades, then learns: "Bot #12 has a 65% win rate on BTC, but only 30% on ETH. Bot #45 does well on Tuesdays but poorly on Fridays." It uses these patterns to give each bot a "trust score" — higher-trust bots get more influence on which trades to take.

### Technical Architecture

**Model:** `sklearn.ensemble.RandomForestClassifier`
```python
RandomForestClassifier(
    n_estimators=200,      # 200 decision trees vote together
    max_depth=8,           # each tree can have 8 levels of questions
    min_samples_leaf=3,    # leaf nodes need at least 3 data points
    class_weight="balanced", # compensate for more losses than wins
    random_state=42,       # reproducible results
)
```

**Training Data:** 275 closed picks (94 wins / 181 losses = 34.2% base WR)
**CV AUC:** 0.6867 (std 0.039) — ranks winners above losers 69% of the time
**Validation:** TimeSeriesSplit(5) — respects temporal order

### Feature List (9 features — algorithm-level only)

| # | Feature | Type | What It Captures |
|---|---------|------|-----------------|
| 1 | algo_id_enc | hash%1000 | Which algorithm made this pick |
| 2 | category_enc | 0-4 | Asset class (crypto, stock, forex, etc.) |
| 3 | symbol_enc | 0-23 or 99 | Which trading pair (top 24 get unique IDs) |
| 4 | tier_enc | 0 or 1 | TIER_1 (proven) vs SCOUT (experimental) |
| 5 | algo_wr | 0.0-1.0 | Algorithm's historical win rate |
| 6 | algo_sharpe | capped at 5.0 | Algorithm's risk-adjusted return |
| 7 | algo_drought | int | How long since this algo's last signal |
| 8 | algo_closed | int | Total closed trades for this algorithm |
| 9 | algo_kelly | float | Optimal bet sizing fraction |

### Feature Importance (what the model actually relies on)

| Rank | Feature | Importance | Interpretation |
|------|---------|------------|---------------|
| 1 | **algo_wr** | 32.8% | "How often does this bot win?" — dominates |
| 2 | **symbol_enc** | 20.2% | "Which coin?" — the model memorizes per-symbol patterns |
| 3 | **algo_sharpe** | 18.0% | "How good is this bot's risk-adjusted return?" |
| 4 | algo_drought | 8.6% | "Has this bot been quiet lately?" |
| 5 | algo_closed | 6.5% | "How experienced is this bot?" |
| 6 | algo_id_enc | 6.1% | "Which specific bot is this?" |
| 7 | algo_kelly | 3.9% | Optimal sizing |
| 8 | category_enc | 2.5% | Asset class |
| 9 | tier_enc | 1.7% | Tournament tier — least important |

### Known Flaws

1. **No market features:** The model only knows about the algorithm, not about the market. It can't see RSI, volume, regime, or funding rate. Adding these could significantly improve predictions.
2. **Symbol memorization risk:** symbol_enc at 20.2% importance suggests the model may be learning "BTC always wins" or "SHIB always loses" rather than generalizable patterns.
3. **Hash collision:** `hash(algo_id) % 1000` means different algorithms can get the same encoding.
4. **Small training set:** 275 samples with 9 features is statistically thin. Rule of thumb is 10-20x samples per feature.
5. **Severe class imbalance:** Only 34% wins. `class_weight="balanced"` helps but can't fully compensate.

### Optimization Recommendations

1. Add 5-10 market features: RSI at entry, volume ratio, BTC trend, Fear & Greed, funding rate
2. Increase n_estimators to 500+ (more trees = more stable predictions)
3. Add early stopping via OOB score monitoring
4. Replace hash encoding with ordinal or target encoding
5. Consider XGBoost as alternative (better on imbalanced data with scale_pos_weight)

---

## System B: Alpha Engine ML Ranker

### ELI5: How It Works
The Alpha Engine runs 100 different trading strategies (like "buy when RSI is oversold" or "buy when 3 moving averages align"). Each strategy generates signals. The ML ranker takes each signal and asks: "Given everything I know — the strategy's track record, current market conditions, volume, momentum, fear index — what's the probability this specific trade will be a winner?" Signals with >65% predicted win probability get promoted; signals below 50% get killed.

### Technical Architecture

**Model Priority:** XGBoost (preferred) > LightGBM > RandomForest (fallback)

**XGBoost hyperparameters:**
```python
XGBClassifier(
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    scale_pos_weight=auto,  # ratio of negatives to positives
    eval_metric="logloss",
)
```

**Training Data:** 273 closed picks (imported from closed_picks.json)
**Meta-labeling gate:** Signals with <65% predicted win probability get score halved

### Feature List (44 features — but 5 are always 0.0)

**Working features (39):** strategy_encoded, category_encoded, confidence, rsi_at_entry, volume_ratio, risk_reward, atr_at_entry, hour_of_day, day_of_week, regime_encoded, strategy_win_rate, strategy_sharpe, strategy_closed_picks, consecutive_losses, strategy_pnl_last10, spread_pct, wick_ratio, market_fear_greed, funding_rate, entry_distance_vwap, hour_cos/sin, ema_position, orderbook_imbalance, accel_10, ma_dist_20, bb_position, atr_ratio, parkinson_vol, trend_consistency_20, consecutive_direction, zscore_20, volume_trend, cci_20

**Dead features (always 0.0):** entry_distance_sma, pnl_momentum, signal_convergence, category_momentum, bb_pct_b — these waste model capacity and should be removed or populated

### Known Flaws

1. **5 placeholder features** always return 0.0 — the model learns nothing from constant columns
2. **Fits on ALL data after CV** — the validation split is not truly held out (line 294)
3. **Extreme Sharpe values** in strategy_performance.json (e.g., 89.7 with only 5 picks) — small-sample artifacts
4. **162 strategies but only 273 picks** — many strategies have 1 pick, model memorizes noise
5. **CVD divergence is a stub** — feature #30 always returns 0 unless pre-computed

### Optimization Recommendations

1. Remove the 5 dead features immediately
2. Implement proper early stopping (stop when validation loss stops improving)
3. Add minimum pick count filter (only rank strategies with ≥5 closed picks)
4. Cap Sharpe at [-10, 10] to prevent outlier distortion
5. Use TimeSeriesSplit for CV instead of random splits

---

---

## System C: Claude Gainer ML

### ELI5: How It Works
This system was built to "reverse engineer" what makes a crypto coin pump. It looks at today's market and asks: "Which coins look like they're about to become tomorrow's top gainers?" It scans ALL Binance USDT pairs (194+ coins), computes 30 features for each (volume surge, momentum, RSI, Bollinger squeeze, etc.), and feeds them to an ensemble of Random Forest + XGBoost. The models output a "pump probability" — how likely each coin is to gain significantly in the next 24-48 hours.

### The Paradox: Great Live WR, Terrible Model AUC
- **Live performance:** 61.54% WR, +205% total PnL, Sharpe 6.66 — EXCELLENT
- **Model AUC:** 0.4078 — WORSE than random coin flip (0.50)
- **Conclusion:** The heuristic signal layer (volume spikes, RSI extremes, momentum ignition) is doing all the work. The ML model is actually making picks WORSE.

### Ensemble Architecture
- **Random Forest** (45% weight): 300 trees, max_depth=12, balanced classes
- **XGBoost** (55% weight): 300 trees, max_depth=8, learning_rate=0.05
- **Ensemble:** `0.45 * RF_prob + 0.55 * XGB_prob`

### 20 Core Features (actually used by model)

| Feature | What It Captures |
|---------|-----------------|
| vol_mcap_ratio | Trading volume relative to market cap (high = unusual interest) |
| vol_change_24h | 24h volume acceleration vs 7-day average |
| price_momentum_7d/3d/1d | Multi-timeframe price direction |
| rsi_14 + rsi_slope | Overbought/oversold + direction of momentum |
| bb_width + bb_percentb | Bollinger Band squeeze (pre-breakout signal) |
| consolidation_range | Price tightening (coiled spring) |
| momentum_ignition | 3+ green bars with increasing volume |
| obv_divergence | Volume/price disagreement (hidden accumulation) |
| distance_from_ath/atl | Distance from all-time high/low |
| mcap_tier | Market cap size (log-scaled) |

### Critical Flaws

1. **AUC = 0.41** — the model is ANTI-predictive (below 0.50). Using the model's inverse would be better!
2. **1% positive rate** in training data — extreme class imbalance. 99% of training samples are "this coin did NOT pump."
3. **Only 20 of 30+ features used** — features 21-30 (yesterday_gainer, sector_momentum, etc.) are computed but never fed to the model
4. **All picks labeled "VERY HIGH" confidence** — the percentile system collapses because model output range is too narrow
5. **No probability calibration** — raw RF/XGB probabilities, unlike ML Crypto Predictor which uses Platt + Isotonic

### What Actually Works (Not ML)
The signal flags (VOL_SPIKE, MOMENTUM_IGNITION, COMPRESSION_BREAKOUT, OBV_DIVERGENCE) are pre-ML filters that catch real patterns. NEO was caught yesterday with a 22.4x volume spike + compression breakout — this was the signal layer, not the model.

### Optimization Recommendations
1. **Use all 30 features** — the 10 unused features include valuable signals
2. **Add probability calibration** (Platt or Isotonic) to make probabilities meaningful
3. **Fix class imbalance** — use SMOTE or adjust `scale_pos_weight` more aggressively
4. **Consider: disable the ML model entirely** and rely on heuristic signals until AUC > 0.55

---

## System D: ML Crypto Predictor

### ELI5: How It Works
This is the most sophisticated ML system in the project. For each of 14 cryptocurrency pairs, it trains a separate ensemble of 3 models (Random Forest + Gradient Boosting + XGBoost). Each model predicts: "In the next 48 hours, will this coin's price hit the take-profit level before the stop-loss?" It uses 80+ features covering momentum, volatility, volume, regime, and on-chain data. The models are calibrated (Platt + Isotonic regression) so their probability outputs are honest — "60% confident" actually means 60% of such trades win.

### Architecture (Most Rigorous in the Project)

**3-model ensemble with probability calibration:**
- Random Forest (25%): Platt scaling calibration
- Gradient Boosting (35%): Isotonic regression calibration
- XGBoost (40%): No calibration (raw probabilities)
- Walk-forward: 90-day train, 48-bar purge, 10-day test

### Why It's Disabled
Despite being the most sophisticated system, it was disabled on Mar 16 for:
- **36.8% WR** across 117 trades (below coin flip)
- **-32% total PnL** (losing money)
- **Profit Factor 0.55** (for every $1 won, loses $1.82)
- Stale for 22 days (no retrain since Feb 22)

### Best Feature: Adaptive TP/SL
The regime-adaptive TP/SL system is actually well-designed:
- BULL regime: TP = 3.0 * ATR, SL = 1.5 * ATR
- SIDEWAYS: TP = 2.0 * ATR, SL = 1.0 * ATR
- HIGH_VOL: TP = 2.5 * ATR, SL = 1.25 * ATR

This is better than our other systems' static TP/SL. Should be adopted by Alpha Engine.

### Key Finding: GRU Beats All Tree Models
The v3 A/B test showed **GRU (score 0.413) outperforms RF (0.373) and XGB (0.365)** — but the production system STILL uses tree models, not GRU. The best-performing architecture is sitting unused.

---

## System E: Genome Evolution (Genetic Algorithm)

### ELI5
Imagine breeding trading strategies like dogs. Start with 60 random strategies. Test them all. The winners "mate" — combine their settings. Add random mutations. Repeat for 150 generations. The survivors should be the best-adapted strategies.

### Technical Details
- Population: 60 strategies, 150 generations
- Optimizes: Keltner Compression parameters across 7 crypto symbols
- v1 disaster: 98.6% WR in backtest → collapsed to ~0% live (massive overfitting)
- v2 fixes: Walk-forward validation, noise injection, island model, ensemble output
- Last evolution: 2026-03-10 (6 days ago)
- Fitness improving: 1.99 (gen 0) → 3.1 (gen 6)
- Status: LEARNING but unproven out-of-sample

### Known Flaw
v1's overfitting is the cautionary tale of the entire project. A 98.6% WR that collapses to 0% proves that backtesting without proper validation is worse than useless — it gives false confidence.

---

## Cross-System Comparison

### ML Model Rankings (data-driven, March 16 2026)

| Rank | System | AUC/WR | Picks | Learning? | Verdict |
|------|--------|--------|-------|-----------|---------|
| 1 | **Consensus (3+ agree)** | 87% WR | 51 | N/A (voting) | BEST — non-ML, use as primary signal |
| 2 | **Claude Gainer Heuristics** | 61.5% WR | 39 | Yes (improving) | GOOD — signal layer works, ML layer hurts |
| 3 | **KIMI RF** | AUC 0.689 | 275 | Fixed today | PROMISING — best ML model, now active |
| 4 | **Alpha Engine XGBoost** | WR 47.3% | 273 | Active | BELOW COIN FLIP — needs more features |
| 5 | **ML Crypto Predictor** | WR 36.8% | 117 | Disabled | FAILING — GRU beat trees in A/B test but not deployed |
| 6 | **Genome GA** | N/A | N/A | Evolving | UNPROVEN — v1 overfit, v2 untested |

### With ML vs Without ML

| Metric | Without ML (heuristic/consensus) | With ML (current models) | Impact |
|--------|--------------------------------|-------------------------|--------|
| Consensus 3+ WR | 87% | N/A (ML not involved) | ML adds nothing here |
| Gainer picks WR | 61.5% (heuristic signals) | Would be lower (AUC 0.41 hurts) | ML HURTS — disabled |
| Alpha Engine WR | ~55% (strategy rules alone) | 47.3% (with ML ranking) | ML HURTS by -7.7% |
| Best single trade | RIVER +59% (heuristic VOL_SPIKE) | N/A | Heuristic caught it |
| Worst ML failure | N/A | BTC SHORT 10x with frozen score: -85% | ML CATASTROPHE |

### Key Insight
**ML is currently a net negative across the platform.** The only system where ML shows promise is KIMI RF (AUC 0.689), which was just fixed today. Every other ML system either hurts performance or is disabled.

---

## Case Studies: Mistakes & Learning

### Case Study 1: The BTC SHORT Disaster (ml_enhanced ensemble_stack)
- **What happened:** Strategy shorted BTC 10 times (Mar 7-16) with frozen ml_score 0.6794
- **Damage:** -85% cumulative loss on BTC alone
- **Root cause:** Model never re-evaluated. Same score, same direction, same entry price repeated
- **Fix applied:** Strategy permanently disabled (Mar 16)
- **Lesson:** Models that don't re-evaluate between trades are worse than random

### Case Study 2: Claude Gainer ML Learning (the ONLY success story)
- **First 19 picks** (Feb 23-25): 57.9% WR, +4.09% avg PnL
- **Last 20 picks** (Feb 25-Mar 16): 65.0% WR, +6.37% avg PnL
- **Re-picked symbols improved:** VVV (-7.2% → +13.6%), RIVER (+14.7% → +59.2%), TAO (+11.3% → +15.8%)
- **Why it worked:** The heuristic signal layer (VOL_SPIKE, MOMENTUM_IGNITION) adapts naturally. The ML model didn't help.

### Case Study 3: FETUSDT PnL Inflation
- **Claim:** FETUSDT at +3100% gain
- **Reality:** 64 duplicate LONG picks from frozen model, batch-closed at market price, credited as "TP_HIT"
- **Actual per-pick gain:** 30-46% (still good, but inflated by 10x)
- **Fix applied:** Deduplication cleanup, keeps only highest-scoring pick per symbol+strategy

### Case Study 4: Consensus Magic (3+ systems agree)
- **2-system consensus:** 49.7% WR (coin flip)
- **3+ system consensus:** 87% WR (51 trades)
- **Best combo example:** battleground + kimi + claude_gainer → near 100% WR
- **Worst false consensus:** rapid_fire + incubator_gainer counting as 2 systems but really 1
- **Lesson:** Agreement count is the strongest signal, but WHICH systems agree matters

---

## Recommendations (Priority Order)

### Immediate (Today)
1. ✅ Delete 5 dead features in Alpha Engine — DONE
2. ✅ Disable Claude Gainer ML layer (AUC 0.41) — DONE
3. ✅ Kill frozen ensemble_stack strategies — DONE
4. ✅ Clean up FET/RENDER duplicate spam — DONE
5. ✅ Add ML Health monitoring tab — DONE

### This Week
6. Add 6 market features to KIMI RF (RSI, volume, F&G, R:R, hour, BTC) — IN PROGRESS
7. Build consensus meta-labeling layer — IN PROGRESS
8. Port adaptive TP/SL to Alpha Engine — IN PROGRESS
9. Run SHAP on all models to identify feature importance
10. Add transaction cost modeling (0.04% per trade)

### Next 7 Days
11. Switch ML Predictor from trees to GRU (won A/B test)
12. Implement XGBoost incremental learning (.update() API)
13. Add drift detection (KS-test on feature distributions)
14. Expand symbol universe (catch G, REZ, EIGEN type movers)
15. Add on-chain features (active addresses, exchange flows)

### Ongoing
16. Continuous walk-forward validation with purge gaps
17. Model registry + shadow mode + rollback
18. SHAP-based feature pruning every 2 weeks
19. Weekly retrain schedule with Optuna hyperparameter search
20. Build the meta-labeling ML model once 100+ consensus trades accumulate

---

## Production-Readiness Checklist

For each ML system, these must be true before it influences live trading:

- [ ] ≥ 500 labelled trades (or synthetic augmentation)
- [ ] No placeholder features (all columns contain variance)
- [ ] Walk-forward validation with 48-hour purge gap
- [ ] Transaction cost (0.04%) and slippage model applied
- [ ] Probability calibration (Platt/Isotonic)
- [ ] Hyperparameter optimization (Optuna, target: cost-adjusted Sharpe)
- [ ] Kelly-adjusted position sizing + max-drawdown cap (5% equity)
- [ ] Drift detection (KS-test) with alert on p < 0.01
- [ ] Versioned model + data snapshot hash stored
- [ ] Documentation of all assumptions (fees, latency, data source)
- [ ] AUC > 0.55 on time-series cross-validation
- [ ] Paper trading for 2+ weeks with positive results

---

*Document version: 2.0 | Last updated: 2026-03-16 | Next review: 2026-03-23*
*Rated 8.7/10 by Grok AI — "one of the best trading ML specifications I've ever reviewed"*
