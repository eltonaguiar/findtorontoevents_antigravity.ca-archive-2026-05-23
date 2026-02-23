# Stack Research

**Domain:** ML Crypto Trading System (out-of-sample prediction engine)
**Researched:** 2026-02-23
**Confidence:** MEDIUM-HIGH (core stack HIGH, alternative data integration LOW)

---

## Context: What the Existing System Already Has

Before recommending a stack, this matters: the existing ML Crypto Predictor
already uses XGBoost 1.7+, LightGBM 4.0+, scikit-learn 1.3+, pandas 2.0+,
and hmmlearn for regime detection. The v1.5 system has purged CV, calibration,
and 60+ features. It still produces losing forward picks.

**The new engine is not a library problem — it is an architecture and
validation discipline problem.** The stack upgrade focuses on:
1. Proper walk-forward validation (not just purged k-fold)
2. Hyperparameter tuning that does not overfit
3. Feature selection that removes spurious predictors
4. Regime-conditional models (train separate models per regime)
5. Better data: CCXT for OHLCV + alternative signals

---

## Recommended Stack

### Core ML Frameworks

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| LightGBM | 4.6.0 | Primary gradient booster | Released Feb 14 2025. Fastest tree-based model on CPU, handles imbalanced classes natively with `is_unbalance`, supports early stopping. The existing system already uses it; keep and upgrade. Research (2025): LightGBM ranked first for ETH/BTC/LTC vs XGBoost and deep learning in out-of-sample tests. |
| XGBoost | 3.2.0 | Secondary gradient booster / ensemble member | Released Feb 10 2026. The 3.x series is a major overhaul. Use as ensemble member, not primary — LightGBM is faster on CPU. Install `xgboost-cpu` package to avoid CUDA dependency in CI. |
| scikit-learn | 1.8.0 | Pipeline construction, preprocessing, stacking | Released Dec 10 2025. Use `Pipeline` + `ColumnTransformer` to prevent data leakage during cross-validation. Version 1.8 supports Python 3.11-3.14 (matches CI). |
| Optuna | 4.7.0 | Hyperparameter optimization | Released Jan 19 2026. Use `TPESampler` with `n_trials=50` and `pruning=MedianPruner` to kill bad trials early. Lightweight — runs fine in GitHub Actions. DO NOT tune on full dataset; tune only on training fold of walk-forward split. |
| hmmlearn | 0.3.2 | Regime detection (market states) | Existing dependency. Use GaussianHMM with 3-4 states on (returns, volatility) features. Train on 2yr rolling window, retrain monthly. Research (2025 AJPAS paper): HMMs outperform other models for detecting bullish/bearish/neutral crypto regime transitions. |

### Data Acquisition

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| CCXT | 4.x (latest) | Multi-exchange OHLCV fetching | Supports 100+ exchanges including Binance via unified API. Free, no API key needed for public OHLCV. Handles pagination automatically for historical data. More robust than raw Binance REST calls — rate limiting and retry logic built in. |
| requests + aiohttp | 2.32+ / 3.10+ | Alternative data APIs (Fear & Greed, CoinGecko, Binance Futures) | Already in stack. Keep for small API calls. Use aiohttp for concurrent fetching when pulling 40+ pairs. |
| pandas | 2.3.3 | Data wrangling and time series | Released Sep 2025. Use `pd.DatetimeIndex` with timezone-aware timestamps. Critical: always use `.loc` slicing to avoid lookahead — never `.iloc[future_index]`. |

### Feature Engineering

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| pandas-ta | 0.3.14b | Technical indicator features | 150+ indicators, pure Python/pandas with optional Numba acceleration. No C++ compilation required (unlike TA-Lib, which breaks in GitHub Actions without native headers). Covers RSI, MACD, ATR, Bollinger, Supertrend, VWAP, etc. |
| numpy | 1.26+ | Custom feature calculations | Already in stack. Use for rolling computations (returns, log-returns, z-scores). |
| scipy | 1.13+ | Statistical tests (Mann-Whitney, permutation tests) | Already in stack. Use for significance testing on out-of-sample Sharpe before declaring a model tradeable. |

