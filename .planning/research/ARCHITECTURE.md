# Architecture Research

**Domain:** Crypto ML prediction engine (signal generation, not execution)
**Researched:** 2026-02-23
**Confidence:** MEDIUM-HIGH (multiple verified sources, cross-referenced against existing codebase)

---

## Standard Architecture

### System Overview

The canonical production crypto ML trading architecture separates into three pipelines with a shared data layer. This pattern appears consistently across open-source systems (asavinov/intelligent-trading-bot, yakub268/algo-trading-platform), academic research (arxiv 2407.18334, arxiv 2512.12924), and the 3-pipeline design documented by Pau Labarta Bajo.

```
┌────────────────────────────────────────────────────────────────────┐
│                     OFFLINE (BATCH) PIPELINE                        │
│                     Runs: weekly or on-demand                       │
├────────────────────┬───────────────────────┬───────────────────────┤
│   Data Acquisition │  Feature Engineering  │    Model Training      │
│                    │                       │                        │
│  Binance OHLCV     │  Technical indicators │  Walk-forward splits   │
│  Funding rates     │  On-chain proxies     │  CPCV validation       │
│  Market structure  │  Regime labels        │  XGBoost / LightGBM    │
│  Fear/Greed index  │  Triple Barrier label │  Hyperparameter search │
└────────────────────┴───────────────────────┴────────┬──────────────┘
                                                       │ .joblib artifacts
                                                       ▼
┌────────────────────────────────────────────────────────────────────┐
│                         MODEL REGISTRY                              │
│    models/{pair}_{tf}_{variant}.joblib  +  metadata.json           │
│    Feature schema, training date, validation Sharpe, regime scope  │
└────────────────────────────────────────────────────────────────────┘
                                                       │
                                                       ▼
┌────────────────────────────────────────────────────────────────────┐
│                      ONLINE (INFERENCE) PIPELINE                    │
│                      Runs: every 15-30 min via GitHub Actions       │
├──────────────────┬──────────────────┬──────────────┬───────────────┤
│  Data Fetcher    │  Regime Detector │  ML Ranker   │  Signal Gate   │
│                  │                  │              │                │
│  Live OHLCV      │  Bull/Bear/Chop  │  Win prob    │  Confidence    │
│  Funding rate    │  HMM or simple   │  per signal  │  threshold     │
│  Fear/Greed      │  vol regime      │  Top-N filter│  Regime filter │
└────────┬─────────┴──────────────────┴──────────────┴───────┬───────┘
         │                                                    │
         ▼                                                    ▼
┌──────────────────────┐                        ┌────────────────────────┐
│   FEATURE STORE      │                        │    SIGNAL OUTPUT       │
│   (in-memory or      │                        │                        │
│    JSON cache)       │                        │  active_picks.json     │
│   Computed features  │                        │  entry, TP, SL,        │
│   same schema as     │                        │  confidence, regime,   │
│   training time      │                        │  model_version         │
└──────────────────────┘                        └─────────────┬──────────┘
                                                              │
                                                              ▼
┌────────────────────────────────────────────────────────────────────┐
│                    PERFORMANCE TRACKING PIPELINE                    │
│                    Runs: every cycle, async                         │
├───────────────────────────┬────────────────────────────────────────┤
│   TP/SL Validator         │    Performance DB                       │
│                           │                                         │
│   Check live prices vs    │    SQLite: signal log, outcomes,        │
│   open picks              │    per-model Sharpe, WR, drawdown       │
│   Mark hit/miss           │    Model drift detection                 │
└───────────────────────────┴────────────────────────────────────────┘
                                                              │
                                                              ▼
┌────────────────────────────────────────────────────────────────────┐
│                          DASHBOARD LAYER                            │
│   HTML polling active_picks.json + results DB → GitHub Pages       │
└────────────────────────────────────────────────────────────────────┘
```

