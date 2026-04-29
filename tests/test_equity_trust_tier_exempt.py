"""
Tests for the opt-in EQUITY trust-tier exemption (2026-04-29).

Per round 2 4-AI panel verdict (reports/ai_round2_synthesis_2026_04_29.md
Finding 2), the trust-tier gate is INVERTED on EQUITY:

  EQUITY UNTRUSTED: n=185, WR 58.9%, sum +$246.23 (TOP)
  EQUITY BANNED:    n=143, WR 47.6%, sum  +$51.05 (positive!)
  EQUITY RELIABLE:  n= 26, WR 61.5%, sum  -$10.51 (LOSING)

CRYPTO behaves normally (RELIABLE +$107, BANNED -$57). The trust model is
overfit to CRYPTO mean-reversion and misfires on EQUITY momentum picks.

Safety: default-off env-flag EQUITY_TRUST_TIER_EXEMPT_ENABLED.
  - Flag OFF (default): legacy behavior — EQUITY BANNED is blocked.
  - Flag ON: EQUITY picks bypass the trust-tier gate.
  - CRYPTO behavior is NEVER altered, regardless of the flag.
"""

import os
from datetime import datetime, timezone

import pytest

import audit_trail.quality_gates as qg
from audit_trail.quality_gates import passes_active_gate


def _equity_pick(**overrides):
    """Build an EQUITY pick that would otherwise pass the active gate."""
    pick = {
        "id": "eq-1",
        "symbol": "AAPL",
        "asset_class": "EQUITY",
        "source_system": "alpha_engine",
        "strategy": "alpha_engine_momo_v3",
        "status": "OPEN",
        "direction": "LONG",
        "entry_price": 100.0,
        "take_profit": 110.0,
        "stop_loss": 95.0,
        "score": 65,
        "elite_score": None,
        "trust_score": 6,
        "trust_label": "MODERATE",
        "trust_tier": "RELIABLE",
        "confidence": 0.85,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_tier": "PROVEN",
    }
    pick.update(overrides)
    return pick


def _crypto_pick(**overrides):
    """Build a CRYPTO pick that would otherwise pass the active gate."""
    pick = {
        "id": "cr-1",
        "symbol": "BTCUSDT",
        "asset_class": "CRYPTO",
        "source_system": "pm_whale_signals",
        "strategy": "pm_whale_0xeee92f",
        "status": "OPEN",
        "direction": "LONG",
        "entry_price": 100.0,
        "take_profit": 110.0,
        "stop_loss": 95.0,
        "score": 65,
        "elite_score": None,
        "trust_score": 6,
        "trust_label": "MODERATE",
        "trust_tier": "RELIABLE",
        "confidence": 0.88,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_tier": "PROVEN",
    }
    pick.update(overrides)
    return pick


@pytest.fixture(autouse=True)
def _clear_flag(monkeypatch):
    """Each test starts with the flag explicitly cleared."""
    monkeypatch.delenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", raising=False)
    yield


def test_default_env_flag_is_off():
    """Env-flag default is '0' (i.e., absence reads as off)."""
    # The implementation reads via os.environ.get(...,"0"); when unset it
    # MUST evaluate to "0" so back-compat is preserved.
    assert os.environ.get("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "0") == "0"


def test_equity_banned_blocked_when_flag_off_default():
    """Default off: EQUITY BANNED stays blocked (back-compat)."""
    pick = _equity_pick(trust_tier="BANNED")
    assert passes_active_gate(pick) is False


def test_equity_avoid_blocked_when_flag_off_default():
    """Default off: EQUITY AVOID stays blocked (back-compat)."""
    pick = _equity_pick(trust_tier="AVOID")
    assert passes_active_gate(pick) is False


def test_equity_untrusted_blocked_when_flag_off_default():
    """Default off: EQUITY UNTRUSTED stays blocked (back-compat).

    UNTRUSTED is in BLOCKED_ACTIVE_TRUST_TIERS today, so the legacy gate
    rejects it. The panel verdict notes UNTRUSTED is the TOP performer on
    EQUITY (WR 58.9% sum +$246), but we keep legacy behavior unless the
    flag is explicitly enabled.
    """
    pick = _equity_pick(trust_tier="UNTRUSTED")
    assert passes_active_gate(pick) is False


def test_equity_banned_passes_when_flag_on(monkeypatch):
    """Flag ON: EQUITY BANNED passes the trust-tier gate."""
    monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "1")
    pick = _equity_pick(trust_tier="BANNED")
    assert passes_active_gate(pick) is True


def test_equity_untrusted_passes_when_flag_on(monkeypatch):
    """Flag ON: EQUITY UNTRUSTED passes (this is the target — top WR cohort)."""
    monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "1")
    pick = _equity_pick(trust_tier="UNTRUSTED")
    assert passes_active_gate(pick) is True


def test_equity_avoid_passes_when_flag_on(monkeypatch):
    """Flag ON: EQUITY AVOID also passes (full bypass for EQUITY)."""
    monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "1")
    pick = _equity_pick(trust_tier="AVOID")
    assert passes_active_gate(pick) is True


def test_crypto_banned_blocked_when_flag_off():
    """CRYPTO BANNED is blocked when flag is OFF (control)."""
    pick = _crypto_pick(trust_tier="BANNED")
    assert passes_active_gate(pick) is False


def test_crypto_banned_blocked_when_flag_on(monkeypatch):
    """CRYPTO BANNED is STILL blocked when flag is ON — flag is EQUITY-only.

    This is the most important safety test: enabling the EQUITY exemption
    must NOT alter CRYPTO behavior. The trust model is correctly calibrated
    for crypto; the exemption is a surgical bypass for EQUITY only.
    """
    monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "1")
    pick = _crypto_pick(trust_tier="BANNED")
    assert passes_active_gate(pick) is False


def test_crypto_untrusted_blocked_when_flag_on(monkeypatch):
    """CRYPTO UNTRUSTED is STILL blocked when flag is ON (CRYPTO unchanged)."""
    monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "1")
    pick = _crypto_pick(trust_tier="UNTRUSTED")
    assert passes_active_gate(pick) is False


def test_crypto_avoid_blocked_when_flag_on(monkeypatch):
    """CRYPTO AVOID is STILL blocked when flag is ON (CRYPTO unchanged)."""
    monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "1")
    pick = _crypto_pick(trust_tier="AVOID")
    assert passes_active_gate(pick) is False


def test_equity_reliable_passes_regardless_of_flag():
    """EQUITY RELIABLE is not in the blocked set — passes either way."""
    pick = _equity_pick(trust_tier="RELIABLE")
    assert passes_active_gate(pick) is True


def test_equity_reliable_passes_with_flag_on(monkeypatch):
    """EQUITY RELIABLE still passes when flag is ON (no regression)."""
    monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "1")
    pick = _equity_pick(trust_tier="RELIABLE")
    assert passes_active_gate(pick) is True


def test_flag_string_zero_is_off(monkeypatch):
    """Explicit '0' string disables the bypass (treated as off)."""
    monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", "0")
    pick = _equity_pick(trust_tier="BANNED")
    assert passes_active_gate(pick) is False


def test_flag_other_values_are_off(monkeypatch):
    """Only literal '1' enables the bypass; other values are treated as off."""
    for val in ("true", "yes", "ON", "2", " 1 "):
        monkeypatch.setenv("EQUITY_TRUST_TIER_EXEMPT_ENABLED", val)
        pick = _equity_pick(trust_tier="BANNED")
        assert (
            passes_active_gate(pick) is False
        ), f"Expected non-'1' value {val!r} to leave the gate ENABLED"
