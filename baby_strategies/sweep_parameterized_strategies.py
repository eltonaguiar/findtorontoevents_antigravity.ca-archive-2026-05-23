"""
Parameterized strategy templates for mega-sweep (not standalone production files).

Each class exposes .NAME and .generate_signals(df, symbol) compatible with baby backtest simulators.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def coerce_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    return out


def atr_series(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    tr = pd.concat(
        [
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(period, min_periods=period).mean()


def rsi_series(close: pd.Series, period: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    ag = gain.rolling(period, min_periods=period).mean()
    al = loss.rolling(period, min_periods=period).mean()
    rs = ag / al.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


class SweepRsiTrendDipLong:
    """LONG: RSI < oversold, close > SMA200, optional volume confirmation."""

    def __init__(
        self,
        name: str,
        rsi_n: int,
        oversold: float,
        tp_atr: float,
        sl_atr: float,
        max_hold: int,
        vol_mult: float = 1.0,
    ):
        self.NAME = name
        self.rsi_n = rsi_n
        self.oversold = oversold
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr
        self.max_hold = max_hold
        self.vol_mult = vol_mult

    def generate_signals(self, df: pd.DataFrame, symbol: str = "") -> list[dict]:
        df = coerce_ohlcv(df)
        if not {"high", "low", "close"}.issubset(df.columns) or len(df) < 220:
            return []
        has_vol = "volume" in df.columns
        close = df["close"].astype(float)
        volume = df["volume"].astype(float) if has_vol else None
        vol_ma = volume.rolling(20, min_periods=20).mean() if has_vol else None
        atr = atr_series(df, 14)
        sma200 = close.rolling(200, min_periods=200).mean()
        rsi = rsi_series(close, self.rsi_n)
        signals: list[dict] = []
        for i in range(200, len(df)):
            if pd.isna(rsi.iloc[i]) or pd.isna(atr.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue
            if float(close.iloc[i]) <= float(sma200.iloc[i]):
                continue
            # First bounce from oversold (avoid firing every bar RSI stays low)
            if float(rsi.iloc[i - 1]) >= self.oversold:
                continue
            if float(rsi.iloc[i]) >= self.oversold:
                continue
            if float(rsi.iloc[i]) <= float(rsi.iloc[i - 1]):
                continue
            if has_vol and vol_ma is not None and float(vol_ma.iloc[i]) > 0:
                if float(volume.iloc[i]) < self.vol_mult * float(vol_ma.iloc[i]):
                    continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(c + a * self.tp_atr),
                    "stop_loss": float(c - a * self.sl_atr),
                    "strength": 55,
                    "reason": "sweep rsi trend dip",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )
        return signals


class SweepMaCrossLong:
    """LONG on bullish SMA cross (fast above slow), trend filter SMA200."""

    def __init__(self, name: str, fast: int, slow: int, tp_atr: float, sl_atr: float, max_hold: int):
        self.NAME = name
        self.fast = fast
        self.slow = slow
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr
        self.max_hold = max_hold

    def generate_signals(self, df: pd.DataFrame, symbol: str = "") -> list[dict]:
        df = coerce_ohlcv(df)
        if len(df) < self.slow + 50:
            return []
        close = df["close"].astype(float)
        af = close.rolling(self.fast, min_periods=self.fast).mean()
        sl = close.rolling(self.slow, min_periods=self.slow).mean()
        sma200 = close.rolling(200, min_periods=200).mean()
        atr = atr_series(df, 14)
        signals: list[dict] = []
        for i in range(self.slow + 5, len(df)):
            if pd.isna(af.iloc[i]) or pd.isna(sl.iloc[i]) or pd.isna(sma200.iloc[i]) or pd.isna(atr.iloc[i]):
                continue
            bull = float(af.iloc[i]) > float(sl.iloc[i]) and float(af.iloc[i - 1]) <= float(sl.iloc[i - 1])
            if not bull:
                continue
            if float(close.iloc[i]) <= float(sma200.iloc[i]):
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(c + a * self.tp_atr),
                    "stop_loss": float(c - a * self.sl_atr),
                    "strength": 55,
                    "reason": "sweep ma cross",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )
        return signals


class SweepBbRevertLong:
    """LONG: wick below lower BB, close back inside (liquidity-style)."""

    def __init__(self, name: str, bb_n: int, bb_std: float, tp_atr: float, sl_atr: float, max_hold: int):
        self.NAME = name
        self.bb_n = bb_n
        self.bb_std = bb_std
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr
        self.max_hold = max_hold

    def generate_signals(self, df: pd.DataFrame, symbol: str = "") -> list[dict]:
        df = coerce_ohlcv(df)
        if not {"high", "low", "close"}.issubset(df.columns) or len(df) < 220:
            return []
        close = df["close"].astype(float)
        low = df["low"].astype(float)
        mid = close.rolling(self.bb_n, min_periods=self.bb_n).mean()
        sd = close.rolling(self.bb_n, min_periods=self.bb_n).std(ddof=0)
        lo = mid - self.bb_std * sd
        sma200 = close.rolling(200, min_periods=200).mean()
        atr = atr_series(df, 14)
        signals: list[dict] = []
        for i in range(200, len(df)):
            if pd.isna(lo.iloc[i]) or pd.isna(atr.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue
            if float(close.iloc[i]) < 0.92 * float(sma200.iloc[i]):
                continue
            wick = float(low.iloc[i]) < float(lo.iloc[i])
            reclaim = float(close.iloc[i]) > float(lo.iloc[i])
            if wick and reclaim:
                c = float(close.iloc[i])
                a = float(atr.iloc[i])
                if a <= 0:
                    continue
                signals.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": c,
                        "take_profit": float(c + a * self.tp_atr),
                        "stop_loss": float(c - a * self.sl_atr),
                        "strength": 55,
                        "reason": "sweep bb revert",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )
        return signals


class SweepDonchianBreakLong:
    """LONG: SMA50>SMA200, close > prior N-day high, ADX filter."""

    def __init__(
        self,
        name: str,
        donchian_n: int,
        adx_min: float,
        tp_atr: float,
        sl_atr: float,
        max_hold: int,
    ):
        self.NAME = name
        self.donchian_n = donchian_n
        self.adx_min = adx_min
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr
        self.max_hold = max_hold

    def generate_signals(self, df: pd.DataFrame, symbol: str = "") -> list[dict]:
        df = coerce_ohlcv(df)
        if not {"high", "low", "close"}.issubset(df.columns) or len(df) < 260:
            return []
        high = df["high"].astype(float)
        close = df["close"].astype(float)
        sma50 = close.rolling(50, min_periods=50).mean()
        sma200 = close.rolling(200, min_periods=200).mean()
        prior_max = high.shift(1).rolling(self.donchian_n, min_periods=self.donchian_n).max()
        atr = atr_series(df, 14)

        high_s = df["high"].astype(float)
        low = df["low"].astype(float)
        c_prev = close.shift(1)
        tr = pd.concat(
            [high_s - low, (high_s - c_prev).abs(), (low - c_prev).abs()],
            axis=1,
        ).max(axis=1)
        atr14 = tr.rolling(14, min_periods=14).mean()
        up_move = high_s.diff()
        down_move = -low.diff()
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
        plus_di = 100 * pd.Series(plus_dm, index=df.index).rolling(14, min_periods=14).sum() / atr14.replace(0.0, np.nan)
        minus_di = 100 * pd.Series(minus_dm, index=df.index).rolling(14, min_periods=14).sum() / atr14.replace(0.0, np.nan)
        dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)).fillna(0.0)
        adx = dx.rolling(14, min_periods=14).mean()

        signals: list[dict] = []
        for i in range(220, len(df)):
            if pd.isna(prior_max.iloc[i]) or pd.isna(atr.iloc[i]) or pd.isna(adx.iloc[i]):
                continue
            if float(sma50.iloc[i]) <= float(sma200.iloc[i]):
                continue
            if float(adx.iloc[i]) < self.adx_min:
                continue
            if float(close.iloc[i]) <= float(prior_max.iloc[i]):
                continue
            if float(close.iloc[i - 1]) > float(prior_max.iloc[i - 1]):
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(c + a * self.tp_atr),
                    "stop_loss": float(c - a * self.sl_atr),
                    "strength": 55,
                    "reason": "sweep donchian break",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )
        return signals


class SweepRocMomentumLong:
    """LONG: ROC(n) > thresh and close > SMA100."""

    def __init__(self, name: str, roc_n: int, roc_min_pct: float, tp_atr: float, sl_atr: float, max_hold: int):
        self.NAME = name
        self.roc_n = roc_n
        self.roc_min_pct = roc_min_pct
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr
        self.max_hold = max_hold

    def generate_signals(self, df: pd.DataFrame, symbol: str = "") -> list[dict]:
        df = coerce_ohlcv(df)
        if len(df) < 220:
            return []
        close = df["close"].astype(float)
        roc = (close / close.shift(self.roc_n) - 1.0) * 100.0
        sma100 = close.rolling(100, min_periods=100).mean()
        atr = atr_series(df, 14)
        signals: list[dict] = []
        for i in range(200, len(df)):
            if pd.isna(roc.iloc[i]) or pd.isna(atr.iloc[i]) or pd.isna(sma100.iloc[i]):
                continue
            if float(roc.iloc[i]) < self.roc_min_pct:
                continue
            if float(roc.iloc[i - 1]) >= self.roc_min_pct:
                continue
            if float(close.iloc[i]) <= float(sma100.iloc[i]):
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(c + a * self.tp_atr),
                    "stop_loss": float(c - a * self.sl_atr),
                    "strength": 55,
                    "reason": "sweep roc mom",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )
        return signals


class SweepStochDipLong:
    """LONG: Stochastic K < oversold, %K crosses up, above SMA200."""

    def __init__(self, name: str, stoch_n: int, smooth_k: int, oversold: float, tp_atr: float, sl_atr: float, max_hold: int):
        self.NAME = name
        self.stoch_n = stoch_n
        self.smooth_k = smooth_k
        self.oversold = oversold
        self.tp_atr = tp_atr
        self.sl_atr = sl_atr
        self.max_hold = max_hold

    def generate_signals(self, df: pd.DataFrame, symbol: str = "") -> list[dict]:
        df = coerce_ohlcv(df)
        if not {"high", "low", "close"}.issubset(df.columns) or len(df) < 220:
            return []
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        lowest_low = low.rolling(self.stoch_n, min_periods=self.stoch_n).min()
        highest_high = high.rolling(self.stoch_n, min_periods=self.stoch_n).max()
        rng = (highest_high - lowest_low).replace(0.0, np.nan)
        k_raw = 100.0 * (close - lowest_low) / rng
        k = k_raw.rolling(self.smooth_k, min_periods=self.smooth_k).mean()
        sma200 = close.rolling(200, min_periods=200).mean()
        atr = atr_series(df, 14)
        signals: list[dict] = []
        for i in range(200, len(df)):
            if pd.isna(k.iloc[i]) or pd.isna(k.iloc[i - 1]) or pd.isna(atr.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue
            if float(close.iloc[i]) <= float(sma200.iloc[i]):
                continue
            cross_up = float(k.iloc[i - 1]) < self.oversold and float(k.iloc[i]) > float(k.iloc[i - 1])
            if not cross_up:
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(c + a * self.tp_atr),
                    "stop_loss": float(c - a * self.sl_atr),
                    "strength": 55,
                    "reason": "sweep stoch dip",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )
        return signals


def build_all_sweep_strategies() -> list[object]:
    """Return a large list of distinct parameterized strategy instances (~52 templates)."""
    out: list[object] = []

    # RSI grid (18)
    for rsi_n in (3, 5, 14):
        for os in (28.0, 35.0):
            for tp, sl, mh in ((2.2, 1.25, 10), (2.8, 1.4, 12), (3.2, 1.5, 14)):
                nm = f"sweep_rsi_trend_r{rsi_n}_os{int(os)}_tp{tp}_sl{sl}"
                out.append(SweepRsiTrendDipLong(nm, rsi_n, os, tp, sl, mh, vol_mult=1.0))

    # MA cross (6)
    for fast, slow in ((10, 50), (20, 100), (50, 200)):
        for tp, sl, mh in ((2.5, 1.3, 12), (3.5, 1.6, 18)):
            nm = f"sweep_ma_{fast}_{slow}_tp{tp}"
            out.append(SweepMaCrossLong(nm, fast, slow, tp, sl, mh))

    # BB revert (6)
    for bb_n, bstd in ((20, 2.0), (20, 2.2), (26, 2.0)):
        for tp, sl, mh in ((2.4, 1.3, 10), (2.8, 1.45, 12)):
            nm = f"sweep_bb_{bb_n}_std{bstd}_tp{tp}"
            out.append(SweepBbRevertLong(nm, bb_n, bstd, tp, sl, mh))

    # Donchian (6)
    for n in (10, 20, 55):
        for adx in (20.0,):
            for tp, sl, mh in ((2.5, 1.2, 8), (3.0, 1.4, 10)):
                nm = f"sweep_donch_{n}_adx{int(adx)}_tp{tp}"
                out.append(SweepDonchianBreakLong(nm, n, adx, tp, sl, mh))

    # ROC (8)
    for roc_n in (20, 60):
        for thresh in (4.0, 8.0):
            for tp, sl, mh in ((2.5, 1.3, 14), (3.0, 1.5, 16)):
                nm = f"sweep_roc_{roc_n}_t{thresh}_tp{tp}"
                out.append(SweepRocMomentumLong(nm, roc_n, thresh, tp, sl, mh))

    # Stochastic (8)
    for st_n in (10, 14):
        for os in (18.0, 22.0):
            for tp, sl, mh in ((2.2, 1.2, 8), (2.6, 1.35, 10)):
                nm = f"sweep_stoch_{st_n}_os{int(os)}_tp{tp}"
                out.append(SweepStochDipLong(nm, st_n, 3, os, tp, sl, mh))

    return out
