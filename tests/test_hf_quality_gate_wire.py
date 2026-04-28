"""Wire-up tests for the opt-in HF Quality Gate companion in passes_smart_gate.

PR: feat/wire-hf-quality-gate-2026-04-28
Wire site: audit_trail/quality_gates.py::passes_smart_gate (after high_conviction_gate_passed)
"""
from datetime import datetime, timezone

from audit_trail.quality_gates import passes_smart_gate


def _pick(**overrides):
    p = {
        "id": "p", "symbol": "BTCUSDT", "asset_class": "CRYPTO",
        "source_system": "pm_whale_signals", "strategy": "pm_whale_test",
        "status": "OPEN", "direction": "LONG",
        "entry_price": 100.0, "take_profit": 110.0, "stop_loss": 95.0,
        "score": 65, "trust_score": 6, "trust_label": "MODERATE",
        "confidence": 0.88, "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_tier": "PROVEN",
    }
    p.update(overrides)
    return p


def test_hf_off_baseline_unchanged(monkeypatch):
    monkeypatch.delenv("HF_QUALITY_GATE_ENABLED", raising=False)
    p = _pick()
    assert passes_smart_gate(p) is True
    # Default-OFF must not even consult the HF module:
    assert "_hf_quality_gate_pass" not in p


def test_hf_off_passes_pick_hf_would_reject(monkeypatch):
    """Smart-gate-passing pick in CRYPTO dead-band [0.60,0.70) must still pass when HF is off.

    score=80 keeps the pick above the floor after the post-#475 penalty stack
    (conf_below_avg + long_deadzone_combo on confidence=0.65 trims ~15 pts).
    """
    monkeypatch.delenv("HF_QUALITY_GATE_ENABLED", raising=False)
    assert passes_smart_gate(_pick(confidence=0.65, score=80)) is True


def test_hf_on_baseline_pick_passes(monkeypatch):
    monkeypatch.setenv("HF_QUALITY_GATE_ENABLED", "1")
    p = _pick()
    assert passes_smart_gate(p) is True
    assert p.get("_hf_quality_gate_pass") is True


def test_hf_on_tightens_dead_band(monkeypatch):
    monkeypatch.setenv("HF_QUALITY_GATE_ENABLED", "1")
    p = _pick(confidence=0.65, score=80)
    assert passes_smart_gate(p) is False
    assert "dead band" in p.get("_hf_quality_gate_reason", "")


def test_hf_on_rejects_banned_symbol(monkeypatch):
    monkeypatch.setenv("HF_QUALITY_GATE_ENABLED", "1")
    p = _pick(symbol="DOGEUSDT")
    assert passes_smart_gate(p) is False
    assert "DOGEUSDT" in p.get("_hf_quality_gate_reason", "")


def test_hf_module_exception_soft_fails(monkeypatch):
    """If the HF module raises, smart-gate falls through to its pre-HF verdict."""
    monkeypatch.setenv("HF_QUALITY_GATE_ENABLED", "1")
    import alpha_engine.hedge_fund_quality_gate as hfq

    def _boom(_p):
        raise RuntimeError("simulated HF module failure")
    monkeypatch.setattr(hfq, "passes_hedge_fund_gate", _boom)
    assert passes_smart_gate(_pick()) is True
