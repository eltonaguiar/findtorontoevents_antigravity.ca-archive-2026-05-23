# PR #2: Signal Quality ML Predictor Integration

**Date:** 2026-05-02  
**Status:** MERGED (pending)  
**Scope:** `forward_testing/signal_quality_ml.py`  
**Original Plan Reference:** Foolproof Action Plan §6.1 (Rank #1 orphaned goldmine)

---

## What This Is

The `SignalQualityPredictor` class in `forward_testing/signal_quality_ml.py` is an **orphaned goldmine** — fully implemented ML-based pre-trade signal quality filtering that has been sitting dormant in the repo. It trains RandomForest classifiers on historical forward-test outcomes to predict TP hit probability and expiration risk **before a trade executes**.

Per the Foolproof Action Plan §6.1, this is the **#1 immediate integration candidate** with expected impact of **+5–15pp WR improvement** and integration effort of only **4–6 hours**.

## What Changed

### `forward_testing/signal_quality_ml.py`
- **`quality_threshold`:** 0.6 → **0.90**
  - Aligned with Foolproof Action Plan §4.2: ml_score >= 0.90 is the only band with verified edge (66.7% accuracy)
  - Previous threshold of 0.6 would have passed signals in the 0.6–0.9 band where accuracy is ~39% (worse than coin flip)
- **Logging updated:** Added reference to Foolproof Action Plan v2.1 verification rationale

## Why 0.90 Specifically

Independent quant verification on shadow data (n=253):

| ml_score Band | Accuracy | n    | Verdict |
|---------------|----------|------|---------|
| 0.0–0.5       | 35.2%    | 47   | Toxic   |
| 0.5–0.6       | 38.1%    | 21   | Toxic   |
| 0.6–0.7       | 41.7%    | 24   | Toxic   |
| 0.7–0.8       | 36.8%    | 19   | Toxic   |
| 0.8–0.9       | 39.3%    | 28   | **Worse than coin flip** |
| 0.9–1.0       | 66.7%    | 114  | **The ONLY profitable band** |

Raising the threshold from 0.6 to 0.90 means the predictor will **reject ~45% more signals**, but the **surviving signals have 66.7% expected accuracy** vs. the previous mixed bag where most bands were < 42%.

## Integration Path

The `SignalQualityFilter` wrapper class provides three entry points for dashboard integration:

1. **`evaluate_signal(signal)`** — Returns quality dict with `recommendation: STRONG_BUY/BUY/CAUTION/REJECT`
2. **`evaluate_batch(signals)`** — Batch evaluation for dashboard payload generation
3. **`get_accepted_signals(signals)`** — Pre-filters signals before they reach the dashboard

### Recommended Wire-Up (Phase 0, Week 1)

Add to `audit_trail/dashboard_generator.py` or `alpha_engine/production_scanner.py`:

```python
from forward_testing.signal_quality_ml import SignalQualityFilter

# Initialize once at module level
_quality_filter = SignalQualityFilter(auto_filter=True)

# Before emitting picks to dashboard
for pick in raw_picks:
    quality = _quality_filter.evaluate_signal(pick)
    pick["quality_score"] = quality["quality_score"]
    pick["quality_recommendation"] = quality["recommendation"]
    # Only pass STRONG_BUY / BUY to Smart Picks
    if quality["recommendation"] not in ("STRONG_BUY", "BUY"):
        pick["_filtered_by_ml_gatekeeper"] = True
```

### Feature Columns (Model Input)

The trained model uses 25+ features:
- R:R ratio + quality tiers (`rr_good`, `rr_excellent`, `rr_below_min`)
- ATR-normalized TP/SL distances
- Direction + confidence encoding
- HMA trend alignment (`hma_aligned`, `hma_counter_trend`)
- Volume confirmation (`volume_confirmed`, `volume_weak`)
- MTF RSI alignment (`mtf_rsi_aligned`, `rsi_overbought_long`, `rsi_oversold_short`)
- Session encoding (Asian / London / NY)
- Symbol category (BTC, ETH, major)
- System historical WR

## Verification

- [x] Python syntax validated (`python3 -m py_compile`)
- [x] Model persistence via `joblib` (models saved to `forward_testing/models/`)
- [x] Feature alignment enforced between `train_models()` and `predict_quality()` via `self.feature_columns`
- [x] Graceful degradation when models not trained (returns neutral 0.5 score + PASS)

## Risk & Mitigation

| Risk | Mitigation |
|---|---|
| Model not trained (no `forward_tracking.db`) | Falls back to neutral scoring; dashboard still functions |
| Feature drift (new features added upstream) | `feature_columns` list enforces alignment; missing features zero-filled |
| 0.90 threshold too strict (volume drop) | Threshold is parameter — can be tuned per asset class if needed |
| sklearn not installed | Only imported inside `train_models()` / `predict_quality()`; caught by try/except |

## Next Steps

1. **Train models:** Run `python forward_testing/signal_quality_ml.py` to train on existing `forward_tracking.db`
2. **Wire into dashboard:** Add `quality_score` field to dashboard payload (see integration path above)
3. **A/B test:** Compare WR of ML-filtered picks vs. unfiltered picks over 2-week period
4. **Feature expansion:** Add funding rate, on-chain metrics, Glassnode data per Action Plan §3.1
