import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from audit_trail.display_tiering import classify_display_tier  # noqa: E402
from audit_trail.quality_gates import calculate_smart_score  # noqa: E402


def _base_pick(**overrides):
    pick = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "entry_price": 100.0,
        "take_profit": 115.0,
        "stop_loss": 95.0,
        "score": 70,
        "strategy": "non_copy_strategy",
        "asset_class": "CRYPTO",
        "confidence": 0.65,
        "trust_tier": "WATCH",
        "trust_score": 5,
        "trade_timeframe": "SWING",
        "strat_fwd_wr": 0.50,
        "strat_fwd_trades": 5,
    }
    pick.update(overrides)
    return pick


def test_smart_score_normalizes_percent_confidence():
    unit = calculate_smart_score(_base_pick(confidence=0.85))
    pct = calculate_smart_score(_base_pick(confidence=85))
    assert unit == pct


def test_proven_without_edge_does_not_get_free_trust_boost():
    weak_watch = calculate_smart_score(
        _base_pick(trust_tier="WATCH", trust_score=5, strat_fwd_wr=0.0, strat_fwd_trades=0)
    )
    weak_proven = calculate_smart_score(
        _base_pick(trust_tier="PROVEN", trust_score=5, strat_fwd_wr=0.0, strat_fwd_trades=0)
    )
    assert weak_proven == weak_watch


def test_proven_with_real_edge_still_gets_confirmation_bonus():
    proven = calculate_smart_score(
        _base_pick(trust_tier="PROVEN", trust_score=7, strat_fwd_wr=0.65, strat_fwd_trades=20)
    )
    watch = calculate_smart_score(
        _base_pick(trust_tier="WATCH", trust_score=5, strat_fwd_wr=0.65, strat_fwd_trades=20)
    )
    assert proven > watch


def test_display_tier_requires_forward_edge_not_raw_proven():
    tier = classify_display_tier(
        _base_pick(trust_tier="PROVEN", score=72, strat_fwd_wr=0.0, strat_fwd_trades=0),
        strong=False,
    )
    assert tier == "STANDARD"


def test_display_tier_promotes_non_proven_pick_with_real_edge():
    tier = classify_display_tier(
        _base_pick(trust_tier="DEVELOPING", score=60, strat_fwd_wr=0.55, strat_fwd_trades=12),
        strong=False,
    )
    assert tier == "PREMIUM"


def test_negative_display_tier_cannot_be_premium():
    tier = classify_display_tier(
        _base_pick(trust_tier="PROBATION", score=60, strat_fwd_wr=0.55, strat_fwd_trades=12),
        strong=True,
    )
    assert tier == "STANDARD"
