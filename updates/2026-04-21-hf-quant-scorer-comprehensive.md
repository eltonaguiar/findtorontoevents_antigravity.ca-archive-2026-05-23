# HF Quant Scorer — Comprehensive Hedge-Fund-Grade Scoring Engine

**Date:** 2026-04-21  
**Branch:** `feature/hf-quant-scorer`  
**Scope:** `audit_dashboard` / `audit_trail` / `hyrotrader` scoring infrastructure  
**Target:** Improve win-rate, profit factor, and lower risk across ALL asset classes

## Problem Statement

Our audit/hyrotrader scoring system (`ml_pick_scorer.py`, `empirical_bayes_scorer.py`, `hyrotrader_enhanced_scoring.py`) evaluates picks independently without considering:
1. **Portfolio-level correlation risk** — multiple picks can load on the same hidden factor
2. **Seasonality effects** — day-of-week and month anomalies are ignored
3. **Multi-metric strategy quality** — no unified composite of Sharpe, PF, Sortino, Calmar, and drawdown
4. **Volatility-targeted sizing** — position sizes don't scale inversely to risk
5. **Macro regime alignment** — picks aren't checked against current market regime
6. **Multi-timeframe confirmation** — no requirement for HTF trend alignment

We researched 5 hedge-fund/AI-trading repos and synthesized their best quantitative concepts into a single deterministic scoring engine.

## Sources & Concepts Harvested

