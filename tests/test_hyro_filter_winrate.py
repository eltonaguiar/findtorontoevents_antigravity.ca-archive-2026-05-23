"""Regression tests for tools.hyro_filter_from_dashboard._apply_hyro_winrate_filter.

Mirrors tests/test_winrate_filter_smart_picks.py to keep hyrotrader and
smart_picks in lockstep. If these tests pass but the smart_picks tests
regress, the two filter implementations have drifted.
"""
from __future__ import annotations

import importlib
import json

import pytest


def _reload_hyro_with_config(monkeypatch, config: dict | None, mode: str = "shadow"):
    from pathlib import Path

    mod = importlib.import_module("tools.hyro_filter_from_dashboard")
    cfg_path = (
        Path(mod.__file__).resolve().parent.parent
        / "alpha_engine" / "data" / "winrate_filter_config.json"
    )
    original = cfg_path.read_text(encoding="utf-8") if cfg_path.exists() else None
    try:
        if config is None:
            if cfg_path.exists():
                cfg_path.unlink()
        else:
            cfg_path.write_text(json.dumps(config), encoding="utf-8")

        monkeypatch.setenv("WINRATE_FILTER_MODE", mode)
        reloaded = importlib.reload(mod)
        yield reloaded
    finally:
        if original is not None:
            cfg_path.write_text(original, encoding="utf-8")
        elif cfg_path.exists():
            cfg_path.unlink()
        monkeypatch.delenv("WINRATE_FILTER_MODE", raising=False)
        importlib.reload(mod)


@pytest.fixture
def cfg():
    return {
        "version": "test",
        "thresholds": {"min_confidence": 0.8},
        "strategy_whitelist": [],
        "strategy_blacklist": ["volume_spike_breakout", "unknown"],
        "symbol_whitelist": [],
        "symbol_blacklist": ["BADCOIN"],
    }


def test_buy_label_normalized(monkeypatch, cfg):
    gen = _reload_hyro_with_config(monkeypatch, cfg, "shadow")
    mod = next(gen)
    picks = [{"symbol": "BTCUSDT", "strategy": "rsi", "direction": "BUY", "confidence": 0.9}]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    assert picks[0]["direction"] == "LONG"
    assert stats["label_normalized"] == 1
    assert len(out) == 1  # shadow mode admits
    next(gen, None)


def test_strict_rejects_low_confidence(monkeypatch, cfg):
    gen = _reload_hyro_with_config(monkeypatch, cfg, "strict")
    mod = next(gen)
    picks = [
        {"symbol": "BTCUSDT", "strategy": "rsi", "direction": "LONG", "confidence": 0.55},
        {"symbol": "ETHUSDT", "strategy": "rsi", "direction": "LONG", "confidence": 0.85},
    ]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    assert [p["symbol"] for p in out] == ["ETHUSDT"]
    assert stats["would_reject_low_conf"] == 1
    next(gen, None)


def test_strict_rejects_blacklisted_strategy(monkeypatch, cfg):
    gen = _reload_hyro_with_config(monkeypatch, cfg, "strict")
    mod = next(gen)
    picks = [
        {"symbol": "BTCUSDT", "strategy": "volume_spike_breakout", "direction": "LONG", "confidence": 0.9},
        {"symbol": "ETHUSDT", "strategy": "momentum_scalper", "direction": "LONG", "confidence": 0.9},
    ]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    assert [p["symbol"] for p in out] == ["ETHUSDT"]
    next(gen, None)


def test_strict_rejects_blacklisted_symbol(monkeypatch, cfg):
    gen = _reload_hyro_with_config(monkeypatch, cfg, "strict")
    mod = next(gen)
    picks = [
        {"symbol": "BINANCE:BADCOIN", "strategy": "rsi", "direction": "LONG", "confidence": 0.9},
        {"symbol": "BINANCE:GOODCOIN", "strategy": "rsi", "direction": "LONG", "confidence": 0.9},
    ]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    assert [p["symbol"] for p in out] == ["BINANCE:GOODCOIN"]
    next(gen, None)


def test_strict_rejects_hyro_hard_blocked_strategy(monkeypatch, cfg):
    gen = _reload_hyro_with_config(monkeypatch, cfg, "strict")
    mod = next(gen)
    picks = [
        {"symbol": "APTUSDT", "strategy": "enhanced_ml_A_xgboost", "direction": "LONG", "confidence": 0.9},
        {"symbol": "ETHUSDT", "strategy": "momentum_scalper", "direction": "LONG", "confidence": 0.9},
    ]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    assert [p["symbol"] for p in out] == ["ETHUSDT"]
    assert stats["would_reject_blacklist"] == 1
    next(gen, None)


def test_strict_rejects_hyro_hard_blocked_symbol(monkeypatch, cfg):
    gen = _reload_hyro_with_config(monkeypatch, cfg, "strict")
    mod = next(gen)
    picks = [
        {"symbol": "SHIBUSDT", "strategy": "momentum_scalper", "direction": "LONG", "confidence": 0.9},
        {"symbol": "BINANCE:GOODCOIN", "strategy": "momentum_scalper", "direction": "LONG", "confidence": 0.9},
    ]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    assert [p["symbol"] for p in out] == ["BINANCE:GOODCOIN"]
    assert stats["would_reject_blacklist"] == 1
    next(gen, None)


def test_shadow_lets_low_conf_through(monkeypatch, cfg):
    gen = _reload_hyro_with_config(monkeypatch, cfg, "shadow")
    mod = next(gen)
    picks = [
        {"symbol": "BTCUSDT", "strategy": "rsi", "direction": "LONG", "confidence": 0.55},
    ]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    assert len(out) == 1
    assert stats["would_reject_low_conf"] == 1
    next(gen, None)


def test_missing_config_is_disabled(monkeypatch):
    gen = _reload_hyro_with_config(monkeypatch, None, "strict")
    mod = next(gen)
    picks = [{"symbol": "BTCUSDT", "strategy": "x", "direction": "BUY", "confidence": 0.1}]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    assert stats["mode"] == "disabled"
    assert len(out) == 1
    next(gen, None)


def test_side_field_also_normalized(monkeypatch, cfg):
    # Hyro picks sometimes use `side` instead of `direction`
    gen = _reload_hyro_with_config(monkeypatch, cfg, "strict")
    mod = next(gen)
    picks = [{"symbol": "BTCUSDT", "strategy": "rsi", "side": "BUY", "confidence": 0.9}]
    out, stats = mod._apply_hyro_winrate_filter(picks)
    # The filter writes the normalized value to `direction`, preserving `side`
    assert picks[0].get("direction") == "LONG"
    next(gen, None)
