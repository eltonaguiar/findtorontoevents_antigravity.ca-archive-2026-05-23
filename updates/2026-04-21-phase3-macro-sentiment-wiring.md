# Phase 3 Macro/Sentiment Wiring — 2026-04-21

## What was done

Wired `macro_data_pipeline` and `fingpt_sentiment` into the full scoring pipeline:

### 1. scanner.py — Macro data pipeline enrichment
- Added `macro_data_pipeline.MacroDataPipeline` import/initialization (graceful fallback if unavailable)
- Added enrichment block after existing FRED liquidity section that calls `run_macro_pipeline()`, extracts `regime_label` (RISK_ON/RISK_OFF/INVERSION), `macro_risk_score`, and `yield_curve_10y2y` from the `series` sub-dict, and attaches them to all signals
- Added `macro_regime`, `macro_composite_score`, `yield_curve_spread` to ML feature sidecar dict (not in `ml_ranker.FEATURES` yet — frozen by cached-model alignment, TODO for next full retrain)

### 2. confluence_pipeline.py — Two new scoring stages
- **Stage 6: `_macro_regime_score`** — RISK_ON + BUY = +0.08, RISK_OFF + BUY = -0.08, INVERSION + BUY = -0.06, inverse for SELL
- **Stage 7: `_sentiment_alignment_score`** — sentiment >0.3 + BUY = +0.05, sentiment <-0.3 + SELL = +0.05, inverse penalties
- Rebalanced `_STAGE_WEIGHTS` from 5 stages to 7 (regime=0.20, smc=0.20, entropy=0.12, volume=0.12, trend=0.16, macro=0.10, sentiment=0.10 — sums to 1.0)
- Added defaults injection in `filter_signals_through_pipeline()` so stages 6-7 have data even if scanner didn't enrich
- Added `_pipeline_macro_scored` / `_pipeline_sentiment_scored` flags on signals to prevent double-counting with engine boosters

### 3. confluence_engine.py — Fallback boosters
- **Section 6: Macro regime booster** — Uses correct RISK_ON/RISK_OFF/INVERSION labels (not STRONG_BULLISH/MILD_BEARISH from fred_liquidity)
  - Halved values (0.04 vs pipeline's 0.08) as fallback only
  - Skips if `_pipeline_macro_scored=True` (pipeline already scored)
- **Section 7: Sentiment alignment booster** — Same pattern, halved values (0.02 vs 0.05), skips if `_pipeline_sentiment_scored=True`

## Verification
- All 3 files compile (`py_compile` passes)
- 40 related tests pass (confluence, macro, sentiment, scanner)
- Isolated logic tests confirm double-counting prevention works:
  - Pipeline-scored signals: engine boosters correctly skip
  - Non-pipeline signals: engine boosters correctly activate
  - RISK_ON + BUY = +0.04, RISK_OFF + SELL = +0.04, etc.

## Key design decisions
- **Supplement, not replace**: macro_data_pipeline runs alongside existing fred_liquidity (not replacing it)
- **Frozen FEATURES**: macro/sentiment fields go on sidecar only, not in ml_ranker.FEATURES (breaks cached model)
- **Pipeline-primary, engine-fallback**: pipeline stages get full weight; engine boosters are halved and only fire when pipeline didn't run
- **Correct regime labels**: Uses macro_data_pipeline's actual labels (RISK_ON/RISK_OFF/INVERSION), not fred_liquidity's (STRONG_BULLISH/MILD_BEARISH)
