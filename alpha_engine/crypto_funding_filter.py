"""Crypto funding-rate regime filter (standalone, not wired into scanner).

Purpose
-------
Gate out LONG crypto picks when perpetual-swap funding is overheated AND price
action does not confirm the leverage. Designed as a *post-scanner* filter: the
scanner produces picks, this module decides whether to forward them to
execution.

Motivation
----------
BNBUSDT 0% WR drain identified on 2026-04-05 was driven by a "funding trap"
regime: funding rate pegged at OKX cap (~0.01% / 8h) for sustained periods
while price drifted sideways. Walk-forward backtest (2026-01-08..04-13,
calibration first 50% / test last 50%) with 4h momentum-breakout entries shows:

    BNB-USDT-SWAP  base 34.2% -> filtered 42.9% WR  (+8.7pp OOS, 49 trades)
    BTC-USDT-SWAP  unchanged (calibration: elasticity >= 0, filter not applied)
    ETH-USDT-SWAP  base 43.5% -> filtered 40.5% WR  (-3.0pp, edge unstable)
    SOL-USDT-SWAP  unchanged  (elasticity -2.7pp, not activated)
    ADA-USDT-SWAP  unchanged  (elasticity -0.2pp, not activated)

In-sample, the filter lifts BNBUSDT from 39.2% -> 48.9% WR (+9.7pp), clearing
the 46.2% HIGH_CONVICTION baseline by +2.7pp. The filter correctly leaves
other symbols untouched because their high-funding cohort is not loss-making.

Key design principle
--------------------
Per-symbol funding elasticity (WR-high-funding - WR-low-funding) is computed
from recent history. The filter only activates for symbols where elasticity
is materially negative (<= -5pp), i.e. symbols where crowded leverage is a
contrarian negative. This prevents false positives on BTC/SOL/ADA.

Usage
-----
    from alpha_engine.crypto_funding_filter import should_trade

    ok, score, reason = should_trade(
        symbol="BNBUSDT",
        side="LONG",
        funding_rate_now=0.00010,       # 0.01% per 8h (OKX current)
        funding_rate_avg3=0.00009,      # mean of last 3 funding periods
        funding_p75=0.00008,            # 75th percentile of 90-day history
        funding_p90=0.00010,            # 90th percentile of 90-day history
        high_funding_wr_cal=0.33,       # calibration WR when funding>=p75
        low_funding_wr_cal=0.73,        # calibration WR when funding<p75
        close=650.0,
        high_24h=655.0,
        return_24h=0.012,               # 1.2% 24h return
    )
    if not ok:
        logger.info("Dropped %s (%s): %s", symbol, side, reason)

The caller (a thin wrapper, NOT scanner.py) is responsible for providing the
market-data inputs. This module is pure-python with zero external deps and
no network I/O.
"""

from __future__ import annotations
from typing import Optional, Tuple

# Activation threshold: only filter symbols where high-funding cohort underperforms
# low-funding cohort by >= 5pp in the calibration window.
ELASTICITY_ACTIVATION_PP: float = -5.0

# Hard-block rule parameters
HARD_BLOCK_MAX_24H_RETURN: float = 0.03  # 3% — legit breakouts have stronger moves

# Soft-block rule parameters
SOFT_BLOCK_MAX_24H_RETURN: float = 0.02  # 2%
SOFT_BLOCK_HIGH_PROX: float = 0.02       # within 2% of trailing 24h high


def _elasticity(high_wr: Optional[float], low_wr: Optional[float]) -> float:
    if high_wr is None or low_wr is None:
        return 0.0
    return 100.0 * (high_wr - low_wr)


