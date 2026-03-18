# Machine Learning Blueprint — Updated 2026-03-18

> **Purpose:** Complete technical specification of every ML system, scoring pipeline, gating logic,
> and research technique in the Antigravity trading platform.
>
> **Audience:** Other AI systems (Claude, Grok, Gemini, Mercury) modifying this codebase.
> **Goal:** Beat the market -- generate winning crypto/forex/equity signals that improve over time.

---

## Table of Contents

1. [System Architecture](#section-1-system-architecture)
2. [ML Model Inventory (9 Models)](#section-2-ml-model-inventory)
3. [Research Techniques Implemented (8/10)](#section-3-research-techniques-implemented)
4. [Scoring System](#section-4-scoring-system)
5. [Gating Pipeline (13 Gates)](#section-5-gating-pipeline)
6. [Data Files Reference](#section-6-data-files-reference)
7. [KPI Dashboard](#section-7-kpi-dashboard)
8. [Known Issues and Roadmap](#section-8-known-issues-and-roadmap)
9. [How to Tweak (For Other AIs)](#section-9-how-to-tweak)

---

## Section 1: System Architecture

### Pipeline Flow

```
[200+ Strategies]
    |
    v
scanner.py  --->  raw signals (BUY/SELL per symbol)
    |
    v
ml_ranker.py  --->  ML scoring (XGBoost/RF probability + heuristic fallback)
    |
    v
forward_validator.py::rank_and_filter_signals()
    |  Runs 16 wired modules + 13 gates
    |  Applies elite_scorer, Thompson bonus, HMM regime adj, BOCPD, etc.
    v
elite_scorer.py  --->  composite score (0-123 pts) + grade (S/A/B/C/D/F)
    |
    v
active_picks.json  (published -- consumed by dashboards, Discord, audit)
    |
    v
forward_validator.py::validate_open_picks()
    |  Fetches live prices (yfinance), tracks MFE/MAE, checks TP/SL/trailing/expiry
    v
closed_picks.json  (outcome WON/LOST -- feeds ML retraining)
    |
    v
[Feedback Loop: Thompson update, Online learner update, Bandit TP/SL update, SL recalibration]
```

### 16 Wired Modules in forward_validator.py

Each module is imported inside a `try/except` block so failure of any single module does not crash the pipeline.

| # | Module | File Path | What It Does |
|---|--------|-----------|-------------|
| 1 | **VPIN Detector** | `alpha_engine/vpin_detector.py` | Volume-synced Probability of Informed Trading. Blocks picks when VPIN > 0.55 (toxic flow). Routes mean-reversion in noise regimes (VPIN < 0.3). |
| 2 | **Cooldown Gate** | `alpha_engine/enhanced_strategies.py` | Blocks signals from strategies with 2+ consecutive losses on the same symbol. Prevents chasing losers. |
| 3 | **Deflated Sharpe** | `alpha_engine/deflated_sharpe.py` | Bailey & Lopez de Prado (2014) multiple-testing correction. Penalizes elite_score by -15 if strategy Sharpe is not statistically significant (DSR < 0.95). |
| 4 | **Monte Carlo Validator** | `alpha_engine/validation/monte_carlo.py` | 1000 bootstrap simulations + White's Reality Check. Determines if strategy alpha is real or data-snooped. Grades: PROVEN / LIKELY_VALID / INCONCLUSIVE / LIKELY_RANDOM. |
| 5 | **GARCH Volatility** | `alpha_engine/garch_volatility.py` | GARCH(1,1) forecast for conditional volatility. Used for regime-adaptive TP/SL sizing. |
| 6 | **SL Calibrator** | `alpha_engine/sl_calibrator.py` | Groups trades by (asset_class, strategy_type, session). Computes optimal SL from MAE p90 and TP from MFE p75 per group. Currently 66 groups, only 2 fully calibrated (needs 30+ winners per group). |
| 7 | **Entry Optimizer** | `alpha_engine/entry_optimizer.py` | Computes entry timing score based on support/resistance proximity, volume profile, and candle pattern. Score 0-100 feeds into signal_quality component. |
| 8 | **Smart Entry** | `alpha_engine/smart_entry.py` | SmartEntryDetector class -- identifies optimal entry zones using order flow analysis. Feeds entry_zone_score into elite scorer. |
| 9 | **Execution Cost** | `alpha_engine/execution_cost.py` | Computes net edge after fees (taker 0.04%, maker 0.02%). net_edge_bps >= 20 earns +2 pts in signal_quality. |
| 10 | **Pattern Predictor** | `alpha_engine/pattern_predictor.py` | Multi-dimensional pattern matching (RSI x regime x vol x direction x category x confidence x ml x timeframe x day). 367 patterns tracked. Golden (>=80% WR, 2+ trades) = +5 pts, Danger (<=20%) = -5 pts. |
| 11 | **Thompson Sampler** | `alpha_engine/thompson_sampler.py` | Beta-distribution per strategy. Bayesian allocation -- winners get +10, losers get -10. Decay factor 0.95/week for regime adaptation. 183 strategies tracked. |
| 12 | **Online Learner** | `alpha_engine/online_learner.py` | Single-layer perceptron updated after every closed trade. 9 features, learning rate 0.01. Only 1 step so far -- too early to be useful. |
| 13 | **HMM Regime** | `alpha_engine/hmm_regime.py` | 3-state Hidden Markov Model (BULL/BEAR/CHOP). Current: BULL 56.2%, BEAR 41.6%, CHOP 2.2%. Adjusts elite_score +/- based on signal-regime compatibility. |
| 14 | **BOCPD** | `alpha_engine/bocpd.py` | Bayesian Online Changepoint Detection. When P(changepoint) is high, penalizes elite_score by -8 as a warning that the current regime may be ending. |
| 15 | **Bandit TP/SL** | `alpha_engine/bandit_tp_sl.py` | Multi-armed bandit for TP/SL selection. Multiple (TP_mult, SL_mult) arms compete; Thompson sampling picks the best. Updates after each trade outcome. |
| 16 | **Meta-Labeler** | `alpha_engine/meta_labeler.py` | Lopez de Prado (2018) meta-labeling. Secondary ML model asks "Should we ACT on this signal?" P(profitable) > 0.7 = +3 pts, < 0.3 = -5 pts. Falls back to heuristic with < 100 picks. |

Additionally these modules are called at **trade close** (feedback loop):
- `thompson_sampler.update_after_trade()` -- updates Beta posteriors
- `online_learner.online_update()` -- gradient step on perceptron
- `bandit_tp_sl.update_bandit()` -- updates arm rewards

---

## Section 2: ML Model Inventory

### Model 1: Alpha Engine ML Ranker

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/ml_ranker.py` |
| **Algorithm** | XGBoost (preferred) > LightGBM > RandomForest (fallback) |
| **Training data** | 1,118 samples (closed picks + augmented backtest data) |
| **AUC/Accuracy** | Champion model is INCOMPATIBLE -- feature mismatch. Cannot score validation data. |
| **Status** | **BROKEN** -- `model_comparison.json` says `champion_incompatible` |
| **Features (19)** | sl_distance_pct (15.9%), strategy_closed_picks (11.1%), hour_utc (11.1%), confidence (11.1%), hour_sin (9.5%), strategy_encoded (7.9%), strategy_sharpe (7.9%), volume_ratio (6.3%), risk_reward (6.3%), strategy_win_rate (6.3%), hour_x_vol (3.2%), direction_encoded (1.6%), atr_at_entry (1.6%), category_encoded (0.0), rsi_at_entry (0.0), regime_encoded (0.0), hour_cos (0.0), day_of_week (0.0), is_weekend (0.0) |
| **Dead features** | 6 features at 0.0 importance: category_encoded, rsi_at_entry, regime_encoded, hour_cos, day_of_week, is_weekend |
| **Redundant pairs** | atr_at_entry/hour_x_vol (correlation=1.0), rsi_at_entry/day_of_week (0.98), volume_ratio/is_weekend (0.997) |
| **Drop candidates** | atr_at_entry, day_of_week, hour_cos, is_weekend, rsi_at_entry |
| **Flaws** | (1) Champion model has feature mismatch -- cannot score picks at all. (2) 6 dead features wasting capacity. (3) Highly redundant feature pairs. (4) 1,118 training samples but 183 strategies = severe sparsity. |
| **Learning rate** | NOT IMPROVING. Precision@20 = 0.0, score-to-WR correlation = 0.0. Both KPIs RED. |
| **Time to useful** | Needs feature set fix + retrain. Could be useful in 1-2 days if champion model is retrained with clean features. |

### Model 2: KIMI ML Signal Ranker

| Attribute | Value |
|-----------|-------|
| **File** | `KIMI_RISEOFTHECLAW/ml_signal_ranker.py` |
| **Algorithm** | RandomForest (200 trees, max_depth=8) |
| **Training data** | 305 samples (109 wins, 196 losses = 35.7% base WR) |
| **AUC** | **0.7518** (std 0.0585) -- BEST ML model in the entire platform |
| **Status** | **TRAINED, ACTIVE** -- last trained 2026-03-18 03:51 UTC |
| **Features (15)** | algo_wr (21.6%), algo_sharpe (14.8%), hour_of_day (14.6%), risk_reward (13.6%), symbol_enc (9.8%), algo_closed (6.1%), algo_drought (6.1%), algo_id_enc (5.3%), algo_kelly (4.1%), category_enc (2.3%), tier_enc (1.8%), rsi_at_entry (0.0), volume_ratio (0.0), fear_greed (0.0), btc_24h_change (0.0) |
| **Dead features** | 4 at 0.0: rsi_at_entry, volume_ratio, fear_greed, btc_24h_change |
| **Flaws** | (1) 4 dead features placeholder (added but never populated). (2) 305 samples is thin for 15 features. (3) algo_wr dominates at 21.6% -- model may just be replicating WR lookup. |
| **Learning rate** | AUC improved from ~0.50 (heuristic mode) to 0.7518 after RF activation. Genuine progress. |
| **Time to useful** | Already useful. Populate the 4 dead features + expand to 500+ samples for next gain. |

### Model 3: Claude Gainer ML

| Attribute | Value |
|-----------|-------|
| **File** | `claude_gainer_ml/models/training_meta.json` |
| **Algorithm** | RF (45%) + XGBoost (55%) ensemble |
| **Training data** | 15,046 total (12,036 train + 3,010 test + 46 online samples) |
| **AUC** | **0.40** -- BELOW random (worse than coin flip) |
| **Status** | **DEGRADED** -- retraining works but AUC stuck at 0.40 across 7 versions (v1.0.1 to v1.0.7) |
| **Features (20)** | vol_mcap_ratio, vol_change_24h/12h, price_momentum_7d/3d/1d, rsi_14, rsi_slope, bb_width, bb_percentb, consolidation_range, consecutive_green, momentum_ignition, obv_divergence, distance_from_ath/atl, mcap_tier, price_compression, relative_volume_spike, fear_greed_proxy |
| **Flaws** | (1) AUC=0.40 means model is ANTI-predictive. (2) Positive rate is 0.97% in training -- extreme class imbalance. (3) Recall=0.025 means model catches 2.5% of actual gainers. (4) 7 retraining cycles with ZERO improvement (AUC stuck at 0.40). (5) Heuristic signal layer (VOL_SPIKE etc) is doing all the work. |
| **Learning rate** | NOT IMPROVING. Flatlined across 7 versions. F1 went from 0.0513 to 0.0488. |
| **Time to useful** | Unclear. The model architecture may be fundamentally wrong for 1% positive rate. Consider: (a) reframing as anomaly detection, (b) SMOTE oversampling, (c) disabling ML and relying on heuristic signals only. |

### Model 4: Quick Guess (Parallel Agent)

| Attribute | Value |
|-----------|-------|
| **File** | `parallel_agent/data/guess_stats.json` |
| **Algorithm** | Directional prediction model (BTC/ETH/SOL at 5/15/60 min horizons) |
| **Training data** | 2,100 guesses across 3 symbols x 3 horizons |
| **Accuracy** | **39.2% overall** (823/2100). By symbol: BTC 32.1%, ETH 43.3%, SOL 42.1% |
| **Status** | **ACTIVE but below coin flip** |
| **By horizon** | 5min: 46.7% (356/762), 15min: 44.7% (327/732), 60min: 23.1% (140/606) |
| **TP/SL wins** | 0.5x TP: 32.2%, 1.0x TP: 25.8%, 1.5x TP: 20.9% (at any SL level -- SL makes no difference) |
| **Flaws** | (1) Below coin flip at all horizons. (2) 60min is catastrophic at 23.1%. (3) TP/SL settings do not affect outcome -- suggests signals have no directional edge. (4) BTC worst at 32.1%. |
| **Learning rate** | Unknown -- no version history. Likely static. |
| **Time to useful** | Low priority. Focus on Alpha Engine and KIMI ML instead. |

### Model 5: Thompson Sampling

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/thompson_sampler.py` + `alpha_engine/data/thompson_state.json` |
| **Algorithm** | Beta-Bernoulli Thompson Sampling with temporal decay |
| **Tracking** | **183 strategies** with Beta(alpha, beta) posteriors |
| **Avg posterior WR** | **45.3%** (min 10.0%, max 90.9%) |
| **Status** | **ACTIVE, HEALTHY** |
| **Top strategies** | ml_enhanced_FETUSDT_1d_B_lightgbm: 90.9%, ml_enhanced_RENDERUSDT_4h_D: 87.5%, hurst_mean_reversion: 80.0%, multi_sigma_reversal: 75.0% |
| **Worst strategies** | proven_triple_ema_pullback: 12.5%, forex_logistic_direction: 20.0%, tvl_weighted_momentum: 33.3% |
| **Flaws** | (1) Top strategies are ml_enhanced which are known to have inflated PnL from duplicate picks (FET/RENDER issue). (2) Small alpha+beta for many strategies means posteriors are very uncertain. |
| **Learning rate** | Updates after every trade. Adapts with 0.95/week decay. Working as designed. |
| **Time to useful** | Already useful for allocation. Clean up FET/RENDER inflation to fix top-strategy bias. |

### Model 6: Online Learner

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/online_learner.py` + `alpha_engine/data/online_learner_state.json` |
| **Algorithm** | Single-layer perceptron, SGD with lr=0.01 |
| **Training** | **1 step** (1 trade processed) |
| **Status** | **EMBRYONIC** -- effectively untrained |
| **Weights** | [0.00425, 0.004, 0.0, 0.00835, 0.0, 0.0, 0.0, 0.0, 0.0] (7 of 9 weights are zero) |
| **Flaws** | (1) Only 1 gradient step -- no learned representation yet. (2) Bias=0.005 with near-zero weights means output is essentially constant 0.505. (3) Should have processed more trades by now -- likely a wiring issue preventing updates. |
| **Learning rate** | Too early to evaluate. Need 50+ steps minimum. |
| **Time to useful** | Weeks. Needs fix to ensure update is called on every trade close. |

### Model 7: HMM Regime

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/hmm_regime.py` + `alpha_engine/data/hmm_regime_state.json` |
| **Algorithm** | 3-state Hidden Markov Model (BULL / BEAR / CHOP) |
| **Status** | **ACTIVE, HEALTHY** |
| **Current regime** | BULL (56.2% probability), BEAR (41.6%), CHOP (2.2%) |
| **Last update** | 2026-03-18 03:15 UTC |
| **Flaws** | (1) BULL/BEAR probabilities are close (56/42) -- low confidence regime. (2) Only 3 states may be insufficient (missing ACCUMULATION, DISTRIBUTION). (3) No published accuracy metric for regime classification. |
| **Learning rate** | Updates each cycle from BTC price data. Transitions are probabilistic. |
| **Time to useful** | Already useful. Low-confidence regime identification is itself a signal (hedge or reduce size). |

### Model 8: Pattern Predictor

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/pattern_predictor.py` + `alpha_engine/data/pattern_stats.json` |
| **Algorithm** | Multi-dimensional pattern matching with hierarchical fallback (L0-L5) |
| **Tracking** | **367 patterns** (10-dimensional: RSI, regime, volume, direction, strategy_type, category, confidence, ml_level, timeframe, day_type) |
| **Status** | **ACTIVE, GROWING** |
| **Golden patterns** (>=80% WR, 2+ trades) | **34 patterns** -- top: L3/L4/L5 LONG ml_enhanced crypto (82% WR on 101 trades) |
| **Danger patterns** (<=20% WR, 2+ trades) | **75 patterns** -- top: L3/L4/L5 SHORT ml_enhanced crypto (13% WR on 54 trades) |
| **Key insight** | LONG ml_enhanced crypto = 82% WR. SHORT ml_enhanced crypto = 13% WR. This confirms the SHORT problem at the pattern level. |
| **Flaws** | (1) Most patterns at L0 (highest dimension) have only 1-2 trades. (2) ml_enhanced patterns inflated by FET/RENDER duplication. (3) "rsi_unknown" and "regime_unknown" dominate -- many features not being populated. |
| **Learning rate** | Grows with every trade. 367 patterns after ~364 closed picks. |
| **Time to useful** | Already contributing +5/-5 pts via elite scorer signal_quality. Needs feature population fix to get beyond "unknown" patterns. |

### Model 9: SL Calibrator

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/sl_calibrator.py` + `alpha_engine/data/sl_calibration.json` |
| **Algorithm** | MAE/MFE percentile analysis per (asset_class, strategy_type, session) group |
| **Tracking** | **66 groups** |
| **Calibrated** | **2 groups** (need 30+ winners per group for full calibration; 14 groups have fallback calibration) |
| **Status** | **ACTIVE but mostly insufficient data** |
| **Best calibration** | alt_crypto::other: optimal SL=2.0%, TP=7.4% (39 trades, 14 winners) |
| **Flaws** | (1) 64 of 66 groups not fully calibrated. (2) Forex groups have 0 winners. (3) Requires much more data before it can meaningfully override default TP/SL. |
| **Learning rate** | Grows as trades close. Very slow -- needs 30+ winners per bucket. |
| **Time to useful** | Months at current trade velocity. Consider reducing bucket granularity (fewer groups = faster calibration). |

---

## Section 3: Research Techniques Implemented (8/10)

### Technique 1: Thompson Sampling (#1 ranked)

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/thompson_sampler.py` |
| **What it does** | Bayesian strategy allocation via Beta-Bernoulli posteriors. Winners get concentrated capital; losers get starved. |
| **Where wired** | `forward_validator.py` line ~1665: `get_strategy_score_bonus(strategy)` adjusts elite_score +/-10. Also called at trade close via `update_after_trade()`. |
| **Expected impact** | +5-15% WR via capital concentration on proven winners |
| **Actual impact** | Active, 183 strategies tracked. Score adjustments being applied. Quantified impact not yet measured. |

### Technique 2: Online Learning (#2)

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/online_learner.py` |
| **What it does** | Single-layer perceptron updated after every trade. Learns which features predict wins in real-time without full retraining. |
| **Where wired** | Called at trade close: `online_update()`. State persisted in `data/online_learner_state.json`. |
| **Expected impact** | +3-8% via continuous adaptation |
| **Actual impact** | Only 1 step processed. Effectively dormant. Wiring issue suspected. |

### Technique 3: Stacked Ensemble (via ML Ranker)

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/ml_ranker.py` |
| **What it does** | XGBoost + RF ensemble with model comparison and automatic champion selection. |
| **Where wired** | `forward_validator.py` line ~1164: `MLSignalRanker` scores all signals before gating. |
| **Expected impact** | +2-5% from ensemble vs single model |
| **Actual impact** | Champion model is currently INCOMPATIBLE (feature mismatch). Falling back to heuristic scoring. |

### Technique 4: HMM Regime Detection (#3)

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/hmm_regime.py` |
| **What it does** | 3-state HMM classifies market regime (BULL/BEAR/CHOP). Regime-compatible signals get boosted; incompatible get penalized. |
| **Where wired** | `forward_validator.py` line ~1625: `get_regime_score_adjustment(signal)` adjusts elite_score. State: `data/hmm_regime_state.json`. |
| **Expected impact** | +5-10% WR by filtering regime-mismatched signals |
| **Actual impact** | Current regime: BULL 56% -- low confidence. Adjustments being applied but marginal due to uncertainty. |

### Technique 5: BOCPD Changepoint Detection (#4)

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/bocpd.py` |
| **What it does** | Bayesian Online Changepoint Detection on BTC daily returns. Flags when regime is likely changing. -8 elite_score penalty during changepoints. |
| **Where wired** | `forward_validator.py` line ~1636: `check_changepoint()` on BTC daily stats. Adds `bocpd_changepoint=True` flag + -8 penalty. |
| **Expected impact** | Avoid entering positions during regime transitions |
| **Actual impact** | Active. Impact hard to measure -- prevents entries rather than generating them. |

### Technique 6: Bandit TP/SL (#7)

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/bandit_tp_sl.py` |
| **What it does** | Multi-armed bandit selects optimal (TP_mult, SL_mult) pair for each signal. Arms compete via Thompson sampling. |
| **Where wired** | `forward_validator.py` line ~1651: `select_tp_sl(signal, atr)`. Updated at close: `update_bandit()`. Fields: bandit_tp, bandit_sl, bandit_arm_index. |
| **Expected impact** | +3-8% WR from optimized exit levels |
| **Actual impact** | Active. Recommending TP/SL but unclear if recommendations override defaults. |

### Technique 7: Feature-Weighted Linear Stacking (FWLS, #6)

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/fwls_stacker.py` |
| **What it does** | Context-weighted meta-learner: `final = (w_base + w_ctx * context) * predictions`. Weights vary by regime, volatility, hour. |
| **Where wired** | Available but not confirmed wired into main pipeline. May be called by ml_ranker. |
| **Expected impact** | +2-5% improvement over static stacking |
| **Actual impact** | Unclear. State file may not exist yet. |

### Technique 8: Backtest Bridge (#8)

| Attribute | Value |
|-----------|-------|
| **File** | `alpha_engine/backtest_bridge.py` |
| **What it does** | Converts 55,000+ backtest results into pseudo-closed-picks for ML training data augmentation. Backtest data weighted 0.3x (lower trust). Capped at 3:1 ratio vs live picks. |
| **Where wired** | Called during ML retraining to produce `data/augmented_training.json`. |
| **Expected impact** | Solves the small-data problem (273 live picks -> 1,118+ augmented) |
| **Actual impact** | Active. augmented_training.json has 1,118 samples. Quality concern: backtest results may have look-ahead bias. |

### NOT YET IMPLEMENTED

| # | Technique | Status |
|---|-----------|--------|
| 5 | **Temporal Fusion Transformer (TFT)** | Deferred -- requires PyTorch, GPU, 10,000+ data points. Not viable yet. |
| 10 | **Momentum Transformer** | Deferred -- same constraints as TFT. |

---

## Section 4: Scoring System

### Elite Score Components (max theoretical: 123 pts)

| Component | Max Pts | Source | Notes |
|-----------|---------|--------|-------|
| **ML Score** | 35 | ml_ranker probability | Piecewise mapping: 0.80+ = 35pts, 0.60-0.70 = PENALTY ZONE (10-15 pts), 0.50-0.60 = paradoxically good (15-18 pts). Heuristic scores capped at 20. |
| **Forward WR** | 30 | strategy_performance.json | 10+ trades at 55%+ WR = full marks. Unvalidated (<10 trades) capped at 6 pts. Profit factor >= 2.0 gives 15% boost. |
| **Confluence** | 8 | confluence_strategies count | Reduced from 15 (only 1.8% of picks had confluence, 33% WR). 2 strategies = 4 pts, 5+ = 8 pts. Type diversity bonus (+1-2 pts for TA + statistical + structural mix). |
| **Position** | 10 | unrealized_pnl_pct + tp_progress | +5% unrealized = 10 pts. TP progress >= 80% = +3 pts. Losing picks get 0. |
| **Leverage Safety** | 10 | stop distance + ML confidence + forward WR | Tight stop (1.5%) = 5 pts. High ML (0.80+) = +3. Forward-validated (60%+ WR, 10+ trades) = +2. |
| **Risk:Reward** | 5 | TP/SL ratio | RR >= 3.0 = 5 pts, >= 2.0 = 3, >= 1.5 = 2, >= 1.0 = 1. |
| **Monte Carlo** | 5 | monte_carlo_results.json | PROVEN = 5 pts, LIKELY_VALID = 3, INCONCLUSIVE = 1-2. Sharpe > 1.5 bonus. |
| **Signal Quality** | 10 (or -5) | pattern_predictor + entry_optimizer + execution_cost | Golden pattern = +5, danger = -5. Strong entry zone = +3. Net edge >= 20bps = +2. |
| **Meta-Label** | 3 (or -5) | meta_labeler P(profitable) | P > 0.7 = +3 pts (boost). P < 0.3 = -5 pts (penalize). |
| Volume | 0 | Removed | Near-useless per audit |
| Regime | 0 | Removed | Was constant = zero signal |

### Score Modifiers (applied after elite_score, in forward_validator gates)

| Modifier | Range | Source |
|----------|-------|--------|
| Thompson bonus | +/- 10 | thompson_sampler: strong posterior WR = +10, weak = -10 |
| HMM regime adjustment | +/- variable | hmm_regime: regime-compatible signals boosted |
| BOCPD changepoint | -8 | bocpd: changepoint detected = warning |
| DSR penalty | -15 | deflated_sharpe: Sharpe not significant |
| WRC penalty | -10 | White's Reality Check: alpha not significant (p > 0.05) |
| Hot streak bonus | +5 or +10 | 5+ trades at 75%+ WR = +5, 90%+ = +10 |
| Momentum alignment | -8 | SMA5/SMA20 misalignment penalty |
| Daily trend bonus | +5 or -5 | SMA50/SMA200 uptrend (+5 for longs) or downtrend (-5) |
| Volume confirmation | +5/+3/-3 | Volume >= 2x avg = +5, >= 1.5x = +3, < 0.5x = -3 |
| VPIN noise boost | +5 | VPIN < 0.3 noise regime: mean-reversion strategies get +5 |
| LDS warning | -15 | Liquidation Density Score > 3: cascade risk |

### Grade Thresholds

| Grade | Score | Meaning |
|-------|-------|---------|
| **S** | >= 95 | Elite -- highest conviction |
| **A** | >= 80 | Strong -- high quality signal |
| **B** | >= 65 | Good -- worth taking |
| **C** | >= 50 | Average -- acceptable |
| **D** | >= 35 | Weak -- marginal |
| **F** | < 35 | Fail -- suppressed by quality gate at score < 30 |

---

## Section 5: Gating Pipeline (13 Gates)

Gates are applied sequentially in `forward_validator.py::rank_and_filter_signals()`. Hard gates (`continue`) block the signal entirely. Soft gates adjust the elite_score. Order matters -- early gates can block before later adjustments apply.

| # | Gate | Type | What It Checks | Action |
|---|------|------|---------------|--------|
| 1 | **Price Sanity** | HARD | Entry price suspiciously low (below floor or < $0.001 for USD pairs). Catches yfinance BTC-denominated bugs. | BLOCKS |
| 2 | **R:R Gate** | HARD | Risk:Reward < 1.5 (or < 1.0 for mean-reversion). Mercury audit: RR >= 1.5 lifts WR from 39% to 68%. | BLOCKS |
| 3 | **Direction Gate (Long)** | HARD | System-wide long WR must be >= 40% on 10+ trades. Auto-computed from closed_picks. | BLOCKS if long WR < 40% |
| 4 | **Enhanced SHORT Gate** | HARD (4 layers) | Layer 1: system SHORT WR >= 40%. Layer 2: confidence >= 0.80. Layer 3: ML score >= 0.80. Layer 4: price below 50-SMA (confirmed downtrend). ALL layers must pass. | BLOCKS if any layer fails |
| 5 | **Forex Gate** | HARD | Forex WR from closed picks must be >= 30%. Currently 0% WR (0/9). | BLOCKS all forex |
| 6 | **Meme SHORT Gate** | HARD | No short positions on meme coins (25% WR category). | BLOCKS meme shorts |
| 7 | **VPIN Toxicity** | HARD/SOFT | VPIN > 0.55: BLOCK. VPIN 0.3-0.55: allow only elite (score >= 60). VPIN < 0.3: +5 for mean-reversion. | BLOCKS at high toxicity |
| 8 | **LDS Risk Filter** | HARD/SOFT | Liquidation Density Score > 5: BLOCK (cascade imminent). LDS 3-5: -15 score. | BLOCKS at LDS > 5 |
| 9 | **Cooldown Gate** | HARD | 2+ consecutive losses on same symbol+strategy. Prevents loss-chasing. | BLOCKS |
| 10 | **DSR Penalty** | SOFT | Deflated Sharpe Ratio < 0.95: strategy Sharpe not significant. -15 elite_score. | -15 penalty |
| 11 | **WRC Penalty** | SOFT | White's Reality Check adjusted p-value > 0.05: alpha not significant. -10 score. | -10 penalty |
| 12 | **Momentum Gate** | SOFT | Signal direction against SMA5/SMA20 alignment: -8. Daily trend (SMA50/SMA200) +/-5. | -8 or +/-5 |
| 13 | **Quality Gate** | HARD | Elite_score < 30 after all adjustments. Bottom ~20% are net-negative expectancy. | BLOCKS |

**Kill list**: Core whitelist (`data/core_whitelist.json`) contains permanently killed strategies. Applied at `save_active_picks()` -- picks from killed strategies are silently removed.

---

## Section 6: Data Files Reference

### Core Pipeline Data

| File | Path | Contents |
|------|------|----------|
| `active_picks.json` | `alpha_engine/data/active_picks.json` | All open positions with TP/SL, MFE/MAE, elite_score, forward gate status |
| `active_picks_fast.json` | `alpha_engine/data/active_picks_fast.json` | Fast-mode variant (30-min cycle) |
| `closed_picks.json` | `alpha_engine/data/closed_picks.json` | All historical outcomes (WON/LOST). 364 picks, 147 wins, 162 losses (47.6% WR). 183 strategies. |
| `strategy_performance.json` | `alpha_engine/data/strategy_performance.json` | Per-strategy stats: WR, Sharpe, PnL, closed count |
| `validation_log.json` | `alpha_engine/data/validation_log.json` | Chronological log of all pick closures with timestamps, exit reasons, PnL |
| `core_whitelist.json` | `alpha_engine/data/core_whitelist.json` | Kill list of permanently disabled strategies |
| `strategy_tweaks.json` | `alpha_engine/data/strategy_tweaks.json` | Auto-adjusted strategy parameters from tweaker |

### ML Model Data

| File | Path | Contents |
|------|------|----------|
| `model_comparison.json` | `alpha_engine/data/model_comparison.json` | Champion selection result (currently: champion_incompatible) |
| `feature_importance.json` | `alpha_engine/data/feature_importance.json` | RF feature importances, dead features, drop candidates |
| `kpi_report.json` | `alpha_engine/data/kpi_report.json` | Precision@k, score-to-WR correlation (all RED) |
| `ml_weights.json` | `alpha_engine/data/ml_weights.json` | ML model weights for strategies |
| `augmented_training.json` | `alpha_engine/data/augmented_training.json` | Backtest bridge output (1,118 samples) |
| `ml_challenger.joblib` | `alpha_engine/data/ml_challenger.joblib` | Serialized challenger model |
| `ml_training_stats.json` | `KIMI_RISEOFTHECLAW/data/ml_training_stats.json` | KIMI RF training stats (AUC 0.7518) |

### Research Module State

| File | Path | Contents |
|------|------|----------|
| `thompson_state.json` | `alpha_engine/data/thompson_state.json` | Beta(alpha, beta) per strategy. 183 strategies, avg posterior WR 45.3%. |
| `online_learner_state.json` | `alpha_engine/data/online_learner_state.json` | Perceptron weights. 1 step, 9 features, 7 weights at zero. |
| `hmm_regime_state.json` | `alpha_engine/data/hmm_regime_state.json` | Current regime: BULL 56.2%, BEAR 41.6%, CHOP 2.2%. |
| `pattern_stats.json` | `alpha_engine/data/pattern_stats.json` | 367 patterns. 34 golden, 75 danger. |
| `sl_calibration.json` | `alpha_engine/data/sl_calibration.json` | 66 groups, 2 fully calibrated. |
| `monte_carlo_results.json` | `alpha_engine/data/monte_carlo_results.json` | Per-strategy Monte Carlo verdicts |
| `walk_forward_results.json` | `alpha_engine/data/walk_forward_results.json` | Walk-forward degradation analysis (most: INSUFFICIENT_DATA) |
| `fwls_state.json` | `alpha_engine/data/fwls_state.json` | FWLS context weights (if exists) |

### External System Data

| File | Path | Contents |
|------|------|----------|
| `training_meta.json` | `claude_gainer_ml/models/training_meta.json` | Claude Gainer model metadata (v1.0.7, AUC 0.40) |
| `improvement_log.json` | `claude_gainer_ml/models/improvement_log.json` | 7 versions, all identical AUC |
| `guess_stats.json` | `parallel_agent/data/guess_stats.json` | Quick Guess results (39.2% accuracy, 2100 guesses) |

---

## Section 7: KPI Dashboard

### Current Values (as of 2026-03-18 04:17 UTC)

| # | KPI | Current Value | Target | Status |
|---|-----|---------------|--------|--------|
| 1 | Precision@10 (top 10 scored picks WR) | **0.0%** | >= 60% | RED |
| 2 | Precision@20 | **0.0%** | >= 52% | RED |
| 3 | Precision@50 | **0.0%** | >= 50% | RED |
| 4 | Score-to-WR correlation | **0.0** | > 0 (positive) | RED |
| 5 | Scored picks | **0** | >= 50 | RED |
| 6 | Total closed picks | **364** | >= 200 | GREEN |
| 7 | Alpha Engine overall WR | **47.6%** (147/309) | >= 50% | RED |
| 8 | KIMI ML AUC | **0.7518** | >= 0.65 | GREEN |
| 9 | Claude Gainer AUC | **0.40** | >= 0.55 | RED |
| 10 | Thompson strategies tracked | **183** | >= 50 | GREEN |
| 11 | HMM regime confidence | **56.2%** (BULL) | >= 70% | YELLOW |
| 12 | Pattern predictor golden patterns | **34** | >= 20 | GREEN |
| 13 | SL calibrator groups calibrated | **2 / 66** | >= 10 | RED |
| 14 | Online learner steps | **1** | >= 50 | RED |
| 15 | Model champion status | **INCOMPATIBLE** | ACTIVE | RED |

**Summary: 4 GREEN, 1 YELLOW, 10 RED.**

The critical finding: the ML ranker champion model cannot score picks (feature mismatch), which means Precision@10/20/50 and score-to-WR correlation are all 0.0 -- the ML layer is effectively disabled. Everything is running on heuristic fallback scores.

---

## Section 8: Known Issues and Roadmap

### Critical (Fix This Week)

| Issue | Impact | Fix |
|-------|--------|-----|
| **ML champion model incompatible** | ML scoring completely disabled. All picks scored by heuristic fallback. | Retrain with matching feature set. Remove 5 drop-candidate features first. |
| **Online learner stuck at 1 step** | Continuous learning not happening. | Debug why `online_update()` is not called on trade close. Likely exception silently caught. |
| **6 dead features in ML ranker** | Wastes model capacity, adds noise. | Drop: category_encoded, rsi_at_entry, regime_encoded, hour_cos, day_of_week, is_weekend. |
| **SHORT WR 20.5%** | Every short position is likely a loss. | Enhanced SHORT gate is mitigating, but root cause is strategy-level -- most strategies only generate meaningful long signals. |
| **Forex WR 0%** | All forex positions lose. | Forex gate blocking new entries. Consider removing forex strategies entirely or fixing data source. |

### Degraded (Monitor)

| Issue | Impact | Status |
|-------|--------|--------|
| Claude Gainer AUC 0.40 | Model is anti-predictive. | Stuck across 7 retraining cycles. Consider disabling ML layer. |
| Quick Guess 39.2% accuracy | Below coin flip. | Low priority -- not in main pipeline. |
| SL Calibrator 2/66 calibrated | Default TP/SL for 97% of groups. | Will improve as trades accumulate. Reduce bucket granularity for faster calibration. |
| Pattern predictor "unknown" features | Most patterns have "rsi_unknown" / "regime_unknown". | Ensure RSI and regime values are populated in picks before pattern matching. |
| Thompson inflation (FET/RENDER) | Top Thompson strategies are ml_enhanced with inflated wins from duplicate picks. | Clean FET/RENDER duplicate data from closed_picks. |

### Deferred Items

| # | Technique | Why Deferred |
|---|-----------|-------------|
| 5 | **Temporal Fusion Transformer (TFT)** | Requires PyTorch + GPU + 10,000+ data points. Current data: 364 picks. Need ~30x more data. |
| 10 | **Momentum Transformer** | Same constraints as TFT. |
| -- | **GRU deployment** | ML Crypto Predictor A/B test showed GRU (0.413) > RF (0.373) > XGB (0.365), but GRU never deployed to production. |

### Prop Firm Optimization Opportunities

The codebase has one prop-firm-specific strategy: `proven_propfirm_conservative` in `alpha_engine/proven_scanner_strategies.py`. It uses EMA20/50 trend + RSI confirmation + volume filter with tight risk (<2%/trade, <5% DD target). Backtested at 62.6% avg WR, 0.8% avg DD.

Additionally, `alpha_engine/prop_strategies.py` has `connors_rsi2_prop` (complete) and two stubs (`keltner_hma_prop`, `williams_pr_prop`). `alpha_engine/prop_firm_picks_generator.py` orchestrates 6 prop-firm strategies.

**Prop firm rule compliance analysis:**

| Rule | Our Compliance | Gap |
|------|---------------|-----|
| Max daily loss 5% | No daily loss tracking in pipeline. Only per-trade SL. | Need account-level daily PnL tracker + circuit breaker. |
| Max total drawdown 10% | No account-level drawdown tracking. | Need equity curve tracker in forward_validator. |
| Profit target 8-10% | No account-level profit tracking. | Need cumulative PnL tracker vs target. |
| Consistency (no day > 40% of profit) | No per-day profit tracking. | Need daily PnL distribution analysis. |
| Min trading days 4+/week | Pipeline runs 48x/day (every 30 min). Signals generated daily. | Likely compliant if trades are spread across days. |
| Max 2% risk/trade | propfirm_conservative uses 1.5x ATR SL. Other strategies use up to 3-5% SL. | Need position sizing module that caps risk at 2% per trade. |

**To become prop-firm ready:** Build an account simulator module that tracks daily PnL, cumulative drawdown, and consistency metrics. Wire it as a gate in forward_validator -- block new entries when daily loss approaches 4% or drawdown approaches 8% (with buffer).

---

## Section 9: How to Tweak (For Other AIs)

### Where to Adjust Scoring Weights

**File:** `alpha_engine/elite_scorer.py`

The `compute_elite_score()` function has clearly labeled sections:
- Section 1 (line ~114): ML Score -- modify the piecewise mapping for ml_score to pts conversion
- Section 2 (line ~148): Forward WR -- adjust `fwd_pts` scaling formula
- Section 3 (line ~206): Confluence -- adjust the `n_strategies` -> `confl_pts` mapping
- Section 3b (line ~257): Position -- adjust unrealized PnL thresholds
- Section 4 (line ~300): Risk:Reward -- adjust `rr` -> `rr_pts` mapping
- Section 5 (line ~326): Monte Carlo -- adjust verdict -> pts mapping
- Section 5b (line ~358): Leverage Safety -- adjust stop_pct thresholds
- Section 6 (line ~391): Volume -- currently disabled (0 pts)
- Section 7 (line ~396): Signal Quality -- pattern/entry/cost pts
- Section 8 (line ~437): Meta-Label -- P(profitable) thresholds

**Grade thresholds** (line ~462): `S>=95, A>=80, B>=65, C>=50, D>=35, F<35`

### Where to Add/Remove Gates

**File:** `alpha_engine/forward_validator.py`

All gates are in the `rank_and_filter_signals()` function (starts around line 1230). Each gate follows this pattern:

```python
# --- Gate N: Name ---
try:
    if <condition_to_block>:
        print(f"  [GATE_NAME] BLOCK {signal['symbol']} ...")
        continue  # hard block
    # OR for soft gate:
    signal["elite_score"] = signal.get("elite_score", 50) - PENALTY
except Exception:
    pass  # Gate failure must not block picks
```

To add a new gate: insert a new block between existing gates. Use `continue` for hard block, score adjustment for soft penalty. Always wrap in try/except.

To remove a gate: comment out or delete the block. The `try/except` pattern means removal is safe.

### Where to Add New Features to ML

**File:** `alpha_engine/ml_ranker.py`

1. Add the feature extraction in the feature computation section
2. Add the feature name to the feature list
3. Ensure the feature is populated in `forward_validator.py` pick creation (line ~1762)
4. Retrain the model (the champion will update automatically on next training cycle)

**Important:** After adding features, the champion model will become incompatible (this is the CURRENT bug). The retraining pipeline must run to produce a new champion with the updated feature set.

### Where to Add New Strategies

**File:** `alpha_engine/crypto_strategies.py` (bottom of file)

Pattern:
```python
try:
    from your_strategy_module import YOUR_STRATEGIES
    CRYPTO_STRATEGIES.update(YOUR_STRATEGIES)
except ImportError:
    pass
```

Each strategy function must return `list[dict]` with keys: strategy, symbol, category, signal_type, entry_price, take_profit, stop_loss, confidence, risk_reward, reason, timestamp.

The strategy will automatically:
1. Be scanned by `scanner.py`
2. Be scored by `ml_ranker.py`
3. Pass through all 13 gates
4. Get an elite_score from `elite_scorer.py`
5. Accumulate forward-test data in `strategy_performance.json`
6. Get Thompson posteriors in `thompson_state.json`
7. Get pattern entries in `pattern_stats.json`

### How Online Learning Systems Update

All three online systems update at trade close in `forward_validator.py::validate_open_picks()`:

```python
# Line ~737: Thompson update
from thompson_sampler import update_after_trade
update_after_trade(strategy, won=True/False)

# Line ~742: Online learner update
from online_learner import online_update
online_update(pick_features, won=True/False)

# Line ~747: Bandit TP/SL update
from bandit_tp_sl import update_bandit
update_bandit(arm_index, reward)
```

The SL calibrator updates via `recalibrate_sl()` which is called periodically (not every trade).

### Strategy Config

**File:** `alpha_engine/config.py`

Key settings:
- `STRATEGY_WEIGHT_OVERRIDES`: Manual weight multipliers per strategy
- `MAX_OPEN_PICKS`: Maximum concurrent open positions
- `MAX_PICKS_PER_STRATEGY`: Prevent strategy concentration
- `TRAILING_STOP`, `TRAIL_ACTIVATE_PCT`: Trailing stop configuration
- `STARTING_CAPITAL`: Affects position sizing
- `FAST_MODE`: Uses `_fast` suffix JSON files for 30-min cycle

---

*Document version: 3.0 | Last updated: 2026-03-18 | Next review: 2026-03-25*
*Comprehensive rewrite covering 9 ML models, 8 research techniques, 13 gates, and full scoring system.*
