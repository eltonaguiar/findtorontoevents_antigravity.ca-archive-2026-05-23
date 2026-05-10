"""
B13 — Per-asset-class HMM regime filter sidecar (default-OFF).

Controls:
  REGIME_FILTER_ENABLED=1     — activate the filter (default: 0 = off)
  REGIME_FILTER_LOG_ONLY=1    — shadow mode: log rejections, don't block (default: 1)
  REGIME_FILTER_CRYPTO_ENABLED=1 — enable CRYPTO class filtering (default: 0)

Design constraints:
  - Only CRYPTO has a confirmed regime-edge correlation from regime_report.json.
  - All other asset classes default to permissive (allow-all) stubs until per-class
    regime enrichment lands (future follow-up item).
  - A CHOPPY/RANGING/NEUTRAL regime does NOT block LONGs — only BEAR blocks LONGs
    and BULL blocks SHORTs for CRYPTO. This preserves the CHOPPY-is-ok behaviour
    observed in the existing CRYPTO short gate.
  - Regime data staleness >24h → warn and default to permissive (no blocking).
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

_REGIME_REPORT_PATH = Path(__file__).parent.parent / "data" / "regime_report.json"
_REGIME_STALENESS_HOURS = 24

# Allow matrix: per-class, per-regime, per-direction → True=allow, False=block.
# Non-CRYPTO classes are fully permissive stubs; CRYPTO reflects confirmed edge.
_ALLOW_MATRIX: Dict[str, Dict[str, Dict[str, bool]]] = {
    "CRYPTO": {
        "BULL":    {"LONG": True,  "SHORT": False},
        "BEAR":    {"LONG": False, "SHORT": True},
        "CHOPPY":  {"LONG": True,  "SHORT": True},
        "RANGING": {"LONG": True,  "SHORT": True},
        "NEUTRAL": {"LONG": True,  "SHORT": True},
    },
    # Permissive stubs — per-class regime enrichment is a future item
    "FOREX":     {r: {"LONG": True, "SHORT": True} for r in ("BULL", "BEAR", "CHOPPY", "RANGING", "NEUTRAL")},
    "EQUITY":    {r: {"LONG": True, "SHORT": True} for r in ("BULL", "BEAR", "CHOPPY", "RANGING", "NEUTRAL")},
    "COMMODITY": {r: {"LONG": True, "SHORT": True} for r in ("BULL", "BEAR", "CHOPPY", "RANGING", "NEUTRAL")},
    "FUTURES":   {r: {"LONG": True, "SHORT": True} for r in ("BULL", "BEAR", "CHOPPY", "RANGING", "NEUTRAL")},
    "ETF":       {r: {"LONG": True, "SHORT": True} for r in ("BULL", "BEAR", "CHOPPY", "RANGING", "NEUTRAL")},
    "BOND":      {r: {"LONG": True, "SHORT": True} for r in ("BULL", "BEAR", "CHOPPY", "RANGING", "NEUTRAL")},
}

_regime_cache: Optional[Dict[str, Any]] = None
_regime_cache_loaded_at: Optional[datetime] = None


def _load_regime() -> Optional[Dict[str, Any]]:
    """Return cached regime_report.json; refresh if older than 5 minutes."""
    global _regime_cache, _regime_cache_loaded_at
    now = datetime.now(timezone.utc)
    if (
        _regime_cache is not None
        and _regime_cache_loaded_at is not None
        and (now - _regime_cache_loaded_at).total_seconds() < 300
    ):
        return _regime_cache
    try:
        with open(_REGIME_REPORT_PATH) as fh:
            data = json.load(fh)
        _regime_cache = data
        _regime_cache_loaded_at = now
        return data
    except Exception as exc:
        logger.warning("regime_filter: failed to load regime_report.json: %s", exc)
        return None


def _regime_is_fresh(data: Dict[str, Any]) -> bool:
    """Return True if regime_report.json was written within _REGIME_STALENESS_HOURS."""
    ts_raw = data.get("timestamp") or data.get("generated_at") or ""
    if not ts_raw:
        return False
    try:
        ts = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        age_h = (datetime.now(timezone.utc) - ts).total_seconds() / 3600
        return age_h < _REGIME_STALENESS_HOURS
    except Exception:
        return False


def _normalize_direction(pick: Dict[str, Any]) -> str:
    raw = str(pick.get("direction") or pick.get("side") or "").upper()
    if raw in ("SELL", "SHORT"):
        return "SHORT"
    return "LONG"


def _normalize_asset_class(pick: Dict[str, Any]) -> str:
    return str(pick.get("asset_class") or "").upper()


def passes_regime_filter(pick: Dict[str, Any]) -> Optional[str]:
    """
    Return a rejection reason string if the pick should be blocked, else None.

    Callers wrap this in try/except ImportError so the gate degrades gracefully.
    When REGIME_FILTER_LOG_ONLY=1 (default), the function logs but still returns
    None (shadow mode — no blocking). Set REGIME_FILTER_LOG_ONLY=0 to enforce.
    """
    if os.environ.get("REGIME_FILTER_ENABLED", "0") != "1":
        return None

    asset_class = _normalize_asset_class(pick)
    if asset_class == "CRYPTO" and os.environ.get("REGIME_FILTER_CRYPTO_ENABLED", "0") != "1":
        return None
    if asset_class != "CRYPTO":
        # Non-CRYPTO classes are permissive stubs in v1
        return None

    log_only = os.environ.get("REGIME_FILTER_LOG_ONLY", "1") == "1"

    data = _load_regime()
    if data is None:
        logger.debug("regime_filter: no regime data; permissive")
        return None

    if not _regime_is_fresh(data):
        logger.warning(
            "regime_filter: regime_report.json is stale (>%dh); permissive for safety",
            _REGIME_STALENESS_HOURS,
        )
        return None

    regime = str(data.get("regime") or "NEUTRAL").upper()
    direction = _normalize_direction(pick)
    class_matrix = _ALLOW_MATRIX.get(asset_class, {})
    regime_row = class_matrix.get(regime, {"LONG": True, "SHORT": True})
    allowed = regime_row.get(direction, True)

    if not allowed:
        reason = (
            f"regime_filter: {asset_class} {direction} blocked in {regime} regime"
        )
        if log_only:
            logger.info("SHADOW %s (pick_id=%s)", reason, pick.get("id", "?"))
            return None
        return reason

    return None
