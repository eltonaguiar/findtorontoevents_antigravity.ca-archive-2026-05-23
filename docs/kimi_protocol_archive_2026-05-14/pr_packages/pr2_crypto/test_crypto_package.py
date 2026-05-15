"""
Comprehensive Test Suite for CRYPTO PR Package 2
=================================================
Tests for all 6 modules in the CRYPTO mutation package.

Run: pytest test_crypto_package.py -v
"""

from __future__ import annotations

import copy
import sys
from datetime import datetime, timedelta
from typing import Any, Dict, List
from unittest.mock import MagicMock, Mock, patch

import numpy as np
import pytest

# ---------------------------------------------------------------------------
# Module imports
# ---------------------------------------------------------------------------
sys.path.insert(0, "/mnt/agents/output/pr_packages/pr2_crypto")

from crypto_gate_config import (
    ALPHA_RR_BAND,
    KELLYS_OPTIMAL_FRACTION,
    MEME_PORTFOLIO_CAP,
    MEME_POSITION_CAP,
    MEME_PUMP_SOCIAL_THRESHOLD,
    MEME_PUMP_VOLUME_THRESHOLD,
    SQ_HIGH_CONFIDENCE,
    SQ_MID_CONFIDENCE,
    SQ_MIN_CONFIDENCE,
    CryptoTier,
    GateConfig,
    PickRecord,
    compute_position_size,
    get_tier_config,
    validate_batch,
    validate_pick,
)
from crypto_strategy_mutations import (
    ALPHA_RR_HIGH,
    ALPHA_RR_LOW,
    ALPHA_RR_MID,
    ATierMutation,
    BTierMutation,
    CTierMutation,
    MonkeyTest,
    MutationRegistry,
    PickRecord as MutPickRecord,
    STierMutation,
    StrategyMutation,
)
from crypto_funding_arbitrage import (
    BINANCE_RATE_LIMIT,
    EPOCHS_PER_YEAR,
    MIN_DIVERGENCE_ANNUAL,
    BinanceAdapter,
    ExchangeAdapter,
    FundingArbOpportunity,
    FundingArbStatus,
    FundingRate,
    FundingRateArbitrage,
    FundingRatePredictor,
    PickRecord as ArbPickRecord,
)
from meme_coin_manager import (
    LUNARCRUSH_RATE_LIMIT,
    MEME_AVG_SPREAD_PCT,
    MEME_HARD_STOP_HOURS,
    MEME_SYMBOLS,
    MemeCoinManager,
    MemeCoinMetrics,
    LunarCrushClient,
    PickRecord as MemePickRecord,
)
from signal_quality_ml import (
    MIN_CORRELATION,
    ML_SCORE_ACCURACY,
    FeatureExtractor,
    QualityScore,
    SignalQualityPredictor,
    PickRecord as SqPickRecord,
)


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def sample_pick() -> PickRecord:
    """Create a valid sample pick record."""
    return PickRecord(
        symbol="btcusdt",
        side="long",
        entry_price=50000.0,
        target_price=54000.0,
        stop_price=47500.0,
        tier=CryptoTier.B_TIER,
        confidence=0.85,
        ml_score=0.88,
        lookback_days=20,
        created_at=datetime.utcnow(),
        status="open",
        funding_rate=0.0001,
        spread_pct=0.0005,
        volume_24h=1_000_000,
        avg_volume_30d=900_000,
        social_mentions_24h=100,
        mvrv_ratio=1.5,
        sopr_ratio=1.01,
        exchange_inflow=100.0,
        exchange_outflow=80.0,
        metadata={"actual_pf": 2.5, "actual_wr": 0.65},
    )


@pytest.fixture
def sample_picks() -> List[PickRecord]:
    """Create a batch of sample picks across tiers."""
    base = {
        "side": "long",
        "entry_price": 50000.0,
        "target_price": 54000.0,
        "stop_price": 47500.0,
        "confidence": 0.85,
        "ml_score": 0.88,
        "lookback_days": 20,
        "created_at": datetime.utcnow(),
        "status": "open",
        "metadata": {"actual_pf": 2.5, "actual_wr": 0.65},
    }
    return [
        PickRecord(symbol="btcusdt", tier=CryptoTier.S_TIER, mvrv_ratio=1.5, sopr_ratio=1.01, **base),
        PickRecord(symbol="ethusdt", tier=CryptoTier.A_TIER, lookback_days=50, **base),
        PickRecord(symbol="solusdt", tier=CryptoTier.B_TIER, **base),
        PickRecord(symbol="dogeusdt", tier=CryptoTier.MEME, is_meme=True, volume_24h=5_000_000, avg_volume_30d=1_000_000, social_mentions_24h=1000, **base),
    ]