---

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| Data Acquisition | Fetch and normalize OHLCV, funding rates, on-chain proxy data | Python + Binance REST + CoinGecko REST; retry with backoff |
| Feature Engine | Compute indicators, regime labels, statistical transforms consistently in both training and inference | Pandas + TA-Lib or manual; must be identical code path in batch and live |
| Label Generator | Produce binary/ternary targets from future price using Triple Barrier or Fixed Horizon | Forward-looking only; labels computed at batch time, never at inference |
| Model Trainer | Train, validate (CPCV), select best model per pair/timeframe | scikit-learn, XGBoost, LightGBM; walk-forward splits |
| Model Registry | Store artifacts with metadata (training date, Sharpe, regime scope) | File system (.joblib) + JSON sidecar |
| Regime Detector | Classify current market state: trending/mean-reverting/volatile | HMM or simple vol-percentile classifier; fed BTC daily returns |
| ML Ranker / Inference | Load model, compute features, produce win probability | Same feature engine as batch; output confidence score 0-1 |
| Signal Gate | Filter to top-N high-confidence signals in current regime | Threshold config; blocks signals when regime makes model unreliable |
| TP/SL Validator | Validate open picks against real prices; record outcomes | Async check against Binance price; writes to SQLite |
| Performance Tracker | Track per-model Sharpe, WR, max drawdown; trigger retraining alerts | SQLite + rolling window aggregation |
| Dashboard | Show active picks, historical P&L, model health | HTML + JSON polling; GitHub Pages |

---

## Recommended Project Structure

```
crypto_ml_engine/
├── data/
│   ├── fetcher.py          # OHLCV + funding + on-chain proxy fetch
│   ├── cache.py            # Local parquet/CSV caching of raw data
│   └── sources/            # One module per data source (binance, coingecko, alt_me)
│
├── features/
│   ├── engine.py           # Central feature computation (SINGLE source of truth)
│   ├── technical.py        # RSI, MACD, ATR, Bollinger, volume features
│   ├── regime.py           # Regime labels (HMM or vol-percentile)
│   ├── microstructure.py   # Funding rate, OI, order book imbalance proxies
│   └── schema.py           # Feature schema definition (column names, dtypes)
│
├── labels/
│   ├── triple_barrier.py   # Triple Barrier labeling (TP hit=1, SL hit=-1, time=0)
│   └── fixed_horizon.py    # Fallback: N-bar return > threshold
│
├── training/
│   ├── trainer.py          # Walk-forward training orchestrator
│   ├── validator.py        # CPCV validation, Deflated Sharpe Ratio
│   ├── models.py           # XGBoost, LightGBM, RF wrapper classes
│   └── hyperparams.py      # Hyperparameter search space definitions
│
├── registry/
│   ├── store.py            # Save/load .joblib with metadata sidecar
│   └── schema.py           # Metadata structure (training date, Sharpe, pairs)
│
├── inference/
│   ├── predictor.py        # Load model, compute features, score signal
│   ├── regime_gate.py      # Block signals in adverse regime
│   └── signal_builder.py   # Format output: entry, TP, SL, confidence
│
├── tracking/
│   ├── tp_sl_checker.py    # Validate open picks vs live prices
│   ├── db.py               # SQLite schema + queries
│   └── metrics.py          # Rolling Sharpe, WR, drawdown per model
│
├── dashboard/
│   └── index.html          # GitHub Pages dashboard, polls data JSON
│
├── data/
│   ├── active_picks.json   # Current live signals output
│   └── model_results.json  # Training/validation results
│
├── pipeline_train.py       # Entry: run full training pipeline
├── pipeline_live.py        # Entry: run inference + tracking cycle
└── config.py               # Symbols, timeframes, thresholds
```

### Structure Rationale

- **features/engine.py as single source of truth:** Training-serving skew is the #1 cause of models that backtest well but fail live. One module computes features in both contexts.
- **labels/ separated from features/:** Labels are only ever used during batch training. Keeping them isolated prevents accidental forward-looking leakage in inference code.
- **registry/ with metadata sidecar:** Each model artifact needs its training date, validation Sharpe, and applicable pairs stored alongside it. Without this, retraining decisions become guesswork.
- **tracking/ separated from inference/:** Performance tracking is an async concern. It must not block or slow the inference cycle.
- **Two entry points only:** `pipeline_train.py` and `pipeline_live.py`. One trains, one runs. GitHub Actions calls one of these — no ambiguity.

---

## Architectural Patterns

### Pattern 1: Three-Pipeline Separation (Feature / Training / Inference)

**What:** The system decomposes into three independent, separately deployable pipelines: a feature pipeline that transforms raw data into features, a training pipeline that consumes features to produce models, and an inference pipeline that loads models and features to produce predictions.

