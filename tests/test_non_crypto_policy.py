"""Tests for alpha_engine.non_crypto_policy symbol blocklist.

Added 2026-04-13 after cross-account paper-trading audit identified mass-deployed
losers that must not be re-deployed in the next cycle.
"""
from __future__ import annotations

import pytest

from alpha_engine.non_crypto_policy import (
    BLOCKED_SYMBOLS,
    evaluate_non_crypto_candidate,
    is_symbol_blocked,
)


@pytest.mark.parametrize(
    "symbol",
    [
        "NYMEX:NG1!",
        "CME_MINI:MNQ1!",
        "CME_MINI:MES1!",
        "NYSE:T",
        "BINANCE:FETUSDT",
    ],
)
def test_blocked_symbols_long_side(symbol: str) -> None:
    """All 5 audit-flagged symbols must be blocked on the LONG side."""
    assert is_symbol_blocked(symbol, "long") is True


def test_btcusdt_is_not_blocked() -> None:
    assert is_symbol_blocked("BTCUSDT", "long") is False
    assert is_symbol_blocked("BINANCE:BTCUSDT", "short") is False


def test_fetusdt_short_side_still_allowed() -> None:
    """FETUSDT is LONG-only blocked; SHORT side must remain valid."""
    assert is_symbol_blocked("BINANCE:FETUSDT", "long") is True
    assert is_symbol_blocked("BINANCE:FETUSDT", "short") is False


def test_bare_ticker_matches_qualified_key() -> None:
    """Callers passing 'FETUSDT' (no exchange prefix) should still hit the block."""
    assert is_symbol_blocked("FETUSDT", "long") is True
    assert is_symbol_blocked("T", "long") is True
    assert is_symbol_blocked("NG1!", "long") is True


def test_evaluate_non_crypto_candidate_rejects_blocked_symbol() -> None:
    """Blocklist must short-circuit the main evaluator."""
    result = evaluate_non_crypto_candidate(
        {
            "symbol": "NYSE:T",
            "direction": "LONG",
            "strategy": "quality-momentum-scout",
            "category": "equity",
            "confidence": 0.9,
            "rr": 2.0,
            "elite_score": 80,
            "forward_trades": 50,
            "forward_wr": 0.6,
        }
    )
    assert result["allowed"] is False
    assert "symbol_blocklisted" in result["reason"]


def test_blocklist_contains_expected_keys() -> None:
    expected = {
        "NYMEX:NG1!",
        "CME_MINI:MNQ1!",
        "CME_MINI:MES1!",
        "NYSE:T",
        "BINANCE:FETUSDT",
    }
    assert expected.issubset(set(BLOCKED_SYMBOLS.keys()))
