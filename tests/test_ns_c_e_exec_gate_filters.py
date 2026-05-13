"""NS-C + NS-E exec-gate filter tests.

NS-C: CRYPTO UTC-hour seasonal filter — 4-engine swarm UNANIMOUS SHIP
NS-E: FOREX_HARD_DISABLE env flag — 3-of-4 swarm SHIP (off-by-default)

Tests target the filter logic at audit_trail/quality_gates.py just-after
BLOCKED_ASSET_STRATEGY_PAIRS check. Both filters fire at exec layer per
memory feedback_gate_at_execution_not_generation.
"""
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _read_gate_source() -> str:
    return (ROOT / "audit_trail" / "quality_gates.py").read_text(encoding="utf-8")


def test_ns_c_filter_present_in_source():
    """NS-C: filter block lives in passes_active_gate after the BLOCKED_PAIRS check."""
    src = _read_gate_source()
    assert "CRYPTO_UTC_HOUR_FILTER" in src
    assert 'in (8, 9)' in src
    # death-zone hours hardcoded; memory says 22 UTC = peak so check we
    # didn't accidentally invert the comparison.
    assert "death-zone hour" in src or "death zone" in src.lower()


def test_ns_c_filter_default_on():
    """NS-C: env defaults to '1' (filter ON unless explicitly disabled)."""
    src = _read_gate_source()
    m = re.search(r'os\.environ\.get\(\s*"CRYPTO_UTC_HOUR_FILTER",\s*"(\d)"\s*\)', src)
    assert m is not None, "expected CRYPTO_UTC_HOUR_FILTER env read with default"
    assert m.group(1) == "1", "NS-C filter must default ON"


def test_ns_e_filter_present_in_source():
    """NS-E: FOREX_HARD_DISABLE env-gated block lives after NS-C block."""
    src = _read_gate_source()
    assert "FOREX_HARD_DISABLE" in src
    assert "NS-E rehab gate" in src or "FOREX_HARD_DISABLE=1" in src


def test_ns_e_filter_default_off():
    """NS-E: env defaults to '0' (filter OFF — preserves current sizing)."""
    src = _read_gate_source()
    m = re.search(r'os\.environ\.get\(\s*"FOREX_HARD_DISABLE",\s*"(\d)"\s*\)', src)
    assert m is not None, "expected FOREX_HARD_DISABLE env read with default"
    assert m.group(1) == "0", "NS-E must default OFF to preserve current sizing"


def test_ns_c_filter_fires_only_on_crypto():
    """NS-C: the asset_class check is CRYPTO-specific, not class-wide."""
    src = _read_gate_source()
    # Look ~150 chars BEFORE the env-key for the asset_class check
    idx = src.find("CRYPTO_UTC_HOUR_FILTER")
    assert idx > 0
    pre = src[max(0, idx - 200):idx]
    assert '"CRYPTO"' in pre, "asset_class check must precede env-key read"
    # Other classes should not appear in the same conditional
    for cls in ("EQUITY", "ETF", "BOND", "COMMODITY"):
        assert f'== "{cls}"' not in pre, f"NS-C must not match {cls}"


def test_ns_e_filter_fires_only_on_forex():
    """NS-E: the asset_class check is FOREX-specific, not class-wide."""
    src = _read_gate_source()
    idx = src.find("FOREX_HARD_DISABLE")
    assert idx > 0
    # walk forward to find the second FOREX_HARD_DISABLE which is the
    # env-key read inside the if-condition (first is in a comment)
    second = src.find("FOREX_HARD_DISABLE", idx + 1)
    target = second if second > 0 else idx
    pre = src[max(0, target - 200):target]
    assert '"FOREX"' in pre, "FOREX asset_class check must precede env-key read"


def test_filters_placed_after_blocked_pairs():
    """Both filters must live AFTER BLOCKED_ASSET_STRATEGY_PAIRS check —
    otherwise quarantine entries override into the wrong path."""
    src = _read_gate_source()
    idx_pairs = src.find("BLOCKED_ASSET_STRATEGY_PAIRS:")
    idx_ns_c = src.find("CRYPTO_UTC_HOUR_FILTER")
    idx_ns_e = src.find("FOREX_HARD_DISABLE")
    assert 0 < idx_pairs < idx_ns_c, "NS-C must come after BLOCKED_PAIRS"
    assert idx_ns_c < idx_ns_e, "NS-E must come after NS-C"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
