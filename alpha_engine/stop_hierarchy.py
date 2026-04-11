"""
Multi-tier stop-loss hierarchy.

Implements the three-tier stop system from QUANT_FORENSIC_REVIEW_2026-04-11.md
sections 5.3 (three-tier stop system) and 5.4 (per-asset-class TP/SL table).

The legacy system used a fixed ``TP = 2.5 * ATR`` / ``SL = 1.5 * ATR`` across all
asset classes. Per the forensic review this is inadequate:

* CRYPTO: a 1.5 * ATR stop translates to ~4.5% which is too wide for scalps
  and kills intraday R:R.
* EQUITY: the realised SL_HIT average of -5.19% is ~2x the ATR target because
  of gaps, so EQUITY needs a wider TP/SL and a 7-day max-hold.
* FUTURES / ETF: blocked / paused pending strategy rework.

This module is a self-contained library. Consumers (scanner, executors,
``tiered_tp_executor``) must import ``compute_stop_hierarchy`` /
``update_trailing_stop`` / ``should_time_exit`` rather than re-implementing.

Three tiers
-----------
1. **Hard stop (Tier 1)** — ``entry -/+ sl_atr_mult * ATR``. NEVER moved.
2. **Trailing stop (Tier 2)** — activates once price has moved
   ``trail_activation_atr * ATR`` in favour of the position, then trails at
   ``trail_distance_atr * ATR`` from the running high (LONG) or low (SHORT).
3. **Time exit (Tier 3)** — if neither TP nor stops hit within
   ``max_hold_hours``, exit at market.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional


# ---------------------------------------------------------------------------
# Per-asset-class configuration (QUANT_FORENSIC_REVIEW §5.4)
# ---------------------------------------------------------------------------

STOP_HIERARCHY_CONFIG: dict = {
    "CRYPTO": {
        "tp_atr_mult": 2.0,
        "sl_atr_mult": 1.0,
        "trail_activation_atr": 1.0,
        "trail_distance_atr": 1.5,
        "max_hold_hours": 24,
    },
    "EQUITY": {
        # Wider targets to absorb gap risk; realised SL_HIT avg was -5.19% on
        # a 1.5*ATR nominal target, so we push TP to 3.0*ATR and SL to 2.0*ATR.
        "tp_atr_mult": 3.0,
        "sl_atr_mult": 2.0,
        "trail_activation_atr": 1.0,
        "trail_distance_atr": 1.5,
        "max_hold_hours": 168,  # 7 days
    },
    "FOREX_SCALP": {
        "tp_atr_mult": 1.5,
        "sl_atr_mult": 1.0,
        "trail_activation_atr": 1.0,
        "trail_distance_atr": 1.5,
        "max_hold_hours": 1,
    },
    "FOREX_SWING": {
        "tp_atr_mult": 2.5,
        "sl_atr_mult": 1.5,
        "trail_activation_atr": 1.0,
        "trail_distance_atr": 1.5,
        "max_hold_hours": 336,  # 14 days
    },
    "COMMODITY": {
        # 16-20 UTC session only — enforced by scanner, not by this module.
        "tp_atr_mult": 2.0,
        "sl_atr_mult": 1.0,
        "trail_activation_atr": 1.0,
        "trail_distance_atr": 1.5,
        "max_hold_hours": 1,
    },
    "BOND": {
        "tp_atr_mult": 2.5,
        "sl_atr_mult": 1.5,
        "trail_activation_atr": 1.0,
        "trail_distance_atr": 1.5,
        "max_hold_hours": 168,  # 7 days
    },
    "ETF": {
        # PAUSED per QUANT_FORENSIC_REVIEW §5.4 pending cohort rework.
        "tp_atr_mult": 2.5,
        "sl_atr_mult": 1.5,
        "trail_activation_atr": 1.0,
        "trail_distance_atr": 1.5,
        "max_hold_hours": 168,
        "status": "PAUSED",
    },
    "FUTURES": {
        # BLOCKED per QUANT_FORENSIC_REVIEW §5.4 — micro-futures scoring
        # hardening is still in flight.
        "tp_atr_mult": 2.0,
        "sl_atr_mult": 1.0,
        "trail_activation_atr": 1.0,
        "trail_distance_atr": 1.5,
        "max_hold_hours": 4,
        "status": "BLOCKED",
    },
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _normalize_asset_class(raw: str, timeframe: Optional[str] = None) -> str:
    """Map a raw asset-class + timeframe tuple to a STOP_HIERARCHY_CONFIG key.

    ``forex`` + ``1h`` / ``15m`` / ``5m`` → ``FOREX_SCALP``.
    ``forex`` + ``1d`` / ``4h`` / ``1w``  → ``FOREX_SWING``.
    Default forex (no timeframe) → ``FOREX_SCALP``.
    """
    if raw is None:
        return "CRYPTO"
    key = str(raw).strip().upper().replace("-", "_").replace(" ", "_")

    if key in ("FX", "FOREX"):
        if timeframe is None:
            return "FOREX_SCALP"
        tf = str(timeframe).strip().lower()
        swing_tfs = {"1d", "d", "daily", "4h", "240", "1w", "w", "weekly"}
        if tf in swing_tfs:
            return "FOREX_SWING"
        return "FOREX_SCALP"

    aliases = {
        "STOCK": "EQUITY",
        "STOCKS": "EQUITY",
        "EQUITIES": "EQUITY",
        "CRYPTOCURRENCY": "CRYPTO",
        "COIN": "CRYPTO",
        "COMMODITIES": "COMMODITY",
        "BONDS": "BOND",
        "FIXED_INCOME": "BOND",
        "FUND": "ETF",
        "ETFS": "ETF",
        "FUTURE": "FUTURES",
        "MICRO_FUTURES": "FUTURES",
    }
    return aliases.get(key, key)


def _direction(direction: str) -> int:
    """Return +1 for LONG, -1 for SHORT."""
    d = str(direction).strip().upper()
    if d in ("LONG", "BUY", "L", "+1", "1"):
        return 1
    if d in ("SHORT", "SELL", "S", "-1"):
        return -1
    raise ValueError(f"Unknown direction: {direction!r}")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def compute_stop_hierarchy(
    entry_price: float,
    direction: str,
    atr: float,
    asset_class: str,
) -> dict:
    """Compute the three-tier stop structure for a new position.

    Returns a dict with keys ``hard_stop``, ``take_profit``,
    ``trailing_activation_pct``, ``trailing_distance_pct``, ``max_hold_hours``.

    For ETF / FUTURES returns ``{"status": "PAUSED"|"BLOCKED", "reason": str}``.
    """
    if entry_price <= 0:
        raise ValueError(f"entry_price must be > 0, got {entry_price}")
    if atr <= 0:
        raise ValueError(f"atr must be > 0, got {atr}")

    key = _normalize_asset_class(asset_class)
    cfg = STOP_HIERARCHY_CONFIG.get(key)
    if cfg is None:
        raise KeyError(f"Unknown asset class: {asset_class!r} → {key!r}")

    status = cfg.get("status")
    if status == "BLOCKED":
        return {
            "status": "BLOCKED",
            "reason": (
                f"{key} is blocked per QUANT_FORENSIC_REVIEW §5.4 — "
                "no stop hierarchy emitted."
            ),
        }
    if status == "PAUSED":
        return {
            "status": "PAUSED",
            "reason": (
                f"{key} is paused per QUANT_FORENSIC_REVIEW §5.4 — "
                "no stop hierarchy emitted."
            ),
        }

    sign = _direction(direction)
    hard_stop = entry_price - sign * cfg["sl_atr_mult"] * atr
    take_profit = entry_price + sign * cfg["tp_atr_mult"] * atr

    trailing_activation_pct = (cfg["trail_activation_atr"] * atr) / entry_price
    trailing_distance_pct = (cfg["trail_distance_atr"] * atr) / entry_price

    return {
        "asset_class": key,
        "hard_stop": hard_stop,
        "take_profit": take_profit,
        "trailing_activation_pct": trailing_activation_pct,
        "trailing_distance_pct": trailing_distance_pct,
        "max_hold_hours": cfg["max_hold_hours"],
    }


def update_trailing_stop(
    current_price: float,
    entry_price: float,
    direction: str,
    atr: float,
    current_trail: Optional[float],
    asset_class: str,
) -> Optional[float]:
    """Advance the Tier-2 trailing stop.

    Rules:
    * Before the trail activation threshold (``trail_activation_atr * ATR``
      in favour), returns ``current_trail`` unchanged (usually ``None``).
    * Once active, proposes a new trail at
      ``current_price -/+ trail_distance_atr * ATR``.
    * The trail only ever moves in the favourable direction (up for LONG,
      down for SHORT). Never regresses.
    """
    if current_price <= 0 or entry_price <= 0 or atr <= 0:
        return current_trail

    key = _normalize_asset_class(asset_class)
    cfg = STOP_HIERARCHY_CONFIG.get(key)
    if cfg is None or cfg.get("status") in ("BLOCKED", "PAUSED"):
        return current_trail

    sign = _direction(direction)
    favourable_move = sign * (current_price - entry_price)
    activation_threshold = cfg["trail_activation_atr"] * atr

    if favourable_move < activation_threshold:
        # Not yet armed.
        return current_trail

    proposed = current_price - sign * cfg["trail_distance_atr"] * atr

    if current_trail is None:
        return proposed

    # Only move in the favourable direction.
    if sign > 0:
        return max(current_trail, proposed)
    return min(current_trail, proposed)


def should_time_exit(
    opened_at: str,
    asset_class: str,
    now: Optional[datetime] = None,
) -> bool:
    """Return True iff the position has exceeded its ``max_hold_hours``.

    ``opened_at`` is parsed as ISO-8601. Naive timestamps are treated as UTC.
    ETF / FUTURES (PAUSED / BLOCKED) return False — they should not even have
    open positions, and this function refuses to time-exit something it did
    not gate entry on.
    """
    key = _normalize_asset_class(asset_class)
    cfg = STOP_HIERARCHY_CONFIG.get(key)
    if cfg is None or cfg.get("status") in ("BLOCKED", "PAUSED"):
        return False

    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    ts = str(opened_at).strip()
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    try:
        opened_dt = datetime.fromisoformat(ts)
    except ValueError:
        return False
    if opened_dt.tzinfo is None:
        opened_dt = opened_dt.replace(tzinfo=timezone.utc)

    elapsed_hours = (now - opened_dt).total_seconds() / 3600.0
    return elapsed_hours >= cfg["max_hold_hours"]


__all__ = [
    "STOP_HIERARCHY_CONFIG",
    "compute_stop_hierarchy",
    "update_trailing_stop",
    "should_time_exit",
    "_normalize_asset_class",
]