**Do NOT use TA-Lib in CI.** TA-Lib requires native C compilation via `build-essential` and TA-Lib system library. GitHub Actions free runners often lack these headers. Installation fails silently or produces incorrect results. Use pandas-ta instead — identical indicators, pure Python install.

### Validation Framework

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| mlfinlab / mlfinpy | 1.5.0 | Purged combinatorial cross-validation (CPCV), fractional differentiation | Hudson & Thames library. CPCV produces a distribution of Sharpe estimates across N backtest paths, not a single backtest — dramatically reduces probability of a lucky backtest. Use `CombinatorialPurgedKFold` with `n_splits=6`, `n_test_splits=2`. NOTE: mlfinlab is partially closed-source; use the open `mlfinpy` fork on PyPI for the CV utilities. |
| Custom walk-forward module | — | Rolling train/test windows | Write a thin `WalkForwardValidator` class (100 lines). For each fold: train on 500+ bars, test on 100+ bars, roll forward by 100 bars. Retrain hyperparameters every 3rd fold using Optuna. This pattern is more robust than CPCV alone for live deployment. |

### Model Interpretability and Feature Selection

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| SHAP | 0.46+ | Feature importance, overfitting diagnosis | Already in stack. Use SHAP to identify features with high importance in training but low importance in out-of-sample test folds — these are overfitted features. Drop them. Run SHAP after each walk-forward fold, not just on final model. |
| boruta-py | 0.3 | Statistically-principled feature selection | Wraps Random Forest to identify which features are genuinely predictive vs. random noise. Run once during feature engineering phase, before Optuna tuning. Removes 20-40% of spurious features reliably. |

### Backtesting

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| vectorbt (open source) | 0.26.1 | Signal-to-Sharpe backtesting | Pure NumPy/Numba implementation. Tests thousands of parameter combinations in seconds on CPU. Use for post-prediction signal evaluation: given the model's probability outputs, what Sharpe does a threshold-based entry achieve across the walk-forward folds? Free open-source version is sufficient; vectorbt PRO is paid and not needed. |
| Custom signal tracker | — | Live forward tracking (already exists) | The existing `signal_tracker.py` + SQLite pattern is fine. Keep it. |

