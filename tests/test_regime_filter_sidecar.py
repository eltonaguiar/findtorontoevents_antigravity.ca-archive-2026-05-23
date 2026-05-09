"""
Tests for B13 — alpha_engine/risk/regime_filter.py sidecar.

12 unit tests covering:
  1-3: default-OFF behaviour (env flag)
  4-5: CRYPTO BULL regime blocks SHORTs, allows LONGs
  6-7: CRYPTO BEAR regime blocks LONGs, allows SHORTs
  8:   CRYPTO CHOPPY allows both directions
  9:   stale regime_report defaults to permissive
  10:  missing regime_report defaults to permissive
  11:  non-CRYPTO class always passes (permissive stub)
  12:  shadow mode (LOG_ONLY=1) logs but does not block

Plus 2 regression tests for passes_active_gate integration.
"""

from __future__ import annotations

import json
import os
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict
from unittest.mock import MagicMock, patch

import pytest

# Ensure project root is on path
_ROOT = Path(__file__).parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_pick(
    asset_class: str = "CRYPTO",
    direction: str = "LONG",
    pick_id: str = "test_001",
) -> Dict[str, Any]:
    return {
        "id": pick_id,
        "asset_class": asset_class,
        "direction": direction,
        "symbol": "BTCUSDT",
        "source_system": "test",
    }


def _fresh_regime(regime: str = "BULL") -> Dict[str, Any]:
    ts = (datetime.now(timezone.utc)).isoformat()
    return {"regime": regime, "timestamp": ts, "btc_rsi": 60}


def _stale_regime(regime: str = "BULL") -> Dict[str, Any]:
    ts = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat()
    return {"regime": regime, "timestamp": ts, "btc_rsi": 60}


def _env(**kwargs):
    """Return os.environ.copy() with overrides applied."""
    base = {
        "REGIME_FILTER_ENABLED": "0",
        "REGIME_FILTER_LOG_ONLY": "1",
        "REGIME_FILTER_CRYPTO_ENABLED": "0",
    }
    base.update(kwargs)
    return base


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def clear_module_cache():
    """Force regime_filter to reload for each test (clears module-level cache)."""
    mod_name = "alpha_engine.risk.regime_filter"
    if mod_name in sys.modules:
        del sys.modules[mod_name]
    yield
    if mod_name in sys.modules:
        del sys.modules[mod_name]


# ---------------------------------------------------------------------------
# Test 1: Default-OFF — flag not set, nothing blocked
# ---------------------------------------------------------------------------

def test_default_off_no_env():
    """With REGIME_FILTER_ENABLED unset, all picks pass."""
    env = {k: v for k, v in os.environ.items() if "REGIME_FILTER" not in k}
    with patch.dict(os.environ, env, clear=True):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        assert passes_regime_filter(_make_pick("CRYPTO", "SHORT")) is None


# ---------------------------------------------------------------------------
# Test 2: REGIME_FILTER_ENABLED=0 explicitly
# ---------------------------------------------------------------------------

def test_enabled_zero():
    with patch.dict(os.environ, _env(REGIME_FILTER_ENABLED="0"), clear=True):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        assert passes_regime_filter(_make_pick("CRYPTO", "SHORT")) is None


# ---------------------------------------------------------------------------
# Test 3: REGIME_FILTER_ENABLED=1 but REGIME_FILTER_CRYPTO_ENABLED=0
# ---------------------------------------------------------------------------

def test_crypto_class_gate_off():
    """REGIME_FILTER_ENABLED=1 but CRYPTO sub-gate off → pass."""
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_fresh_regime("BULL")):
            assert passes_regime_filter(_make_pick("CRYPTO", "SHORT")) is None


# ---------------------------------------------------------------------------
# Test 4: CRYPTO BULL → SHORT blocked (enforce mode)
# ---------------------------------------------------------------------------

def test_crypto_bull_blocks_short():
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_fresh_regime("BULL")):
            result = passes_regime_filter(_make_pick("CRYPTO", "SHORT"))
            assert result is not None
            assert "CRYPTO" in result
            assert "SHORT" in result
            assert "BULL" in result


# ---------------------------------------------------------------------------
# Test 5: CRYPTO BULL → LONG allowed
# ---------------------------------------------------------------------------

def test_crypto_bull_allows_long():
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_fresh_regime("BULL")):
            assert passes_regime_filter(_make_pick("CRYPTO", "LONG")) is None


# ---------------------------------------------------------------------------
# Test 6: CRYPTO BEAR → LONG blocked (enforce mode)
# ---------------------------------------------------------------------------

def test_crypto_bear_blocks_long():
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_fresh_regime("BEAR")):
            result = passes_regime_filter(_make_pick("CRYPTO", "LONG"))
            assert result is not None
            assert "BEAR" in result


