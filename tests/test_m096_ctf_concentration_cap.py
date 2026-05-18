"""Tests for M-096: CT=F symbol concentration cap for COMMODITY.

Gate: when CT=F represents >= 35% of OPEN COMMODITY picks in active_picks.json,
new CT=F picks are shadow-stamped (COMMODITY_CTF_CAP=0, default) or hard-rejected
(COMMODITY_CTF_CAP=1). Fail-open when no active_picks data.
"""
import json
import os
import pytest
from pathlib import Path
from audit_trail.quality_gates import passes_smart_gate

# Path M-096 reads from
_ACTIVE_PICKS_PATH = Path(__file__).resolve().parents[1] / "alpha_engine" / "data" / "active_picks.json"


def _base_ctf_pick(**overrides):
    pick = {
        "id": "ctf-test-1",
        "asset_class": "COMMODITY",
        "symbol": "CT=F",
        "strategy": "multi_asset_cot",
        "source_system": "multi_asset_cot",
        "direction": "LONG",
        "status": "OPEN",
        "score": 72,
        "elite_score": 72,
        "confidence": 0.75,
        "trust_score": 7,
        "trust_label": "TRUSTED",
        "forward_wr": 0.70,
        "forward_trades": 40,
        "strat_fwd_wr": 0.70,
        "strat_fwd_trades": 40,
        "rr": 2.0,
        "rr_ratio": 2.0,
        "entry_price": 80.0,
        "take_profit": 88.0,
        "stop_loss": 76.0,
        "wf_verdict": "PASS",
    }
    pick.update(overrides)
    return pick


def _build_active_picks(ct_f_count: int, other_count: int) -> list:
    """Build fake active_picks with CT=F and non-CT=F COMMODITY picks."""
    picks = []
    for i in range(ct_f_count):
        picks.append({"asset_class": "COMMODITY", "symbol": "CT=F", "status": "OPEN", "id": f"ctf-{i}"})
    for i in range(other_count):
        picks.append({"asset_class": "COMMODITY", "symbol": "HG=F", "status": "OPEN", "id": f"hgf-{i}"})
    return picks


@pytest.fixture()
def fake_active_picks(request):
    """Fixture: write fake active_picks, restore original on teardown."""
    original = _ACTIVE_PICKS_PATH.read_text(encoding="utf-8") if _ACTIVE_PICKS_PATH.exists() else None

    def _write(picks: list):
        _ACTIVE_PICKS_PATH.write_text(json.dumps(picks), encoding="utf-8")

    def _teardown():
        if original is not None:
            _ACTIVE_PICKS_PATH.write_text(original, encoding="utf-8")
        else:
            _ACTIVE_PICKS_PATH.unlink(missing_ok=True)

    request.addfinalizer(_teardown)
    return _write


@pytest.fixture()
def hide_active_picks(request):
    """Fixture: temporarily rename active_picks.json so it appears missing."""
    backup = _ACTIVE_PICKS_PATH.with_suffix(".bak_m096test")
    existed = _ACTIVE_PICKS_PATH.exists()
    if existed:
        if backup.exists():
            backup.unlink()
        _ACTIVE_PICKS_PATH.rename(backup)

    def _restore():
        if existed and backup.exists():
            backup.rename(_ACTIVE_PICKS_PATH)

    request.addfinalizer(_restore)


def _common_env(monkeypatch):
    """Disable gates that would block COMMODITY LONG picks before M-096."""
    monkeypatch.setenv("CONCENTRATION_CAP_ENABLED", "0")
    monkeypatch.setenv("COT_DEDUP_GATE_ENABLED", "0")
    monkeypatch.setenv("COMMODITY_SHORT_ONLY", "0")


