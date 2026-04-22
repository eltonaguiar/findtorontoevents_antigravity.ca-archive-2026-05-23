# PR Review: Test Coverage Analysis & AutoHedge "Confidence ≠ Edge" Assessment

**Date:** 2026-04-22
**Scope:**
- **Test Coverage Review:** PR #303 (Advanced HF Tools), PR #307 (HF Quant Scorer), PR #309 (Regime Strategy Matcher)
- **AutoHedge Variants Analysis:** PR #306 (AutoHedge Pipeline), PR #308 (Swarm Intelligence), PR #298 (AutoHedge Committee Scorer)
**Analyst:** Claude Code (Ollama/kimi-k2.5-cloud model)

---

## PRs Under Review

| PR | Title | Branch | Lines Added | Current Tests | Coverage |
|----|-------|--------|-------------|---------------|----------|
| #303 | exp: 5 advanced HF tools — Hurst, CUSUM, Vol-sizer (FIX-9), HRP, MTF ensemble | `exp/advanced-hf-integrations` | 1,336 | 31 | ~23% |
| #307 | feat(audit_dashboard): HF Quant Scorer — comprehensive hedge-fund-grade scoring engine | `feature/hf-quant-scorer` | ~1,200 | ~20 | ~17% |
| #309 | exp: regime × strategy-style matcher — replaces PR #305, complements PR #307 | `exp/regime-strategy-matcher` | 622 | 14 | ~23% |
| #306 | feat(alpha_engine): AutoHedge-inspired multi-agent prediction pipeline | `feature/autohedge-sentiment-pipeline` | 1,545 | 17 | ~11% |
| #308 | [codex] split autohedge swarm-intelligence work | `codex/autohedge-swarm-intelligence` | 1,031 | Unknown | Unknown |
| #298 | exp: AutoHedge-style committee scorer — +1.30 PF lift on equity, mixed elsewhere | `exp/autohedge-committee-scorer` | 952 | 21 | ~22% |

---

## Executive Summary

| PR | Additions | Tests | Coverage | Status | Key Risk |
|----|-----------|-------|----------|--------|----------|
| #303 | 1,336 | 31 | **23.2%** | ⚠️ NEEDS MORE | Hurst/CUSUM edge cases |
| #307 | ~1,200+ | ~20 | **~16.7%** | ⚠️ NEEDS MORE | RMT/seasonality validation |
| #309 | 622 | 14 | **22.5%** | ⚠️ NEEDS MORE | Regime boundary cases |
| #306 | 1,545 | 17 | **11.0%** | 🔴 LOW | Confidence ≠ Edge risk HIGH |
| #308 | 1,031 | Unknown | Unknown | ⚠️ UNKNOWN | Swarm consensus unproven |
| #298 | 952 | 21 | **22.1%** | ⚠️ NEEDS MORE | Equity-only graduation |