def should_trade(
    symbol: str,
    side: str,
    funding_rate_now: Optional[float],
    funding_rate_avg3: Optional[float],
    funding_p75: Optional[float],
    funding_p90: Optional[float],
    high_funding_wr_cal: Optional[float],
    low_funding_wr_cal: Optional[float],
    close: Optional[float],
    high_24h: Optional[float],
    return_24h: Optional[float],
) -> Tuple[bool, float, str]:
    """Decide whether to forward a crypto LONG pick given funding conditions.

    Returns
    -------
    (allow, score, reason)
        allow: True if the pick should pass through.
        score: Confidence score in [0.0, 1.0]. 1.0 = pristine, 0.0 = blocked.
        reason: Short tag explaining the decision.
    """
    # SHORT picks bypass — the filter is calibrated for LONGs only
    if side.upper() != "LONG":
        return True, 1.0, "not_long_bypass"

    # Any missing input → fail open (do not drop picks on data gaps)
    required = (
        funding_rate_now, funding_rate_avg3, funding_p75, funding_p90,
        close, high_24h, return_24h,
    )
    if any(x is None for x in required):
        return True, 0.8, "insufficient_data_allow"

    # Symbol-selective activation: only apply if calibration elasticity is negative
    elast_pp = _elasticity(high_funding_wr_cal, low_funding_wr_cal)
    if elast_pp > ELASTICITY_ACTIVATION_PP:
        return True, 1.0, f"elasticity_{elast_pp:+.1f}pp_not_activated"

    # Hard block: funding in top decile AND price not actually breaking out
    if funding_rate_now >= funding_p90 and return_24h <= HARD_BLOCK_MAX_24H_RETURN:
        return False, 0.0, "hard_block_overheat_no_breakout"

    # Soft block: persistent high funding + chasing trailing high + weak return
    if funding_rate_now >= funding_p75 and funding_rate_avg3 >= funding_p75:
        if high_24h > 0 and (high_24h - close) / high_24h < SOFT_BLOCK_HIGH_PROX:
            if return_24h <= SOFT_BLOCK_MAX_24H_RETURN:
                return False, 0.15, "soft_block_leverage_trap"

    # Allowed, confidence grades down as funding approaches p90
    if funding_p90 > 0:
        cushion = max(0.0, (funding_p90 - funding_rate_now) / funding_p90)
        score = 0.6 + 0.4 * min(1.0, cushion)
    else:
        score = 0.85
    return True, score, "allow"


def funding_regime_tag(
    funding_rate_now: Optional[float],
    funding_rate_avg3: Optional[float],
    funding_p75: Optional[float],
    funding_p90: Optional[float],
) -> str:
    """Label the current funding regime for logging/dashboard purposes.

    Aligns with perp-funding-basis skill framework but uses per-symbol
    percentiles instead of absolute thresholds (more robust when funding
    is pegged at exchange caps, as on BNB/ADA).
    """
    if funding_rate_now is None or funding_p75 is None or funding_p90 is None:
        return "unknown"
    if funding_rate_now >= funding_p90:
        if funding_rate_avg3 is not None and funding_rate_avg3 >= funding_p75:
            return "overheated_long_persistent"
        return "overheated_long_transient"
    if funding_rate_now >= funding_p75:
        return "elevated_long"
    if funding_rate_now <= -abs(funding_p75):
        return "overheated_short"
    return "neutral"


if __name__ == "__main__":  # pragma: no cover — manual smoke test only
    # BNB funding-trap example
    ok, score, reason = should_trade(
        symbol="BNBUSDT", side="LONG",
        funding_rate_now=0.00010, funding_rate_avg3=0.00009,
        funding_p75=0.00008, funding_p90=0.00010,
        high_funding_wr_cal=0.33, low_funding_wr_cal=0.73,
        close=650.0, high_24h=655.0, return_24h=0.010,
    )
    print(f"BNB trap case: allow={ok} score={score:.2f} reason={reason}")

    # BTC healthy breakout (high funding but strong 24h return)
    ok, score, reason = should_trade(
        symbol="BTCUSDT", side="LONG",
        funding_rate_now=0.00009, funding_rate_avg3=0.00008,
        funding_p75=0.00006, funding_p90=0.00009,
        high_funding_wr_cal=0.43, low_funding_wr_cal=0.42,  # elasticity ~+1pp
        close=72000.0, high_24h=72100.0, return_24h=0.045,
    )
    print(f"BTC breakout case: allow={ok} score={score:.2f} reason={reason}")
