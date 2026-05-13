"""Tests confirming CRYPTO_SHORT_REGIME_GATE_ENABLED default flip to ON.

Verifies:
  - default-ON behavior (no env var set) blocks CRYPTO SHORTs in bull regime
  - explicit-OFF override (set to "0") restores legacy pass-through
  - non-CRYPTO assets are never blocked regardless of flag
  - LONG direction is never blocked regardless of flag
  - kill-switch CRYPTO_SHORT_DISABLED=1 still wins over regime gate
"""
from __future__ import annotations
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from audit_trail import quality_gates as qg


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch):
    for k in ("CRYPTO_SHORT_REGIME_GATE_ENABLED", "CRYPTO_SHORT_DISABLED"):
        monkeypatch.delenv(k, raising=False)
    yield


def _short_pick():
    return {
        "asset_class": "CRYPTO",
        "symbol": "BTCUSDT",
        "direction": "SHORT",
    }


def _long_pick():
    return {
        "asset_class": "CRYPTO",
        "symbol": "BTCUSDT",
        "direction": "LONG",
    }


def _non_crypto_short():
    return {
        "asset_class": "FOREX",
        "symbol": "EURUSD",
        "direction": "SHORT",
    }


def test_default_on_blocks_short_in_bull_regime(monkeypatch):
    """With no env override (gate now default-ON), bull regime blocks SHORTs."""
    monkeypatch.setattr(qg, "_is_crypto_bull_regime", lambda: True)
    reason = qg._crypto_short_gate_block_reason(_short_pick())
    assert reason == "crypto_short_blocked_in_bull_regime"


def test_default_on_passes_short_in_non_bull_regime(monkeypatch):
    """Bear/choppy regime → SHORTs pass through even with gate default-ON."""
    monkeypatch.setattr(qg, "_is_crypto_bull_regime", lambda: False)
    reason = qg._crypto_short_gate_block_reason(_short_pick())
    assert reason is None


def test_explicit_off_override_restores_pass_through(monkeypatch):
    """Setting env=0 explicitly disables the gate even in bull regime."""
    monkeypatch.setenv("CRYPTO_SHORT_REGIME_GATE_ENABLED", "0")
    monkeypatch.setattr(qg, "_is_crypto_bull_regime", lambda: True)
    reason = qg._crypto_short_gate_block_reason(_short_pick())
    assert reason is None


def test_non_crypto_short_never_blocked(monkeypatch):
    """FOREX/EQUITY SHORTs are not affected by the CRYPTO gate."""
    monkeypatch.setattr(qg, "_is_crypto_bull_regime", lambda: True)
    reason = qg._crypto_short_gate_block_reason(_non_crypto_short())
    assert reason is None


def test_crypto_long_never_blocked(monkeypatch):
    """LONG direction is never blocked by this gate."""
    monkeypatch.setattr(qg, "_is_crypto_bull_regime", lambda: True)
    reason = qg._crypto_short_gate_block_reason(_long_pick())
    assert reason is None


def test_kill_switch_wins_over_regime_gate(monkeypatch):
    """CRYPTO_SHORT_DISABLED=1 fires globally regardless of regime/gate."""
    monkeypatch.setenv("CRYPTO_SHORT_DISABLED", "1")
    monkeypatch.setattr(qg, "_is_crypto_bull_regime", lambda: False)
    reason = qg._crypto_short_gate_block_reason(_short_pick())
    assert reason == "crypto_short_killed_globally"


def test_default_on_string_value_one_is_truthy(monkeypatch):
    """Confirm env coerced to '1' is truthy and gate fires in bull."""
    monkeypatch.setenv("CRYPTO_SHORT_REGIME_GATE_ENABLED", "1")
    monkeypatch.setattr(qg, "_is_crypto_bull_regime", lambda: True)
    reason = qg._crypto_short_gate_block_reason(_short_pick())
    assert reason == "crypto_short_blocked_in_bull_regime"


def test_current_regime_state_is_choppy_no_op(monkeypatch):
    """Sanity: under current production regime state (CHOPPY/FLAT), the
    default-ON flip is a no-op for SHORT picks."""
    monkeypatch.setattr(qg, "_is_crypto_bull_regime", lambda: False)
    assert qg._crypto_short_gate_block_reason(_short_pick()) is None
