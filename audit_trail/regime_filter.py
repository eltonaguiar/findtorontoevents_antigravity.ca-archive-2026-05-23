"""Per-asset-class regime filter sidecar (B13, default-OFF).

Reads alpha_engine/data/regime_report.json and returns a rejection reason
when a pick is directionally misaligned with the detected market regime.

Feature flags (all default-OFF → zero production impact until opted in):
    REGIME_FILTER_ENABLED=1          master switch
    REGIME_FILTER_CRYPTO_ENABLED=1   CRYPTO sub-gate (requires master ON)
    REGIME_FILTER_LOG_ONLY=1         shadow mode: log but do not block (default 1)

Activation sequence recommended by operator:
    1. Set REGIME_FILTER_ENABLED=1 + REGIME_FILTER_CRYPTO_ENABLED=1
       (LOG_ONLY defaults to 1 → shadow mode only)
    2. Monitor 7d of log output for false positives
    3. Set REGIME_FILTER_LOG_ONLY=0 to begin hard blocking

Non-CRYPTO asset classes are always permissive (all-allow stub matrix) pending
per-class regime enrichment in a future item.

Staleness guard: if regime_report.json is older than STALENESS_HOURS (default
24h), the sidecar is permissive (returns None for all picks).
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_REGIME_REPORT = REPO_ROOT / "alpha_engine" / "data" / "regime_report.json"

STALENESS_HOURS = 24

# CRYPTO allow-matrix: keyed (direction_upper, regime_upper) → allowed bool
# BULL regime blocks SHORTs; BEAR regime blocks LONGs; others allow both.
_CRYPTO_MATRIX: Dict[tuple, bool] = {
    ("LONG",  "BULL"):     True,
    ("SHORT", "BULL"):     False,
    ("LONG",  "BEAR"):     False,
    ("SHORT", "BEAR"):     True,
    ("LONG",  "CHOPPY"):   True,
    ("SHORT", "CHOPPY"):   True,
    ("LONG",  "RANGING"):  True,
    ("SHORT", "RANGING"):  True,
    ("LONG",  "NEUTRAL"):  True,
    ("SHORT", "NEUTRAL"):  True,
}

# Non-CRYPTO classes are permissive stubs (all allow) pending per-class work.
_NON_CRYPTO_ALLOW_ALL: bool = True


def _is_enabled() -> bool:
    return os.environ.get("REGIME_FILTER_ENABLED", "0") == "1"


def _is_log_only() -> bool:
    return os.environ.get("REGIME_FILTER_LOG_ONLY", "1") != "0"


def _crypto_enabled() -> bool:
    return os.environ.get("REGIME_FILTER_CRYPTO_ENABLED", "0") == "1"


def _load_regime(path: Path = _DEFAULT_REGIME_REPORT) -> Optional[Dict[str, Any]]:
    """Return regime dict or None on any error / staleness."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None

    # Staleness check — use regime_last_checked if available, else timestamp.
    ts_str = data.get("regime_last_checked") or data.get("timestamp")
    if ts_str:
        try:
            ts = datetime.fromisoformat(ts_str)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age = datetime.now(tz=timezone.utc) - ts
            if age > timedelta(hours=STALENESS_HOURS):
                logger.debug(
                    "regime_filter: regime_report.json is %.1fh old (> %dh) — permissive",
                    age.total_seconds() / 3600,
                    STALENESS_HOURS,
                )
                return None
        except (ValueError, TypeError):
            pass

    return data


def passes_regime_filter(
    pick: Dict[str, Any],
    _report_path: Path = _DEFAULT_REGIME_REPORT,
) -> Optional[str]:
    """Return a rejection reason string if the pick should be blocked, else None.

    None means "allowed to pass" (either feature is off, or pick is aligned).
    A string return is the block reason.  In LOG_ONLY mode this function always
    returns None even when it would block, but it logs the would-be block.
    """
    if not _is_enabled():
        return None

    asset_class = str(pick.get("asset_class") or pick.get("class") or "").upper()
    direction = str(pick.get("direction") or pick.get("side") or "LONG").upper()

    if asset_class == "CRYPTO":
        if not _crypto_enabled():
            return None

        regime_data = _load_regime(_report_path)
        if regime_data is None:
            # Permissive on missing / stale data
            return None

        regime = str(regime_data.get("regime") or "NEUTRAL").upper()
        allowed = _CRYPTO_MATRIX.get((direction, regime), True)

        if not allowed:
            reason = (
                f"regime_filter: CRYPTO {direction} blocked in {regime} regime"
            )
            if _is_log_only():
                logger.info("SHADOW %s (pick_id=%s)", reason, pick.get("id", "?"))
                return None
            return reason
        return None

    # Non-CRYPTO: permissive stub — all directions allowed in all regimes.
    return None
