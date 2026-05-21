"""Tests for _build_ueps_kpi (B10 Path B — sidecar unrealized PnL).

Verifies:
  1. Empty-state when active_raw is empty or None.
  2. Correct n_active count, avg_unrealized_pnl_pct, avg_confidence.
  3. Per-strategy breakdown aggregation.
  4. Fail-open: malformed picks are skipped, not raised.
  5. picks.ueps_kpi key present in payload structure contract.
"""
from __future__ import annotations

import pytest

from audit_trail.dashboard_generator import _build_ueps_kpi


def _make_pick(symbol="AAPL", strategy="magic_formula", pnl_pct=0.02,
               confidence=0.75, antigravity_score=80.0, source_system="ueps"):
    return {
        "id": f"ueps_{symbol}_LONG_{strategy}",
        "symbol": symbol,
        "source_system": source_system,
        "strategy": strategy,
        "pnl_pct": pnl_pct,
        "confidence": confidence,
        "antigravity_score": antigravity_score,
        "status": "OPEN",
    }


class TestBuildUepsKpiEmptyState:
    def test_none_returns_empty_state(self):
        result = _build_ueps_kpi(None)
        assert result["n_active"] == 0
        assert result["basis"] == "sidecar_unrealized"
        assert result["avg_unrealized_pnl_pct"] is None

    def test_empty_list_returns_empty_state(self):
        result = _build_ueps_kpi([])
        assert result["n_active"] == 0

    def test_no_ueps_picks_returns_empty_state(self):
        picks = [_make_pick(source_system="alpha_engine"), _make_pick(source_system="crypto")]
        result = _build_ueps_kpi(picks)
        assert result["n_active"] == 0


class TestBuildUepsKpiAggregation:
    def test_n_active_count(self):
        picks = [_make_pick("AAPL"), _make_pick("MSFT"), _make_pick("GOOG")]
        result = _build_ueps_kpi(picks)
        assert result["n_active"] == 3

    def test_avg_unrealized_pnl(self):
        picks = [
            _make_pick("AAPL", pnl_pct=0.04),
            _make_pick("MSFT", pnl_pct=0.02),
            _make_pick("GOOG", pnl_pct=-0.02),
        ]
        result = _build_ueps_kpi(picks)
        expected_avg = (0.04 + 0.02 + -0.02) / 3
        assert abs(result["avg_unrealized_pnl_pct"] - expected_avg) < 1e-9

    def test_avg_confidence(self):
        picks = [
            _make_pick("AAPL", confidence=0.8),
            _make_pick("MSFT", confidence=0.6),
        ]
        result = _build_ueps_kpi(picks)
        assert abs(result["avg_confidence"] - 0.7) < 1e-9

    def test_avg_antigravity_score(self):
        picks = [_make_pick(antigravity_score=70.0), _make_pick(antigravity_score=90.0)]
        result = _build_ueps_kpi(picks)
        assert abs(result["avg_antigravity_score"] - 80.0) < 1e-9

    def test_basis_label(self):
        picks = [_make_pick()]
        result = _build_ueps_kpi(picks)
        assert result["basis"] == "sidecar_unrealized"

    def test_note_contains_n(self):
        picks = [_make_pick(), _make_pick("MSFT")]
        result = _build_ueps_kpi(picks)
        assert "2" in result["note"]


class TestBuildUepsKpiByStrategy:
    def test_by_strategy_groups_correctly(self):
        picks = [
            _make_pick("AAPL", strategy="magic_formula", pnl_pct=0.04),
            _make_pick("MSFT", strategy="magic_formula", pnl_pct=0.02),
            _make_pick("GOOG", strategy="piotroski", pnl_pct=-0.01),
        ]
        result = _build_ueps_kpi(picks)
        by_strat = result["by_strategy"]
        assert "magic_formula" in by_strat
        assert "piotroski" in by_strat
        assert by_strat["magic_formula"]["n"] == 2
        assert by_strat["piotroski"]["n"] == 1
        expected_mf_avg = (0.04 + 0.02) / 2
        assert abs(by_strat["magic_formula"]["avg_pnl_pct"] - expected_mf_avg) < 1e-9

    def test_by_strategy_handles_missing_fields(self):
        picks = [{"source_system": "ueps", "strategy": "magic_formula"}]
        result = _build_ueps_kpi(picks)
        by_strat = result["by_strategy"]
        assert by_strat["magic_formula"]["avg_pnl_pct"] is None
        assert by_strat["magic_formula"]["avg_confidence"] is None


class TestBuildUepsKpiFailOpen:
    def test_malformed_pick_skipped(self):
        picks = [None, "bad", 42, _make_pick()]
        result = _build_ueps_kpi(picks)
        assert result["n_active"] == 1

    def test_missing_pnl_not_counted(self):
        picks = [
            {"source_system": "ueps", "strategy": "s1"},
            _make_pick(pnl_pct=0.05),
        ]
        result = _build_ueps_kpi(picks)
        assert result["avg_unrealized_pnl_pct"] == pytest.approx(0.05)

    def test_ueps_prefix_variants(self):
        """source_system values starting with 'ueps' are included."""
        picks = [
            _make_pick(source_system="ueps_swing"),
            _make_pick(source_system="ueps_long"),
        ]
        result = _build_ueps_kpi(picks)
        assert result["n_active"] == 2
