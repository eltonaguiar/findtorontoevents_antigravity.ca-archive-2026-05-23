"""Regression tests for smart_picks_engine._apply_winrate_filter.

Protects the 2026-04-11 wiring of winrate_filter_config.json into the pick
emission path. Covers:
- BUY→LONG / SELL→SHORT label normalization (unconditional, both modes)
- confidence gate (reject below min_confidence in strict mode)
- strategy blacklist (reject in strict mode)
- symbol blacklist (reject in strict mode)
- shadow mode lets everything through (with label normalization)
- missing config = no-op
"""
from __future__ import annotations

import importlib
import json
import os

import pytest


def _reload_engine(monkeypatch, config: dict | None, mode: str = "shadow"):
    """Reload smart_picks_engine with a temp config file + given mode.

    Returns the fresh module and the actual _apply_winrate_filter it exposes.
    """
    from pathlib import Path

    engine_mod = importlib.import_module("alpha_engine.smart_picks_engine")
    data_dir = Path(engine_mod.__file__).resolve().parent / "data"
    cfg_path = data_dir / "winrate_filter_config.json"

    # Snapshot original content so we can restore after the test.
    original = cfg_path.read_text(encoding="utf-8") if cfg_path.exists() else None
    try:
        if config is None:
            if cfg_path.exists():
                cfg_path.unlink()
        else:
            cfg_path.write_text(json.dumps(config), encoding="utf-8")

        monkeypatch.setenv("WINRATE_FILTER_MODE", mode)
        reloaded = importlib.reload(engine_mod)
        yield reloaded
    finally:
        if original is not None:
            cfg_path.write_text(original, encoding="utf-8")
        elif cfg_path.exists():
            cfg_path.unlink()
        # Reload one more time with original env/state to keep module clean for
        # subsequent tests.
        monkeypatch.delenv("WINRATE_FILTER_MODE", raising=False)
        importlib.reload(engine_mod)


@pytest.fixture
def cfg_basic():
    return {
        "version": "test-1.0",
        "thresholds": {"min_confidence": 0.8},
        "strategy_whitelist": [],
        "strategy_blacklist": ["volume_spike_breakout", "unknown"],
        "symbol_whitelist": [],
        "symbol_blacklist": ["BADCOIN"],
    }


def test_buy_label_normalized_to_long_in_shadow(monkeypatch, cfg_basic):
    gen = _reload_engine(monkeypatch, cfg_basic, "shadow")
    engine = next(gen)
    picks = [{"symbol": "BTCUSDT", "strategy": "rsi", "direction": "BUY", "confidence": 0.9}]
    out, stats = engine._apply_winrate_filter(picks)
    assert picks[0]["direction"] == "LONG"
    assert stats["label_normalized"] == 1
    assert stats["admitted"] == 1  # shadow lets it through
    next(gen, None)


def test_sell_label_normalized_to_short(monkeypatch, cfg_basic):
    gen = _reload_engine(monkeypatch, cfg_basic, "strict")
    engine = next(gen)
    picks = [{"symbol": "BTCUSDT", "strategy": "rsi", "direction": "SELL", "confidence": 0.9}]
    out, stats = engine._apply_winrate_filter(picks)
    assert picks[0]["direction"] == "SHORT"
    assert stats["label_normalized"] == 1
    next(gen, None)


def test_strict_rejects_low_confidence(monkeypatch, cfg_basic):
    gen = _reload_engine(monkeypatch, cfg_basic, "strict")
    engine = next(gen)
    picks = [
        {"symbol": "BTCUSDT", "strategy": "rsi", "direction": "LONG", "confidence": 0.55},
        {"symbol": "ETHUSDT", "strategy": "rsi", "direction": "LONG", "confidence": 0.85},
    ]
    out, stats = engine._apply_winrate_filter(picks)
    assert len(out) == 1
    assert out[0]["symbol"] == "ETHUSDT"
    assert stats["would_reject_low_conf"] == 1
    next(gen, None)


def test_shadow_keeps_low_confidence_but_logs(monkeypatch, cfg_basic):
    gen = _reload_engine(monkeypatch, cfg_basic, "shadow")
    engine = next(gen)
    picks = [
        {"symbol": "BTCUSDT", "strategy": "rsi", "direction": "LONG", "confidence": 0.55},
    ]
    out, stats = engine._apply_winrate_filter(picks)
    assert len(out) == 1  # passed through despite flag
    assert stats["would_reject_low_conf"] == 1
    next(gen, None)


def test_strict_rejects_blacklisted_strategy(monkeypatch, cfg_basic):
    gen = _reload_engine(monkeypatch, cfg_basic, "strict")
    engine = next(gen)
    picks = [
        {"symbol": "BTCUSDT", "strategy": "volume_spike_breakout", "direction": "LONG", "confidence": 0.9},
        {"symbol": "ETHUSDT", "strategy": "fear_greed_contrarian", "direction": "LONG", "confidence": 0.9},
    ]
    out, stats = engine._apply_winrate_filter(picks)
    assert len(out) == 1
    assert out[0]["symbol"] == "ETHUSDT"
    assert stats["would_reject_blacklist"] == 1
    next(gen, None)


def test_strict_rejects_blacklisted_symbol(monkeypatch, cfg_basic):
    gen = _reload_engine(monkeypatch, cfg_basic, "strict")
    engine = next(gen)
    picks = [
        {"symbol": "BINANCE:BADCOIN", "strategy": "rsi", "direction": "LONG", "confidence": 0.9},
        {"symbol": "BINANCE:GOODCOIN", "strategy": "rsi", "direction": "LONG", "confidence": 0.9},
    ]
    out, stats = engine._apply_winrate_filter(picks)
    assert len(out) == 1
    assert out[0]["symbol"] == "BINANCE:GOODCOIN"
    next(gen, None)


def test_missing_config_is_no_op(monkeypatch):
    gen = _reload_engine(monkeypatch, None, "strict")
    engine = next(gen)
    picks = [
        {"symbol": "BTCUSDT", "strategy": "rsi", "direction": "BUY", "confidence": 0.1},
    ]
    out, stats = engine._apply_winrate_filter(picks)
    # With no config file, filter is disabled — everything passes through
    # AND label normalization does NOT apply (no-op path).
    assert len(out) == 1
    assert stats["mode"] == "disabled"
    next(gen, None)
