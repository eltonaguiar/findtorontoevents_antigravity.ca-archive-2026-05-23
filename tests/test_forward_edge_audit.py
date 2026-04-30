"""Tests for tools/forward_edge_audit.py.

Covers:
- wilson_lb math (cross-validated against tests/test_data_integrity_wilson.py values)
- _infer_asset_class symbol-pattern fallback
- _build_strategy_stats cost deduction, Wilson lb, symbol concentration, capacity
- CLI entrypoint with a temp resolved-picks file (no live data dependency)
"""

from __future__ import annotations

import json
import math
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Import under test
# ---------------------------------------------------------------------------
import sys
REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.forward_edge_audit import (
    wilson_lb,
    profit_factor,
    _infer_asset_class,
    _build_strategy_stats,
    _load_costs,
    run,
)


# ---------------------------------------------------------------------------
# wilson_lb
# ---------------------------------------------------------------------------

def test_wilson_lb_known_value():
    """80 wins / 100 n → lb is in the expected range for a 95% CI lower bound."""
    lb = wilson_lb(80, 100)
    assert lb is not None
    # Wilson 95% lb for 80/100 should be roughly 0.71 (different formulations
    # vary slightly; acceptable range 0.70–0.73)
    assert 0.70 <= lb <= 0.73


def test_wilson_lb_zero_n():
    assert wilson_lb(0, 0) is None
    assert wilson_lb(5, 0) is None


def test_wilson_lb_all_wins():
    # 7/7 → lb > 0.64 (from B16 doc: Wilson 95% lb on 7/7 = 64.6%)
    lb = wilson_lb(7, 7)
    assert lb is not None
    assert abs(lb - 0.646) < 0.01


def test_wilson_lb_small_sample_pulls_down():
    # 5/7: paper WR = 71.4%, lb should be < 71%
    lb = wilson_lb(5, 7)
    assert lb is not None
    assert lb < 5 / 7


def test_wilson_lb_symmetric_at_50pct():
    # At exactly 50%/n=100, lb should be below 0.50
    lb = wilson_lb(50, 100)
    assert lb is not None
    assert lb < 0.50


# ---------------------------------------------------------------------------
# profit_factor
# ---------------------------------------------------------------------------

def test_profit_factor_basic():
    pf = profit_factor([2.0, 3.0], [-1.0, -2.0])
    assert abs(pf - 5.0 / 3.0) < 1e-6


def test_profit_factor_no_losses():
    assert profit_factor([1.0, 2.0], []) is None


def test_profit_factor_all_losses():
    pf = profit_factor([], [-1.0, -2.0])
    assert pf == 0.0


# ---------------------------------------------------------------------------
# _infer_asset_class
# ---------------------------------------------------------------------------

def test_infer_from_ss_map():
    assert _infer_asset_class("SOMETHING", "ml_crypto_pred", {"ml_crypto_pred": "CRYPTO"}) == "CRYPTO"


def test_infer_crypto_by_symbol():
    assert _infer_asset_class("BTCUSDT", "unknown_ss", {}) == "CRYPTO"
    assert _infer_asset_class("ETHUSDT", "unknown_ss", {}) == "CRYPTO"


def test_infer_commodity_by_symbol():
    assert _infer_asset_class("CL=F", "unknown_ss", {}) == "COMMODITY"
    assert _infer_asset_class("GC=F", "unknown_ss", {}) == "COMMODITY"


def test_infer_forex_by_symbol():
    assert _infer_asset_class("EURUSD=X", "unknown_ss", {}) == "FOREX"


def test_infer_equity_default():
    assert _infer_asset_class("AAPL", "unknown_ss", {}) == "EQUITY"
    assert _infer_asset_class("NVDA", "unknown_ss", {}) == "EQUITY"


def test_infer_prefers_ss_map_over_symbol():
    # Even if symbol looks like crypto, ss_map takes precedence
    assert _infer_asset_class("BTCUSDT", "some_forex_ss", {"some_forex_ss": "FOREX"}) == "FOREX"


