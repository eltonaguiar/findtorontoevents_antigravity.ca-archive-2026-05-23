"""Tests for B17 HC after-cost shadow gate (tools/dashboard_hc_rules + tools/hc_gates_python)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

from tools.dashboard_hc_rules import (
    passes_hc_after_cost,
    filter_hc_after_cost,
    passes_high_conviction_pick,
)
import tools.hc_gates_python as _hcg


# ── Fixtures ──────────────────────────────────────────────────────────────

def _pick(strategy="st_fear_greed_contrarian", asset_class="CRYPTO",
          after_cost=0.562, wilson_lb=68.9, is_ac=True, **extra):
    """Build a minimal pick dict with B17 fields pre-stamped."""
    return {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "strategy": strategy,
        "asset_class": asset_class,
        "after_cost_net_per_trade": after_cost,
        "wilson_lb_wr": wilson_lb,
        "is_ac_survivor": is_ac,
        "score": 72,
        "trust_score": 7,
        "strat_fwd_wr": 68.0,
        "strat_fwd_trades": 50,
        **extra,
    }


def _pick_no_data(**extra):
    """Pick with no B17 fields (artifact missing or strategy not in artifact)."""
    return {
        "symbol": "XRPUSDT",
        "direction": "LONG",
        "strategy": "unknown_strategy",
        "asset_class": "CRYPTO",
        "after_cost_net_per_trade": None,
        "wilson_lb_wr": None,
        "is_ac_survivor": None,
        **extra,
    }


# ── Flag-OFF behavior (default) ────────────────────────────────────────────

class TestFlagOff:
    """When HC_AFTER_COST_GATE_ENABLED is not set, passes_hc_after_cost falls back
    to the original passes_high_conviction_pick gate and must NOT change behavior."""

    def test_flag_off_delegates_to_original_gate(self):
        pick = _pick()
        with mock.patch.dict(os.environ, {}, clear=True):
            # Reload module flag state
            import importlib
            import tools.dashboard_hc_rules as _rules
            orig_flag = _rules._HC_AFTER_COST_ENABLED
            _rules._HC_AFTER_COST_ENABLED = False
            try:
                result_after_cost = passes_hc_after_cost(pick)
                result_original = passes_high_conviction_pick(pick)
                assert result_after_cost == result_original, (
                    "With flag OFF, passes_hc_after_cost must equal passes_high_conviction_pick"
                )
            finally:
                _rules._HC_AFTER_COST_ENABLED = orig_flag

    def test_flag_off_none_pick(self):
        import tools.dashboard_hc_rules as _rules
        orig_flag = _rules._HC_AFTER_COST_ENABLED
        _rules._HC_AFTER_COST_ENABLED = False
        try:
            assert passes_hc_after_cost(None) == passes_high_conviction_pick(None)
        finally:
            _rules._HC_AFTER_COST_ENABLED = orig_flag


# ── Flag-ON behavior ───────────────────────────────────────────────────────

class TestFlagOn:
    """When HC_AFTER_COST_GATE_ENABLED=1, gate uses after_cost_net_per_trade + wilson_lb."""

    def _on(self):
        import tools.dashboard_hc_rules as _rules
        return mock.patch.object(_rules, '_HC_AFTER_COST_ENABLED', True)

    def test_survivor_passes(self):
        """A pick from a proven survivor (after-cost>0, wilson_lb>=50) passes."""
        pick = _pick(after_cost=0.562, wilson_lb=68.9)
        with self._on():
            assert passes_hc_after_cost(pick) is True

    def test_negative_after_cost_fails(self):
        """A pick with negative after-cost mean PnL fails regardless of wilson lb."""
        pick = _pick(after_cost=-0.10, wilson_lb=70.0)
        with self._on():
            assert passes_hc_after_cost(pick) is False

    def test_low_wilson_lb_fails(self):
        """A pick with after-cost>0 but wilson lb < 50% fails."""
        pick = _pick(after_cost=0.30, wilson_lb=45.0)
        with self._on():
            assert passes_hc_after_cost(pick) is False

    def test_zero_after_cost_fails(self):
        """A pick with exactly 0 after-cost net fails (must be strictly positive)."""
        pick = _pick(after_cost=0.0, wilson_lb=60.0)
        with self._on():
            assert passes_hc_after_cost(pick) is False

    def test_none_fields_fallback_to_original(self):
        """When fields are None (no artifact), gate falls back to original HC gate."""
        pick = _pick_no_data()
        with self._on():
            result = passes_hc_after_cost(pick)
            expected = passes_high_conviction_pick(pick)
            assert result == expected

    def test_none_pick_returns_false(self):
        with self._on():
            import tools.dashboard_hc_rules as _rules
            with mock.patch.object(_rules, '_HC_AFTER_COST_ENABLED', True):
                assert passes_hc_after_cost(None) is False

    def test_bond_lower_wilson_floor(self):
        """BOND class uses a lower Wilson lb floor (40%) per _WILSON_LB_FLOOR."""
        pick = _pick(asset_class="BOND", after_cost=0.20, wilson_lb=45.0)
        with self._on():
            assert passes_hc_after_cost(pick) is True, "BOND floor is 40%, so 45% should pass"

    def test_bond_below_floor_fails(self):
        pick = _pick(asset_class="BOND", after_cost=0.20, wilson_lb=35.0)
        with self._on():
            assert passes_hc_after_cost(pick) is False


# ── filter_hc_after_cost ──────────────────────────────────────────────────

class TestFilterHcAfterCost:
    def test_filters_to_survivors(self):
        import tools.dashboard_hc_rules as _rules
        survivor = _pick(after_cost=0.5, wilson_lb=60.0)
        loser = _pick(after_cost=-0.1, wilson_lb=70.0, symbol="ETHUSDT")
        with mock.patch.object(_rules, '_HC_AFTER_COST_ENABLED', True):
            result = filter_hc_after_cost([survivor, loser])
        assert len(result) == 1
        assert result[0]["symbol"] == "BTCUSDT"

    def test_empty_list(self):
        assert filter_hc_after_cost([]) == []


# ── hc_gates_python parity ────────────────────────────────────────────────

class TestHcGatesPythonParity:
    """hc_gates_python.passes_hc_after_cost must behave identically to dashboard_hc_rules."""

    def _on_hcg(self):
        return mock.patch.object(_hcg, '_HC_AFTER_COST_ENABLED', True)

    def test_survivor_passes(self):
        pick = _pick(after_cost=0.562, wilson_lb=68.9)
        with self._on_hcg():
            assert _hcg.passes_hc_after_cost(pick) is True

    def test_negative_after_cost_fails(self):
        pick = _pick(after_cost=-0.1, wilson_lb=60.0)
        with self._on_hcg():
            assert _hcg.passes_hc_after_cost(pick) is False

    def test_none_fields_fallback(self):
        pick = _pick_no_data()
        with self._on_hcg():
            assert _hcg.passes_hc_after_cost(pick) == _hcg.passes_high_conviction_pick(pick)


# ── dashboard_generator stamp_after_cost_fields ───────────────────────────

class TestStampAfterCostFields:
    """stamp_after_cost_fields in dashboard_generator stamps per-pick fields from artifact."""

    def _make_artifact(self, strategies: list[dict]) -> dict:
        return {
            "generated_at": "2026-05-01T00:00:00Z",
            "date": "2026-05-01",
            "version": "1.0",
            "strategies": strategies,
            "survivors": [],
            "summary": {},
            "caveat": "test",
            "wiring_status": "test",
        }

    def test_stamps_known_strategy(self, tmp_path, monkeypatch):
        import audit_trail.dashboard_generator as dg
        # Reset module cache
        monkeypatch.setattr(dg, '_FEA_LOOKUP', None)
        # Write a fake artifact
        artifact = self._make_artifact([{
            "strategy": "st_fear_greed_contrarian",
            "after_cost_mean_pnl_pct": 0.562,
            "wilson_lb_wr_pct": 68.9,
            "both_survive": True,
        }])
        artifact_path = tmp_path / "forward_edge_audit_2026-05-01.json"
        artifact_path.write_text(json.dumps(artifact))
        # Point ROOT to tmp_path parent
        monkeypatch.setattr(dg, 'ROOT', tmp_path.parent)
        # Create reports/ dir
        (tmp_path.parent / "reports").mkdir(exist_ok=True)
        import shutil
        shutil.copy(artifact_path, tmp_path.parent / "reports" / "forward_edge_audit_2026-05-01.json")
        monkeypatch.setattr(dg, '_FEA_LOOKUP', None)
        pick = {"strategy": "st_fear_greed_contrarian", "symbol": "BTCUSDT"}
        dg.stamp_after_cost_fields(pick)
        assert pick["after_cost_net_per_trade"] == pytest.approx(0.562)
        assert pick["wilson_lb_wr"] == pytest.approx(68.9)
        assert pick["is_ac_survivor"] is True

    def test_unknown_strategy_gets_none(self, tmp_path, monkeypatch):
        import audit_trail.dashboard_generator as dg
        monkeypatch.setattr(dg, '_FEA_LOOKUP', None)
        artifact = self._make_artifact([])
        artifact_path = tmp_path / "forward_edge_audit_2026-05-01.json"
        artifact_path.write_text(json.dumps(artifact))
        (tmp_path.parent / "reports").mkdir(exist_ok=True)
        import shutil
        shutil.copy(artifact_path, tmp_path.parent / "reports" / "forward_edge_audit_2026-05-01.json")
        monkeypatch.setattr(dg, '_FEA_LOOKUP', None)
        monkeypatch.setattr(dg, 'ROOT', tmp_path.parent)
        pick = {"strategy": "no_such_strategy", "symbol": "XRPUSDT"}
        dg.stamp_after_cost_fields(pick)
        assert pick["after_cost_net_per_trade"] is None
        assert pick["wilson_lb_wr"] is None
        assert pick["is_ac_survivor"] is None

    def test_no_artifact_graceful(self, tmp_path, monkeypatch):
        import audit_trail.dashboard_generator as dg
        monkeypatch.setattr(dg, '_FEA_LOOKUP', None)
        # reports/ dir with no artifact files
        (tmp_path / "reports").mkdir()
        monkeypatch.setattr(dg, 'ROOT', tmp_path)
        pick = {"strategy": "anything"}
        dg.stamp_after_cost_fields(pick)
        assert pick.get("after_cost_net_per_trade") is None
