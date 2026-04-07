"""Tests for regime_direction_gate + symbol danger LONG list."""

import json

from alpha_engine import regime_direction_gate as rdg


def test_long_danger_blocks_long_only(tmp_path, monkeypatch):
    cfg = {"version": 1, "enabled": True, "symbols": ["DYDXUSDT"]}
    p = tmp_path / "symbol_danger_long.json"
    p.write_text(json.dumps(cfg), encoding="utf-8")
    monkeypatch.setattr(rdg, "_LONG_DANGER", p)
    rdg.clear_caches_for_tests()
    assert rdg.long_danger_symbol_block("DYDXUSDT", "LONG") == "symbol_danger_long"
    assert rdg.long_danger_symbol_block("DYDXUSDT", "SHORT") is None
    assert rdg.long_danger_symbol_block("BTCUSDT", "LONG") is None


def test_midcap_gate_disabled_by_default():
    pick = {"strategy": "st_fear_greed_contrarian"}
    assert (
        rdg.midcap_long_blocked_in_weak_regime(
            pick, "FETUSDT", "LONG", "bear", proven_winners={}, strat_symbol_affinity={}
        )
        is None
    )


def test_midcap_gate_when_enabled(tmp_path, monkeypatch):
    gate = {
        "enabled": True,
        "weak_regime_substrings": ["bear"],
        "major_symbols": ["BTCUSDT"],
        "block_midcap_long_in_weak_regime": True,
        "exempt_if_strategy_symbol_affinity_positive": True,
        "exempt_if_strategy_in_proven_winners": True,
    }
    gp = tmp_path / "regime_direction_gates.json"
    gp.write_text(json.dumps(gate), encoding="utf-8")
    monkeypatch.setattr(rdg, "_CFG", gp)
    rdg.clear_caches_for_tests()

    pick = {"strategy": "random_strat"}
    assert (
        rdg.midcap_long_blocked_in_weak_regime(
            pick, "FETUSDT", "LONG", "bear", proven_winners=set(), strat_symbol_affinity={}
        )
        == "regime_midcap_long_weak"
    )

    pick2 = {"strategy": "x"}
    aff = {"x": {"FETUSDT": 5}}
    assert (
        rdg.midcap_long_blocked_in_weak_regime(
            pick2, "FETUSDT", "LONG", "bear", proven_winners=set(), strat_symbol_affinity=aff
        )
        is None
    )


def test_kelly_mercury2():
    from mercury2.risk_engine import kelly_position_fraction

    k = kelly_position_fraction(0.55, 2.0, 1.5, half_kelly=True, max_fraction=0.5)
    assert 0 < k <= 0.5


def test_cross_book_mult():
    from mercury2.risk_engine import _cross_book_size_multiplier

    assert _cross_book_size_multiplier(1) == 1.0
    assert abs(_cross_book_size_multiplier(3) - (1.0 / 3.0)) < 1e-9