| Source | Concept Adapted | File |
|--------|-----------------|------|
| **AutoHedge** | Multi-agent structured pipeline, sentiment integration | `autohedge_pipeline.py` (PR #306) |
| **Eiten** | Random Matrix Theory covariance filtering, Eigen portfolios, Genetic Algorithm fitness, histogram Monte Carlo | `hf_quant_scorer.py` — `RMTDiversificationScorer`, `HybridFitnessScorer` |
| **HedgeFundData (MEDUSA)** | Dual-output vol forecasting, macro-enriched models, day-of-week seasonality, attention time-series | `hf_quant_scorer.py` — `SeasonalityEngine`, `MacroRegimeAlignment`, `TargetVolSizer` |
| **HF-Replication (Payne & Tresl)** | GA feature selection, hybrid fitness (tracking-error + moment-matching), parsimony penalty, volatility scaling, correlation optimization | `hf_quant_scorer.py` — `RMTDiversificationScorer`, `HybridFitnessScorer`, `TargetVolSizer` |
| **ai-hedge-fund** | Hierarchical deterministic scorecards, multi-timeframe confirmation, cross-agent conflict resolution, news deny-list filters | `hf_quant_scorer.py` — `MultiTimeframeConfirmation`, rejection logic |

## What Changed

### New Files

| File | Purpose |
|------|---------|
| `audit_dashboard/hf_quant_scorer.py` | **Unified HF Quant Scorer** (~850 lines). Integrates 6 sub-engines: RMT diversification, seasonality, hybrid fitness, target-vol sizing, multi-timeframe confirmation, macro regime alignment |
| `tests/test_hf_quant_scorer.py` | 20 unit tests covering all sub-engines and end-to-end pipeline |

### Modified Files

| File | Change |
|------|--------|
| `audit_dashboard/ml_pick_scorer.py` | Added optional `HFQuantScorer` integration. When available, applies HF scoring as a layer on top of existing ML enhancement, then sorts by `hf_score`. Falls back gracefully if module unavailable. |

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    HFQuantScorer (Orchestrator)              │
├─────────────────────────────────────────────────────────────┤
│  RMTDiversificationScorer  │  SeasonalityEngine            │
│  - MP eigenvalue filtering │  - DOW empirical WR           │
│  - Factor exposure per pick│  - Month empirical WR         │
│  - Portfolio concentration │  - Boost/penalty per pick     │
│    penalty                 │                               │
├─────────────────────────────────────────────────────────────┤
│  HybridFitnessScorer       │  TargetVolSizer               │
│  - Sharpe/PF/WR/Sortino/   │  - Vol-adjusted position size │
│    Calmar/DD composite     │  - 25% annual target vol      │
│  - Parsimony penalty (<20) │  - Hard caps 0.5% - 10%       │
├─────────────────────────────────────────────────────────────┤
│  MultiTimeframeConfirmation │  MacroRegimeAlignment         │
│  - 1h + 4h EMA alignment   │  - BTC regime detection       │
│  - All-aligned bonus       │  - Fear & Greed overlay       │
│                            │  - Direction-regime scoring   │
└─────────────────────────────────────────────────────────────┘
```

### Scoring Weights

| Component | Weight | Source |
|-----------|--------|--------|
| Hybrid Fitness (strategy quality) | 30% | HF-Replication + Eiten |
| Multi-Timeframe Confirmation | 20% | ai-hedge-fund |
| Macro Regime Alignment | 15% | HedgeFundData |
| RMT Diversification | 15% | Eiten |
| Seasonality | 10% | HedgeFundData |
| Base Confidence | 10% | Existing pick metadata |

### Hard Filters (Auto-Rejection)

| Condition | Rejection Reason |
|-----------|------------------|
| Fitness score < 0.15 AND ≥ 10 trades | `low_fitness_score` |
| MTF score < 0.30 | `mtf_misalignment` |
| CRISIS regime + LONG direction | `crisis_regime_long_rejected` |

### Confidence Boosts

| Condition | Boost |
|-----------|-------|
| All timeframes aligned | +0.05 |
| Macro aligned | +0.03 |
| High diversification score (>0.7) | +0.02 |
| Seasonality favorable | +/- up to 0.15 |

## Key Design Decisions

1. **Zero external dependencies beyond numpy** — Uses stdlib `urllib` for API calls, no pandas required in the scorer itself. Keeps it lightweight for GitHub Actions.
2. **Deterministic & reproducible** — No LLMs, no randomness in scoring (only in tests). Same inputs always produce same outputs.
3. **Empirical from closed trades** — Seasonality and strategy fitness are learned from actual `closed_picks.json` history, not assumed.
4. **Asset-class aware** — Vol anchors, seasonality buckets, and regime logic all respect asset class (CRYPTO, EQUITY, FOREX, COMMODITY, FUTURES).
5. **Portfolio-level penalty** — Second pass applies RMT concentration penalty so that a batch of picks doesn't cluster on the same hidden factor.
6. **Graceful degradation** — If closed picks are unavailable, APIs are down, or modules fail, the scorer falls back to neutral scores (0.5) rather than crashing.

## Verification

```bash
# Run the new test suite
python -m pytest tests/test_hf_quant_scorer.py -v
# Result: 20 passed

# Smoke test the scorer directly
python -c "
from audit_dashboard.hf_quant_scorer import HFQuantScorer
scorer = HFQuantScorer()
pick = {'symbol': 'BTCUSDT', 'direction': 'LONG', 'strategy': 'breakout', 'asset_class': 'CRYPTO', 'score': 70, 'confidence': 0.6}
result = scorer.score_pick(pick)
print('HF Score:', result['hf_score'])
print('HF Confidence:', result['hf_confidence'])
print('HF Position Size:', result['hf_position_size_pct'])
print('HF Approved:', result['hf_approved'])
"
```

## Integration Notes

- `audit_dashboard/ml_pick_scorer.py` now calls `HFQuantScorer.score_batch()` after its existing ML enhancement. The output JSON contains both `enhanced_score` (legacy) and `hf_score` (new).
- `audit_dashboard/hyrotrader/` can import `HFQuantScorer` to enrich hyrotrader picks before they hit the live signals panel.
- `audit_trail/empirical_bayes_scorer.py` can consume `hf_score` as an additional prior in Bayesian shrinkage.
- The `hf_reject_reason` field can be used by the audit dashboard to filter out low-quality picks before they appear on `/audit` or `/audit/hyrotrader`.

## Future Work (not in this PR)

- Replace heuristic `MultiTimeframeConfirmation` with direct `alpha_engine/hyrotrader_enhanced_scoring.py` indicator calls
- Add news deny-list risk filter (ai-hedge-fund concept) via CryptoPanic or RSS feeds
- Implement histogram-based Monte Carlo for pick-level VaR (Eiten concept)
- Wire `persona_critic_committee.py` as a 7th approval layer
