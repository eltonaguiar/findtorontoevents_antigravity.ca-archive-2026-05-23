"""
ATR-Adaptive Stop/Take-Profit — Volatility-Adjusted Trade Geometry.

Addresses HEDGE_FUND_LEVEL_ROOT_CAUSE_ANALYSIS.md:
Fixed TP/SL percentages don't work across volatility regimes.
A 1.5% TP on EURUSD is meaningless when daily ATR is 0.5%.

Industry standard: ATR-based stops adapt to current market conditions.
- Stop = entry ± N × ATR
- Take-Profit = entry ± M × ATR (where M/N = reward:risk ratio)

Usage:
    from audit_trail.atr_adaptive_stops import (
        compute_atr_stops,
        validate_atr_geometry,
        atr_risk_reward_ratio,
    )
"""

from __future__ import annotations
import logging
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ATRStops:
    """ATR-derived stop loss and take profit levels."""
    entry: float
    atr: float
    atr_multiplier_sl: float   # N in: stop = entry ± N × ATR
    atr_multiplier_tp: float   # M in: tp = entry ± M × ATR
    stop_loss: float
    take_profit: float
    risk_reward_ratio: float
    atr_pct: float             # ATR as % of entry price
    asset_class: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entry": self.entry,
            "atr": round(self.atr, 6),
            "atr_pct": round(self.atr_pct, 4),
            "atr_multiplier_sl": self.atr_multiplier_sl,
            "atr_multiplier_tp": self.atr_multiplier_tp,
            "stop_loss": round(self.stop_loss, 6),
            "take_profit": round(self.take_profit, 6),
            "risk_reward_ratio": round(self.risk_reward_ratio, 4),
        }


# ── ATR MULTIPLIER DEFAULTS BY ASSET CLASS ────────────────────────────
# These are starting points. The system should learn optimal multipliers
# from closed-pick MFE/MAE data over time.
ATR_MULTIPLIERS: Dict[str, Dict[str, float]] = {
    # Crypto: high vol → wider stops (2-3× ATR for SL, 3-5× for TP)
    "CRYPTO": {"sl": 2.0, "tp": 3.5, "label": "Crypto (2× ATR SL, 3.5× TP)"},
    "MEMECOIN": {"sl": 2.5, "tp": 4.0, "label": "Meme (2.5× ATR SL, 4× TP)"},
    # Forex: tighter vol → tighter stops (1.5× ATR SL, 2.5× TP)
    "FOREX": {"sl": 1.5, "tp": 2.5, "label": "Forex (1.5× ATR SL, 2.5× TP)"},
    # Equities: moderate vol
    "EQUITY": {"sl": 1.8, "tp": 3.0, "label": "Equity (1.8× ATR SL, 3× TP)"},
    "STOCK": {"sl": 1.8, "tp": 3.0, "label": "Stock (1.8× ATR SL, 3× TP)"},
    # ETFs: lower vol
    "ETF": {"sl": 1.5, "tp": 2.5, "label": "ETF (1.5× ATR SL, 2.5× TP)"},
    # Bonds: very low vol → very tight
    "BOND": {"sl": 1.2, "tp": 2.0, "label": "Bond (1.2× ATR SL, 2× TP)"},
    # Commodities: moderate-high vol
    "COMMODITY": {"sl": 2.0, "tp": 3.0, "label": "Commodity (2× ATR SL, 3× TP)"},
    # Futures: similar to underlying
    "FUTURES": {"sl": 2.0, "tp": 3.0, "label": "Futures (2× ATR SL, 3× TP)"},
}


