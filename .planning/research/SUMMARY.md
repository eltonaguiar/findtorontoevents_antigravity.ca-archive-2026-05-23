# Project Research Summary

**Project:** Crypto ML Edge Engine (new superior ML prediction system)
**Domain:** Crypto ML Trading Signal Generation (Sharpe > 2 target)
**Researched:** 2026-02-23
**Confidence:** MEDIUM-HIGH

## Executive Summary

This project is a rebuild of an existing crypto ML prediction system that has consistently produced losing forward picks despite architectural sophistication (116+ features, HMM regime detection, meta-labeling, ensemble models). Research across all four domains converges on a single diagnosis: the existing system has multiple simultaneous critical pitfalls — scaler fit on full dataset, SMOTE applied before train/test split, `train_test_split` used on time series instead of chronological split, and indicator stacking without empirical evidence of predictive power. These errors compound: a model trained with lookahead bias, on a label threshold tuned for class balance rather than real trading profitability, evaluated without transaction costs, will produce spectacular backtests and losing live picks. That is exactly what the current system does. The correct response is a clean rebuild with these errors prevented from day one, not adding more strategies or features.

The recommended approach is a three-pipeline architecture (offline training, online inference, performance tracking) built around LightGBM as primary model, purged walk-forward cross-validation spanning 2020-2024 (including the 2022 bear market), triple-barrier labeling, and a strict Deflated Sharpe Rate gate before any model graduates to live picks. The stack requires no expensive infrastructure: GitHub Actions, SQLite, and Parquet files are sufficient. The key architectural discipline is a single shared `features/engine.py` module that runs identically in both the training pipeline and the live inference pipeline — training-serving skew is the most likely cause of the current system's live failure. Feature count should be 10-20, not 116, with each feature justified by a research citation or empirical forward-test evidence.

The key risk is repeating the same architecture mistakes in a new codebase. Every element of the new system must be built with the pitfall checklist active: no scaler outside a fold, no SMOTE outside a Pipeline, no `train_test_split`, no single Sharpe number without DSR correction, no backtest without transaction cost deduction. The second risk is scope: research confirms that alpha in large-cap crypto (BTC, ETH, SOL) is smallest because these assets are most efficiently priced. Starting with 5-10 pairs and proving edge before expanding is the correct approach. Momentum (lagged returns) and funding rates are the two highest-evidence signals to build on first.

---

## Key Findings

### Recommended Stack

The existing stack (XGBoost 1.7+, LightGBM 4.0+, scikit-learn 1.3+, pandas 2.0+, hmmlearn) is architecturally adequate — the problem is not the libraries but how they are used. The upgrade focuses on: LightGBM 4.6.0 as primary model (outperforms in crypto out-of-sample per 2025 research), Optuna 4.7.0 for hyperparameter tuning with `MedianPruner` (tuned only within training folds, never on full dataset), pandas-ta replacing TA-Lib (CI-safe, pure Python, identical indicators), mlfinpy for Combinatorial Purged Cross-Validation, and CCXT for multi-exchange OHLCV fetching. The most important addition is a custom `WalkForwardValidator` class and strict use of `sklearn.Pipeline` to enforce that all preprocessing (including scaling) happens inside each fold.

**Core technologies:**
- **LightGBM 4.6.0:** Primary gradient booster — fastest CPU tree model, native class imbalance handling, ranked first for crypto out-of-sample vs XGBoost and deep learning (2025 research)
- **Optuna 4.7.0:** Hyperparameter optimization — use TPESampler + MedianPruner, tune only inside walk-forward training folds, serialize best params for CI reuse
- **pandas-ta 0.3.14b:** Feature engineering — pure Python, CI-safe (no C compilation), 150+ indicators; never TA-Lib in CI
- **scikit-learn 1.8.0 + Pipeline:** Preprocessing wrapper — ensures scaler/SMOTE never leak across fold boundaries; mandatory pattern
- **mlfinpy (CPCV):** Validation — CombinatorialPurgedKFold produces Sharpe distribution, not a single number; prevents backtest overfitting
- **vectorbt 0.26.1:** Post-prediction backtesting — signal-to-Sharpe evaluation with realistic fee deduction
- **CCXT 4.x:** Data acquisition — unified API for 100+ exchanges, built-in rate limiting and retry logic
- **pyarrow/Parquet:** Data storage — 5 years of 1h OHLCV per symbol fits in ~4KB vs 200KB CSV; load 40 symbols in under 1 second

**Do not use:** Deep learning (LSTM/Transformer) — GPU required for practical training at scale, LightGBM matches or beats it out-of-sample; TA-Lib in CI — C compilation fails on standard runners; standard k-fold — leaks future data; CatBoost — slower than LightGBM with no accuracy gain.