def test_infer_ignores_unknown_ss_ac():
    # If ss_map returns UNKNOWN, fall back to symbol pattern
    assert _infer_asset_class("BTCUSDT", "bad_ss", {"bad_ss": "UNKNOWN"}) == "CRYPTO"


# ---------------------------------------------------------------------------
# _build_strategy_stats — cost deduction math
# ---------------------------------------------------------------------------

def _make_pick(strategy, symbol, source_system, pnl_pct, ts_offset_days=0):
    base = datetime(2026, 4, 1, tzinfo=timezone.utc)
    ts = (base + timedelta(days=ts_offset_days)).isoformat()
    return {
        "strategy": strategy,
        "symbol": symbol,
        "source_system": source_system,
        "pnl_pct": pnl_pct,
        "timestamp": ts,
    }


def test_after_cost_deduction_equity():
    """EQUITY 10bp = 0.10% per trade subtracted from pnl_pct."""
    picks = [_make_pick("strat_a", "AAPL", "alpha_engine", 1.0, d) for d in range(15)]
    costs = {"EQUITY": 10}  # 10 bps
    rows = _build_strategy_stats(picks, {"alpha_engine": "EQUITY"}, costs, min_n=10)
    assert len(rows) == 1
    r = rows[0]
    # paper_sum = 15 * 1.0 = 15.0
    assert abs(r["paper_sum_pnl"] - 15.0) < 0.01
    # after_cost = 15 * (1.0 - 0.10) = 15 * 0.90 = 13.5
    assert abs(r["after_cost_sum_pnl"] - 13.5) < 0.01
    assert r["cost_bps"] == 10


def test_after_cost_deduction_crypto():
    """CRYPTO 30bp = 0.30% per trade."""
    picks = [_make_pick("strat_b", "BTCUSDT", "ml_crypto", 1.0, d) for d in range(10)]
    costs = {"CRYPTO": 30}
    rows = _build_strategy_stats(picks, {"ml_crypto": "CRYPTO"}, costs, min_n=10)
    assert len(rows) == 1
    r = rows[0]
    assert abs(r["paper_sum_pnl"] - 10.0) < 0.01
    # after_cost = 10 * (1.0 - 0.30) = 7.0
    assert abs(r["after_cost_sum_pnl"] - 7.0) < 0.01


def test_after_cost_worsens_losses():
    """Losing trades get worse with costs applied."""
    picks = [_make_pick("loser", "BTCUSDT", "ss", -1.0, d) for d in range(10)]
    costs = {"CRYPTO": 30}
    rows = _build_strategy_stats(picks, {}, costs, min_n=10)
    assert len(rows) == 1
    r = rows[0]
    # paper = -10.0, after_cost = 10 * (-1.0 - 0.30) = -13.0
    assert r["after_cost_sum_pnl"] < r["paper_sum_pnl"]
    assert abs(r["after_cost_sum_pnl"] - (-13.0)) < 0.01


# ---------------------------------------------------------------------------
# _build_strategy_stats — symbol concentration
# ---------------------------------------------------------------------------

def test_symbol_concentration_100pct():
    """All picks on one symbol → 100% concentration."""
    picks = [_make_pick("s", "BTCUSDT", "ss", 1.0, d) for d in range(12)]
    rows = _build_strategy_stats(picks, {}, {"UNKNOWN": 20}, min_n=10)
    assert rows[0]["top3_concentration_pct"] == 100.0
    assert rows[0]["top3_symbols"] == ["BTCUSDT"]


def test_symbol_concentration_spread():
    """Equal spread across 4 symbols → top-3 = 75%."""
    symbols = ["A", "B", "C", "D"]
    picks = []
    for i in range(12):
        picks.append(_make_pick("s", symbols[i % 4], "ss", 1.0, i))
    rows = _build_strategy_stats(picks, {}, {"UNKNOWN": 20}, min_n=10)
    assert abs(rows[0]["top3_concentration_pct"] - 75.0) < 1.0