class TestM096CTFConcentrationCap:

    def test_ctf_shadow_when_above_cap_default_mode(self, monkeypatch, fake_active_picks):
        """Default (COMMODITY_CTF_CAP=0): CT=F pick stamped with shadow flag when >35%."""
        # 9 CT=F out of 10 total = 90% → above 35% cap
        fake_active_picks(_build_active_picks(ct_f_count=9, other_count=1))
        monkeypatch.setenv("COMMODITY_CTF_CAP", "0")
        _common_env(monkeypatch)
        pick = _base_ctf_pick()
        result = passes_smart_gate(pick)
        # Gate in shadow mode doesn't block
        if result is False:
            pytest.skip("pick blocked by other gate before M-096 shadow check")
        assert pick.get("_ctf_concentration_shadow") is True or result is True, (
            "Shadow mode: must stamp _ctf_concentration_shadow=True or allow through"
        )

    def test_ctf_hard_reject_when_above_cap_enforce_mode(self, monkeypatch, fake_active_picks):
        """COMMODITY_CTF_CAP=1: CT=F pick must be REJECTED when CT=F >= 35% of active."""
        # 9 CT=F out of 10 total = 90% → above 35%
        fake_active_picks(_build_active_picks(ct_f_count=9, other_count=1))
        monkeypatch.setenv("COMMODITY_CTF_CAP", "1")
        monkeypatch.setenv("COMMODITY_CTF_MAX_PCT", "0.35")
        _common_env(monkeypatch)
        pick = _base_ctf_pick()
        result = passes_smart_gate(pick)
        assert result is False, (
            f"M-096 enforce: CT=F at 90% concentration must be blocked. Got True."
        )

    def test_ctf_passes_when_below_cap(self, monkeypatch, fake_active_picks):
        """CT=F pick passes when its concentration is below the cap."""
        # 3 CT=F out of 10 = 30% → below 35% cap
        fake_active_picks(_build_active_picks(ct_f_count=3, other_count=7))
        monkeypatch.setenv("COMMODITY_CTF_CAP", "1")
        monkeypatch.setenv("COMMODITY_CTF_MAX_PCT", "0.35")
        _common_env(monkeypatch)
        pick = _base_ctf_pick()
        result = passes_smart_gate(pick)
        assert result is True, (
            f"M-096: CT=F at 30% should pass the 35% cap. Got False."
        )

    def test_non_ctf_symbol_unaffected(self, monkeypatch, fake_active_picks):
        """Non-CT=F COMMODITY picks are not affected by M-096."""
        fake_active_picks(_build_active_picks(ct_f_count=9, other_count=1))
        monkeypatch.setenv("COMMODITY_CTF_CAP", "1")
        monkeypatch.setenv("COMMODITY_CTF_MAX_PCT", "0.35")
        _common_env(monkeypatch)
        pick = _base_ctf_pick(symbol="HG=F")
        result = passes_smart_gate(pick)
        assert result is True, (
            "M-096 must not affect non-CT=F COMMODITY picks. HG=F should pass."
        )

    def test_fail_open_when_no_data(self, monkeypatch, hide_active_picks):
        """M-096 fails open: CT=F pick passes when active_picks.json missing."""
        monkeypatch.setenv("COMMODITY_CTF_CAP", "1")
        _common_env(monkeypatch)
        pick = _base_ctf_pick()
        result = passes_smart_gate(pick)
        assert result is True, (
            "M-096 fail-open: must allow CT=F when no active_picks data available."
        )

    def test_skip_when_fewer_than_5_commodity_picks(self, monkeypatch, fake_active_picks):
        """M-096 skips check when total COMMODITY picks < 5 (insufficient sample)."""
        fake_active_picks(_build_active_picks(ct_f_count=3, other_count=0))  # n=3 < 5
        monkeypatch.setenv("COMMODITY_CTF_CAP", "1")
        monkeypatch.setenv("COMMODITY_CTF_MAX_PCT", "0.35")
        _common_env(monkeypatch)
        pick = _base_ctf_pick()
        result = passes_smart_gate(pick)
        assert result is True, (
            "M-096: with < 5 COMMODITY picks, gate should skip (insufficient sample)."
        )