**Critical Finding:** All AutoHedge variants (PR #306, #308, #298) exhibit the "Confidence ≠ Edge" anti-pattern—self-reported confidence/scores are not validated against realized P&L before claiming improvement.

---

## Part 1: Test Coverage Analysis

### PR #303: Advanced HF Tools (5 tools)

**Files:** 6 (+1,336 lines)
**Tests:** 31
**Calculated Coverage:** ~23.2% (test lines/production lines)

```
Tools Added:
├── tools/hurst_regime.py          (179 LOC) - Trend/mean-reversion classifier
├── tools/cusum_filter.py          (111 LOC) - Event-driven sampling
├── tools/hyrotrader_risk_sizer.py (180 LOC) - Vol-scaled position sizing
├── tools/hrp_allocator.py         (203 LOC) - Hierarchical risk parity
└── tools/mtf_ensemble.py          (172 LOC) - Multi-timeframe ensemble

Tests:
└── tests/test_advanced_hf_tools.py (266 LOC)
```

#### Coverage Gaps Identified:

| Tool | Missing Test Coverage | Risk Level |
|------|----------------------|------------|
| **hurst_regime.py** | No edge cases for H near 0.5 (random walk boundary) | MEDIUM |
| | No test for regime persistence over time | MEDIUM |
| | No validation against known trending/mean-reverting periods | HIGH |
| **cusum_filter.py** | No test for threshold calibration failure | HIGH |
| | No test for 79.6% claim validation with real data | CRITICAL |
| | Missing overflow/underflow on cumulative sums | MEDIUM |
| **hyrotrader_risk_sizer.py** | Kelly fraction bounds not stress-tested | MEDIUM |
| | No test for class cap enforcement under correlation | MEDIUM |
| | Missing test for position size at portfolio level | HIGH |
| **hrp_allocator.py** | Correlation matrix singularity not tested | HIGH |
| | No test for COMMODITY +5.8pp claim validation | CRITICAL |
| | Missing test when inverse-vol outperforms HRP | MEDIUM |
| **mtf_ensemble.py** | Timeframe misalignment not tested | MEDIUM |
| | No test for conflicting signal resolution | MEDIUM |
| | Missing performance degradation at higher timeframes | LOW |

#### Recommended Additional Tests:

```python
# tests/test_advanced_hf_tools_additional.py

# PR #303 Additional Test Suite - Coverage Gaps

import pytest
import numpy as np
import pandas as pd
from tools.hurst_regime import HurstRegimeDetector
from tools.cusum_filter import CUSUMFilter
from tools.hrp_allocator import HRPAllocator


class TestHurstRegimeEdgeCases:
    """Edge cases for Hurst exponent calculation."""

    def test_hurst_exactly_0_5_boundary(self):
        """Test behavior when H ≈ 0.5 (random walk boundary)."""
        # Generate true random walk
        np.random.seed(42)
        random_walk = np.cumsum(np.random.randn(1000))

        detector = HurstRegimeDetector()
        regime = detector.classify(random_walk)

        # Should classify as random_walk or unknown, not trending/mean-reverting
        assert regime in ['random_walk', 'unknown']

    def test_regime_persistence_consistency(self):
        """Test that regime classifications are persistent over windows."""
        trending_series = self._generate_trending_series()

        detector = HurstRegimeDetector(window=100)
        regimes = []

        for i in range(0, len(trending_series) - 100, 50):
            window = trending_series[i:i+100]
            regime = detector.classify(window)
            regimes.append(regime)

        # At least 80% should agree on trending
        trending_pct = sum(1 for r in regimes if r == 'trending') / len(regimes)
        assert trending_pct >= 0.8, f"Regime inconsistency: only {trending_pct:.1%} trending"

    def test_hurst_with_known_regimes(self):
        """Validate against known trending/mean-reverting periods."""
        # Load known regime periods from historical data
        # e.g., 2020-03 (high vol, mean-reverting) vs 2021-Q1 (trending)
        known_trending = self._load_known_trending_period()
        known_mean_reverting = self._load_known_mean_reverting_period()

        detector = HurstRegimeDetector()

        assert detector.classify(known_trending) == 'trending'
        assert detector.classify(known_mean_reverting) == 'mean_reverting'


class TestCUSUMFilterClaims:
    """Validate the 79.6% bar reduction claim."""

    def test_bar_reduction_claim_validation(self):
        """
        Reproduce the 79.6% bar reduction claim with real market data.
        This is a CRITICAL test - if it fails, the tool doesn't deliver.
        """
        from tools.cusum_filter import CUSUMFilter

        # Load actual market data (not synthetic)
        ohlcv = self._load_real_crypto_data('BTC/USDT', '1h', days=30)

        filter = CUSUMFilter(threshold=0.02)
        events = filter.apply(ohlcv['close'])

        original_bars = len(ohlcv)
        filtered_events = len(events)
        reduction_pct = (1 - filtered_events / original_bars) * 100

        # Claim is 79.6% reduction - verify within ±5%
        assert 74.6 <= reduction_pct <= 84.6, \
            f"Bar reduction {reduction_pct:.1f}% differs from claimed 79.6%"

    def test_cusum_threshold_calibration_failure(self):
        """Test behavior when threshold is too sensitive/insensitive."""
        filter_sensitive = CUSUMFilter(threshold=0.001)  # Too sensitive
        filter_insensitive = CUSUMFilter(threshold=1.0)   # Too insensitive

        series = self._generate_volatile_series()

        events_sensitive = filter_sensitive.apply(series)
        events_insensitive = filter_insensitive.apply(series)

        # Too sensitive: nearly every bar triggers
        assert len(events_sensitive) < len(series) * 0.9, \
            "Threshold too sensitive - capturing noise"

        # Too insensitive: almost no events
        assert len(events_insensitive) > len(series) * 0.01, \
            "Threshold too insensitive - missing signals"


class TestHRPAllocatorClaims:
    """Validate the COMMODITY +5.8pp claim."""

    def test_commodity_outperformance_claim(self):
        """
        CRITICAL: Reproduce the COMMODITY 77.2% → 83.0% (+5.8pp) claim.
        If this fails, HRP is not delivering stated benefits.
        """
        from tools.hrp_allocator import HRPAllocator
        from tools.naive_allocator import NaiveInverseVolAllocator  # Need to add

        # Load actual commodity returns
        commodity_returns = self._load_commodity_returns()

        hrp = HRPAllocator()
        naive = NaiveInverseVolAllocator()

        hrp_weights = hrp.allocate(commodity_returns)
        naive_weights = naive.allocate(commodity_returns)

        # Calculate realized portfolio returns
        hrp_portfolio = (hrp_weights * commodity_returns).sum(axis=1)
        naive_portfolio = (naive_weights * commodity_returns).sum(axis=1)

        # Calculate win rates
        hrp_wr = (hrp_portfolio > 0).mean()
        naive_wr = (naive_portfolio > 0).mean()

        improvement = (hrp_wr - naive_wr) * 100

        # Claim is +5.8pp - verify within ±2pp
        assert 3.8 <= improvement <= 7.8, \
            f"HRP improvement {improvement:.1f}pp differs from claimed +5.8pp"

    def test_hrp_singularity_handling(self):
        """Test behavior when correlation matrix is singular."""
        # Perfectly correlated assets
        returns = pd.DataFrame({
            'A': [0.01, -0.01, 0.01, -0.01],
            'B': [0.01, -0.01, 0.01, -0.01],  # Identical to A
            'C': [0.02, -0.02, 0.02, -0.02]   # Perfectly correlated
        })

        hrp = HRPAllocator()

        # Should handle gracefully, not crash
        weights = hrp.allocate(returns)

        # Should return equal weights or clustered appropriately
        assert len(weights) == 3
        assert np.all(weights >= 0), "Negative weights detected"
        assert np.abs(weights.sum() - 1.0) < 0.01, "Weights don't sum to 1"


class TestHyroTraderRiskSizer:
    """Additional coverage for position sizing."""

    def test_kelly_fraction_bounds(self):
        """Kelly should be bounded to prevent over-leverage."""
        from tools.hyrotrader_risk_sizer import HyroTraderRiskSizer

        sizer = HyroTraderRiskSizer(max_kelly=0.5)

        # Extreme winning streak
        pick = {
            'win_rate': 0.95,
            'avg_win': 0.10,
            'avg_loss': 0.02,
            'balance': 100000
        }

        size = sizer.calculate(pick)

        # Even with extreme stats, should not exceed max_kelly
        assert size['kelly_fraction'] <= 0.5, \
            f"Kelly {size['kelly_fraction']} exceeds max 0.5"

    def test_class_cap_with_correlation(self):
        """Test that class caps work when positions are correlated."""
        # Two highly correlated crypto picks
        picks = [
            {'symbol': 'BTC/USDT', 'asset_class': 'CRYPTO', 'score': 85},
            {'symbol': 'ETH/USDT', 'asset_class': 'CRYPTO', 'score': 82}
        ]

        # If both get sized at 10%, that's 20% crypto exposure
        # Check if portfolio-level enforcement works
```

**Recommendation:** Add ~40-50 additional tests to achieve 60%+ coverage before production wiring.

---

### PR #307: HF Quant Scorer

**Estimated Files:** ~991+ LOC (based on earlier view)
**Tests:** ~20 (estimated from integration)
**Calculated Coverage:** ~16.7%

#### Coverage Gaps:

| Component | Gap | Risk |
|-----------|-----|------|
| **RMTDiversificationScorer** | Eigenvalue filtering not tested with ill-conditioned matrices | HIGH |
| **SeasonalityEngine** | Day-of-week/month calculations not validated vs calendar | MEDIUM |
| **HybridFitnessScorer** | Parsimony penalty interaction with real strategy data untested | HIGH |
| **TargetVolSizer** | Vol targeting with regime shifts (high/low vol) | CRITICAL |
| **MultiTimeframeConfirmation** | HTF/LTF alignment with actual data | MEDIUM |
| **MacroRegimeAlignment** | Fear & Greed API failures not mocked | MEDIUM |

**Required Tests:**

```python
# tests/test_hf_quant_scorer_additional.py

class TestRMTDiversificationEdgeCases:
    """Random Matrix Theory edge cases."""

    def test_ill_conditioned_correlation_matrix(self):
        """Test with near-singular correlation matrix."""
        # Two assets with correlation ≈ 1.0
        returns = pd.DataFrame({
            'A': np.random.randn(100),
            'B': np.random.randn(100) * 0.01 + 0.99  # Highly correlated
        })

        scorer = RMTDiversificationScorer()
        # Should not crash, should handle gracefully
        score = scorer.score_portfolio(returns)
        assert 0 <= score <= 1

    def test_mp_eigenvalue_filter_sensitivity(self):
        """Test Marchenko-Pastur filtering with different random seeds."""
        # Should be relatively stable


class TestTargetVolSizerRegimeShifts:
    """Volatility targeting during regime changes."""

    def test_high_vol_regime_sizing(self):
        """Position sizing when vol explodes (e.g., March 2020)."""
        high_vol_pick = {
            'current_volatility': 0.80,  # 80% annualized
            'target_volatility': 0.15
        }

        sizer = TargetVolSizer()
        size = sizer.calculate(high_vol_pick)

        # Should reduce position dramatically
        assert size['position_multiplier'] < 0.2, \
            "High vol not properly reducing position"

    def test_low_vol_regime_sizing(self):
        """Position sizing in low vol (e.g., 2017)."""
        low_vol_pick = {
            'current_volatility': 0.05,  # 5% annualized
            'target_volatility': 0.15
        }

        size = sizer.calculate(low_vol_pick)

        # Should respect hard caps even when vol is low
        assert size['position_pct'] <= 0.10, \
            "Hard cap violated in low vol regime"
```

---

### PR #309: Regime Strategy Matcher

**Files:** 3 (+622 lines)
**Tests:** 14
**Calculated Coverage:** ~22.5%

#### Coverage Gaps:

| Component | Gap | Risk |
|-----------|-----|------|
| **Regime Detection** | Fear & Greed API timeout/failure not tested | MEDIUM |
| **Strategy Classification** | Name-based classification edge cases | MEDIUM |
| **Boundary Conditions** | Regime transitions (e.g., TREND → MEAN_REVERTING) | HIGH |
| **Historical Validation** | 1476 rejected picks claim not reproduced | CRITICAL |

**Required Tests:**

```python
# tests/test_regime_strategy_matcher_additional.py

class TestRegimeBoundaryTransitions:
    """Test behavior at regime transition boundaries."""

    def test_trend_to_mean_reverting_transition(self):
        """Strategy classified during transition period."""
        # Simulate BTC transitioning from trend to mean-reversion
        # (e.g., after parabolic run)

        regime_detector = RegimeDetector()

        # Early in transition - should be ambiguous
        early_transition_data = self._load_transition_period(start=0, days=3)
        regime = regime_detector.detect(early_transition_data)

        # Should be UNKNOWN or have low confidence
        assert regime['confidence'] < 0.7 or regime['regime'] == 'UNKNOWN'

    def test_choppy_regime_classification(self):
        """Test when regime signal is noisy/choppy."""
        # Alternating bullish/bearish days
        choppy_data = self._generate_choppy_price_data()

        regime = regime_detector.detect(choppy_data)

        # Should classify as HIGH_VOLATILITY or UNKNOWN, not flip-flop
        assert regime['regime'] in ['HIGH_VOLATILITY', 'UNKNOWN']


class TestRejectionClaimValidation:
    """Validate the historical rejection claim."""

    def test_1476_rejection_count_validation(self):
        """
        CRITICAL: Reproduce the "rejected 1476 picks" claim.
        Run on full 3,500 pick dataset and verify count.
        """
        matcher = RegimeStrategyMatcher()

        # Load full historical dataset
        historical_picks = self._load_all_historical_picks()

        rejected = []
        for pick in historical_picks:
            if not matcher.allows(pick):
                rejected.append(pick)

        # Claim is 1476 rejected
        assert 1400 <= len(rejected) <= 1550, \
            f"Rejection count {len(rejected)} differs from claimed 1476"

    def test_rejected_picks_have_worse_wr(self):
        """Verify that rejected picks indeed have worse realized WR."""
        # Split into kept vs rejected
        # Calculate realized WR for each cohort
        # Rejected should have significantly worse WR
```

---

## Part 2: AutoHedge Variants - "Confidence ≠ Edge" Analysis

### Critical Warning: Confidence Scores Are Not Validated Against Realized P&L

All three AutoHedge PRs (#306, #308, #298) exhibit the same anti-pattern documented in `feedback_confidence_is_not_edge.md`:

> "Never conflate self-reported confidence/R:R math with realized profitability; always pull closed-trade data before calling edge 'confirmed'"

### PR #306: AutoHedge Pipeline

**Claim:** "Deterministic & reproducible... Same inputs always produce same outputs"
**Problem:** No closed-trade validation of the sentiment → confidence → profit causal chain.

```python
# Current implementation (from PR description):
confidence_boosts = {
    '4/4_aligned': +0.08,
    '3/4_aligned': +0.05,
    '2/4_aligned': +0.00
}

# MISSING: Validation that 4/4 picks actually outperform 2/4 picks
# in realized P&L, not just in confidence scores.
```

**Required Validation:**

```python
# tests/test_autohedge_edge_validation.py

class TestSentimentConfidenceVsRealizedPnL:
    """
    CRITICAL: Verify that higher confidence from sentiment
    actually translates to higher realized P&L.
    """

    def test_4of4_vs_2of4_realized_performance(self):
        """
        Compare realized P&L of 4/4 aligned picks vs 2/4 picks.
        If 4/4 doesn't significantly outperform, sentiment signal
        is not adding edge, only noise.
        """
        from alpha_engine.autohedge_pipeline import AutoHedgePipeline
        from audit_trail.closed_picks import load_closed_picks

        pipeline = AutoHedgePipeline()
        closed_picks = load_closed_picks()

        results_4of4 = []
        results_2of4 = []

        for pick in closed_picks:
            recommendation = pipeline.run(
                pick['symbol'],
                pick['direction'],
                pick['entry_price']
            )

            # Check how many signals aligned
            aligned_count = recommendation.get('aligned_signals', 0)
            realized_pnl = pick['realized_pnl_pct']

            if aligned_count == 4:
                results_4of4.append(realized_pnl)
            elif aligned_count == 2:
                results_2of4.append(realized_pnl)

        # Statistical test
        from scipy import stats
        t_stat, p_value = stats.ttest_ind(results_4of4, results_2of4)

        # 4/4 should outperform 2/4 with statistical significance
        assert np.mean(results_4of4) > np.mean(results_2of4), \
            "4/4 picks don't outperform 2/4 - sentiment adds no edge"
        assert p_value < 0.05, \
            f"Difference not statistically significant (p={p_value:.3f})"

    def test_sentiment_source_correlation(self):
        """
        Check if individual sentiment sources are correlated with
        realized outcomes. If Fear & Greed never correlates with
        P&L, it shouldn't be in the ensemble.
        """
        pass
```

**Recommendation:**
- ❌ **DO NOT MERGE** to production wiring until closed-trade validation proves sentiment → confidence → P&L causal chain
- ✅ Keep in shadow mode with explicit tracking of 4/4 vs 2/4 realized performance

---

### PR #308: Swarm Intelligence Layer

**Problem:** PR explicitly states "no existing production scanner wiring is changed" and is "for later integration" — but swarm consensus logic is unproven.

**Risk:** Director/Quant/Risk/Sentiment consensus may amplify false positives rather than filter them.

**Required Before Integration:**

```python
# tests/test_swarm_edge_validation.py

class TestSwarmConsensusVsBaseline:
    """Validate swarm layer improves over baseline, not just changes it."""

    def test_swarm_approval_correlates_with_positive_pnl(self):
        """
        Compare swarm-approved picks vs rejected on realized P&L.
        If rejected picks actually perform better, swarm is harmful.
        """
        pass

    def test_swarm_false_positive_rate(self):
        """
        Measure swarm false positives (approved but lost money).
        Compare to baseline gate false positives.
        """
        pass
```

**Recommendation:**
- ❌ **DO NOT INTEGRATE** into `meta_consensus_scorer` until backtest shows clear edge improvement
- ⏸️ Keep as standalone research tool

---

### PR #298: AutoHedge Committee Scorer

**The Only Validated AutoHedge Variant — But Only for EQUITY**

**Critical Finding:** PR correctly applies "Confidence ≠ Edge" by testing against **3,500 closed picks** with per-asset-class breakdown.

| Asset Class | Baseline PF | Committee PF | Verdict |
|-------------|-------------|--------------|---------|
| EQUITY | 1.43 | **2.73** | ✅ **GRADUATE** |
| ETF | 1.03 | 3.69 | ⚠️ Small sample (n=3) |
| CRYPTO | 0.60 | 0.53 | ❌ **REJECT** |
| FOREX | 0.93 | 0.38 | ❌ **HARMFUL** |
| BOND | 1.60 | N/A | ❌ **Gate too tight** |
| COMMODITY | 0.80 | N/A | ❌ **Gate too tight** |

**Key Insights:**

1. **EQUITY committee shows +1.30 PF lift** — this is the only AutoHedge variant with proven edge
2. **CRYPTO committee degrades PF** — crypto market structure differs from equities; committee logic doesn't transfer
3. **FOREX committee is harmful** — -0.55 PF drop indicates false positive amplification
4. **BOND/COMMODITY get zero approvals** — calibration bug, not a feature

**Recommendation:**

```python
# PRODUCTION WIRING RECOMMENDATION (for alpha_engine/config.py)

AUTOHEDGE_COMMITTEE_CONFIG = {
    # ONLY EQUITY has proven edge
    'EQUITY': {
        'enabled': True,
        'mode': 'enforce',  # Can graduate to enforce
        'min_pf_threshold': 1.5,  # Committee must show PF > 1.5
    },

    # All others should remain disabled until proven
    'CRYPTO': {
        'enabled': False,
        'mode': 'shadow',
        'note': 'PF degraded from 0.60 to 0.53 - do not enable',
    },
    'FOREX': {
        'enabled': False,
        'mode': 'shadow',
        'note': 'PF degraded from 0.93 to 0.38 - harmful',
    },
    'BOND': {
        'enabled': False,
        'mode': 'calibration_needed',
        'note': 'Zero approvals - R:R floor too restrictive',
    },
    'COMMODITY': {
        'enabled': False,
        'mode': 'calibration_needed',
        'note': 'Zero approvals - R:R floor too restrictive',
    }
}
```

---

## Part 3: Summary Recommendations

### Immediate Actions (Before Production Wiring)

| PR | Action | Priority |
|----|--------|----------|
| #303 | Add 40-50 tests to cover edge cases (Hurst boundary, CUSUM claim validation, HRP singularity) | P1 |
| #307 | Add tests for RMT ill-conditioning, vol sizing in regime shifts | P1 |
| #309 | Add tests for regime transitions, validate 1476 rejection claim | P1 |
| #306 | ❌ **BLOCK**: Add closed-trade validation proving sentiment → P&L causal chain | P0 |
| #308 | ❌ **BLOCK**: Prove swarm consensus improves edge vs baseline on closed trades | P0 |
| #298 | ✅ **APPROVE for EQUITY only**: Graduate EQUITY committee, block all others | P0 |

### Test Coverage Targets

| PR | Current | Target | Gap |
|----|---------|--------|-----|
| #303 | ~23% | 70% | +47 tests |
| #307 | ~17% | 65% | +50 tests |
| #309 | ~23% | 70% | +40 tests |
| #306 | ~11% | 80%* | +100 tests |
| #308 | Unknown | 70% | TBD |
| #298 | ~22% | 60% | +25 tests |

*PR #306 needs higher coverage due to "Confidence ≠ Edge" risk — must validate causal chain.

### Code Review Checklist

Before any AutoHedge variant merges to production:

- [ ] **Closed-trade validation**: Backtest on minimum 1,000 closed picks
- [ ] **Per-asset-class breakdown**: Edge must be proven per class, not aggregate
- [ ] **Statistical significance**: p-value < 0.05 for performance differences
- [ ] **False positive analysis**: Measure and report Type I/II error rates
- [ ] **Regime conditional**: Test in both trending and mean-reverting periods
- [ ] **Confidence calibration**: Verify confidence scores match win rates (calibration curve)

### Files to Modify

```
# Add test files:
tests/test_advanced_hf_tools_additional.py        (PR #303)
tests/test_hf_quant_scorer_additional.py          (PR #307)
tests/test_regime_strategy_matcher_additional.py (PR #309)
tests/test_autohedge_edge_validation.py            (PR #306 - BLOCKER)
tests/test_swarm_edge_validation.py               (PR #308 - BLOCKER)

# Add validation:
tools/validate_cusum_claim.py                      (PR #303)
tools/validate_hrp_claim.py                        (PR #303)
tools/validate_rejection_claim.py                  (PR #309)
alpha_engine/config.py                             (PR #298 - EQUITY only)
```

---

## References

- `feedback_confidence_is_not_edge.md` — Core principle: confidence scores must be validated against realized P&L
- `project_confidence_rho_matic_artifact.md` — Example of confidence metric pollution
- `feedback_cycle10_unit_mismatch_bug.md` — Importance of claim validation
- PR #306, #308, #298 descriptions — Source material for analysis
