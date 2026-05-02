"""Tests for tools/slippage_stress_test.py (B14)."""

import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from tools.slippage_stress_test import (
    DEFAULT_STRESS_MULTIPLIER,
    apply_cost,
    compute_strategy_stats,
    format_markdown_report,
    load_closed_picks,
    load_tx_costs,
    run_stress_test,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_picks(n_wins: int, n_losses: int, win_pnl: float = 3.0,
                loss_pnl: float = -2.0, strategy: str = "test_strat",
                asset_class: str = "CRYPTO") -> list:
    picks = []
    for _ in range(n_wins):
        picks.append({"strategy": strategy, "asset_class": asset_class,
                      "status": "WON", "pnl_pct": win_pnl})
    for _ in range(n_losses):
        picks.append({"strategy": strategy, "asset_class": asset_class,
                      "status": "LOST", "pnl_pct": loss_pnl})
    return picks


_COSTS = {"CRYPTO": 0.30, "EQUITY": 0.10, "FOREX": 0.08,
          "COMMODITY": 0.15, "BOND": 0.05, "ETF": 0.10, "UNKNOWN": 0.20}


# ---------------------------------------------------------------------------
# apply_cost
# ---------------------------------------------------------------------------

class TestApplyCost:
    def test_positive_pnl_base_cost(self):
        assert apply_cost(3.0, 0.30) == pytest.approx(2.70)

    def test_negative_pnl_base_cost(self):
        assert apply_cost(-2.0, 0.30) == pytest.approx(-2.30)

    def test_zero_pnl(self):
        assert apply_cost(0.0, 0.30) == pytest.approx(-0.30)

    def test_zero_cost(self):
        assert apply_cost(5.0, 0.0) == pytest.approx(5.0)


# ---------------------------------------------------------------------------
# compute_strategy_stats
# ---------------------------------------------------------------------------

class TestComputeStrategyStats:
    def test_base_scenario_positive_net(self):
        picks = _make_picks(8, 2, win_pnl=3.0, loss_pnl=-1.0)
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=1.0)
        assert len(rows) == 1
        r = rows[0]
        assert r["n"] == 10
        assert r["wr_pct"] == 80.0
        assert r["survives_base"] is True
        assert r["after_cost_sum_pct"] == pytest.approx(22.0 - 10 * 0.30)

    def test_stress_double_cost_fails_thin_margin(self):
        picks = _make_picks(7, 3, win_pnl=1.0, loss_pnl=-0.5, asset_class="CRYPTO")
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=2.0)
        r = rows[0]
        assert r["survives_base"] is True
        assert r["survives_stress"] is False

    def test_stress_survivor(self):
        picks = _make_picks(10, 0, win_pnl=5.0, asset_class="CRYPTO")
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=2.0)
        r = rows[0]
        assert r["survives_base"] is True
        assert r["survives_stress"] is True

    def test_both_fail(self):
        picks = _make_picks(3, 7, win_pnl=1.0, loss_pnl=-3.0)
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=2.0)
        r = rows[0]
        assert r["survives_base"] is False
        assert r["survives_stress"] is False

    def test_none_pnl_skipped(self):
        picks = [
            {"strategy": "s", "asset_class": "EQUITY", "status": "WON", "pnl_pct": None},
            {"strategy": "s", "asset_class": "EQUITY", "status": "WON", "pnl_pct": 2.0},
        ]
        rows = compute_strategy_stats(picks, _COSTS)
        assert rows[0]["n"] == 1

    def test_multiple_strategies(self):
        p1 = _make_picks(8, 2, strategy="alpha", asset_class="EQUITY")
        p2 = _make_picks(5, 5, strategy="beta", asset_class="FOREX")
        rows = compute_strategy_stats(p1 + p2, _COSTS)
        strats = {r["strategy"] for r in rows}
        assert "alpha" in strats and "beta" in strats

    def test_unknown_asset_class_uses_default_cost(self):
        picks = _make_picks(6, 4, asset_class="EXOTIC")
        rows = compute_strategy_stats(picks, _COSTS)
        assert rows[0]["cost_pct"] == 0.20

    def test_wr_calculation(self):
        picks = _make_picks(6, 4)
        rows = compute_strategy_stats(picks, _COSTS)
        assert rows[0]["wr_pct"] == 60.0

    def test_stressed_cost_in_output(self):
        picks = _make_picks(5, 5, asset_class="CRYPTO")
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=3.0)
        assert rows[0]["stressed_cost_pct"] == pytest.approx(0.90)


# ---------------------------------------------------------------------------
# run_stress_test
# ---------------------------------------------------------------------------