### Expected Features

The existing feature set of 116+ is an anti-feature. Research shows out-of-sample R² does not improve beyond 10-15 features for crypto tabular ML. The feature philosophy must reverse: start with the 8 P1 features that are necessary for a valid system, add 5-6 differentiators only after P1 proves edge, and aggressively defer everything else.

**Must have (table stakes — system is invalid without these):**
- **Correct label construction (no lookahead)** — labels use `close[t+N]`, never any future data; embargo period required; this is a prerequisite, not a feature
- **Purged walk-forward validation** — chronological splits with purge window; CPCV already in codebase but not enforced in training; must be the only CV method used
- **Transaction cost model in backtester** — Binance taker 0.1% + 0.1-0.3% slippage; every backtest deducts these; no Sharpe claim is valid without this
- **Stationarity enforcement** — fractional differentiation (d≈0.4) or percentage returns; raw OHLCV is never acceptable as model input
- **Momentum signal (lagged returns 1h/4h/24h/7d)** — the single strongest documented predictor in crypto across 5+ independent peer-reviewed studies; this alone beats most complex feature sets out-of-sample
- **Liquidity filter** — trade only pairs with minimum $5M daily volume; thin-book altcoins have edge that is not realizable after slippage
- **ATR-based position sizing** — fractional Kelly (10-25% of full Kelly); fixed-size positions collapse Sharpe when volatility expands
- **Deflated Sharpe gate (hard enforcement)** — DSR probability > 0.95 required before any model generates live picks; already coded in `advanced_validation.py`, must be a hard gate not optional

**Should have (differentiators — add after P1 validates):**
- **Regime-conditional model switching** — HMM already in codebase; wire it to actually gate which model variant runs; research shows +60% signal improvement in correct regime
- **Funding rate signal** — Binance perpetual funding rate; free, public, 60% WR documented in carry context; low complexity to add
- **Cross-sectional momentum ranking** — rank assets relative to universe peers; more robust to distribution shift than absolute momentum
- **Meta-labeling M2 filter** — activate only after 200+ closed picks are accumulated; training on fewer samples overfit severely
- **Fear/Greed Index as sentiment gate** — suspend trading during extreme negative sentiment; free from Alternative.me; already in codebase