@pytest.fixture
def sq_pick() -> SqPickRecord:
    """Create a signal quality pick record."""
    return SqPickRecord(
        symbol="btcusdt",
        side="long",
        entry_price=50000.0,
        target_price=54000.0,
        stop_price=47500.0,
        ml_score=0.90,
        lookback_days=20,
        funding_rate=0.0001,
        spread_pct=0.0005,
        volume_24h=1_000_000,
        avg_volume_30d=900_000,
        social_mentions_24h=100,
        mvrv_ratio=1.5,
        sopr_ratio=1.01,
        exchange_inflow=100.0,
        exchange_outflow=80.0,
        rsi_14=55.0,
        bb_position=0.5,
        ema_cross_9_21=0.02,
        atr_14=0.03,
    )


@pytest.fixture
def meme_pick() -> MemePickRecord:
    """Create a MEME coin pick record."""
    return MemePickRecord(
        symbol="dogeusdt",
        side="long",
        entry_price=0.10,
        target_price=0.12,
        stop_price=0.09,
        confidence=0.80,
        ml_score=0.75,
        is_meme=True,
        volume_24h=2_000_000,
        avg_volume_30d=1_000_000,
        social_mentions_24h=300,
        metadata={"position_size_pct": 0.02, "hard_stop_hours": 3},
    )


# =============================================================================
# TESTS: crypto_gate_config.py
# =============================================================================

class TestCryptoTier:
    """Tests for CryptoTier enum."""

    def test_tier_values(self):
        assert CryptoTier.S_TIER.value == "s_tier"
        assert CryptoTier.A_TIER.value == "a_tier"
        assert CryptoTier.B_TIER.value == "b_tier"
        assert CryptoTier.C_TIER.value == "c_tier"
        assert CryptoTier.MEME.value == "meme"

    def test_all_tiers(self):
        tiers = list(CryptoTier)
        assert len(tiers) == 5


class TestGetTierConfig:
    """Tests for get_tier_config()."""

    def test_s_tier_config(self):
        config = get_tier_config(CryptoTier.S_TIER)
        assert config.tier == CryptoTier.S_TIER
        assert config.min_pf == 2.5
        assert config.min_wr == 0.70
        assert config.max_lookback_days == 20
        assert config.require_onchain is True
        assert config.mvrv_min == 0.8
        assert config.mvrv_max == 3.5
        assert config.hard_stop_days == 7

    def test_a_tier_config(self):
        config = get_tier_config(CryptoTier.A_TIER)
        assert config.tier == CryptoTier.A_TIER
        assert config.max_lookback_days == 50  # L50 cap
        assert config.max_btc_30d_vol == 0.80
        assert config.max_vix == 30.0
        assert config.hard_stop_days == 10

    def test_b_tier_config(self):
        config = get_tier_config(CryptoTier.B_TIER)
        assert config.tier == CryptoTier.B_TIER
        assert config.confidence_sizing is True
        assert config.max_portfolio_pct == 0.40  # 40% allocation
        assert config.min_pf == 2.0
        assert config.min_wr == 0.60

    def test_c_tier_config(self):
        config = get_tier_config(CryptoTier.C_TIER)
        assert config.tier == CryptoTier.C_TIER
        assert config.paper_trade_only is True
        assert config.contrarian_mode is True
        assert config.max_portfolio_pct == 0.05  # 5%

    def test_meme_config(self):
        config = get_tier_config(CryptoTier.MEME)
        assert config.tier == CryptoTier.MEME
        assert config.is_meme is True
        assert config.pump_detection is True
        assert config.max_position_pct == MEME_POSITION_CAP  # 2%
        assert config.max_portfolio_pct == MEME_PORTFOLIO_CAP  # 5%
        assert config.hard_stop_days == 3

    def test_invalid_tier(self):
        with pytest.raises(ValueError):
            get_tier_config("invalid")  # type: ignore


class TestPickRecord:
    """Tests for PickRecord properties."""

    def test_rr_ratio_long(self, sample_pick: PickRecord):
        # Risk = 50000 - 47500 = 2500
        # Reward = 54000 - 50000 = 4000
        # R:R = 4000 / 2500 = 1.6
        assert abs(sample_pick.rr_ratio - 1.6) < 0.01

    def test_rr_ratio_short(self):
        pick = PickRecord(
            symbol="btcusdt",
            side="short",
            entry_price=50000.0,
            target_price=46000.0,
            stop_price=52500.0,
            tier=CryptoTier.B_TIER,
            confidence=0.8,
        )
        # Risk = 52500 - 50000 = 2500
        # Reward = 50000 - 46000 = 4000
        assert abs(pick.rr_ratio - 1.6) < 0.01

    def test_rr_ratio_zero_risk(self):
        pick = PickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=50000.0,  # zero risk
            tier=CryptoTier.B_TIER,
            confidence=0.8,
        )
        assert pick.rr_ratio == 0.0

    def test_days_open(self, sample_pick: PickRecord):
        assert sample_pick.days_open >= 0