class TestRunStressTest:
    def test_basic_run(self):
        picks = _make_picks(10, 2, win_pnl=4.0, loss_pnl=-1.0)
        result = run_stress_test(picks=picks, min_n=5)
        assert "strategies" in result
        assert "stress_multiplier" in result
        assert result["stress_multiplier"] == DEFAULT_STRESS_MULTIPLIER

    def test_min_n_filters_small_pockets(self):
        picks = _make_picks(3, 2)
        result = run_stress_test(picks=picks, min_n=10)
        assert result["total_pockets"] == 0

    def test_stress_victim_detected(self):
        picks = _make_picks(8, 2, win_pnl=0.5, loss_pnl=-0.2, asset_class="CRYPTO")
        result = run_stress_test(picks=picks, min_n=10, stress_multiplier=2.0)
        assert result["stress_victims_count"] >= 1

    def test_danger_flag_when_no_stress_survivors(self):
        picks = _make_picks(5, 8, win_pnl=0.5, loss_pnl=-1.5, asset_class="CRYPTO")
        result = run_stress_test(picks=picks, min_n=10, stress_multiplier=5.0)
        if result["stress_survivors_count"] == 0:
            assert result["danger"] is True

    def test_asset_class_filter(self):
        picks = (
            _make_picks(10, 2, asset_class="CRYPTO") +
            _make_picks(10, 2, asset_class="EQUITY")
        )
        result = run_stress_test(picks=picks, min_n=5, asset_classes=["CRYPTO"])
        acs = {r["asset_class"] for r in result["strategies"]}
        assert acs == {"CRYPTO"}

    def test_result_metadata(self):
        picks = _make_picks(10, 2)
        result = run_stress_test(picks=picks, min_n=5, stress_multiplier=3.5)
        assert result["stress_multiplier"] == 3.5
        assert "generated_at" in result
        assert "min_n" in result

    def test_empty_picks(self):
        result = run_stress_test(picks=[], min_n=5)
        assert result["total_pockets"] == 0
        assert result["base_survivors_count"] == 0


# ---------------------------------------------------------------------------
# format_markdown_report
# ---------------------------------------------------------------------------

class TestFormatMarkdownReport:
    def test_report_contains_required_sections(self):
        picks = _make_picks(10, 2, win_pnl=4.0)
        result = run_stress_test(picks=picks, min_n=5)
        report = format_markdown_report(result)
        assert "# Slippage Stress Test Report" in report
        assert "Stress multiplier:" in report
        assert "pockets" in report

    def test_danger_banner_present_when_no_survivors(self):
        picks = _make_picks(3, 10, win_pnl=0.1, loss_pnl=-5.0, asset_class="CRYPTO")
        result = run_stress_test(picks=picks, min_n=10, stress_multiplier=10.0)
        if result["danger"]:
            report = format_markdown_report(result)
            assert "DANGER" in report

    def test_strategy_table_present_when_rows_exist(self):
        picks = _make_picks(12, 3, win_pnl=3.0)
        result = run_stress_test(picks=picks, min_n=10)
        report = format_markdown_report(result)
        assert "Strategy" in report
        assert "test_strat" in report


# ---------------------------------------------------------------------------
# load_tx_costs
# ---------------------------------------------------------------------------

class TestLoadTxCosts:
    def test_returns_dict_with_crypto(self):
        costs = load_tx_costs()
        assert "CRYPTO" in costs
        assert isinstance(costs["CRYPTO"], float)
        assert 0 < costs["CRYPTO"] < 1.0

    def test_equity_lower_than_crypto(self):
        costs = load_tx_costs()
        assert costs["EQUITY"] < costs["CRYPTO"]


# ---------------------------------------------------------------------------
# load_closed_picks
# ---------------------------------------------------------------------------

class TestLoadClosedPicks:
    def test_loads_from_dashboard_data(self):
        picks = load_closed_picks()
        assert isinstance(picks, list)

    def test_fallback_fractional_normalisation(self):
        data = [
            {"strategy": "s", "asset_class": "EQUITY", "status": "WON",
             "pnl_pct": 0.025},
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            picks = load_closed_picks(path=tmp)
            assert picks[0]["pnl_pct"] == pytest.approx(2.5)
        finally:
            os.unlink(tmp)

    def test_fallback_percent_form_unchanged(self):
        data = [
            {"strategy": "s", "asset_class": "EQUITY", "status": "WON",
             "pnl_pct": 3.5},
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            picks = load_closed_picks(path=tmp)
            assert picks[0]["pnl_pct"] == pytest.approx(3.5)
        finally:
            os.unlink(tmp)
