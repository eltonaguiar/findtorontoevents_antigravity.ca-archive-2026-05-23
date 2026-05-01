"""Unit tests for tools/slippage_stress_test.py (B14).

All pnl_pct values are in PERCENT UNITS (e.g. 5.0 = 5%, -2.0 = -2%)
to match the schema from audit_trail/data/universal_resolved_picks.json.

Covers:
- apply_cost() arithmetic (percent-unit inputs)
- compute_strategy_stats() aggregation + profit factor
- run_stress_test() with synthetic dashboard payload
- format_markdown_report() structure and content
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
    DEFAULT_STRESS_MULTIPLIER,
)


# ---------------------------------------------------------------------------
# apply_cost  (pnl_pct in percent units)
# ---------------------------------------------------------------------------
class TestApplyCost:
    def test_basic_deduction_percent_units(self):
        # 5% gain, 30bp (=0.30%) cost → 4.70%
        assert apply_cost(5.0, 30) == pytest.approx(4.70)

    def test_negative_pnl_gets_larger_loss(self):
        # -2% loss, 30bp cost → -2.30%
        assert apply_cost(-2.0, 30) == pytest.approx(-2.30)

    def test_zero_pnl_becomes_negative(self):
        # 0% pnl, 30bp cost → -0.30%
        assert apply_cost(0.0, 30) == pytest.approx(-0.30)

    def test_zero_cost_no_change(self):
        assert apply_cost(5.0, 0) == pytest.approx(5.0)

    def test_thin_winner_flips_negative_under_high_cost(self):
        # 0.20% gain, 60bp (=0.60%) cost → -0.40%
        assert apply_cost(0.20, 60) == pytest.approx(-0.40)

    def test_sixty_bp_stress_is_double_thirty_bp_cost(self):
        base = apply_cost(5.0, 30)
        stress = apply_cost(5.0, 60)
        assert (5.0 - stress) == pytest.approx(2 * (5.0 - base))


# ---------------------------------------------------------------------------
# compute_strategy_stats
# ---------------------------------------------------------------------------
_SAMPLE_PICKS = [
    {"strategy": "strat_a", "pnl_pct": 5.0, "status": "CLOSED"},
    {"strategy": "strat_a", "pnl_pct": -2.0, "status": "CLOSED"},
    {"strategy": "strat_a", "pnl_pct": 3.0, "status": "CLOSED"},
    {"strategy": "strat_b", "pnl_pct": 10.0, "status": "CLOSED"},
    {"strategy": "strat_c", "pnl_pct": None, "status": "CLOSED"},  # skipped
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

    def test_paper_sum_pnl_percent_units(self):
        stats = compute_strategy_stats(_SAMPLE_PICKS, 0)
        assert stats["strat_a"]["paper_sum_pnl"] == pytest.approx(5.0 - 2.0 + 3.0)

    def test_after_cost_deducts_in_percent(self):
        # 30bp = 0.30% per pick; 3 picks → total cost 0.90%
        stats = compute_strategy_stats(_SAMPLE_PICKS[:3], 30)
        paper_sum = 5.0 - 2.0 + 3.0  # = 6.0%
        assert stats["strat_a"]["after_cost_sum_pnl"] == pytest.approx(paper_sum - 3 * 0.30)

    def test_stress_cost_larger_than_base(self):
        base = compute_strategy_stats(_SAMPLE_PICKS, 30)
        stress = compute_strategy_stats(_SAMPLE_PICKS, 60)
        assert stress["strat_a"]["after_cost_sum_pnl"] < base["strat_a"]["after_cost_sum_pnl"]

    def test_source_system_fallback(self):
        picks = [{"source_system": "fallback_strat", "pnl_pct": 5.0}]
        stats = compute_strategy_stats(picks, 0)
        assert "fallback_strat" in stats

    def test_min_n_filter(self):
        stats = compute_strategy_stats(_SAMPLE_PICKS, 0, min_n=2)
        assert "strat_a" in stats   # n=3, passes
        assert "strat_b" not in stats  # n=1, filtered

    def test_all_losers_zero_gross_win_zero_pf(self):
        picks = [{"strategy": "s", "pnl_pct": -1.0} for _ in range(5)]
        stats = compute_strategy_stats(picks, 0)
        assert stats["s"]["paper_pf"] == pytest.approx(0.0)

    def test_all_winners_inf_pf(self):
        picks = [{"strategy": "s", "pnl_pct": 1.0} for _ in range(5)]
        stats = compute_strategy_stats(picks, 0)
        assert stats["s"]["paper_pf"] == float("inf")


# ---------------------------------------------------------------------------
# load_closed_picks with synthetic data
# ---------------------------------------------------------------------------
def _write_tmp_json(payload: dict | list) -> Path:
    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    )
    json.dump(payload, tmp)
    tmp.flush()
    return Path(tmp.name)


class TestLoadClosedPicks:
    def test_flat_list_source(self):
        path = _write_tmp_json([
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 5.0, "status": "CLOSED"}
        ])
        picks, src = load_closed_picks("CRYPTO", [path])
        assert len(picks) == 1

    def test_nested_picks_closed_source(self):
        path = _write_tmp_json({"picks": {"closed": [
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 5.0, "status": "CLOSED"}
        ]}})
        picks, src = load_closed_picks("CRYPTO", [path])
        assert len(picks) == 1

    def test_asset_class_filter(self):
        path = _write_tmp_json([
            {"asset_class": "CRYPTO", "strategy": "c", "pnl_pct": 5.0, "status": "CLOSED"},
            {"asset_class": "EQUITY", "strategy": "e", "pnl_pct": 5.0, "status": "CLOSED"},
        ])
        picks, _ = load_closed_picks("CRYPTO", [path])
        assert all(p["strategy"] == "c" for p in picks)

    def test_category_crypto_fallback(self):
        path = _write_tmp_json([
            {"category": "crypto", "strategy": "s", "pnl_pct": 5.0, "status": "CLOSED"}
        ])
        picks, _ = load_closed_picks("CRYPTO", [path])
        assert len(picks) == 1

    def test_missing_file_raises(self):
        with pytest.raises(FileNotFoundError):
            load_closed_picks("CRYPTO", [Path("/nonexistent/path.json")])


# ---------------------------------------------------------------------------
# run_stress_test
# ---------------------------------------------------------------------------
class TestRunStressTest:
    def _synthetic_path(self, picks: list[dict]) -> list[Path]:
        return [_write_tmp_json(picks)]

    def test_stress_bps_is_multiplier_times_base(self):
        paths = self._synthetic_path([
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 5.0, "status": "CLOSED"}
        ])
        result = run_stress_test("CRYPTO", data_paths=paths)
        assert result["stress_bps"] == result["base_bps"] * DEFAULT_STRESS_MULTIPLIER

    def test_n_picks_correct(self):
        paths = self._synthetic_path([
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 5.0, "status": "CLOSED"},
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": -2.0, "status": "CLOSED"},
        ])
        result = run_stress_test("CRYPTO", data_paths=paths)
        assert result["n_picks"] == 2

    def test_stress_sum_less_than_base(self):
        paths = self._synthetic_path([
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 5.0, "status": "CLOSED"},
            {"asset_class": "CRYPTO", "strategy": "s", "pnl_pct": 3.0, "status": "CLOSED"},
        ])
        result = run_stress_test("CRYPTO", data_paths=paths)
        assert (
            result["stress_stats"]["s"]["after_cost_sum_pnl"]
            < result["base_stats"]["s"]["after_cost_sum_pnl"]
        )

    def test_thin_strategy_flips_negative_under_60bp_stress(self):
        # 0.25% gain per pick, 60bp stress (0.60%) → -0.35% per pick → flips negative
        paths = self._synthetic_path([
            {"asset_class": "CRYPTO", "strategy": "thin", "pnl_pct": 0.25, "status": "CLOSED"}
        ])
        result = run_stress_test("CRYPTO", data_paths=paths)
        assert result["stress_stats"]["thin"]["after_cost_sum_pnl"] < 0

    def test_strong_strategy_survives_stress(self):
        # 5% gain per pick, 60bp stress (0.60%) → 4.40% → still positive
        paths = self._synthetic_path([
            {"asset_class": "CRYPTO", "strategy": "strong", "pnl_pct": 5.0, "status": "CLOSED"}
        ])
        result = run_stress_test("CRYPTO", data_paths=paths)
        assert result["stress_stats"]["strong"]["after_cost_sum_pnl"] > 0


# ---------------------------------------------------------------------------
# format_markdown_report
# ---------------------------------------------------------------------------
_SAMPLE_RESULT = {
    "asset_class": "CRYPTO",
    "n_picks": 20,
    "source_file": "audit_trail/data/universal_resolved_picks.json",
    "base_bps": 30,
    "stress_bps": 60,
    "stress_multiplier": 2.0,
    "base_stats": {
        "good_strat": {
            "n": 15, "paper_wr": 0.7, "paper_sum_pnl": 25.0, "paper_pf": 2.0,
            "after_cost_wr": 0.6, "after_cost_sum_pnl": 12.0, "after_cost_pf": 1.5,
        },
        "bad_strat": {
            "n": 5, "paper_wr": 0.4, "paper_sum_pnl": -5.0, "paper_pf": 0.8,
            "after_cost_wr": 0.3, "after_cost_sum_pnl": -10.0, "after_cost_pf": 0.6,
        },
    },
    "stress_stats": {
        "good_strat": {
            "n": 15, "paper_wr": 0.55, "paper_sum_pnl": 12.0, "paper_pf": 1.5,
            "after_cost_wr": 0.5, "after_cost_sum_pnl": 3.0, "after_cost_pf": 1.1,
        },
        "bad_strat": {
            "n": 5, "paper_wr": 0.2, "paper_sum_pnl": -10.0, "paper_pf": 0.5,
            "after_cost_wr": 0.1, "after_cost_sum_pnl": -20.0, "after_cost_pf": 0.3,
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
        assert "✅" in report

    def test_non_survivor_marked(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        assert "❌" in report

    def test_methodology_section_present(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        assert "Methodology" in report

    def test_danger_callout_when_zero_survivors(self):
        no_survivors = dict(_SAMPLE_RESULT)
        no_survivors["stress_stats"] = {
            "s": {"after_cost_wr": 0.0, "after_cost_sum_pnl": -5.0, "after_cost_pf": 0.0}
        }
        no_survivors["base_stats"] = {
            "s": {"n": 5, "paper_wr": 0.4, "paper_sum_pnl": -2.0, "paper_pf": 0.8,
                  "after_cost_wr": 0.3, "after_cost_sum_pnl": -3.0, "after_cost_pf": 0.6}
        }
        report = format_markdown_report(no_survivors)
        assert "DANGER" in report or "⚠" in report

    def test_summary_survivor_count(self):
        report = format_markdown_report(_SAMPLE_RESULT)
        # 1 survivor (good_strat), 2 total
        assert "1/2" in report