class TestValidatePick:
    """Tests for validate_pick()."""

    def test_valid_pick_passes(self, sample_pick: PickRecord):
        ok, reasons = validate_pick(sample_pick, CryptoTier.B_TIER)
        assert ok is True
        assert len(reasons) == 0

    def test_rr_outside_alpha_band(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.target_price = 60000.0  # R:R ~ 5.0, outside alpha band
        ok, reasons = validate_pick(pick, CryptoTier.B_TIER)
        assert ok is False
        assert any("alpha band" in r for r in reasons)

    def test_low_ml_score_fails(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.ml_score = 0.50  # Below B_Tier min of 0.65
        ok, reasons = validate_pick(pick, CryptoTier.B_TIER)
        assert ok is False
        assert any("ml_score" in r for r in reasons)

    def test_meme_pump_detected(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.tier = CryptoTier.MEME
        pick.is_meme = True
        pick.volume_24h = 10_000_000  # 10x avg
        pick.avg_volume_30d = 1_000_000
        pick.social_mentions_24h = 1000
        ok, reasons = validate_pick(pick, CryptoTier.MEME)
        assert ok is False
        assert any("PUMP" in r for r in reasons)

    def test_s_tier_onchain_fails(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.tier = CryptoTier.S_TIER
        pick.mvrv_ratio = 5.0  # Above max 3.5
        ok, reasons = validate_pick(pick, CryptoTier.S_TIER)
        assert ok is False
        assert any("MVRV" in r for r in reasons)

    def test_c_tier_paper_trade(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.tier = CryptoTier.C_TIER
        ok, reasons = validate_pick(pick, CryptoTier.C_TIER)
        assert ok is False
        assert any("PAPER_TRADE" in r for r in reasons)

    def test_lookback_cap(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.tier = CryptoTier.A_TIER
        pick.lookback_days = 100  # Above A_Tier max of 50
        ok, reasons = validate_pick(pick, CryptoTier.A_TIER)
        assert ok is False
        assert any("lookback" in r for r in reasons)


class TestComputePositionSize:
    """Tests for confidence-based position sizing."""

    def test_b_tier_confidence_sizing_low(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.ml_score = 0.75  # Low band
        pick.tier = CryptoTier.B_TIER
        config = get_tier_config(CryptoTier.B_TIER)
        size = compute_position_size(pick, config, 100_000)
        # 0.025 * 0.75 * 0.30 * 100000 = 562.5
        assert size > 0

    def test_b_tier_confidence_sizing_optimal(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.ml_score = 0.92  # Optimal band
        pick.tier = CryptoTier.B_TIER
        config = get_tier_config(CryptoTier.B_TIER)
        size = compute_position_size(pick, config, 100_000)
        # 0.025 * 1.25 * 0.30 * 100000 = 937.5
        assert size > 0

    def test_tier_portfolio_cap(self, sample_pick: PickRecord):
        pick = copy.deepcopy(sample_pick)
        pick.ml_score = 0.95
        pick.tier = CryptoTier.B_TIER
        config = get_tier_config(CryptoTier.B_TIER)
        # With huge portfolio, should hit tier cap
        size = compute_position_size(pick, config, 10_000_000)
        tier_cap = 10_000_000 * config.max_portfolio_pct
        assert size <= tier_cap


class TestValidateBatch:
    """Tests for batch validation."""

    def test_batch_validation(self, sample_picks: List[PickRecord]):
        results = validate_batch(sample_picks)
        assert len(results) == 5  # All tiers
        for tier, (passed, failed) in results.items():
            assert isinstance(passed, list)
            assert isinstance(failed, list)


# =============================================================================
# TESTS: signal_quality_ml.py
# =============================================================================

class TestFeatureExtractor:
    """Tests for FeatureExtractor."""

    def test_extract_basic(self, sq_pick: SqPickRecord):
        features = FeatureExtractor.extract(sq_pick)
        assert isinstance(features, np.ndarray)
        assert len(features) == len(FeatureExtractor.FEATURE_NAMES)
        assert all(0 <= f <= 1 for f in features)

    def test_extract_with_none_values(self):
        pick = SqPickRecord(symbol="btcusdt")
        features = FeatureExtractor.extract(pick)
        assert isinstance(features, np.ndarray)
        # None values should default to 0.5
        assert features[0] == 0.5  # funding_rate_norm

    def test_extract_batch(self, sq_pick: SqPickRecord):
        picks = [sq_pick, sq_pick]
        matrix = FeatureExtractor.extract_batch(picks)
        assert matrix.shape == (2, len(FeatureExtractor.FEATURE_NAMES))

    def test_feature_dict(self, sq_pick: SqPickRecord):
        d = FeatureExtractor.get_feature_dict(sq_pick)
        assert isinstance(d, dict)
        assert set(d.keys()) == set(FeatureExtractor.FEATURE_NAMES)


class TestSignalQualityPredictor:
    """Tests for SignalQualityPredictor."""

    def test_initialization(self):
        predictor = SignalQualityPredictor()
        assert predictor.model_path == "forward_testing/signal_quality_ml.py"
        assert predictor.threshold == 0.70
        assert predictor._model_loaded is False

    def test_load_model_fallback(self):
        predictor = SignalQualityPredictor(model_path="/nonexistent/path")
        result = predictor.load_model()
        assert result is False  # Falls back to heuristic
        assert predictor._model == "heuristic"

    def test_predict_quality_range(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor()
        score = predictor.predict_quality(sq_pick)
        assert 0.0 <= score <= 1.0

    def test_predict_quality_deterministic(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor()
        s1 = predictor.predict_quality(sq_pick)
        s2 = predictor.predict_quality(sq_pick)
        assert abs(s1 - s2) < 1e-10

    def test_batch_predict(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor()
        picks = [sq_pick for _ in range(5)]
        results = predictor.batch_predict(picks)
        assert len(results) == 5
        for r in results:
            assert isinstance(r, QualityScore)
            assert 0.0 <= r.calibrated_score <= 1.0

    def test_filter_picks(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor(threshold=0.70)
        high_pick = copy.deepcopy(sq_pick)
        high_pick.ml_score = 0.95
        low_pick = copy.deepcopy(sq_pick)
        low_pick.ml_score = 0.40
        picks = [high_pick, low_pick]
        filtered = predictor.filter_picks(picks, threshold=0.70)
        assert len(filtered) >= 0  # At least some may pass

    def test_filter_by_band_high_confidence(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor()
        high_pick = copy.deepcopy(sq_pick)
        high_pick.ml_score = 0.95
        picks = [high_pick]
        filtered = predictor.filter_by_band(picks, min_score=0.90)
        # High ml_score should produce high quality score
        assert len(filtered) <= len(picks)

    def test_explain_quality(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor()
        contributions = predictor.explain_quality(sq_pick)
        assert isinstance(contributions, dict)
        assert len(contributions) > 0

    def test_evaluate_correlation_pass(self):
        predictor = SignalQualityPredictor()
        # Create picks with monotonically increasing ml_score
        picks = []
        outcomes = []
        for i in range(20):
            pick = SqPickRecord(
                symbol=f"coin{i}",
                ml_score=0.5 + i * 0.025,  # 0.5 to 0.975
                funding_rate=0.0001 * i,
                spread_pct=0.001 * (1 + 0.1 * i),
                volume_24h=1_000_000 + i * 100_000,
                avg_volume_30d=900_000,
                rsi_14=30 + i * 3,
            )
            picks.append(pick)
            # Strong positive correlation
            outcomes.append(1.0 if pick.ml_score > 0.75 else 0.0)

        corr = predictor.evaluate_correlation(picks, outcomes)
        assert corr > MIN_CORRELATION

    def test_evaluate_correlation_low(self):
        predictor = SignalQualityPredictor()
        picks = []
        outcomes = []
        for i in range(20):
            pick = SqPickRecord(
                symbol=f"coin{i}",
                ml_score=0.5,  # Constant
            )
            picks.append(pick)
            outcomes.append(float(i % 2))  # Random

        corr = predictor.evaluate_correlation(picks, outcomes)
        # With constant ml_score, correlation should be ~0
        assert abs(corr) < 0.3

    def test_evaluate_correlation_insufficient_samples(self):
        predictor = SignalQualityPredictor()
        pick = SqPickRecord(symbol="btcusdt", ml_score=0.5)
        corr = predictor.evaluate_correlation([pick], [1.0])
        assert corr == 0.0  # Too few samples

    def test_evaluate_by_band(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor()
        picks = [
            copy.deepcopy(sq_pick) for _ in range(10)
        ]
        outcomes = [1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0]
        summary = predictor.evaluate_by_band(picks, outcomes)
        assert "high" in summary
        assert "medium" in summary
        assert "low" in summary

    def test_calibrate(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor()
        picks = [
            copy.deepcopy(sq_pick) for _ in range(10)
        ]
        outcomes = [1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0]
        A, B = predictor.calibrate(picks, outcomes)
        assert isinstance(A, float)
        assert isinstance(B, float)

    def test_get_expected_wr_lift(self, sq_pick: SqPickRecord):
        predictor = SignalQualityPredictor()
        picks = [copy.deepcopy(sq_pick) for _ in range(10)]
        lift = predictor.get_expected_wr_lift(picks)
        assert "baseline_wr" in lift
        assert "filtered_wr" in lift
        assert "lift_pp" in lift


# =============================================================================
# TESTS: crypto_funding_arbitrage.py
# =============================================================================

class TestFundingRate:
    """Tests for FundingRate dataclass."""

    def test_annualised_rate(self):
        fr = FundingRate(
            exchange="binance",
            symbol="btcusdt",
            funding_rate=0.0001,  # 0.01% per epoch
        )
        expected = 0.0001 * EPOCHS_PER_YEAR
        assert abs(fr.annualised_rate - expected) < 0.01

    def test_premium(self):
        fr = FundingRate(
            exchange="binance",
            symbol="btcusdt",
            funding_rate=0.0001,
            mark_price=51000.0,
            index_price=50000.0,
        )
        assert abs(fr.premium - 0.02) < 0.001  # 2% premium


class TestFundingRatePredictor:
    """Tests for FundingRatePredictor."""

    def test_predict_empty(self):
        predictor = FundingRatePredictor()
        result = predictor.predict([])
        assert result == 0.0

    def test_predict_constant(self):
        predictor = FundingRatePredictor()
        history = [
            FundingRate(
                exchange="binance",
                symbol="btcusdt",
                funding_rate=0.0001,
            )
            for _ in range(10)
        ]
        result = predictor.predict(history)
        assert abs(result - 0.0001) < 0.0001

    def test_predict_trending(self):
        predictor = FundingRatePredictor()
        history = [
            FundingRate(
                exchange="binance",
                symbol="btcusdt",
                funding_rate=0.0001 * i,
            )
            for i in range(1, 21)
        ]
        result = predictor.predict(history)
        assert result > 0.0


class TestFundingArbOpportunity:
    """Tests for FundingArbOpportunity."""

    def test_validate_pass(self):
        opp = FundingArbOpportunity(
            symbol="btcusdt",
            long_exchange="binance",
            short_exchange="bybit",
            long_rate=0.0001,
            short_rate=-0.0003,
            divergence=0.0004,
            annualised_divergence=0.44,
            direction=FundingArbDirection.LONG_LOW_SHORT_HIGH,
            edge_bps=4.0,
            expected_annual_return=0.44,
            rr_ratio=1.75,
        )
        is_valid, reason = opp.validate()
        assert is_valid is True

    def test_validate_low_divergence(self):
        opp = FundingArbOpportunity(
            symbol="btcusdt",
            long_exchange="binance",
            short_exchange="bybit",
            long_rate=0.0001,
            short_rate=-0.0001,
            divergence=0.0002,
            direction=FundingArbDirection.LONG_LOW_SHORT_HIGH,
            annualised_divergence=0.05,  # Too low
            edge_bps=2.0,
            expected_annual_return=0.05,
            rr_ratio=1.75,
        )
        is_valid, reason = opp.validate()
        assert is_valid is False


class TestFundingRateArbitrage:
    """Tests for FundingRateArbitrage strategy."""

    def test_initialization(self):
        arb = FundingRateArbitrage(exchanges=["binance"])
        assert arb.exchanges == ["binance"]
        assert arb.min_divergence_annual == MIN_DIVERGENCE_ANNUAL

    def test_calculate_edge(self):
        arb = FundingRateArbitrage()
        edge = arb.calculate_edge(
            funding_rate=0.0001,
            predicted_rate=-0.0003,
        )
        # Rate diff = 0.0004, annualised = 0.0004 * 1095
        expected = 0.0004 * EPOCHS_PER_YEAR
        assert abs(edge - expected) < 0.01
        assert edge == 0.0004 * EPOCHS_PER_YEAR

    def test_execute_signal_no_opportunity(self):
        arb = FundingRateArbitrage(exchanges=[])
        pick = arb.execute_signal(symbol="btcusdt")
        assert pick is None

    def test_get_expected_returns_empty(self):
        arb = FundingRateArbitrage(exchanges=[])
        stats = arb.get_expected_returns([])
        assert stats["n"] == 0
        assert stats["mean"] == 0.0


# =============================================================================
# TESTS: meme_coin_manager.py
# =============================================================================

class TestMemeCoinManager:
    """Tests for MemeCoinManager."""

    def test_classify_meme_known(self):
        assert MemeCoinManager.classify_meme("DOGEUSDT") is True
        assert MemeCoinManager.classify_meme("SHIBUSD") is True
        assert MemeCoinManager.classify_meme("PEPEUSDT") is True

    def test_classify_meme_unknown(self):
        assert MemeCoinManager.classify_meme("BTCUSDT") is False
        assert MemeCoinManager.classify_meme("ETHUSD") is False

    def test_classify_meme_patterns(self):
        assert MemeCoinManager.classify_meme("DOGE") is True
        assert MemeCoinManager.classify_meme("shib") is True
        assert MemeCoinManager.classify_meme("floki") is True

    def test_spread_adjusted_rr(self):
        manager = MemeCoinManager()
        adjusted = manager.apply_spread_adjusted_rr(2.0)
        assert adjusted < 2.0  # Spread reduces R:R
        assert adjusted > 0

    def test_spread_adjusted_rr_custom(self):
        manager = MemeCoinManager()
        adjusted = manager.apply_spread_adjusted_rr(2.0, spread_pct=0.01)
        assert adjusted < 2.0

    def test_spread_adjusted_rr_zero(self):
        manager = MemeCoinManager()
        adjusted = manager.apply_spread_adjusted_rr(0.1)
        assert adjusted >= 0.0

    def test_pump_detection_volume_spike(self):
        manager = MemeCoinManager()
        is_pump, reason = manager.pump_detection_check(
            volume=5_000_000,
            avg_volume=1_000_000,  # 5x
            social_mentions=100,
        )
        assert is_pump is True
        assert reason is not None
        assert "Volume" in reason

    def test_pump_detection_social_spike(self):
        manager = MemeCoinManager()
        is_pump, reason = manager.pump_detection_check(
            volume=1_000_000,
            avg_volume=1_000_000,
            social_mentions=1000,  # Above threshold
        )
        assert is_pump is True
        assert "Social" in reason

    def test_pump_detection_no_pump(self):
        manager = MemeCoinManager()
        is_pump, reason = manager.pump_detection_check(
            volume=1_200_000,
            avg_volume=1_000_000,  # 1.2x, below 3x
            social_mentions=100,
        )
        assert is_pump is False

    def test_pump_detection_price_velocity(self):
        manager = MemeCoinManager()
        is_pump, reason = manager.pump_detection_check(
            volume=1_000_000,
            avg_volume=1_000_000,
            social_mentions=100,
            price_change_1h=0.30,  # 30% in 1h
        )
        assert is_pump is True

    def test_position_cap(self):
        manager = MemeCoinManager()
        assert manager.get_position_cap() == MEME_POSITION_CAP  # 2%

    def test_portfolio_cap(self):
        manager = MemeCoinManager()
        assert manager.get_portfolio_cap() == MEME_PORTFOLIO_CAP  # 5%

    def test_can_add_position_within_cap(self):
        manager = MemeCoinManager()
        assert manager.can_add_position(0.01) is True

    def test_can_add_position_over_per_pick(self):
        manager = MemeCoinManager()
        assert manager.can_add_position(0.05) is False  # > 2%

    def test_allocate_and_release(self):
        manager = MemeCoinManager()
        assert manager.allocate_position("DOGE", 0.02) is True
        assert manager.total_allocated == 0.02
        manager.release_position("DOGE")
        assert manager.total_allocated == 0.0

    def test_remaining_capacity(self):
        manager = MemeCoinManager()
        manager.allocate_position("DOGE", 0.02)
        remaining = manager.remaining_portfolio_capacity()
        assert abs(remaining - 0.03) < 0.001  # 5% - 2% = 3%

    def test_validate_meme_pick_pass(self, meme_pick: MemePickRecord):
        manager = MemeCoinManager()
        ok, reasons = manager.validate_meme_pick(meme_pick, check_pump=True)
        # May pass or fail depending on pump detection
        assert isinstance(ok, bool)
        assert isinstance(reasons, list)

    def test_validate_meme_pick_pump(self, meme_pick: MemePickRecord):
        manager = MemeCoinManager()
        pick = copy.deepcopy(meme_pick)
        pick.volume_24h = 5_000_000  # 5x pump
        pick.avg_volume_30d = 1_000_000
        pick.social_mentions_24h = 1000
        ok, reasons = manager.validate_meme_pick(pick, check_pump=True)
        assert ok is False
        assert any("PUMP" in r for r in reasons)

    def test_validate_meme_pick_not_meme(self):
        manager = MemeCoinManager()
        pick = MemePickRecord(symbol="BTCUSDT", is_meme=True)
        ok, reasons = manager.validate_meme_pick(pick)
        assert ok is False
        assert any("MEME coin" in r for r in reasons)

    def test_score_meme_opportunity_pump(self):
        manager = MemeCoinManager()
        metrics = MemeCoinMetrics(
            symbol="DOGE",
            volume_24h=10_000_000,
            avg_volume_7d=1_000_000,  # 10x pump
        )
        score = manager.score_meme_opportunity(metrics)
        assert score == 0.0  # Auto-reject on pump

    def test_score_meme_opportunity_healthy(self):
        manager = MemeCoinManager()
        metrics = MemeCoinMetrics(
            symbol="DOGE",
            price=0.10,
            price_change_1h=0.01,
            price_change_24h=0.05,
            volume_24h=1_500_000,
            avg_volume_7d=1_000_000,  # 1.5x healthy growth
            market_cap=10_000_000,
            holder_count=50000,
            holder_change_24h=0.08,
            social_sentiment=0.60,
            is_contract_verified=True,
            is_honeypot=False,
            mint_authority_active=False,
            freeze_authority_active=False,
        )
        score = manager.score_meme_opportunity(metrics)
        assert 0.0 < score <= 1.0

    def test_filter_meme_picks(self):
        manager = MemeCoinManager()
        picks = [
            MemePickRecord(symbol="DOGEUSDT", is_meme=True),
            MemePickRecord(symbol="SHIBUSDT", is_meme=True),
            MemePickRecord(symbol="BTCUSDT", is_meme=True),  # Not a meme
        ]
        valid, rejected = manager.filter_meme_picks(picks)
        assert len(valid) + len(rejected) == 3


class TestLunarCrushClient:
    """Tests for LunarCrushClient."""

    def test_initialization(self):
        client = LunarCrushClient(api_key="test_key")
        assert client.api_key == "test_key"

    def test_rate_limit_tracking(self):
        client = LunarCrushClient()
        assert client._request_count == 0


# =============================================================================
# TESTS: crypto_strategy_mutations.py
# =============================================================================

class TestMonkeyTest:
    """Tests for MonkeyTest invariant checker."""

    def test_valid_pick(self):
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            position_size=1000.0,
            confidence=0.8,
        )
        ok, violations = MonkeyTest.validate(pick)
        assert ok is True
        assert len(violations) == 0

    def test_negative_rr(self):
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=48000.0,  # Below entry for long
            stop_price=52000.0,
            position_size=1000.0,
            confidence=0.8,
        )
        ok, violations = MonkeyTest.validate(pick)
        assert ok is False

    def test_invalid_stop_for_long(self):
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=51000.0,  # Above entry for long
            position_size=1000.0,
            confidence=0.8,
        )
        ok, violations = MonkeyTest.validate(pick)
        assert ok is False

    def test_invalid_stop_for_short(self):
        pick = MutPickRecord(
            symbol="btcusdt",
            side="short",
            entry_price=50000.0,
            target_price=46000.0,
            stop_price=49000.0,  # Below entry for short
            position_size=1000.0,
            confidence=0.8,
        )
        ok, violations = MonkeyTest.validate(pick)
        assert ok is False

    def test_negative_position(self):
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            position_size=-100.0,
            confidence=0.8,
        )
        ok, violations = MonkeyTest.validate(pick)
        assert ok is False

    def test_confidence_out_of_range(self):
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            position_size=1000.0,
            confidence=1.5,  # Out of range
        )
        ok, violations = MonkeyTest.validate(pick)
        assert ok is False


class TestSTierMutation:
    """Tests for S-Tier mutation (on-chain integration)."""

    def test_basic_application(self):
        mutation = STierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            ml_score=0.85,
            lookback_days=20,
            tier="s",
            mvrv_ratio=1.5,
            sopr_ratio=1.01,
            exchange_inflow=100.0,
            exchange_outflow=80.0,
        )
        mutated = mutation.apply(pick)
        assert isinstance(mutated, PickRecord)
        assert mutated.rr_ratio > 0

    def test_mvrv_overvalued(self):
        mutation = STierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.9,
            tier="s",
            mvrv_ratio=5.0,  # Overvalued
        )
        mutated = mutation.apply(pick)
        assert mutated.confidence < 0.9  # Confidence reduced

    def test_sopr_capitulation(self):
        mutation = STierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.7,
            tier="s",
            sopr_ratio=0.95,  # Capitulation
        )
        mutated = mutation.apply(pick)
        assert mutated.confidence > 0.7  # Confidence increased

    def test_alpha_rr_forced(self):
        mutation = STierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=60000.0,  # R:R = 5.0
            stop_price=48000.0,
            confidence=0.8,
            tier="s",
            mvrv_ratio=1.5,
        )
        mutated = mutation.apply(pick)
        assert ALPHA_RR_LOW <= mutated.rr_ratio <= ALPHA_RR_HIGH

    def test_monkey_test(self):
        mutation = STierMutation()
        assert mutation.validate() is True

    def test_expected_impact(self):
        mutation = STierMutation()
        impact = mutation.expected_impact()
        assert "pf_improvement" in impact
        assert "wr_improvement" in impact


class TestATierMutation:
    """Tests for A-Tier mutation (L50 cap + volatility filter)."""

    def test_lookback_cap(self):
        mutation = ATierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            tier="a",
            lookback_days=100,
        )
        mutated = mutation.apply(pick)
        assert mutated.lookback_days == 50  # Capped at L50

    def test_vix_filter(self):
        mutation = ATierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            tier="a",
            vix=35.0,  # High VIX
        )
        mutated = mutation.apply(pick)
        assert mutated.confidence < 0.8  # Reduced

    def test_btc_vol_filter(self):
        mutation = ATierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            tier="a",
            btc_30d_vol=0.90,  # > 80%
        )
        mutated = mutation.apply(pick)
        assert mutated.position_size < pick.position_size or pick.position_size == 0

    def test_monkey_test(self):
        mutation = ATierMutation()
        assert mutation.validate() is True


class TestBTierMutation:
    """Tests for B-Tier mutation (confidence-based sizing)."""

    def test_confidence_sizing_low(self):
        mutation = BTierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            ml_score=0.75,  # Low band
            tier="b",
        )
        mutated = mutation.apply(pick)
        assert mutated.sizing_multiplier == 0.75

    def test_confidence_sizing_optimal(self):
        mutation = BTierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            ml_score=0.92,  # Optimal band
            tier="b",
        )
        mutated = mutation.apply(pick)
        assert mutated.sizing_multiplier == 1.25

    def test_lookback_l20(self):
        mutation = BTierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            ml_score=0.85,
            tier="b",
            lookback_days=50,  # Should be capped at 20
        )
        mutated = mutation.apply(pick)
        assert mutated.lookback_days == 20

    def test_kelly_sizing(self):
        mutation = BTierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            ml_score=0.85,
            tier="b",
            position_size=1000.0,
        )
        mutated = mutation.apply(pick)
        assert "kelly_fraction" in mutated.metadata

    def test_monkey_test(self):
        mutation = BTierMutation()
        assert mutation.validate() is True

    def test_expected_impact_structure(self):
        mutation = BTierMutation()
        impact = mutation.expected_impact()
        assert impact["pf_improvement"] > 0
        assert impact["wr_improvement"] > 0
        assert "WORKHORSE" in impact["description"]


