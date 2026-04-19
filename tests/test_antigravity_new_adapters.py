from __future__ import annotations

import sys
import types

import pandas as pd

from alpha_engine.antigravity_strategies import (
    ANTIGRAVITY_STRATEGIES,
    ag_are_long,
    ag_rc_long,
    ag_sweep_short,
)

STUB_ENTRY = 100.0
STUB_LONG_TP = 103.0
STUB_LONG_SL = 98.5
STUB_SHORT_TP = 97.0
STUB_SHORT_SL = 101.5


def _market_df(rows: int = 120) -> pd.DataFrame:
    base = [100 + i * 0.25 for i in range(rows)]
    return pd.DataFrame(
        {
            "open": [b - 0.2 for b in base],
            "high": [b + 0.6 for b in base],
            "low": [b - 0.6 for b in base],
            "close": base,
            "volume": [1000 + i * 5 for i in range(rows)],
        }
    )


def _inject_strategy_module(monkeypatch, module_name: str, class_name: str, direction: str) -> None:
    module = types.ModuleType(module_name)

    class _Stub:
        def generate_signals(self, data, symbol="BTCUSDT"):
            return [
                {
                    "symbol": symbol,
                    "direction": direction,
                    "entry_price": STUB_ENTRY,
                    "take_profit": STUB_LONG_TP if direction in ("BUY", "LONG") else STUB_SHORT_TP,
                    "stop_loss": STUB_LONG_SL if direction in ("BUY", "LONG") else STUB_SHORT_SL,
                    "confidence": 0.71,
                    "reason": f"{class_name} stub signal",
                }
            ]

    setattr(module, class_name, _Stub)
    monkeypatch.setitem(sys.modules, module_name, module)


def test_ag_are_long_adapter_maps_signal(monkeypatch):
    _inject_strategy_module(monkeypatch, "baby_strategies.are_engine", "ARELongStrategy", "BUY")
    out = ag_are_long({"BTC-USD": _market_df()})

    assert len(out) == 1
    assert out[0]["strategy"] == "ag_are_long"
    assert out[0]["signal"] == "BUY"
    assert out[0]["symbol"] == "BTC-USD"


def test_ag_rc_long_adapter_maps_signal(monkeypatch):
    _inject_strategy_module(monkeypatch, "baby_strategies.rc_engine", "RCLongStrategy", "LONG")
    out = ag_rc_long({"ETH-USD": _market_df()})

    assert len(out) == 1
    assert out[0]["strategy"] == "ag_rc_long"
    assert out[0]["signal"] == "BUY"
    assert out[0]["symbol"] == "ETH-USD"


def test_ag_sweep_short_adapter_maps_signal(monkeypatch):
    _inject_strategy_module(monkeypatch, "baby_strategies.sweep_engine", "SweepShortStrategy", "SELL")
    out = ag_sweep_short({"SOL-USD": _market_df()})

    assert len(out) == 1
    assert out[0]["strategy"] == "ag_sweep_short"
    assert out[0]["signal"] == "SELL"
    assert out[0]["symbol"] == "SOL-USD"


def test_registry_contains_new_adapters():
    assert "ag_are_long" in ANTIGRAVITY_STRATEGIES
    assert "ag_rc_long" in ANTIGRAVITY_STRATEGIES
    assert "ag_sweep_short" in ANTIGRAVITY_STRATEGIES
