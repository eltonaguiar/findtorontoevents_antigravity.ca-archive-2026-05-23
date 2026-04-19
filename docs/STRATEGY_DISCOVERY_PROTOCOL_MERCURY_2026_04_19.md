# Strategy Discovery Protocol (Mercury 2) — Cross-Reference

**Date:** 2026-04-19
**Source:** Mercury 2 agent output
**Scope:** systematic discovery of NEW strategies across equities, forex, crypto, commodities, ETFs

## What this protocol is

A 10-step workflow for discovering genuinely novel strategies. Complements (does not replace) Strategy Factory v1.1 — v1.1 is the PROMOTION gate for any strategy (existing or new); Mercury's protocol is the DISCOVERY pipeline that feeds candidates into S0.

## Relationship to existing repo frameworks

| Mercury step | Existing equivalent | Gap — Mercury adds |
|---|---|---|
| 1. Objective & constraints | Strategy Factory v1.1 §hypothesis | — |
| 2. Data acquisition + quality checks | TESTING_PROTOCOL.MD Layer 0 + our S0.5 data integrity audit | — |
| 3. Generate candidate signal space | v1.1 §2 Tier 1-4 (manual hypothesis) | **Combinatorial rule generation**, **PCA/ICA factor extraction**, **ML feature selection (LASSO)** |
| 4. Preliminary screening IS | v1.1 S1 Backtest | **Correlation pruning (<0.2 vs library)** — NEW CRITICAL STEP |
| 5. Parameter optimization + robustness | v1.1 S2-S3 (Walk-forward + Monte Carlo) | **Return-series shuffling / noise baseline** |
| 6. OOS Evaluation | v1.1 S4 Forward Paper | — |
| 7. Risk management + sizing | v1.1 Amendments §4 + TESTING_PROTOCOL Layer 5 | **Volatility-targeting with portfolio vol ceiling** |
| 8. Documentation + audit | v1.1 hypothesis docs + S0 template | **Every run's data snapshot hash + random seed** |
| 9. Continuous improvement loop | (missing) | NEW — formalized cycle |
| 10. Advanced (ensemble, meta-learn, SHAP, HMM regime) | Partially in repo (genome/, regime_router) | **HMM-based macro regime switching** |

## 5 genuinely new techniques worth adopting

### a. **Correlation pruning at the PRE-backtest stage**
Every surviving candidate must have Pearson ρ < 0.2 vs every existing strategy BEFORE running full backtest. This is stronger than v1.1's S3.5 ensemble orthogonality check (which is only applied to Tier-4 meta-strategies).

**Action**: Add to `alpha_engine/strategy_validation_gate.py` as a pre-S1 step. Inputs: candidate daily-return series + matrix of all existing strategy daily-return series. Fail any candidate with ρ ≥ 0.2 to any existing.

### b. **Combinatorial rule-based generation**
Build a grammar of building blocks (`price > EMA(N)`, `RSI(N) < X`, `3-day lower close`, etc), enumerate permutations systematically. Today's approach was "hand-pick academic anomalies" — which produced 7 S1 FAILs out of 7. Combinatorial has higher surface area.

**Action**: New file `tools/strategy_combinatorial_generator.py`. Seeds 1000-10000 candidates. Fast vectorized backtest on subset. Top-1% survive to correlation pruning.

### c. **PCA/ICA orthogonal factor extraction**
Apply dimensionality reduction to the indicator-matrix → extract orthogonal factors → each loading becomes a potential signal. Guarantees low correlation with existing TA.

**Action**: Spike only — 1-day exploration to see if ICA factors on 4400-row closed_picks.json produce tradeable patterns.

### d. **Return-series shuffling as noise baseline**
For every candidate, shuffle returns and rerun backtest. If shuffled Sharpe ≥ actual Sharpe, strategy is indistinguishable from random — reject. Stronger than Monte Carlo trade reordering.

**Action**: Add to `tools/s05_data_integrity_audit.py` or new S1 helper.

### e. **HMM-based regime switching for strategy activation**
Use hidden-Markov model on macro variables to dynamically enable/disable strategies by detected regime. Different from our existing `audit_dashboard/template.html _marketRegime` which uses a hard-coded threshold.

**Action**: Research-only spike — `hmmlearn` + `DX=F, VIX, HYG-LQD spread, F&G` → 3-state classifier. Compare against existing regime labels.

## What's NOT new (already covered)

- Data quality checks — our S0.5 audit already does ADF stationarity + outlier + completeness + schema consistency
- Walk-forward validation — `institutional_backtest_suite` already supports `--bootstrap-sims 10000`
- Transaction cost modeling — `docs/QUANT_SIGNAL_ENGINE_FRAMEWORK_V1.md` §5 specifies asset-class costs
- OOS evaluation — Layer 2 of TESTING_PROTOCOL.MD
- Explainability (SHAP) — covered in existing `ml_battleground/` systems

## Priority

If we implement just ONE Mercury technique, it should be **(a) correlation pruning** — the repo's biggest weakness today is strategy bloat with high cross-correlation (400+ strategies, many testing essentially the same signal via different indicators). A <0.2 correlation gate would have caught the redundant Williams %R variants from PR #256 before they even reached S1.

## The ETH/USO question (from Mercury's opening)

Mercury asked if we want to tune ETH/USO underperformers with per-symbol parameters + volatility filters + BTC-only defaults.

**Answer per v1.1**: NO, we don't tune failing strategies per-symbol. That's the "parameter overfitting trap" the v1.1 spec explicitly rejects (and DS-v3.1 peer review reinforced). Instead:
1. Route failing (strategy × symbol × direction) combos to Rehab Pipeline
2. Test cross-symbol → cross-asset → inverse → mutation → regime → crossover per TESTING_PROTOCOL.MD §7
3. Only if ALL 6 axes fail → graveyard
4. Per-symbol tuning = survivorship engineering, not edge discovery

## Recommended next action

Wait for the in-flight V3 re-analysis agent (`a2514723dabd40ec0`) to deliver verdict on restored 160-strategy track data. If it surfaces any existing strategies that newly clear Wilson LB + Bonferroni, those become our working list BEFORE generating more candidates via Mercury's combinatorial approach.

Combinatorial generation on top of an unfixed pipeline = more noise. Fix the pipeline (P0 already shipped), analyze the restored data (agent running), THEN decide if we need Mercury's tools.