**Defer to v2+:**
- Real on-chain data (paid API; validate free 200d SMA proxy works first)
- Microstructure features (VPIN, Kyle's lambda — marginal gain over momentum, high complexity)
- Multi-asset portfolio optimization (only relevant once multiple single-asset signals are proven)
- FinBERT sentiment (Fear/Greed Index covers this signal at 1% of the implementation cost)

### Architecture Approach

The canonical production crypto ML architecture separates into three independently deployable pipelines: an offline batch pipeline (weekly/on-demand) for data acquisition, feature engineering, and model training; an online inference pipeline (every 15-30 minutes via GitHub Actions) for live signal generation; and a performance tracking pipeline (async, every cycle) for TP/SL validation and model drift detection. The single most critical architectural rule is that `features/engine.py` is the ONLY path to feature computation — it runs identically in both batch training and live inference, making training-serving skew impossible. Every other architectural decision flows from this constraint.

**Major components:**
1. **data/fetcher.py** — OHLCV + funding rate + Fear/Greed acquisition; CCXT-based; retry with backoff; validate bar gaps before feature computation
2. **features/engine.py** — Single source of truth for all feature computation; called identically by training and inference pipelines; enforces FEATURE_SCHEMA column contract
3. **labels/triple_barrier.py** — Triple Barrier labeling only (TP=1.5x ATR, SL=1.0x ATR); no fixed-horizon labeling; labels computed at batch time only, never at inference
4. **training/trainer.py** — Walk-forward training orchestrator; 5 folds minimum, gap=embargo; purges boundary rows; runs Deflated Sharpe validation before registry write
5. **registry/store.py** — Model artifacts (.joblib) with JSON sidecar (training date, Sharpe distribution, regime scope, feature schema hash); inference loads by filename pattern
6. **inference/regime_gate.py** — Vol-percentile regime detection (simpler and more stable than HMM in production); blocks signals in high-vol or regime-mismatch conditions
7. **inference/signal_builder.py** — Filters to top-5 by win probability > 0.65; computes TP/SL from ATR (not from model); writes active_picks.json
8. **tracking/tp_sl_checker.py** — Async TP/SL validation against live Binance prices; writes outcomes to SQLite; triggers model decay alerts

**Two entry points only:** `pipeline_train.py` (weekly batch) and `pipeline_live.py` (15-30min inference). GitHub Actions calls one of these — no ambiguity.

### Critical Pitfalls

1. **Lookahead bias from scaler fit on full dataset and `train_test_split`** — Use sklearn `Pipeline` so all preprocessing (scaling, SMOTE) fits only on training data inside each fold; use `TimeSeriesSplit` or custom walk-forward, never random split; confirm with unit tests that each feature at bar T uses only data up to T-1. The existing `train_model.py` uses `train_test_split` — this is textbook lookahead and explains every "good backtest, bad live" result to date.

2. **Multiple hypothesis testing inflation** — With N=793 models tested, expected maximum spurious Sharpe by chance alone is ~sqrt(2 * ln 793) ≈ 3.7. A "Sharpe 4.84" from this search is mostly noise. Apply Deflated Sharpe Ratio correction; require DSR probability > 0.95 as a hard gate; test at most 10 architectures for the new engine, not 100+; pre-register the hypothesis before testing.

3. **Regime blindness** — A model trained without regime labels applies bull-market patterns to bear markets. Include explicit regime label in every training sample; walk-forward validation must span 2022 bear market (not just 2023-2024 bull); vol-percentile regime gate blocks inference in high-vol regimes where models are unreliable.

4. **Wrong label construction** — The existing system tuned the gain threshold from >10% to >5% to >3% to achieve "enough positive samples" — this threshold optimization IS the overfitting. Use Triple Barrier labeling; set TP/SL by minimum viable trade return AFTER fees, not by desired class balance; handle class imbalance with `is_unbalance=True` in LightGBM, not threshold manipulation.

5. **Transaction cost and slippage blindness** — Binance round-trip is 0.15-0.2% in fees plus 0.2-0.6% slippage; for a strategy targeting 3% gains this is a 12-27% haircut on expected return; every backtest must deduct these; never generate signals for pairs with less than $5M daily volume.

---

## Implications for Roadmap

Based on combined research, the pitfall-to-phase mapping from PITFALLS.md and the build order from ARCHITECTURE.md, the recommended phase structure is:

### Phase 1: Foundation Audit and Data Pipeline

**Rationale:** Every downstream component is invalid if the data pipeline has lookahead, wrong labels, or missing transaction costs. This phase must complete before any model training begins — it is not optional and cannot be done later without complete retraining. Three of the eight critical pitfalls (lookahead bias, wrong label construction, point-in-time data unavailability) are data-layer problems that must be fixed at the source.

**Delivers:** Clean data pipeline with verified zero-lookahead features; triple-barrier label generator; transaction cost model baked into backtesting; Parquet-based OHLCV cache for 5 years of data on 5-10 pairs; FEATURE_SCHEMA contract that prevents drift between training and inference.

**Addresses features:** Label construction audit (P1), momentum signals (P1), stationarity enforcement (P1), liquidity filter (P1), transaction cost model (P1).

**Avoids pitfalls:** Lookahead bias, wrong label construction, scaler-on-full-dataset, SMOTE pre-split leakage, point-in-time data unavailability, slippage blindness.

**Gate before Phase 2:** Unit tests confirm each feature at bar T uses only data up to T-1. Verify scaler fit happens inside folds only. Verify labels use no future data.

---

### Phase 2: Training Pipeline with Rigorous Validation

**Rationale:** Model architecture and validation framework must be built together — validation is not a post-training step, it is integral to training. Building a Walk-Forward Validator before training any model prevents the DSR gate from being bypassed. Regime detection must be included as a feature here, not retrofitted later.

**Delivers:** Walk-forward training orchestrator spanning 2020-2024 (including 2022 bear); LightGBM/XGBoost models per pair/timeframe; Optuna hyperparameter search inside training folds only; Deflated Sharpe Rate hard gate (DSR > 0.95 required for registry write); model artifacts with metadata sidecars; regime feature included in all training samples.

**Uses:** LightGBM 4.6.0, Optuna 4.7.0, mlfinpy CPCV, scikit-learn 1.8.0 Pipeline, vectorbt for backtesting signal performance.

**Implements:** `training/trainer.py`, `training/validator.py`, `registry/store.py`, `pipeline_train.py`.

**Avoids pitfalls:** Multiple hypothesis testing inflation (max 10 model variants, DSR gate), insufficient OOS period (4 years minimum, 12-month held-out set defined before training), regime blindness (2022 bear market required in training data), indicator stacking (max 20 features, each justified by research citation or permutation importance test).

**Gate before Phase 3:** At least one pair/timeframe combination passes DSR > 0.95 with min Sharpe > 1.5 across all walk-forward folds, with transaction costs included.

---

### Phase 3: Inference Pipeline and Regime Gating

**Rationale:** Inference can only be built after models exist in the registry. The training-serving skew risk is highest at this phase — the shared `features/engine.py` must be enforced rigorously. Regime gating is simpler to implement with a vol-percentile classifier than HMM, is more stable in production, and should be built here rather than as a later enhancement.

**Delivers:** Live inference pipeline running every 15-30 minutes via GitHub Actions; regime gate (vol-percentile based, blocks high-vol signals); signal builder producing `active_picks.json` (entry, TP, SL, confidence, regime, model version); `pipeline_live.py` entry point; initial GitHub Pages dashboard showing active picks.

**Implements:** `inference/predictor.py`, `inference/regime_gate.py`, `inference/signal_builder.py`, `pipeline_live.py`, basic `dashboard/index.html`.

**Avoids pitfalls:** Training-serving skew (single `features/engine.py` called from both pipelines; feature schema hash validated at inference time), model decay (model metadata includes training date; inference pipeline rejects models older than configured threshold).

---

### Phase 4: Performance Tracking and Regime-Conditional Enhancement

**Rationale:** Performance tracking cannot be built until inference is running and producing picks to track. This phase closes the feedback loop: TP/SL outcomes feed back into model quality metrics, which trigger retraining decisions. Regime-conditional model switching (the highest-value differentiator from FEATURES.md) is added here after the baseline system is proven to produce non-random live picks.

**Delivers:** Async TP/SL validator against live Binance prices; SQLite outcomes database; rolling per-model Sharpe/WR/drawdown metrics; model decay alerts; regime-conditional model switching wired to HMM detector; funding rate signal integrated as additional feature; enhanced dashboard with model health and historical P&L.

**Addresses features:** Regime-conditional model switching (P2), funding rate signal (P2), volatility regime feature (P2).

**Gate for v1.x features:** Meta-labeling M2 activates only after 200 closed picks are accumulated; Fear/Greed sentiment gate adds only after 90 days of forward picks show non-random baseline performance.

---

### Phase Ordering Rationale

- **Phase 1 must precede all others:** Lookahead bias and wrong label construction invalidate every model trained after them. These are not technical debt to fix later — they are architectural foundations.
- **Phase 2 must precede Phase 3:** Cannot build inference without trained models. Cannot validate inference pipeline without a model registry to load from.
- **Phase 3 must precede Phase 4:** Cannot track performance without inference producing picks to track. Dashboard is the final layer, not the first.
- **Regime-conditional switching deferred to Phase 4:** The HMM detector already exists in the codebase. Wiring it to gate models adds value but requires baseline picks to validate against. Build the baseline clean system first.
- **Feature count philosophy throughout:** Phases 1-3 target 10-15 features total. No feature is added without a justifying research citation or empirical permutation importance test. Feature count expansion is explicitly prohibited until Phase 4 and only with evidence.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 2 (Walk-Forward Validation):** The exact configuration of CPCV (n_splits, n_test_splits, embargo length) for 1h crypto data is not well-documented in open literature. Recommend a `/gsd:research-phase` focused on walk-forward configuration for this asset class and timeframe.
- **Phase 2 (Triple Barrier parameters):** TP/SL multipliers (1.5x ATR vs 2.0x ATR) and time horizon selection are empirical choices that affect label quality. Recommend sensitivity analysis during implementation, not research — but flag for explicit documentation.
- **Phase 3 (Regime gate thresholds):** The vol-percentile cutoff for "high-vol" regime (80th percentile vs 85th vs 90th) affects how often signals are blocked. Research recommends starting at 85th percentile based on ARCHITECTURE.md source (yakub268 system), but this needs calibration against the specific pairs being traded.

Phases with standard patterns (skip research-phase):
- **Phase 1 (Data Pipeline):** CCXT data fetching, Parquet storage, pandas feature engineering — well-documented, established patterns. No research needed.
- **Phase 3 (GitHub Actions CI):** Existing CI/CD infrastructure is proven. Running `pipeline_live.py` on cron schedule is straightforward. No research needed.
- **Phase 4 (Dashboard):** Existing Alpha Engine dashboard pattern (GitHub Pages + JSON polling) is proven and working. Reuse the same pattern.

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | Core stack (LightGBM, scikit-learn, Optuna) well-documented with version-specific sources. pandas-ta is beta-tagged but production-ready. Only alternative data integration (CryptoQuant, FRED) is LOW confidence. |
| Features | MEDIUM | Momentum as primary predictor has HIGH confidence from 5+ independent peer-reviewed studies. Funding rate predictive power is MEDIUM (documented but not in a systematic crypto ML study). Regime-conditional improvement is MEDIUM (documented in equity microstructure; transfer to crypto logical but indirect). |
| Architecture | MEDIUM-HIGH | Three-pipeline separation is canonical and multi-source verified. Walk-forward validation and training-serving skew prevention are industry consensus. Specific config params (fold counts, embargo lengths) are research-derived but need empirical calibration. |
| Pitfalls | HIGH | Lookahead bias and multiple testing inflation are mathematically provable and have direct evidence in this codebase (scaler fit on full dataset, `train_test_split` confirmed in `train_model.py`). Transaction cost blindness is well-documented. Regime blindness has direct Springer 2024 evidence. |

**Overall confidence:** MEDIUM-HIGH

### Gaps to Address

- **Which 5-10 pairs to target first:** Research confirms alpha is concentrated in less-efficient assets, but doesn't specify which mid-cap pairs have the best signal-to-noise for this approach. Recommended approach during Phase 1: run permutation importance on momentum signal alone across the existing 36 pairs; rank by OOS R²; trade only top 5-10.

- **Funding rate integration point:** It is unclear whether funding rate is better as a standalone feature or as a regime gate. FEATURES.md recommends it as a feature; ARCHITECTURE.md treats it as auxiliary data. Resolve during Phase 2 by testing both approaches with permutation importance.

- **Alternative.me Fear/Greed point-in-time validity:** PITFALLS.md flags that historical Fear/Greed values may be revised. This needs an explicit validation step in Phase 1: compare a current API fetch for a historical date with a previously stored snapshot if available. If revisions exist, this data source cannot be used for training.

- **M2 meta-labeling minimum sample size:** FEATURES.md cites 200 closed picks as the threshold. This is from a single source (Lopez de Prado, cited in codebase comments). The actual threshold may be higher for crypto with its non-stationarity. Flag for empirical validation once picks start accumulating.

- **GitHub Actions training time for 5-10 pairs:** The 6-hour CI limit is a real constraint. STACK.md provides mitigation (shard by asset tier, pre-compute Optuna studies locally). Phase 2 should benchmark training time on 5 pairs before expanding.

---

## Sources

### Primary (HIGH confidence)
- LightGBM 4.6.0 docs — https://lightgbm.readthedocs.io/
- XGBoost 3.2.0 changelog — https://xgboost.readthedocs.io/en/stable/changes/v3.0.0.html
- scikit-learn 1.8.0 release notes — https://scikit-learn.org/stable/whats_new.html
- Optuna 4.7.0 docs — https://optuna.readthedocs.io/
- CCXT library — https://pypi.org/project/ccxt/
- Bailey & Lopez de Prado (2014): Deflated Sharpe Ratio — https://www.smallake.kr/wp-content/uploads/2018/07/SSRN-id3104847.pdf
- Lopez de Prado (2018): Advances in Financial Machine Learning (Purged CV, Triple Barrier, Meta-labeling)
- Existing codebase analysis — `.planning/codebase/STACK.md`, `.planning/codebase/ARCHITECTURE.md`

### Secondary (MEDIUM confidence)
- SSRN 5225612: "Quantitative Alpha in Crypto Markets" (2025) — momentum as primary predictor, alpha in small caps
- Cambridge Core JFQA: "Trend Factor for Cryptocurrency Cross Section" (2024) — cross-sectional momentum
- ScienceDirect: "Machine learning and the cross-section of cryptocurrency returns" (2024) — feature count findings
- Springer: "ML approaches to crypto trading optimization" (2025) — LightGBM vs deep learning, regime effects
- arXiv 2512.12924: "Interpretable Hypothesis-Driven Trading" (2024) — walk-forward validation framework
- arXiv 2601.19504: "Generating Alpha: Hybrid AI-Driven Trading System" (2026) — sentiment as gate not direction signal
- Springer Nature (2024): regime-aware models vs static models in 2022 bear year
- Pau Labarta Bajo: "How to design a real-time ML system to predict crypto prices" — 3-pipeline architecture
- asavinov/intelligent-trading-bot — open-source production reference
- yakub268/algo-trading-platform — regime detection pattern, HMM position sizing

### Tertiary (LOW confidence / needs validation)
- Alternative.me Fear/Greed historical point-in-time validity — needs empirical check during Phase 1
- CryptoQuant on-chain data retroactive revision extent — flag for Phase 1 data audit
- HMMLEARN 2025 AJPAS paper on crypto regime transitions — single journal, MEDIUM confidence at best

---
*Research completed: 2026-02-23*
*Ready for roadmap: yes*
