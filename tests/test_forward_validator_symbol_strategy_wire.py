from __future__ import annotations

from pathlib import Path

from alpha_engine import forward_validator as fv
from audit_trail import symbol_strategy_tracker as sst


def test_symbol_strategy_tracker_wire_no_closures():
    assert fv._update_symbol_strategy_tracker_from_closures([]) == 0


def test_symbol_strategy_tracker_wire_updates_each_closed_pick(monkeypatch, tmp_path: Path):
    calls = []

    def _fake_update(pick, conn):
        calls.append((pick.get("symbol"), pick.get("strategy")))

    monkeypatch.setattr(sst, "update_from_closed_pick", _fake_update)
    monkeypatch.setattr(fv, "DB_PATH", tmp_path / "wire_test.sqlite3")

    newly_closed = [
        {"symbol": "AAPL", "strategy": "value_screener", "pnl_pct": 0.02},
        {"symbol": "MSFT", "strategy": "swing_screener", "pnl_pct": -0.01},
    ]
    updated = fv._update_symbol_strategy_tracker_from_closures(newly_closed)
    assert updated == 2
    assert calls == [("AAPL", "value_screener"), ("MSFT", "swing_screener")]
