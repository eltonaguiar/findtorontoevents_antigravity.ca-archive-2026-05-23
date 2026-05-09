"""
Per-asset-class regime filter sidecar (B13).

Default-OFF: set REGIME_FILTER_ENABLED=1 to activate.
First activation is shadow-only (REGIME_FILTER_LOG_ONLY defaults to "1").
Only CRYPTO has confirmed regime-edge correlation; all other classes are
permissive stubs until per-class regime enrichment lands in a follow-up.

Env flags:
  REGIME_FILTER_ENABLED        "0" (master on/off)
  REGIME_FILTER_CRYPTO_ENABLED "1" (per-class flag; respected only when master=1)
  REGIME_FILTER_LOG_ONLY       "1" (shadow mode: log blocks but don't return False)
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

_REGIME_REPORT_PATH = Path(__file__).parent.parent / "data" / "regime_report.json"

# ALLOW_MATRIX[asset_class][regime][direction] -> True=pass, False=block
# Non-CRYPTO classes are fully permissive (all True) — no blocking until
# per-class regime data is available.
_ALLOW_MATRIX: Dict[str, Dict[str, Dict[str, bool]]] = {
    "CRYPTO": {
        "BULL":    {"LONG": True,  "SHORT": False},
        "BEAR":    {"LONG": False, "SHORT": True},
        "CHOPPY":  {"LONG": True,  "SHORT": True},
        "RANGING": {"LONG": True,  "SHORT": True},
        "NEUTRAL": {"LONG": True,  "SHORT": True},
    },
    "FOREX": {
        "BULL":    {"LONG": True, "SHORT": True},
        "BEAR":    {"LONG": True, "SHORT": True},
        "CHOPPY":  {"LONG": True, "SHORT": True},
        "RANGING": {"LONG": True, "SHORT": True},
        "NEUTRAL": {"LONG": True, "SHORT": True},
    },
    "COMMODITY": {
        "BULL":    {"LONG": True, "SHORT": True},
        "BEAR":    {"LONG": True, "SHORT": True},
        "CHOPPY":  {"LONG": True, "SHORT": True},
        "RANGING": {"LONG": True, "SHORT": True},
        "NEUTRAL": {"LONG": True, "SHORT": True},
    },
    "EQUITY": {
        "BULL":    {"LONG": True, "SHORT": True},
        "BEAR":    {"LONG": True, "SHORT": True},
        "CHOPPY":  {"LONG": True, "SHORT": True},
        "RANGING": {"LONG": True, "SHORT": True},
        "NEUTRAL": {"LONG": True, "SHORT": True},
    },
    "FUTURES": {
        "BULL":    {"LONG": True, "SHORT": True},
        "BEAR":    {"LONG": True, "SHORT": True},
        "CHOPPY":  {"LONG": True, "SHORT": True},
        "RANGING": {"LONG": True, "SHORT": True},
        "NEUTRAL": {"LONG": True, "SHORT": True},
    },
    "ETF": {
        "BULL":    {"LONG": True, "SHORT": True},
        "BEAR":    {"LONG": True, "SHORT": True},
        "CHOPPY":  {"LONG": True, "SHORT": True},
        "RANGING": {"LONG": True, "SHORT": True},
        "NEUTRAL": {"LONG": True, "SHORT": True},
    },
}

# Env flag names — per-class flags respected only when master is ON.
_CLASS_FLAGS = {
    "CRYPTO":    "REGIME_FILTER_CRYPTO_ENABLED",
    "FOREX":     "REGIME_FILTER_FOREX_ENABLED",
    "COMMODITY": "REGIME_FILTER_COMMODITY_ENABLED",
    "EQUITY":    "REGIME_FILTER_EQUITY_ENABLED",
    "FUTURES":   "REGIME_FILTER_FUTURES_ENABLED",
    "ETF":       "REGIME_FILTER_ETF_ENABLED",
}

# Per-class defaults: only CRYPTO defaults ON (when master is ON).
_CLASS_FLAG_DEFAULTS = {
    "CRYPTO":    "1",
    "FOREX":     "0",
    "COMMODITY": "0",
    "EQUITY":    "0",
    "FUTURES":   "0",
    "ETF":       "0",
}


def _read_regime() -> str:
    """Return the current global regime string, defaulting to CHOPPY on any error."""
    try:
        data = json.loads(_REGIME_REPORT_PATH.read_text())
        regime = str(data.get("regime", "CHOPPY")).upper()
        if regime not in ("BULL", "BEAR", "CHOPPY", "RANGING", "NEUTRAL"):
            return "CHOPPY"
        return regime
    except Exception:
        return "CHOPPY"


def _normalize_direction(pick: Dict[str, Any]) -> str:
    direction = str(pick.get("direction") or pick.get("signal_type") or "").upper()
    if direction in ("BUY",):
        direction = "LONG"
    elif direction in ("SELL",):
        direction = "SHORT"
    return direction


def passes_regime_filter(pick: Dict[str, Any]) -> Optional[str]:
    """
    Returns None if the pick passes the regime filter, or a block-reason string.

    Never raises — all errors are caught and return None (permissive on failure).
    Called from audit_trail/quality_gates.py:passes_active_gate (B13 hook).
    """
    try:
        if os.environ.get("REGIME_FILTER_ENABLED", "0") != "1":
            return None

        log_only = os.environ.get("REGIME_FILTER_LOG_ONLY", "1") == "1"

        asset_class = str(pick.get("asset_class") or "").upper()
        class_flag = _CLASS_FLAGS.get(asset_class)
        if class_flag is None:
            return None  # unknown class — permissive
        default = _CLASS_FLAG_DEFAULTS.get(asset_class, "0")
        if os.environ.get(class_flag, default) != "1":
            return None

        regime = _read_regime()
        direction = _normalize_direction(pick)
        if not direction:
            return None

        class_matrix = _ALLOW_MATRIX.get(asset_class, {})
        regime_row = class_matrix.get(regime, {})
        allowed = regime_row.get(direction, True)

        if not allowed:
            symbol = pick.get("symbol") or pick.get("ticker") or "unknown"
            reason = (
                f"regime_filter: {asset_class} {direction} blocked in {regime} regime"
                f" (symbol={symbol})"
            )
            if log_only:
                logger.info("REGIME_FILTER shadow block: %s", reason)
                return None
            return reason

        return None
    except Exception as exc:
        logger.debug("regime_filter error (permissive): %s", exc)
        return None