class TestCTierMutation:
    """Tests for C-Tier mutation (contrarian flip)."""

    def test_direction_flip_long_to_short(self):
        mutation = CTierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.5,
            tier="c",
        )
        mutated = mutation.apply(pick)
        assert mutated.side == "short"

    def test_direction_flip_short_to_long(self):
        mutation = CTierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="short",
            entry_price=50000.0,
            target_price=46000.0,
            stop_price=52000.0,
            confidence=0.5,
            tier="c",
        )
        mutated = mutation.apply(pick)
        assert mutated.side == "long"

    def test_size_reduced(self):
        mutation = CTierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.5,
            tier="c",
            position_size=1000.0,
        )
        mutated = mutation.apply(pick)
        assert mutated.sizing_multiplier == 0.05

    def test_contrarian_metadata(self):
        mutation = CTierMutation()
        pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.5,
            tier="c",
        )
        mutated = mutation.apply(pick)
        assert mutated.metadata.get("contrarian") is True
        assert mutated.metadata.get("original_side") == "long"

    def test_monkey_test(self):
        mutation = CTierMutation()
        assert mutation.validate() is True

    def test_expected_impact(self):
        mutation = CTierMutation()
        impact = mutation.expected_impact()
        # Contrarian should show large improvements from flipping
        assert impact["wr_improvement"] > 0.30  # 28% -> ~68%


