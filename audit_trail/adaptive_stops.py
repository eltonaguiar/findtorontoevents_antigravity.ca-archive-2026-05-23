"""
Asset-class-aware TP/SL distance calibration for audit dashboard picks.

Non-crypto instruments typically have lower daily range as a fraction of price than
major crypto pairs. Using crypto-tuned percentage stops on equities/FX can place
stops inside normal noise bands. This module supplies (tp_pct, sl_pct, atr_tp_mult,
atr_sl_mult) used by dashboard_generator._vol_aware_tp_sl.

All values are deterministic configuration — no synthetic prices.
"""

from __future__ import annotations

import math
from typing import Any

# tier -> (tp_pct, sl_pct, atr_tp_mult, atr_sl_mult); R:R enforced later in caller
_CRYPTO_VOL_TIER_DEFAULTS: dict[str, tuple[float, float, float, float]] = {
    "LOW": (0.020, 0.0315, 1.0, 1.5),
    "MID": (0.028, 0.0315, 1.4, 1.5),
    "HIGH": (0.035, 0.0315, 1.6, 1.5),
    "DEFAULT": (0.025, 0.0315, 1.5, 1.5),
}

# Wider SL vs prior single DEFAULT for non-crypto (was same as crypto DEFAULT)
_NON_CRYPTO_DEFAULTS: dict[str, tuple[float, float, float, float]] = {
    "EQUITY": (0.028, 0.052, 2.2, 2.4),
    "STOCK": (0.028, 0.052, 2.2, 2.4),
    "FOREX": (0.018, 0.032, 1.4, 1.6),
    "FX": (0.018, 0.032, 1.4, 1.6),
    "ETF": (0.022, 0.045, 1.9, 2.1),
    "COMMODITY": (0.024, 0.048, 2.0, 2.2),
    "COMMODITIES": (0.024, 0.048, 2.0, 2.2),
    "BOND": (0.012, 0.022, 1.0, 1.2),
    "DEFAULT": (0.025, 0.048, 2.0, 2.2),
}


def _norm_ac(asset_class: str) -> str:
    return str(asset_class or "").strip().upper() or "DEFAULT"


def get_vol_tier_percentages(
    symbol: str,
    asset_class: str,
    *,
    crypto_tier: str,
) -> tuple[float, float, float, float]:
    """
    Return (tp_pct, sl_pct, atr_tp_mult, atr_sl_mult) for vol-aware TP/SL.

    `crypto_tier` is one of LOW/MID/HIGH/DEFAULT from dashboard crypto tier map.
    """
    ac = _norm_ac(asset_class)
    if ac == "CRYPTO":
        tier = str(crypto_tier or "DEFAULT").upper()
        return _CRYPTO_VOL_TIER_DEFAULTS.get(tier, _CRYPTO_VOL_TIER_DEFAULTS["DEFAULT"])
    return _NON_CRYPTO_DEFAULTS.get(ac, _NON_CRYPTO_DEFAULTS["DEFAULT"])


def calculate_adaptive_stop(
    entry: float,
    atr: float,
    asset_class: str,
    regime: str,
    vix: float | None = None,
) -> tuple[float | None, float | None, float]:
    """
    Absolute SL/TP prices from ATR (LONG bias in return tuple: tp above, sl below).

    Returns (take_profit, stop_loss, risk_reward). (None, None, rr) if R:R < 1.2.
    """
    if entry <= 0 or atr <= 0 or not math.isfinite(entry) or not math.isfinite(atr):
        return (None, None, 0.0)

    ac = _norm_ac(asset_class)
    base = _NON_CRYPTO_DEFAULTS.get(ac, _NON_CRYPTO_DEFAULTS["DEFAULT"])
    tp_pct, sl_pct, mtp, msl = base

    reg = str(regime or "").upper()
    if reg in ("BEAR", "BEARISH", "DOWN"):
        msl *= 1.25
        mtp *= 0.9
    elif reg in ("CHOP", "CHOPPY", "RANGE", "RANGING"):
        msl *= 0.92
        mtp *= 1.05

    if ac in ("EQUITY", "STOCK", "ETF") and vix is not None and math.isfinite(vix):
        if vix > 30:
            msl *= 1.35
        elif vix < 12:
            msl *= 0.88

    tp_dist = max(atr * mtp, entry * tp_pct * 0.5)
    sl_dist = max(atr * msl, entry * sl_pct * 0.5)

    if sl_dist <= 0:
        return (None, None, 0.0)
    rr = tp_dist / sl_dist
    if rr < 1.2:
        tp_dist = sl_dist * 1.2
        rr = tp_dist / sl_dist

    tp = entry + tp_dist
    sl = entry - sl_dist
    return (round(tp, 8), round(sl, 8), round(rr, 4))