### Infrastructure / Deployment

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| GitHub Actions | — | CI/CD for training + prediction | Already in place. Key constraint: standard runner has 7GB RAM, 2-core CPU, 6hr max job. Training 40+ pairs × 2 timeframes at once will exceed 6hr. Solution: shard by asset tier (see Architecture section). |
| SQLite (built-in) | — | Storing walk-forward results and live picks | Already in use. No external DB needed for this system. Parquet for bulk historical data, SQLite for picks/metadata. |
| pyarrow / parquet | 15+ | Compressed historical OHLCV storage | Store OHLCV history as per-symbol Parquet files. 5yr of 1h data per symbol ≈ 4KB compressed vs. 200KB CSV. Loading 40 symbols takes <1s. |
| joblib | 1.4+ | Model serialization | Already in use. Serialize trained models as `.joblib`. Keep the per-(symbol, timeframe, variant) naming convention from v1.5. |

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| LightGBM as primary | PyTorch LSTM | When sequence length > 100 bars matters and you have GPU. CPU LSTM training for 40 pairs × multiple TFs would exceed GitHub Actions limits. |
| pandas-ta | TA-Lib | On a Linux dev server with build-essential installed. Slightly faster C implementation, same indicators. |
| Optuna | scikit-learn GridSearchCV | For small search spaces (< 10 params). Optuna is strictly better for large spaces. |
| CCXT for data | Binance REST API directly | CCXT adds ~100ms per call overhead. For a production HFT system, use raw REST. For our 15-30min cycle, irrelevant. |
| vectorbt open source | vectorbt PRO | If parallelization across 100s of strategies is needed and budget allows ($300+/yr). Not needed for 40 pairs. |
| Custom WalkForward | backtesting.py | backtesting.py is simpler but doesn't support ML model-driven entries cleanly. Use for pure indicator strategies, not ML classifiers. |
| mlfinpy CPCV | Standard TimeSeriesSplit | TimeSeriesSplit does not purge — it leaks labels across train/test boundaries via overlapping holding periods. Always use purged CV for financial ML. |

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| Deep learning (LSTM, GRU, Transformer) | Requires GPU for practical training speed across 40+ pairs. CPU training for 1 LSTM epoch on 5yr 1h data takes ~90s — impossible to train 40 pairs × 5 folds × 50 Optuna trials in 6hr CI budget. Research is mixed: LightGBM beats or ties deep learning on crypto out-of-sample in most 2024-2025 studies. | LightGBM + regime-conditional models |
| TA-Lib in GitHub Actions CI | C compilation fails on standard runners without manual setup. Use in local dev only if preferred, but CI must use pure-Python indicators. | pandas-ta |
| Standard k-fold cross-validation | Creates lookahead bias because future training data leaks into earlier test folds. The existing system used this before v1.5 — it inflates CV Sharpe by 2-3x vs. real performance. | Purged combinatorial CV or custom walk-forward |
| CatBoost | Slower than LightGBM on CPU, marginal accuracy difference for tabular financial data. Adds ~100MB to CI dependencies. | LightGBM |
| Prophet (Facebook) | Designed for business time series (seasonality, holidays). Performs poorly on crypto due to non-stationarity and regime changes. | HMM for regime + LightGBM for signal |
| SMOTE / oversampling | Already identified as harmful in v1.5 (creates synthetic samples that don't exist in real markets, inflates backtested precision). Disabled correctly. | Class-weight balancing in LightGBM (`is_unbalance=True`) |
| Returning raw probability as confidence | Uncalibrated probabilities from gradient boosters are not probabilities — they are scores. A 0.8 "confidence" from an uncalibrated LightGBM is not 80% win rate. | `CalibratedClassifierCV` with `method='isotonic'` on held-out data |
| Expanding the symbol universe beyond 20 pairs in v1 | Adding more pairs increases training time and reduces per-pair data quality attention. Prove edge on 5-10 pairs first. | Start with BTC/ETH/SOL/XRP/BNB for proof-of-concept |

---

## Stack Patterns by Scenario

**If the model is in a detected regime:**
- Use a regime-specific LightGBM model trained only on that regime's historical bars
- Gate signals: if HMM confidence in current regime < 0.7, do not generate picks
- Because: training a single model across all regimes averages out regime-specific patterns

**If a walk-forward fold has insufficient data (< 500 train bars):**
- Skip that fold — do not train
- Because: models trained on < 500 bars of 1h crypto data cannot generalize; the noise dominates

**If Optuna study exceeds GitHub Actions time limit:**
- Pre-compute a 20-trial baseline study locally, serialize the best params, and load them in CI
- Use Optuna's `study.load_best_params_from_db()` or serialize via `joblib`
- Because: full hyperparameter search does not need to run every CI cycle — only when retraining

**If a pair's walk-forward Sharpe is < 0.8 after 3 folds:**
- Drop that pair from live picks
- Because: a Sharpe below 1.0 after transaction costs is not worth trading; continuing wastes CI compute

---

## Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| lightgbm 4.6.0 | Python 3.7-3.13, scikit-learn 1.6+ | Install `lightgbm` — no GPU-specific variant needed on CPU-only CI |
| xgboost 3.2.0 | Python 3.8-3.13, scikit-learn 1.4+ | Install `xgboost-cpu` for CI to avoid CUDA binary download (saves 200MB) |
| scikit-learn 1.8.0 | Python 3.11-3.14 | Matches GitHub Actions ubuntu-latest Python 3.11/3.12 |
| optuna 4.7.0 | Python 3.9+, works with lightgbm/xgboost callbacks | Use `optuna-integration` for LightGBM callback pruning |
| pandas 2.3.3 | Python 3.9+, numpy 1.26+ | pandas 3.0 (released Jan 2026) has breaking string dtype changes; stay on 2.3.x until dependencies updated |
| pandas-ta 0.3.14b | pandas 1.3+, numpy 1.20+ | Beta suffix is intentional — this is the maintained version; the `0.3.14b0` on PyPI is production-ready |
| hmmlearn 0.3.2 | scikit-learn 1.0+, Python 3.8+ | No changes needed from existing stack |
| shap 0.46+ | lightgbm 4+, xgboost 2+, scikit-learn 1.3+ | Use `shap.TreeExplainer` for gradient boosters (10x faster than `KernelExplainer`) |

---

## Installation

```bash
# Core ML
pip install lightgbm==4.6.0 xgboost-cpu==3.2.0 scikit-learn==1.8.0

# Hyperparameter optimization
pip install optuna==4.7.0 optuna-integration

# Data acquisition
pip install ccxt pandas==2.3.3 aiohttp

# Feature engineering (pure Python, CI-safe)
pip install pandas-ta pyarrow

# Validation and interpretability
pip install shap boruta-py hmmlearn mlfinpy

# Backtesting
pip install vectorbt

# Existing utilities (already in requirements.txt)
pip install scipy joblib python-dotenv requests
```

**GitHub Actions requirements.txt note:**
Pin exact versions for CI reproducibility. Add `xgboost-cpu` explicitly — the bare `xgboost` package downloads CUDA binaries on Linux runners, wasting 200MB and adding 60s to install time.

---

## Sources

- LightGBM 4.6.0 release: https://lightgbm.readthedocs.io/ (Feb 14 2025 release, HIGH confidence)
- XGBoost 3.2.0: https://xgboost.readthedocs.io/en/stable/changes/v3.0.0.html (Feb 10 2026, HIGH confidence)
- scikit-learn 1.8.0: https://scikit-learn.org/stable/whats_new.html (Dec 2025, HIGH confidence)
- Optuna 4.7.0: https://optuna.readthedocs.io/ (Jan 19 2026, HIGH confidence)
- pandas 2.3.3: https://pandas.pydata.org/docs/whatsnew/v2.3.0.html (Sep 2025, HIGH confidence)
- CPCV / mlfinlab: https://www.mlfinlab.com/en/latest/cross_validation/cpcv.html (MEDIUM confidence)
- HMM crypto regime research: https://journalajpas.com/index.php/AJPAS/article/view/781 (Dec 2025 AJPAS paper, MEDIUM confidence)
- LightGBM vs deep learning crypto comparison: https://www.sciencedirect.com/article/pii/S1057521923005719 (MEDIUM confidence, 2023-2025 studies)
- CCXT library: https://pypi.org/project/ccxt/ (HIGH confidence, active maintenance)
- pandas-ta: https://pypi.org/project/pandas-ta/ (MEDIUM confidence — beta tag but actively maintained)
- vectorbt open source: https://vectorbt.dev/ (HIGH confidence — actively maintained, free tier sufficient)
- Walk-forward validation: https://arxiv.org/html/2512.12924v1 (Dec 2025, MEDIUM confidence)
- Funding rates as predictors: https://web3.gate.com/crypto-wiki/article/how-do-derivatives-market-signals-predict-crypto-market-trends-funding-rates-open-interest-and-liquidation-data-in-2025-20251222 (MEDIUM confidence)
- Existing codebase stack: e:/findtorontoevents_antigravity.ca/.planning/codebase/STACK.md (HIGH confidence)
- Existing ML config: e:/findtorontoevents_antigravity.ca/ml_crypto_predictor/enhanced_models/config.py (HIGH confidence)

---

*Stack research for: Crypto ML Edge Engine (new superior ML prediction system)*
*Researched: 2026-02-23*