# ---------------------------------------------------------------------------
# _build_strategy_stats — capacity (picks/week)
# ---------------------------------------------------------------------------

def test_capacity_30_picks_over_30_days():
    """30 picks over 30 days → 7 picks/week."""
    picks = [_make_pick("s", "BTCUSDT", "ss", 1.0, d) for d in range(30)]
    rows = _build_strategy_stats(picks, {}, {"UNKNOWN": 20}, min_n=10)
    assert rows[0]["picks_per_week"] is not None
    assert abs(rows[0]["picks_per_week"] - 7.0) < 0.5


def test_capacity_min_7d_window():
    """All picks on same day → capped to 7-day window, not infinite."""
    picks = [_make_pick("s", "BTCUSDT", "ss", 1.0, 0) for _ in range(14)]
    rows = _build_strategy_stats(picks, {}, {"UNKNOWN": 20}, min_n=10)
    assert rows[0]["picks_per_week"] is not None
    assert rows[0]["picks_per_week"] < 1000


# ---------------------------------------------------------------------------
# _build_strategy_stats — survives_after_cost gating
# ---------------------------------------------------------------------------

def test_survives_requires_positive_sum_and_wlb_50pct():
    """High WR (90%) on n=20, small positive PnL → should survive after costs."""
    picks = (
        [_make_pick("winner", "BTCUSDT", "ss", 1.0, d) for d in range(18)]
        + [_make_pick("winner", "BTCUSDT", "ss", -0.5, 18 + d) for d in range(2)]
    )
    costs = {"CRYPTO": 30}
    rows = _build_strategy_stats(picks, {}, costs, min_n=10)
    assert len(rows) == 1
    r = rows[0]
    # 18/20 wins = 90% WR; Wilson lb > 50% on n=20
    assert r["paper_wr_pct"] == 90.0
    assert (r["wilson_lb_pct"] or 0) >= 50.0
    # after_cost_sum = 18 * (1.0 - 0.30) + 2 * (-0.5 - 0.30) = 12.6 - 1.6 = 11.0
    assert r["after_cost_sum_pnl"] > 0
    assert r["survives_after_cost"] is True


def test_does_not_survive_low_wilson_lb():
    """50% WR on n=12 → Wilson lb < 50% → does not survive."""
    picks = (
        [_make_pick("s", "BTCUSDT", "ss", 5.0, d) for d in range(6)]
        + [_make_pick("s", "BTCUSDT", "ss", -1.0, 6 + d) for d in range(6)]
    )
    costs = {"CRYPTO": 30}
    rows = _build_strategy_stats(picks, {}, costs, min_n=10)
    assert len(rows) == 1
    r = rows[0]
    lb = wilson_lb(6, 12)
    assert lb is not None and lb < 0.50
    assert r["survives_after_cost"] is False


# ---------------------------------------------------------------------------
# min_n filter
# ---------------------------------------------------------------------------

def test_min_n_filter():
    """Strategies with fewer picks than min_n are excluded."""
    picks_5 = [_make_pick("small", "AAPL", "ss", 1.0, d) for d in range(5)]
    picks_15 = [_make_pick("large", "AAPL", "ss", 1.0, d) for d in range(15)]
    rows = _build_strategy_stats(picks_5 + picks_15, {}, {"UNKNOWN": 20}, min_n=10)
    strats = {r["strategy"] for r in rows}
    assert "large" in strats
    assert "small" not in strats


# ---------------------------------------------------------------------------
# Full CLI run test
# ---------------------------------------------------------------------------