def compute_atr_stops(
    entry: float,
    atr: float,
    direction: str,
    asset_class: str = "CRYPTO",
    atr_multiplier_sl: Optional[float] = None,
    atr_multiplier_tp: Optional[float] = None,
) -> ATRStops:
    """Compute ATR-based stop loss and take profit.

    Args:
        entry: Entry price
        atr: Average True Range (14-period daily ATR typically)
        direction: "LONG" or "SHORT"
        asset_class: Asset class for default multipliers
        atr_multiplier_sl: Override default SL multiplier
        atr_multiplier_tp: Override default TP multiplier

    Returns:
        ATRStops with computed levels.
    """
    if entry <= 0 or atr <= 0:
        return ATRStops(
            entry=entry, atr=atr, atr_multiplier_sl=0, atr_multiplier_tp=0,
            stop_loss=0, take_profit=0, risk_reward_ratio=0,
            atr_pct=0, asset_class=asset_class,
        )

    # Get multipliers
    ac_key = str(asset_class or "CRYPTO").upper()
    defaults = ATR_MULTIPLIERS.get(ac_key, ATR_MULTIPLIERS["CRYPTO"])
    sl_mult = atr_multiplier_sl if atr_multiplier_sl is not None else defaults["sl"]
    tp_mult = atr_multiplier_tp if atr_multiplier_tp is not None else defaults["tp"]

    atr_pct = (atr / entry) * 100.0
    d = str(direction or "").upper()

    if d in ("LONG", "BUY"):
        stop_loss = entry - (sl_mult * atr)
        take_profit = entry + (tp_mult * atr)
    elif d in ("SHORT", "SELL"):
        stop_loss = entry + (sl_mult * atr)
        take_profit = entry - (tp_mult * atr)
    else:
        return ATRStops(
            entry=entry, atr=atr, atr_multiplier_sl=sl_mult, atr_multiplier_tp=tp_mult,
            stop_loss=0, take_profit=0, risk_reward_ratio=0,
            atr_pct=atr_pct, asset_class=asset_class,
        )

    # Risk:reward ratio
    risk = abs(entry - stop_loss)
    reward = abs(take_profit - entry)
    rr = reward / max(0.0001, risk)

    return ATRStops(
        entry=entry, atr=atr, atr_multiplier_sl=sl_mult, atr_multiplier_tp=tp_mult,
        stop_loss=round(stop_loss, 6), take_profit=round(take_profit, 6),
        risk_reward_ratio=round(rr, 4), atr_pct=round(atr_pct, 4),
        asset_class=asset_class,
    )


def validate_atr_geometry(
    pick: Dict[str, Any],
    atr: Optional[float] = None,
) -> Tuple[bool, str]:
    """Validate that a pick's TP/SL are ATR-appropriate.

    If ATR is not provided, uses the pick's stored ATR or computes from
    the existing TP/SL geometry.

    Returns (is_valid, reason).
    """
    entry = float(pick.get("entry_price") or 0)
    tp = float(pick.get("take_profit") or 0)
    sl = float(pick.get("stop_loss") or 0)
    direction = str(pick.get("direction") or pick.get("signal_type") or "").upper()
    ac = str(pick.get("asset_class") or "CRYPTO").upper()

    if entry <= 0 or tp <= 0 or sl <= 0:
        return True, "missing_geometry_skip"  # Can't validate, let through

    if atr is None or atr <= 0:
        # Estimate ATR from the stop distance
        if direction in ("LONG", "BUY"):
            implied_atr = abs(entry - sl) / 2.0  # Assume 2× ATR default
        else:
            implied_atr = abs(sl - entry) / 2.0
        atr = implied_atr if implied_atr > 0 else entry * 0.02  # Fallback: 2% of entry

    atr_pct = (atr / entry) * 100.0

    # Check if stops are too tight (SL < 1× ATR)
    if direction in ("LONG", "BUY"):
        sl_distance = abs(entry - sl)
    else:
        sl_distance = abs(sl - entry)

    sl_atr_multiple = sl_distance / max(0.0001, atr)

    if sl_atr_multiple < 0.8:
        return False, f"sl_too_tight: SL={sl_atr_multiple:.1f}×ATR (< 0.8× minimum — triggers on noise)"

    # Check if stops are too wide (> 4× ATR for non-meme, > 5× for meme)
    max_mult = 5.0 if ac in ("MEMECOIN", "CRYPTO_MEME") else 4.0
    if sl_atr_multiple > max_mult:
        return False, f"sl_too_wide: SL={sl_atr_multiple:.1f}×ATR (> {max_mult}× maximum)"

    # Check R:R
    risk = sl_distance
    reward = abs(take_profit - entry) if direction in ("LONG", "BUY") else abs(entry - take_profit)
    rr = reward / max(0.0001, risk)

    if rr < 1.2:
        return False, f"rr_too_low: R:R={rr:.2f} (< 1.2 minimum)"

    return True, f"atr_ok: SL={sl_atr_multiple:.1f}×ATR, R:R={rr:.2f}"


def atr_risk_reward_ratio(
    entry: float,
    atr: float,
    direction: str,
    asset_class: str = "CRYPTO",
) -> float:
    """Quick helper: compute ATR-implied R:R for a given entry and ATR."""
    stops = compute_atr_stops(entry, atr, direction, asset_class)
    return stops.risk_reward_ratio
