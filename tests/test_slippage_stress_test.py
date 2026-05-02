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
        # 8 wins at +3%, 2 losses at -1% → sum_pnl = 22%, after 0.30% cost × 10 = 19%
        picks = _make_picks(8, 2, win_pnl=3.0, loss_pnl=-1.0)
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=1.0)
        assert len(rows) == 1
        r = rows[0]
        assert r["n"] == 10
        assert r["wr_pct"] == 80.0
        assert r["survives_base"] is True
        assert r["after_cost_sum_pct"] == pytest.approx(22.0 - 10 * 0.30)

    def test_stress_double_cost_fails_thin_margin(self):
        # sum_pnl = 1%, base cost 0.30%×10 = 3.0% → after_base = -2.0% (already fails)
        # Use a thicker margin: sum_pnl = 4%, base cost 3% → after_base = +1% (passes)
        # stress (2×) = 6% cost → after_stress = -2% (fails)
        picks = _make_picks(7, 3, win_pnl=1.0, loss_pnl=-0.5, asset_class="CRYPTO")
        # sum = 7*1.0 + 3*(-0.5) = 7 - 1.5 = 5.5
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=2.0)
        r = rows[0]
        # after_base = 5.5 - 10 * 0.30 = 5.5 - 3.0 = +2.5 → survives_base
        # after_stress = 5.5 - 10 * 0.60 = 5.5 - 6.0 = -0.5 → fails stress
        assert r["survives_base"] is True
        assert r["survives_stress"] is False

    def test_stress_survivor(self):
        # 10 wins at +5% → sum = 50%, base cost 3%, stress cost 6% — both survive
        picks = _make_picks(10, 0, win_pnl=5.0, asset_class="CRYPTO")
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=2.0)
        r = rows[0]
        assert r["survives_base"] is True
        assert r["survives_stress"] is True

    def test_both_fail(self):
        # 3 wins 7 losses → sum = 3*1 + 7*(-3) = 3 - 21 = -18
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
        assert rows[0]["cost_pct"] == 0.20  # UNKNOWN default

    def test_wr_calculation(self):
        picks = _make_picks(6, 4)
        rows = compute_strategy_stats(picks, _COSTS)
        assert rows[0]["wr_pct"] == 60.0

    def test_stressed_cost_in_output(self):
        picks = _make_picks(5, 5, asset_class="CRYPTO")
        rows = compute_strategy_stats(picks, _COSTS, stress_multiplier=3.0)
        assert rows[0]["stressed_cost_pct"] == pytest.approx(0.90)  # 0.30 × 3


# ---------------------------------------------------------------------------
# run_stress_test
# ---------------------------------------------------------------------------

class TestRunStressTest:
    def test_basic_run(self):
        picks = _make_picks(10, 2, win_pnl=4.0, loss_pnl=-1.0)
        result = run_stress_test(picks=picks, min_n=5)
        assert "strategies" in result
        assert "stress_multiplier" in result
        assert result["stress_multiplier"] == DEFAULT_STRESS_MULTIPLIER  # noqa: F811

    def test_min_n_filters_small_pockets(self):
        picks = _make_picks(3, 2)
        result = run_stress_test(picks=picks, min_n=10)
        assert result["total_pockets"] == 0

    def test_stress_victim_detected(self):
        # 7 wins at +0.6%, 3 losses at -0.5% → sum = 4.2 - 1.5 = 2.7
        # base cost = 10 × 0.30 = 3.0 → after_base = -0.3 (fails base already)
        # Need a pocket that passes base but fails stress
        # Let's use 8 wins +1%, 2 losses -0.5% → sum = 7.0%
        # base cost = 10 × 0.30 = 3.0 → after_base = +4.0 (passes)
        # stress cost = 10 × 0.60 = 6.0 → after_stress = +1.0 (still passes)
        # Adjust: 7 wins +1%, 3 losses -1.5% → sum = 7 - 4.5 = 2.5%
        # base cost = 10 × 0.30 = 3.0 → after_base = -0.5 (fails base)
        # Need thinner margin: 8 wins +0.5%, 2 losses -0.2% → sum = 4 - 0.4 = 3.6%
        # base = 3.0 → after_base = +0.6 (passes)
        # stress = 6.0 → after_stress = -2.4 (fails)
        picks = _make_picks(8, 2, win_pnl=0.5, loss_pnl=-0.2, asset_class="CRYPTO")
        result = run_stress_test(picks=picks, min_n=10, stress_multiplier=2.0)
        assert result["stress_victims_count"] >= 1

    def test_danger_flag_when_no_stress_survivors(self):
        # All picks lose under stress
        picks = _make_picks(5, 8, win_pnl=0.5, loss_pnl=-1.5, asset_class="CRYPTO")
        result = run_stress_test(picks=picks, min_n=10, stress_multiplier=5.0)
        # stress_survivors should be 0 → danger=True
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
        assert "Strategy × Class Results" in report
        assert "test_strat" in report


# ---------------------------------------------------------------------------
# load_tx_costs
# ---------------------------------------------------------------------------

class TestLoadTxCosts:
    def test_returns_dict_with_crypto(self):
        costs = load_tx_costs()
        assert "CRYPTO" in costs
        assert isinstance(costs["CRYPTO"], float)
        assert 0 < costs["CRYPTO"] < 1.0  # in percent form (e.g., 0.30)

    def test_equity_lower_than_crypto(self):
        costs = load_tx_costs()
        assert costs["EQUITY"] < costs["CRYPTO"]


# ---------------------------------------------------------------------------
# load_closed_picks
# ---------------------------------------------------------------------------

class TestLoadClosedPicks:
    def test_loads_from_dashboard_data(self):
        picks = load_closed_picks()
        # May be empty in CI if file missing; just check type
        assert isinstance(picks, list)

    def test_fallback_fractional_normalisation(self):
        # Build a temp file with fractional pnl_pct
        data = [
            {"strategy": "s", "asset_class": "EQUITY", "status": "WON",
             "pnl_pct": 0.025},  # fractional 2.5%
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            picks = load_closed_picks(path=tmp)
            # abs(0.025) < 0.5 → should be normalised to 2.5
            assert picks[0]["pnl_pct"] == pytest.approx(2.5)
        finally:
            os.unlink(tmp)

    def test_fallback_percent_form_unchanged(self):
        # pnl_pct > 0.5 → treat as already in percent form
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