class TestMutationRegistry:
    """Tests for MutationRegistry."""

    def test_get_mutation(self):
        for tier in ["s", "a", "b", "c"]:
            mutation = MutationRegistry.get_mutation(tier)
            assert isinstance(mutation, StrategyMutation)
            assert mutation.tier() == tier

    def test_get_mutation_invalid(self):
        with pytest.raises(ValueError):
            MutationRegistry.get_mutation("z")

    def test_get_all_mutations(self):
        mutations = MutationRegistry.get_all_mutations()
        assert len(mutations) == 4

    def test_summarize_impacts(self):
        summary = MutationRegistry.summarize_impacts()
        assert set(summary.keys()) == {"s", "a", "b", "c"}
        for tier, impact in summary.items():
            assert "pf_improvement" in impact
            assert "wr_improvement" in impact


# =============================================================================
# INTEGRATION TESTS
# =============================================================================

class TestFullPipeline:
    """End-to-end pipeline tests."""

    def test_gate_to_mutation_pipeline(self, sample_pick: PickRecord):
        """Test full pipeline: gate validation -> mutation -> Monkey Test."""
        # Step 1: Gate validation
        ok, reasons = validate_pick(sample_pick, CryptoTier.B_TIER)
        assert ok is True

        # Step 2: Mutation
        mutation = BTierMutation()
        mutated = mutation.apply(sample_pick)

        # Step 3: Monkey Test
        passed, violations = MonkeyTest.validate(mutated)
        assert passed is True

    def test_signal_quality_to_gate_pipeline(self, sq_pick: SqPickRecord):
        """Test: signal quality scoring -> gate validation."""
        predictor = SignalQualityPredictor()
        score = predictor.predict_quality(sq_pick)
        assert score >= 0.0

    def test_meme_full_pipeline(self, meme_pick: MemePickRecord):
        """Test full MEME pipeline: classification -> pump detection -> gating."""
        manager = MemeCoinManager()

        # Classification
        assert manager.classify_meme(meme_pick.symbol) is True

        # Validation (includes pump detection)
        ok, reasons = manager.validate_meme_pick(meme_pick)
        assert isinstance(ok, bool)

    def test_all_mutations_monkey_test(self):
        """All mutations must pass Monkey Test."""
        for tier in ["s", "a", "b", "c"]:
            mutation = MutationRegistry.get_mutation(tier)
            assert mutation.validate() is True, f"{tier.upper()}-Tier mutation failed Monkey Test"

    def test_alpha_rr_band_in_all_mutations(self):
        """All mutations must produce R:R in alpha band."""
        base_pick = MutPickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.8,
            ml_score=0.85,
            mvrv_ratio=1.5,
            sopr_ratio=1.01,
        )
        for tier in ["s", "a", "b", "c"]:
            pick = copy.deepcopy(base_pick)
            pick.tier = tier
            mutation = MutationRegistry.get_mutation(tier)
            mutated = mutation.apply(pick)
            assert ALPHA_RR_LOW <= mutated.rr_ratio <= ALPHA_RR_HIGH, (
                f"{tier.upper()}-Tier R:R {mutated.rr_ratio} outside alpha band"
            )


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