def test_run_end_to_end(tmp_path):
    """End-to-end test: writes JSON + Markdown artifacts from synthetic picks."""
    base_ts = datetime(2026, 3, 1, tzinfo=timezone.utc)
    picks = []
    for d in range(70):
        ts = (base_ts + timedelta(days=d)).isoformat()
        # 14 picks per strategy: high WR CRYPTO winner
        if d < 14:
            picks.append({
                "strategy": "crypto_winner",
                "symbol": "BTCUSDT",
                "source_system": "ss",
                "pnl_pct": 2.0,
                "timestamp": ts,
            })
        elif d < 28:
            picks.append({
                "strategy": "crypto_winner",
                "symbol": "ETHUSDT",
                "source_system": "ss",
                "pnl_pct": 1.5,
                "timestamp": ts,
            })
        # 12 picks low-WR EQUITY loser
        if d < 12:
            picks.append({
                "strategy": "equity_loser",
                "symbol": "AAPL",
                "source_system": "ss2",
                "pnl_pct": -1.0,
                "timestamp": ts,
            })

    # Write synthetic resolved picks
    resolved_path = tmp_path / "resolved.json"
    resolved_path.write_text(json.dumps(picks))

    # Write costs
    costs_path = tmp_path / "costs.json"
    costs_path.write_text(json.dumps({"CRYPTO": 30, "EQUITY": 10, "UNKNOWN": 20}))

    out_json = tmp_path / "audit.json"
    reports_dir = tmp_path

    result = run(
        resolved_path=resolved_path,
        dashboard_path=Path("/nonexistent"),  # no dashboard; infer from symbol
        costs_path=costs_path,
        min_n=10,
        out_json=out_json,
        reports_dir=reports_dir,
    )

    assert out_json.exists()
    with open(out_json) as f:
        artifact = json.load(f)

    assert "generated_at" in artifact
    assert "strategies" in artifact
    strat_names = {r["strategy"] for r in artifact["strategies"]}
    assert "crypto_winner" in strat_names
    assert "equity_loser" in strat_names

    # Verify cost deduction applied
    winner = next(r for r in artifact["strategies"] if r["strategy"] == "crypto_winner")
    assert winner["cost_bps"] == 30
    assert winner["after_cost_sum_pnl"] < winner["paper_sum_pnl"]

    # Markdown was written
    md_files = list(tmp_path.glob("forward_edge_audit_*.md"))
    assert md_files, "Markdown report not written"
    md_text = md_files[0].read_text()
    assert "crypto_winner" in md_text
    assert "After-Cost Reality" in md_text


def test_json_artifact_schema(tmp_path):
    """Verify the JSON artifact schema matches what dashboard_generator expects."""
    picks = [
        {
            "strategy": "strat_x",
            "symbol": "BTCUSDT",
            "source_system": "ss",
            "pnl_pct": 1.0,
            "timestamp": "2026-04-01T00:00:00Z",
        }
        for _ in range(12)
    ]
    resolved_path = tmp_path / "r.json"
    resolved_path.write_text(json.dumps(picks))
    costs_path = tmp_path / "c.json"
    costs_path.write_text(json.dumps({"CRYPTO": 30, "UNKNOWN": 20}))
    out_json = tmp_path / "out.json"

    run(
        resolved_path=resolved_path,
        dashboard_path=Path("/nonexistent"),
        costs_path=costs_path,
        min_n=10,
        out_json=out_json,
        reports_dir=tmp_path,
    )

    with open(out_json) as f:
        artifact = json.load(f)

    assert set(artifact.keys()) >= {"generated_at", "n_strategies", "n_survivors", "strategies"}
    if artifact["strategies"]:
        r = artifact["strategies"][0]
        required_keys = {
            "strategy", "asset_class", "n", "wins", "paper_wr_pct",
            "wilson_lb_pct", "paper_sum_pnl", "cost_bps",
            "after_cost_sum_pnl", "top3_symbols", "top3_concentration_pct",
            "picks_per_week", "survives_after_cost",
        }
        assert required_keys.issubset(r.keys()), f"Missing keys: {required_keys - r.keys()}"
