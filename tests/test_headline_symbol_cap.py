"""Per-symbol headline PnL concentration cap (stats_cleaner + dashboard helper)."""

from audit_trail.dashboard_generator import _compound_equal_weight_from_headline_pnls
from alpha_engine.stats_cleaner import headline_pnls_trade_and_symbol_capped


def test_headline_symbol_cap_scales_dominant_trx_bucket():
    picks = [{"symbol": "TRXUSDT", "pnl_pct": -98.4, "timestamp": "2026-01-01T00:00:00Z"}] * 10
    picks.append(
        {
            "symbol": "BTCUSDT",
            "pnl_pct": -1.6,
            "timestamp": "2026-01-02T00:00:00Z",
        }
    )
    h, meta = headline_pnls_trade_and_symbol_capped(
        picks, max_abs_per_trade=500.0, max_symbol_share_of_book=0.35
    )
    assert len(h) == len(picks)
    assert meta["symbol_cap_applied"] is True
    assert "TRXUSDT" in meta["scaled_symbols"]
    # Book after trade cap: -984 + -1.6 = -985.6; limit = 0.35 * 985.6 ~= 345
    trx_sum = sum(h[i] for i, p in enumerate(picks) if p["symbol"] == "TRXUSDT")
    assert abs(trx_sum) <= 345.1
    assert abs(sum(h)) < abs(-985.6)


def test_compound_uses_headline_pnls():
    picks = [
        {"symbol": "A", "pnl_pct": 10, "timestamp": "2026-01-01T00:00:00Z"},
        {"symbol": "B", "pnl_pct": -5, "timestamp": "2026-01-02T00:00:00Z"},
    ]
    ew_alt = _compound_equal_weight_from_headline_pnls(picks, [2.0, -5.0], max_pnl_pct=500.0)
    ew_base = _compound_equal_weight_from_headline_pnls(picks, [10.0, -5.0], max_pnl_pct=500.0)
    assert isinstance(ew_alt, float)
    assert ew_alt != ew_base