**When to use:** Always. This is the canonical pattern for production ML systems per multiple sources (Pau Labarta Bajo's real-time ML design, intelligent-trading-bot, the 6-stage "Mining/Data/Model/Prediction/Metrics/Trading" architecture from Pashkovsky).

**Trade-offs:** Adds indirection and requires a feature store or cache layer. The benefit is that each pipeline can change independently — you can improve features without retraining, retrain without changing inference, and upgrade inference without redeploying training.

**Example:**
```python
# features/engine.py — identical code path in both batch and live
def compute_features(df: pd.DataFrame) -> pd.DataFrame:
    df["rsi_14"] = ta.rsi(df["close"], 14)
    df["atr_14"] = ta.atr(df["high"], df["low"], df["close"], 14)
    df["vol_regime"] = compute_vol_regime(df)
    return df[FEATURE_SCHEMA.columns]  # enforce schema

# training/trainer.py
raw = fetch_historical(pair, tf, n_bars=2000)
features = engine.compute_features(raw)          # same engine
labels = triple_barrier.label(raw, tp=0.02, sl=0.01, max_bars=24)
model = train_xgboost(features, labels)

# inference/predictor.py
raw = fetch_live(pair, tf, n_bars=100)
features = engine.compute_features(raw)          # same engine — no skew
score = model.predict_proba(features.iloc[[-1]])[0][1]
```

### Pattern 2: Walk-Forward Validation with Purged CV

**What:** Training windows expand or roll forward in time; each test window is strictly after its training window. Purging (removing rows overlapping the train/test boundary) and embargoing (removing N bars after test start) prevent lookahead bias. Combinatorial Purged Cross-Validation (CPCV) from Lopez de Prado produces a distribution of Sharpe ratios, not a single number.

**When to use:** For all model selection and hyperparameter tuning. Standard k-fold is incorrect for time series — it allows future information to leak into training folds.

**Trade-offs:** CPCV is slow (produces many folds). For the CI constraints in this project (no GPU, 6hr Actions limit), use 5-split walk-forward as a minimum. Full CPCV can be run locally during research.

**Example:**
```python
# training/validator.py
from sklearn.model_selection import TimeSeriesSplit

tscv = TimeSeriesSplit(n_splits=5, gap=24)  # gap = embargo of 24 bars
for train_idx, test_idx in tscv.split(features):
    X_train, y_train = features.iloc[train_idx], labels.iloc[train_idx]
    X_test, y_test = features.iloc[test_idx], labels.iloc[test_idx]
    # Purge: drop train rows whose label horizon overlaps test period
    purge_idx = train_idx[train_idx > test_idx.min() - label_horizon]
    X_train = X_train.drop(index=purge_idx, errors="ignore")
    model.fit(X_train, y_train)
    sharpe_scores.append(compute_sharpe(model.predict(X_test), y_test))
# Report distribution of Sharpe, not mean
```

### Pattern 3: Regime-Conditional Signal Gating

**What:** A regime detector classifies the current market state (trending bull, trending bear, mean-reverting/choppy, high-volatility spike). Signals are only passed through when the model was trained on similar regime data and current regime matches. In adverse regimes, the system produces no signal rather than a bad signal.

**When to use:** Always. This is the single most cited failure mode in production crypto ML: models trained on one regime type get applied to all regimes. The yakub268 production system explicitly states HMM adjusts position sizing system-wide and throttles trend strategies in mean-reverting regimes.

**Trade-offs:** Regime detection itself can mis-classify. A simple vol-percentile regime (realized vol > 80th percentile = high-vol regime) is more reliable in practice than HMM for this use case, because HMM requires substantial training data and its state labels are not stable across retraining.

**Example:**
```python
# inference/regime_gate.py
def get_regime(df_btc_daily: pd.DataFrame) -> str:
    realized_vol = df_btc_daily["close"].pct_change().rolling(14).std()
    vol_percentile = realized_vol.rank(pct=True).iloc[-1]
    trend = df_btc_daily["close"].ewm(21).mean().iloc[-1]
    price = df_btc_daily["close"].iloc[-1]

    if vol_percentile > 0.85:
        return "high_vol"    # avoid signals — models underperform
    elif price > trend:
        return "bull"
    else:
        return "bear"

def gate_signal(signal, current_regime, model_regime_scope):
    if current_regime == "high_vol" and "high_vol" not in model_regime_scope:
        return None  # block: model not trained on this regime
    return signal
```

### Pattern 4: Triple Barrier Labeling for Classification Targets

**What:** Instead of "price goes up in N bars" (fixed horizon, noisy), label each sample as: +1 if TP barrier hit first, -1 if SL barrier hit first, 0 if time barrier hit first (inconclusive). Train a classifier to predict +1 vs not-+1. This creates asymmetric, risk-aware labels that match how actual trades are evaluated.

**When to use:** For all classification targets. Fixed horizon labeling produces too many marginally positive/negative samples that are effectively noise and teach the model the wrong thing.

**Trade-offs:** The 0 label (inconclusive) creates a 3-class problem or can be dropped entirely (drop non-events). Dropping 0s reduces training set size by 30-50%. Use TP=1.5x ATR, SL=1.0x ATR as reasonable defaults; tune per pair.

---

## Data Flow

### Offline Training Flow

```
GitHub Actions (weekly/manual) → pipeline_train.py
    │
    ▼
data/fetcher.py
    Binance REST: 2000 bars per (pair, timeframe)
    CoinGecko: market cap, volume, dominance
    Alternative.me: Fear/Greed index history
    │
    ▼ DataFrame with OHLCV + auxiliary columns
features/engine.py
    Compute: RSI, MACD, ATR, Bollinger, volume ratio,
             funding rate, regime label, BTC dominance
    Apply: log-diff transformation for stationarity
    Enforce: FEATURE_SCHEMA — same columns every time
    │
    ▼ features DataFrame
labels/triple_barrier.py
    For each row: does TP, SL, or time barrier hit first in next N bars?
    Output: label column (1 / -1 / 0)
    │
    ▼ features + labels DataFrame
training/trainer.py
    Walk-forward splits (5 folds, gap=embargo)
    Purge boundary rows
    Train XGBoost / LightGBM
    Validate: Deflated Sharpe Ratio, precision @ high-confidence threshold
    │
    ▼ validated model
registry/store.py
    Save: models/{pair}_{tf}_{variant}.joblib
    Save: models/{pair}_{tf}_{variant}_meta.json
          {training_date, sharpe_distribution, regime_scope,
           feature_schema_hash, n_samples, precision_at_0.7}
```

### Online Inference Flow (every 15-30 min)

```
GitHub Actions (cron) → pipeline_live.py
    │
    ▼
data/fetcher.py
    Binance REST: last 100 bars per active (pair, timeframe)
    Fear/Greed index (current)
    BTC 24h returns (for regime)
    │
    ▼
features/engine.py  [SAME CODE as training]
    Compute identical features
    Validate schema matches FEATURE_SCHEMA
    │
    ▼
inference/regime_gate.py
    Compute current regime from BTC data
    │
    ▼
inference/predictor.py
    For each model in registry:
        Load .joblib
        Check regime_scope vs current_regime → skip if mismatch
        Predict win probability for current bar
    │
    ▼ (pair, tf, model, win_prob, confidence) tuples
inference/signal_builder.py
    Filter: win_prob > threshold (e.g., 0.65)
    Filter: Top 5 by win_prob
    Compute TP = entry + 1.5 * ATR, SL = entry - 1.0 * ATR
    Output: active_picks.json
    │
    ▼
tracking/tp_sl_checker.py  [async, also runs each cycle]
    Load open picks from SQLite
    Fetch current prices from Binance
    Mark hit TP / hit SL / still open
    Write outcomes to SQLite
    Compute rolling model Sharpe / WR
```

### State Management

| State Object | Storage | Updated By | Read By |
|---|---|---|---|
| Active picks | `data/active_picks.json` | `signal_builder.py` each cycle | Dashboard, TP/SL checker |
| Open trade log | SQLite `signals` table | `signal_builder.py` on new pick | TP/SL checker |
| Closed trade log | SQLite `outcomes` table | `tp_sl_checker.py` on resolution | Metrics, dashboard |
| Model artifacts | `models/*.joblib` | `trainer.py` on retraining | `predictor.py` |
| Model metadata | `models/*_meta.json` | `trainer.py` on retraining | Regime gate, dashboard |
| Feature cache | In-memory (not persisted) | `fetcher.py` each cycle | `engine.py` |
| Regime state | In-memory per cycle | `regime_gate.py` | `predictor.py`, signal gate |

---

## Anti-Patterns

### Anti-Pattern 1: Training-Serving Skew

**What people do:** Feature computation in training uses `df["rsi"].shift(1)` to avoid lookahead. The live code recomputes RSI differently or uses different window sizes. Metrics in training look great; live performance is random.

**Why it's wrong:** The model learned on features that don't match what it receives at inference time. This is invisible in backtests. The existing ML Crypto Predictor is likely suffering from this — the diagnosis in PROJECT.md ("forward picks are mostly losing") is consistent with skew.

**Do this instead:** One `features/engine.py` module. It receives a DataFrame and returns features. Both `pipeline_train.py` and `pipeline_live.py` call it. No other path to feature computation exists.

### Anti-Pattern 2: All-Regime Training

**What people do:** Train one model on all historical data without regime labels. The model "averages" across bull, bear, and choppy markets. It learns weak patterns that kind-of work everywhere but excel nowhere.

**Why it's wrong:** Crypto regimes are highly non-stationary. A signal that has 70% win rate in trending markets may have 35% win rate in mean-reverting markets. Pooling destroys both signals. The existing system applies all 81 algorithms to all market conditions — this is the root cause cited in PROJECT.md.

**Do this instead:** Train separate models per regime, or include regime label as a feature and gate inference by regime. The regime gate (`inference/regime_gate.py`) blocks prediction in adverse regimes entirely rather than outputting a degraded signal.

### Anti-Pattern 3: Fixed-Horizon Labels as Ground Truth

**What people do:** Label: "price 4 hours from now is higher" = buy. Train classifier on this. The model predicts directional moves but not tradeable moves. A 0.1% rise gets labeled positive; a 0.1% rise gets wiped by fees and slippage.

**Why it's wrong:** Binary fixed-horizon labels include enormous noise from tiny moves and ignore risk-adjusted outcomes. Backtests show 60% accuracy; live trading loses money because 60% of "correct" predictions are sub-threshold moves.

**Do this instead:** Triple Barrier labeling. Label +1 only when price hits TP (e.g., +2% or 1.5x ATR) before SL (-1.5% or 1.0x ATR). This produces labels that represent actual tradeable outcomes.

### Anti-Pattern 4: Quantity Over Quality (The Existing System's Problem)

**What people do:** Add more strategies, more features, more pairs, more timeframes. 81 → 100 → more. Each addition dilutes attention. Weak strategies corrupt the ensemble signal.

**Why it's wrong:** The existing PROJECT.md explicitly diagnoses this: "Adding more strategies/features hasn't improved real performance. The problem is likely in feature selection, overfitting, and regime detection — not quantity." The 100-strategy Alpha Engine and 81-algorithm KIMI system are cited as having inconsistent forward performance.

**Do this instead:** 3-5 rigorously validated models on 5-10 pairs. A model that produces reliable +Sharpe 2 on 5 pairs is worth more than 100 strategies producing inconsistent results. Research determines which pair/timeframe combinations have genuine predictive edge before building.

### Anti-Pattern 5: Single Backtest Sharpe as Validation

**What people do:** Report "Sharpe 4.8" from a backtest. Ship the model. Performance degrades immediately in live trading.

**Why it's wrong:** Single-path backtest Sharpe is easily inflated by overfitting. The solution is to compute a distribution of Sharpe ratios (one per walk-forward fold or CPCV path), then use the Deflated Sharpe Ratio (Lopez de Prado) to account for selection bias across hyperparameter trials. If the DSR is below 1.0, the backtest result is likely luck.

**Do this instead:** Report min/mean/max Sharpe across walk-forward folds. Require min Sharpe > 1.5 across all folds before deploying. Any single fold below zero is a disqualification.

---

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| Binance REST API | REST polling, no auth required for public OHLCV | Rate limit: 1200 weight/min; batch klines requests to stay under |
| Alternative.me Fear/Greed | REST GET, no auth | Updates once per day; cache locally to avoid repeat calls |
| CoinGecko Free Tier | REST GET with optional API key | Rate limit: 30 req/min free tier; only use for daily supplementary data |
| GitHub Actions | Cron jobs calling `pipeline_live.py` | 15-30 min intervals; 6hr job timeout hard limit |
| GitHub Pages | Push JSON to `data/` dir, served statically | Dashboard reads `active_picks.json` client-side via fetch() |
| SQLite | File-based, no server | Use WAL mode to allow concurrent readers during Actions runs |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Data layer → Feature engine | Pandas DataFrame (OHLCV + aux columns) | Schema must include all columns feature engine expects |
| Feature engine → Model | Pandas DataFrame with FEATURE_SCHEMA columns | Hash the schema at training time; validate at inference time |
| Model → Signal builder | (pair, tf, win_probability: float) tuples | Signal builder decides TP/SL from ATR, not from model |
| Signal builder → TP/SL checker | SQLite write (open signal) | Checker reads SQLite asynchronously each cycle |
| TP/SL checker → Dashboard | SQLite read + JSON aggregate write | Dashboard never reads SQLite directly — only JSON |
| Training pipeline → Registry | .joblib + JSON sidecar files | Inference pipeline loads by filename pattern, never by memory reference |

---

## Suggested Build Order

Build order is driven by dependency: each layer must exist before the layer above it can be tested.

```
Phase 1: Data Foundation
    data/fetcher.py                  ← everything depends on clean data
    data/cache.py                    ← prevents repeated API calls during dev
    config.py                        ← symbols, timeframes, thresholds

Phase 2: Feature Engine + Labels
    features/schema.py               ← define column contracts first
    features/engine.py               ← single source of truth for features
    features/regime.py               ← regime detection
    labels/triple_barrier.py         ← correct labeling is critical
    [GATE: validate features are correct before continuing]

Phase 3: Training Pipeline
    training/validator.py            ← walk-forward + purging
    training/models.py               ← XGBoost/LightGBM wrappers
    training/trainer.py              ← orchestrates validation + training
    registry/store.py                ← save/load with metadata
    pipeline_train.py                ← entry point

Phase 4: Inference Pipeline
    inference/predictor.py           ← load model, score current bar
    inference/regime_gate.py         ← block adverse-regime signals
    inference/signal_builder.py      ← format output JSON
    pipeline_live.py                 ← entry point

Phase 5: Tracking + Dashboard
    tracking/db.py                   ← SQLite schema
    tracking/tp_sl_checker.py        ← validate open picks
    tracking/metrics.py              ← rolling Sharpe/WR per model
    dashboard/index.html             ← live picks + model health
```

**Why this order:**
- Cannot validate features without data
- Cannot train without correct labels
- Cannot run inference without trained models
- Cannot track performance without inference running and producing picks
- Dashboard is the final layer, not the first (don't build the display before the signal)

---

## Scalability Considerations

| Scale | Architecture Adjustments |
|-------|--------------------------|
| 5-10 pairs, 2 TF, 1 model each | Monolith is fine. One script per pipeline. SQLite is sufficient. |
| 30+ pairs, 5 TF, 4 model variants | Add training parallelism (`joblib.Parallel`). Keep SQLite — it handles this. Add model selection logic to registry. |
| 100+ pairs or real-time tick data | Needs Kafka or Redis for data streaming. Feature store moves to database. SQLite replaced with PostgreSQL. Out of scope for v1. |

**First bottleneck:** Training speed. 30 pairs × 5 TF × 4 variants = 600 models takes 30-90 min on GitHub Actions CPU. Mitigation: train only the pairs/timeframes where research shows predictive edge exists, not all pairs.

**Second bottleneck:** Feature computation in live pipeline. Each cycle re-computes features for all active pair/TF combinations. Mitigation: cache raw data locally per cycle; only re-fetch the most recent N bars.

---

## Sources

- Pau Labarta Bajo, "How to design a real-time ML system to predict crypto prices" — 3-pipeline architecture (Feature / Training / Inference)
  https://paulabartabajo.substack.com/p/how-to-design-a-real-time-ml-system

- asavinov/intelligent-trading-bot — open-source production system: offline/online pipeline separation, feature consistency pattern, walk-forward validation
  https://github.com/asavinov/intelligent-trading-bot

- yakub268/algo-trading-platform — production 50+ bot system: HMM regime detection, Thompson sampling, layered risk gates
  https://github.com/yakub268/algo-trading-platform

- arxiv 2407.18334 "A Comprehensive Analysis of Machine Learning Models for Algorithmic Trading of Bitcoin" — 41 model comparison, 3-phase validation setup, feature importance findings
  https://arxiv.org/html/2407.18334v1

- arxiv 2512.12924 "Interpretable Hypothesis-Driven Trading: Walk-Forward Validation Framework" — 34-fold validation, lookahead prevention, information set definition
  https://arxiv.org/html/2512.12924v1

- Lopez de Prado, "Advances in Financial Machine Learning" — Purged CV, Triple Barrier labeling, Deflated Sharpe Ratio
  https://en.wikipedia.org/wiki/Purged_cross-validation
  https://towardsai.net/p/l/the-combinatorial-purged-cross-validation-method

- Hudson & Thames mlfinlab — Triple Barrier method, Meta-labeling
  https://hudsonthames.org/does-meta-labeling-add-to-signal-efficacy-triple-barrier-method/

- Existing codebase analysis (2026-02-23): `.planning/codebase/ARCHITECTURE.md` — lessons learned from KIMI, Alpha Engine, ML Crypto Predictor v1.5

---
*Architecture research for: Crypto ML prediction engine*
*Researched: 2026-02-23*
