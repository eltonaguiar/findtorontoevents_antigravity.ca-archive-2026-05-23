# MERCURY FEEDBACK ANALYSIS — Additional Enhancement Angles

**Source:** Inception Mercury cross-review of PR #621  
**Date:** 2026-05-02  
**Status:** Supplementary enhancements beyond the 8 core modules

---

## Mercury's Additional Considerations (Ranked by Impact)

### 1. LIQUIDITY-ADJUSTED SLIPPAGE MODEL ⭐ CRITICAL

**Why:** Current `transaction_cost_model.py` uses flat assumptions per asset class. Reality: a $50K order on a meme coin with $200K daily volume causes 2-5% slippage, not the 0.3% assumed.

**Implementation:** See `audit_trail/liquidity_adjusted_costs.py` (added in this PR update).

**Key insight:** Slippage should be a function of `(order_size / avg_daily_volume)`, not a fixed percentage.

### 2. SOCIAL-MEDIA SENTIMENT INTEGRATION ⭐ HIGH

**Why:** Meme coins and penny stocks are driven by social momentum, not fundamentals. A Reddit/Twitter sentiment spike is the #1 leading indicator for DOGE/SHIB/PEPE moves.

**Implementation:** See `audit_trail/sentiment_signal_fusion.py` (added in this PR update).

**Key insight:** Sentiment should only boost confidence when regime gate is BULLISH. In bear regimes, sentiment-driven pumps are traps.

### 3. MODEL DRIFT DETECTION ⭐ HIGH

**Why:** The PSI drift gate in `quality_gates.py` is SHADOW-mode only (logs but doesn't block). No alerting when model performance degrades.

**Implementation:** See `audit_trail/drift_detection_monitor.py` (added in this PR update).

**Key insight:** Drift detection should trigger on BOTH feature drift (KL-divergence > 0.2) AND performance drift (rolling WR drops below backtest floor).

### 4. STRESS TESTING & SCENARIO ANALYSIS

**Why:** No way to know if the portfolio survives a -20% crypto crash or a sudden rate hike.

**Quick win:** Add `tools/stress_test_runner.py` that replays historical crash scenarios (COVID March 2020, FTX collapse Nov 2022, SVB Mar 2023) against current active picks.

### 5. EXPLAINABILITY (SHAP/LIME)

**Why:** Hedge fund committees demand rationale for each pick. Current `reason` field is free-text, not structured.

**Quick win:** Extend `get_pick_rationale()` in `quality_gates.py` to include feature importance scores from the ML models.

### 6. DATA QUALITY VALIDATION LAYER

**Why:** Garbage-in → garbage-out. Stale prices, missing candles, out-of-range volumes silently corrupt picks.

**Quick win:** Add `audit_trail/data_quality_gate.py` that rejects picks when:
- Price hasn't changed in >5 minutes (stale quote)
- Volume is 0 or >10× the 30-day average (data error)
- Price is >50% away from 24h VWAP (flash crash / data glitch)

### 7. ENSEMBLE MODEL SELECTION

**Why:** Single model over-fits to regime-specific patterns. Ensemble of gradient-boosted trees + simple factor model + LSTM captures different signal types.

**Quick win:** Extend `alpha_engine/ml_ensemble.py` to include model-level Sharpe/Sortino metrics via `risk_adjusted_metrics.py`.

### 8. REGULATORY/COMPLIANCE GUARDS

**Why:** Penny stocks may trigger SEC Rule 10b-5 (anti-manipulation). Meme coins may violate exchange position limits.

**Quick win:** Add compliance flags to `quality_gates.py` for:
- Position size > 5% of ADV → flag as market-impact risk
- Same-direction cluster > 3 picks on same symbol → flag as concentration risk

---

## MERCURY-SPECIFIC ASKS (Code Provided)

### Ask 1: Liquidity-Adjusted Slippage
See `audit_trail/liquidity_adjusted_costs.py`

### Ask 2: Social-Media Sentiment Integration
See `audit_trail/sentiment_signal_fusion.py`

### Ask 3: Drift Detection & Alerting
See `audit_trail/drift_detection_monitor.py`

---

## INTEGRATION PRIORITY (Updated with Mercury Input)

| Priority | Enhancement | Mercury Impact | Effort |
|----------|-----------|---------------|--------|
| P0 | Liquidity-adjusted costs | CRITICAL | 1 day |
| P0 | Drift detection + alerting | HIGH | 1 day |
| P1 | Sentiment signal fusion | HIGH | 2 days |
| P1 | Data quality validation | HIGH | 1 day |
| P2 | Stress testing | MEDIUM | 1 day |
| P2 | Explainability (SHAP) | MEDIUM | 2 days |
| P3 | Ensemble model selection | MEDIUM | 3 days |
| P3 | Compliance guards | LOW | 1 day |
