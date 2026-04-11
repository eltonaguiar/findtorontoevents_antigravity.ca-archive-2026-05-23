"""
Tests for alpha_engine/data_source_quality_gate.py probation threshold.

Added 2026-04-11 after converting the `self.pnl_pct > -0.15` threshold in
SourceMetrics.status to `> -15.0` to match the canonical PERCENT convention
for pnl_pct (where -15.0 == -15%, not -15 basis points and not a fraction).
"""
from alpha_engine.data_source_quality_gate import SourceMetrics, SourceStatus


def _make_metrics(pnl_pct: float, win_rate_wins: int = 4, trades: int = 10) -> SourceMetrics:
    """Build a SourceMetrics in the PROBATION band (WR >= 0.35, trades >= 5, PF < 1.2).

    Defaults: 10 trades, 4 wins -> win_rate 0.40 (>= 0.35 probation_wr, < 0.45 active_wr).
    profit_factor left at 0.0 so the ACTIVE branch cannot fire.
    """
    return SourceMetrics(
        source="test_source",
        asset_class="crypto",
        trades=trades,
        wins=win_rate_wins,
        pnl_pct=pnl_pct,
        profit_factor=0.0,  # below 1.2 -> not ACTIVE
    )


def test_gate_passes_at_minus_10_percent():
    """Cumulative pnl_pct = -10.0 (i.e. -10%) must remain in PROBATION, not DISABLED."""
    m = _make_metrics(pnl_pct=-10.0)
    assert m.status == SourceStatus.PROBATION, (
        f"Expected PROBATION at -10% cumulative pnl, got {m.status}. "
        "Regression: probation threshold may have reverted to fraction form (-0.15)."
    )


def test_gate_fails_at_minus_20_percent():
    """Cumulative pnl_pct = -20.0 (i.e. -20%) must be DISABLED (below -15% probation floor)."""
    m = _make_metrics(pnl_pct=-20.0)
    assert m.status == SourceStatus.DISABLED, (
        f"Expected DISABLED at -20% cumulative pnl, got {m.status}. "
        "Regression: probation threshold may be wrong."
    )
