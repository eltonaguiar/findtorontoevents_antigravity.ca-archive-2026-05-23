"""Unit tests for tools/slippage_stress_test.py (B14).

Covers:
- apply_cost() arithmetic
- compute_strategy_stats() aggregation logic
- run_stress_test() with synthetic data
- format_markdown_report() structure
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.slippage_stress_test import (
    apply_cost,
    compute_strategy_stats,
    format_markdown_report,
    load_closed_picks,
    run_stress_test,
)


# ---------------------------------------------------------------------------
# apply_cost
# ---------------------------------------------------------------------------
class TestApplyCost:
    def test_basic_deduction(self):
        result = apply_cost(0.01, 30)  # 1% paper, 30bp cost
        assert result == pytest.approx(0.01 - 0.003)

    def test_negative_pnl_gets_larger_loss(self):
        result = apply_cost(-0.01, 30)
        assert result == pytest.approx(-0.01 - 0.003)

    def test_zero_pnl_becomes_negative(self):
        result = apply_cost(0.0, 30)
        assert result == pytest.approx(-0.003)

    def test_zero_cost_no_change(self):
        assert apply_cost(0.05, 0) == pytest.approx(0.05)

    def test_high_cost_flips_winner(self):
        # 0.5% gain, 100bp cost → -0.5%
        assert apply_cost(0.005, 100) == pytest.approx(-0.005)


# ---------------------------------------------------------------------------
# compute_strategy_stats
# ---------------------------------------------------------------------------
_SAMPLE_PICKS = [
    {"strategy": "strat_a", "pnl_pct": 0.05},
    {"strategy": "strat_a", "pnl_pct": -0.02},
    {"strategy": "strat_a", "pnl_pct": 0.03},
    {"strategy": "strat_b", "pnl_pct": 0.10},
    {"strategy": "strat_c", "pnl_pct": None},   # should be skipped
]


class TestComputeStrategyStats:
    def test_n_count(self):
        stats = compute_strategy_stats(_SAMPLE_PICKS, 0)
        assert stats["strat_a"]["n"] == 3
        assert stats["strat_b"]["n"] == 1

    def test_none_pnl_excluded(self):
        stats = compute_strategy_stats(_SAMPLE_PICKS, 0)
        assert "strat_c" not in stats

    def test_paper_wr(self):
        stats = compute_strategy_stats(_SAMPLE_PICKS, 0)
        assert stats["strat_a"]["paper_wr"] == pytest.approx(2 / 3)
        assert stats["strat_b"]["paper_wr"] == pytest.approx(1.0)

    def test_paper_sum_pnl(self):
        stats = compute_strategy_stats(_SAMPLE_PICKS, 0)
        assert stats["strat_a"]["paper_sum_pnl"] == pytest.approx(0.05 - 0.02 + 0.03)

    def test_after_cost_reduces_sum(self):
        base = compute_strategy_stats(_SAMPLE_PICKS, 0)
        with_cost = compute_strategy_stats(_SAMPLE_PICKS, 30)
        assert with_cost["strat_a"]["after_cost_sum_pnl"] < base["strat_a"]["after_cost_sum_pnl"]

    def test_source_system_fallback(self):
        picks = [{"source_system": "fallback_strat", "pnl_pct": 0.01}]
        stats = compute_strategy_stats(picks, 0)
        assert "fallback_strat" in stats

    def test_all_losers_zero_pf(self):
        picks = [{"strategy": "s", "pnl_pct": -0.01} for _ in range(5)]
        stats = compute_strategy_stats(picks, 0)
        # gross_win = 0, so PF should be 0.0 (no wins to divide)
        assert stats["s"]["paper_pf"] == pytest.approx(0.0)

    def test_all_winners_inf_pf(self):
        picks = [{"strategy": "s", "pnl_pct": 0.01} for _ in range(5)]
        stats = compute_strategy_stats(picks, 0)
        assert stats["s"]["paper_pf"] == float("inf")


# ---------------------------------------------------------------------------
# run_stress_test (with synthetic dashboard_data.json)
# ---------------------------------------------------------------------------
def _make_synthetic_dashboard(picks: list[dict]) -> Path:
    """Write a minimal dashboard_data.json with the given closed picks."""
    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    )
    json.dump({"picks": {"closed": picks, "active": []}}, tmp)
    tmp.flush()
    return Path(tmp.name)


class TestRunStressTest:
    def test_stress_bps_is_double_base(self):
        path = _make_synthetic_dashboard([
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 0.05}
        ])
        result = run_stress_test("CRYPTO", data_path=path)
        assert result["stress_bps"] == result["base_bps"] * 2

    def test_asset_class_filter(self):
        path = _make_synthetic_dashboard([
            {"asset_class": "CRYPTO", "strategy": "c", "pnl_pct": 0.05},
            {"asset_class": "EQUITY", "strategy": "e", "pnl_pct": 0.05},
        ])
        result = run_stress_test("CRYPTO", data_path=path)
        assert result["n_picks"] == 1
        assert "c" in result["base_stats"]
        assert "e" not in result["base_stats"]

    def test_stress_sum_less_than_base(self):
        path = _make_synthetic_dashboard([
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 0.05},
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 0.02},
        ])
        result = run_stress_test("CRYPTO", data_path=path)
        assert (
            result["stress_stats"]["s"]["after_cost_sum_pnl"]
            < result["base_stats"]["s"]["after_cost_sum_pnl"]
        )

    def test_thin_strategy_flips_negative_under_stress(self):
        # 0.3% gain but 60bp CRYPTO stress → -0.3%
        path = _make_synthetic_dashboard([
            {"asset_class": "CRYPTO", "strategy": "thin", "pnl_pct": 0.003}
        ])
        result = run_stress_test("CRYPTO", data_path=path)
        assert result["stress_stats"]["thin"]["after_cost_sum_pnl"] < 0


# ---------------------------------------------------------------------------
# format_markdown_report
# ---------------------------------------------------------------------------
_SAMPLE_RESULT = {
    "asset_class": "CRYPTO",
    "n_picks": 20,
    "base_bps": 30,
    "stress_bps": 60,
    "base_stats": {
        "good_strat": {
            "n": 15, "paper_wr": 0.7, "paper_sum_pnl": 0.25, "paper_pf": 2.0,
            "after_cost_wr": 0.6, "after_cost_sum_pnl": 0.12, "after_cost_pf": 1.5,
        },
        "bad_strat": {
            "n": 5, "paper_wr": 0.4, "paper_sum_pnl": -0.05, "paper_pf": 0.8,
            "after_cost_wr": 0.3, "after_cost_sum_pnl": -0.10, "after_cost_pf": 0.6,
        },
    },
    "stress_stats": {
        "good_strat": {
            "n": 15, "paper_wr": 0.55, "paper_sum_pnl": 0.12, "paper_pf": 1.5,
            "after_cost_wr": 0.5, "after_cost_sum_pnl": 0.03, "after_cost_pf": 1.1,
        },
        "bad_strat": {
            "n": 5, "paper_wr": 0.2, "paper_sum_pnl": -0.10, "paper_pf": 0.5,
            "after_cost_wr": 0.1, "after_cost_sum_pnl": -0.20, "after_cost_pf": 0.3,
        },
    },
}


class TestFormatMarkdownReport:
    def test_contains_asset_class(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        assert "CRYPTO" in report

    def test_contains_strategy_names(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        assert "good_strat" in report
        assert "bad_strat" in report

    def test_survivor_marked(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        assert "✅" in report  # good_strat survives stress

    def test_non_survivor_marked(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        assert "❌" in report  # bad_strat does not

    def test_methodology_section_present(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        assert "Methodology" in report

    def test_summary_shows_survivor_count(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        assert "1/2" in report  # 1 of 2 strategies survives