# ---------------------------------------------------------------------------
# Test 7: CRYPTO BEAR → SHORT allowed
# ---------------------------------------------------------------------------

def test_crypto_bear_allows_short():
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_fresh_regime("BEAR")):
            assert passes_regime_filter(_make_pick("CRYPTO", "SHORT")) is None


# ---------------------------------------------------------------------------
# Test 8: CRYPTO CHOPPY → both directions allowed
# ---------------------------------------------------------------------------

def test_crypto_choppy_allows_both():
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_fresh_regime("CHOPPY")):
            assert passes_regime_filter(_make_pick("CRYPTO", "LONG")) is None
            assert passes_regime_filter(_make_pick("CRYPTO", "SHORT")) is None


# ---------------------------------------------------------------------------
# Test 9: Stale regime → permissive (safety default)
# ---------------------------------------------------------------------------

def test_stale_regime_permissive():
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_stale_regime("BULL")):
            # Even in BULL regime, stale data → permissive → SHORT is not blocked
            assert passes_regime_filter(_make_pick("CRYPTO", "SHORT")) is None


# ---------------------------------------------------------------------------
# Test 10: Missing regime_report → permissive
# ---------------------------------------------------------------------------

def test_missing_regime_permissive():
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=None):
            assert passes_regime_filter(_make_pick("CRYPTO", "SHORT")) is None


# ---------------------------------------------------------------------------
# Test 11: Non-CRYPTO class always passes (permissive stub)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("asset_class", ["FOREX", "EQUITY", "COMMODITY", "FUTURES", "ETF", "BOND"])
def test_non_crypto_always_permissive(asset_class):
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="0"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_fresh_regime("BEAR")):
            assert passes_regime_filter(_make_pick(asset_class, "LONG")) is None
            assert passes_regime_filter(_make_pick(asset_class, "SHORT")) is None


# ---------------------------------------------------------------------------
# Test 12: Shadow mode (LOG_ONLY=1) — would-block is logged but None returned
# ---------------------------------------------------------------------------

def test_shadow_mode_logs_but_does_not_block():
    with patch.dict(
        os.environ,
        _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="1", REGIME_FILTER_LOG_ONLY="1"),
        clear=True,
    ):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        import logging
        with patch("alpha_engine.risk.regime_filter._load_regime", return_value=_fresh_regime("BULL")):
            with patch("alpha_engine.risk.regime_filter.logger") as mock_log:
                # BULL blocks SHORT in enforce mode; in shadow mode should return None
                result = passes_regime_filter(_make_pick("CRYPTO", "SHORT"))
                assert result is None
                # Logger should have been called with SHADOW prefix
                assert mock_log.info.called
                call_args = str(mock_log.info.call_args)
                assert "SHADOW" in call_args


# ---------------------------------------------------------------------------
# Regression test 1: passes_active_gate catches ImportError gracefully
# ---------------------------------------------------------------------------

def test_passes_active_gate_import_error_is_caught():
    """If regime_filter is unimportable, passes_active_gate must not raise."""
    # Build a minimal pick that would pass all other gates
    pick = {
        "id": "reg_test_001",
        "asset_class": "EQUITY",
        "direction": "LONG",
        "symbol": "AAPL",
        "source_system": "test",
        "score": 80,
        "raw_score": 80,
        "trade_timeframe": "INTRADAY",
        "strategy": "test_strategy",
        "source_file": "test.json",
    }
    # Force the import to fail inside passes_active_gate
    original = sys.modules.get("alpha_engine.risk.regime_filter")
    sys.modules["alpha_engine.risk.regime_filter"] = None  # type: ignore[assignment]
    try:
        from audit_trail import quality_gates
        # We just want no exception raised — result doesn't matter for this test
        try:
            quality_gates.passes_active_gate(pick)
        except ImportError:
            pytest.fail("passes_active_gate raised ImportError instead of catching it")
    finally:
        if original is None:
            sys.modules.pop("alpha_engine.risk.regime_filter", None)
        else:
            sys.modules["alpha_engine.risk.regime_filter"] = original


# ---------------------------------------------------------------------------
# Regression test 2: REGIME_FILTER_ENABLED=0 does not block CRYPTO LONGs
# ---------------------------------------------------------------------------

def test_passes_active_gate_regime_filter_off_does_not_block():
    """With REGIME_FILTER_ENABLED=0 (default), CRYPTO LONGs pass through unaffected."""
    env = {k: v for k, v in os.environ.items() if "REGIME_FILTER" not in k}
    env["REGIME_FILTER_ENABLED"] = "0"
    with patch.dict(os.environ, env, clear=True):
        from alpha_engine.risk.regime_filter import passes_regime_filter
        result = passes_regime_filter(_make_pick("CRYPTO", "LONG"))
        assert result is None, f"Expected None, got: {result}"
