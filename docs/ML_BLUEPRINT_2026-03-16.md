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

*Detailed system-by-system analysis follows below once research agents complete...*
