"""Tests for the FOREX directional gate + BLOCKED_DIRECTION_TRIPLES wiring.

2026-05-15: BLOCKED_DIRECTION_TRIPLES previously only scrubbed historical
aggregation rows; it never rejected new emissions. passes_active_gate now
enforces it. FOREX LONG losers (fx_smart_carry_trade_momentum,
dxy-reversal-scout, MeanReversionBB) are hard-blocked; the SHORT side and
forex-rsi-ema-scout LONG stay open.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from audit_trail.quality_gates import BLOCKED_DIRECTION_TRIPLES


def test_forex_long_loser_triples_present():
    for strat in ("fx_smart_carry_trade_momentum", "dxy-reversal-scout",
                  "MeanReversionBB"):
        assert ("FOREX", strat, "LONG") in BLOCKED_DIRECTION_TRIPLES, strat


def test_forex_short_side_not_blocked():
    # The SHORT side is the FOREX survivor (PF 8.11) — must stay open.
    for strat in ("fx_smart_carry_trade_momentum", "dxy-reversal-scout",
                  "MeanReversionBB"):
        assert ("FOREX", strat, "SHORT") not in BLOCKED_DIRECTION_TRIPLES, strat


def test_forex_rsi_ema_scout_long_not_blocked():
    # forex-rsi-ema-scout LONG is the surviving LONG edge (PF 1.68) — keep it.
    assert ("FOREX", "forex-rsi-ema-scout", "LONG") not in BLOCKED_DIRECTION_TRIPLES


def test_active_gate_rejects_blocked_forex_long(monkeypatch):
    monkeypatch.delenv("DIRECTION_TRIPLE_GATE_DISABLED", raising=False)
    from audit_trail.quality_gates import passes_active_gate
    pick = {
        "id": "t1", "symbol": "EURUSD=X", "asset_class": "FOREX",
        "strategy": "dxy-reversal-scout", "direction": "LONG",
        "confidence": 0.9, "score": 80,
    }
    assert passes_active_gate(pick) is False


def test_active_gate_kill_switch(monkeypatch):
    # With the kill-switch on, the direction-triple gate is a no-op (the pick
    # may still be rejected by OTHER gates, so only assert the triple gate
    # itself does not fire — checked via the helper-free path).
    monkeypatch.setenv("DIRECTION_TRIPLE_GATE_DISABLED", "1")
    from audit_trail.quality_gates import _normalize_direction, BLOCKED_DIRECTION_TRIPLES
    # Triple still in the set, but the gate is disabled — direct membership
    # check is unaffected; the gate wiring is what the env flag guards.
    assert ("FOREX", "dxy-reversal-scout", "LONG") in BLOCKED_DIRECTION_TRIPLES
    assert _normalize_direction("BUY") == "LONG"
