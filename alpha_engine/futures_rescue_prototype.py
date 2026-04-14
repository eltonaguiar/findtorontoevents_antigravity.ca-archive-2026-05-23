"""Futures Rescue Strategy Prototype (syntax-only; NOT wired to scanner).

Reproduces the top 3 backtested replacement strategies for the silent-dead
futures asset-class module. See ``futures_rescue_strategies.md`` at the repo
root for full spec, metrics, and rationale.

STRATEGIES (all daily bars, long-only, T+1 execution):
    1. donchian_55_20_gold  -- Donchian 55/20 breakout on GC=F
    2. hv_percentile_gold   -- HV percentile mean-reversion on GC=F + SMA200
                               trend filter + 8% hard stop
    3. driving_season_oil   -- Feb15 - May15 seasonal long on CL=F with
                               SMA100 trend filter + 10% hard stop

Backtest metrics (2018-01-02 -> 2026-04-09, 8.25 years, yfinance data):
    1. Donchian 55/20 Gold : trades=16 WR=62.5%  PF=5.42  DD=14.8%  Sharpe=0.64
    2. HV-MeanRev Gold v2  : trades=24 WR=62.5%  PF=3.25  DD=17.5%  Sharpe=0.86
    3. Driving-Season Oil  : trades=15 WR=46.7%  PF=2.73  DD=27.6%  Sharpe=0.46

IMPORTANT:
    This prototype is validated with ``py_compile`` only and is NOT wired into
    ``alpha_engine/scanner.py``, ``production_scanner.py``, or the dashboard
    pipeline. It is a reference implementation for review and walk-forward
    re-validation before any integration.

Author: research agent (2026-04-13)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Dict, Optional

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Data contract
# ---------------------------------------------------------------------------

REQUIRED_COLUMNS = ("open", "high", "low", "close", "volume")


def _validate_ohlcv(df: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"OHLCV frame missing columns: {missing}")
    if not isinstance(df.index, pd.DatetimeIndex):
        raise ValueError("OHLCV frame must have a DatetimeIndex")


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def apply_hard_stop(
    close: pd.Series, signal: pd.Series, stop_pct: float
) -> pd.Series:
    """Force-exit a long signal when drawdown from entry exceeds stop_pct.

    Re-entry is allowed on the next fresh long edge (signal was 0, now 1).
    """
    if stop_pct <= 0:
        return signal.copy()
    out = signal.astype(float).copy()
    in_pos = False
    entry_price: Optional[float] = None
    for i in range(len(close)):
        s = out.iloc[i]
        if not in_pos:
            if s > 0:
                in_pos = True
                entry_price = float(close.iloc[i])
        else:
            dd = float(close.iloc[i]) / float(entry_price) - 1.0  # type: ignore[operator]
            if dd < -stop_pct:
                out.iloc[i] = 0.0
                in_pos = False
                entry_price = None
                # Hold flat until next fresh long edge
                j = i + 1
                while j < len(close) and not (
                    out.iloc[j] > 0 and out.iloc[j - 1] == 0
                ):
                    out.iloc[j] = 0.0
                    j += 1
            elif s == 0:
                in_pos = False
                entry_price = None
    return out


# ---------------------------------------------------------------------------
# Strategy 1: Donchian 55/20 on Gold
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DonchianParams:
    entry_window: int = 55
    exit_window: int = 20


def donchian_55_20_gold(df: pd.DataFrame, params: DonchianParams = DonchianParams()) -> pd.Series:
    """Classic long-only Donchian breakout on GC=F.

    Entry: close > prior ``entry_window`` high
    Exit : close < prior ``exit_window`` low
    """
    _validate_ohlcv(df)
    upper = df["high"].rolling(params.entry_window).max().shift(1)
    lower = df["low"].rolling(params.exit_window).min().shift(1)
    close = df["close"]
    signal = pd.Series(0.0, index=close.index)
    in_pos = False
    for i in range(len(close)):
        if np.isnan(upper.iloc[i]) or np.isnan(lower.iloc[i]):
            continue
        c = float(close.iloc[i])
        if not in_pos and c > float(upper.iloc[i]):
            in_pos = True
        elif in_pos and c < float(lower.iloc[i]):
            in_pos = False
        signal.iloc[i] = 1.0 if in_pos else 0.0
    return signal


# ---------------------------------------------------------------------------
# Strategy 2: HV-Percentile Mean-Reversion on Gold
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class HVMeanRevParams:
    hv_window: int = 20
    lookback: int = 120
    low_pct: float = 20.0
    high_pct: float = 60.0
    trend_len: int = 200
    stop_pct: float = 0.08
    annualize: int = 252


def hv_percentile_gold(df: pd.DataFrame, params: HVMeanRevParams = HVMeanRevParams()) -> pd.Series:
    """Low-volatility long entry on GC=F with SMA200 trend filter + hard stop.

    - Compute annualized realized vol over ``hv_window``.
    - Percentile-rank it over trailing ``lookback``.
    - Long when pct < ``low_pct`` AND close > SMA(close, ``trend_len``).
    - Exit when pct > ``high_pct`` or 8% hard stop.
    """
    _validate_ohlcv(df)
    close = df["close"]
    ret = close.pct_change()
    hv = ret.rolling(params.hv_window).std() * math.sqrt(params.annualize)
    pct = hv.rolling(params.lookback).rank(pct=True) * 100.0
    trend = close > close.rolling(params.trend_len).mean()

    signal = pd.Series(0.0, index=close.index)
    in_pos = False
    for i in range(len(close)):
        p = pct.iloc[i]
        t = bool(trend.iloc[i]) if not pd.isna(trend.iloc[i]) else False
        if np.isnan(p):
            continue
        if not in_pos and p < params.low_pct and t:
            in_pos = True
        elif in_pos and p > params.high_pct:
            in_pos = False
        signal.iloc[i] = 1.0 if in_pos else 0.0

    return apply_hard_stop(close, signal, params.stop_pct)


# ---------------------------------------------------------------------------
# Strategy 3: Driving-Season Seasonal on WTI Crude
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DrivingSeasonParams:
    trend_len: int = 100
    stop_pct: float = 0.10
    start_month: int = 2
    start_day: int = 15
    end_month: int = 5
    end_day: int = 15


def driving_season_oil(df: pd.DataFrame, params: DrivingSeasonParams = DrivingSeasonParams()) -> pd.Series:
    """Feb15 - May15 seasonal long on CL=F with SMA100 filter + hard stop."""
    _validate_ohlcv(df)
    close = df["close"]
    idx = close.index
    sma = close.rolling(params.trend_len).mean()
    trend = (close > sma).fillna(False)

    m = idx.month
    d = idx.day
    in_season = (
        ((m == params.start_month) & (d >= params.start_day))
        | ((m > params.start_month) & (m < params.end_month))
        | ((m == params.end_month) & (d <= params.end_day))
    )
    signal = pd.Series(0.0, index=idx)
    signal[in_season & trend.values] = 1.0
    return apply_hard_stop(close, signal, params.stop_pct)


# ---------------------------------------------------------------------------
# Registry (for future wiring; not consumed by scanner today)
# ---------------------------------------------------------------------------

STRATEGY_REGISTRY: Dict[str, Callable[[pd.DataFrame], pd.Series]] = {
    "donchian_55_20_gold": lambda df: donchian_55_20_gold(df),
    "hv_percentile_gold": lambda df: hv_percentile_gold(df),
    "driving_season_oil": lambda df: driving_season_oil(df),
}

SYMBOL_MAP: Dict[str, str] = {
    "donchian_55_20_gold": "GC=F",
    "hv_percentile_gold": "GC=F",
    "driving_season_oil": "CL=F",
}


def list_strategies() -> Dict[str, str]:
    """Return strategy_name -> target symbol."""
    return dict(SYMBOL_MAP)
