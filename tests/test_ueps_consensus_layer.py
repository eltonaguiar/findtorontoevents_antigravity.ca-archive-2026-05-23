from __future__ import annotations

from alpha_engine.ueps_consensus_layer import (
    apply_consensus_penalty,
    compute_consensus_multiplier,
    estimate_supporting_system_count,
)


def test_estimate_supporting_system_count_defaults_to_one():
    assert estimate_supporting_system_count({"symbol": "AAPL"}) == 1


def test_estimate_supporting_system_count_from_source_systems():
    pick = {"source_systems": ["alpha_engine", "alpha_engine", "prediction_market"]}
    assert estimate_supporting_system_count(pick) == 2


def test_consensus_multiplier_has_6plus_penalty():
    assert compute_consensus_multiplier(5) == 1.0
    assert compute_consensus_multiplier(6) < 1.0
    assert compute_consensus_multiplier(9) <= compute_consensus_multiplier(6)


def test_apply_consensus_penalty_updates_score_and_metadata():
    pick = {"score": 0.8, "consensus_count": 7}
    out = apply_consensus_penalty(pick)
    assert out["score"] < 0.8
    assert out["score_raw_pre_consensus"] == 0.8
    assert out["extra"]["consensus_supporting_systems"] == 7
    assert out["extra"]["consensus_penalized"] is True
