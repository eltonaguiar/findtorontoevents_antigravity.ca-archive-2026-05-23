"""
Crypto Realized Skewness Contrarian (Daily) — Baby Strategy
===========================================================

Asset class: Crypto majors (BTC, ETH, …)

Research:
- Harvey & Siddique (2000), "Conditional Skewness in Asset Pricing Tests"
  — time-varying skewness relates to risk premia; extreme negative realized skew
  often coincides with liquidity-driven overreaction that partially reverses.
- Bollen & Whaley (2004) — implied skew and investor demand; complements realized skew.

Idea:
- Estimate rolling skewness of daily log returns over a short window.
- When skew is severely negative (left-tail fear) *and* price is stretched vs a fast MA
  in a still-bullish longer trend, enter a tactical long (contrarian to the shock).

Entry:
- LONG when 20d return skew < threshold, close below SMA20 − k×ATR, but close > SMA200.

Exit:
- ATR-based TP/SL + max-hold (same convention as other baby strategies).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _coerce_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    return out


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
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


class CryptoRealizedSkewContrarianStrategy:
    NAME = "crypto_realized_skew_contrarian"
    DESCRIPTION = "Long tactical contrarian when rolling return skew is extremely negative in bull regime."
    ENTRY_RULES = (
        "skew20(log returns) < skew_floor AND close < SMA20 − 1.1×ATR14 AND close > SMA200"
    )
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Harvey & Siddique (2000) conditional skew; liquidity shock overreaction."
    EXPECTED_WR = "52-62%"
    EXPECTED_TRADES_PER_YEAR = "10-40 per symbol"

    def __init__(
        self,
        tp_atr_mult: float = 2.2,
        sl_atr_mult: float = 1.35,
        max_hold_days: int = 9,
        skew_window: int = 20,
        skew_floor: float = -0.85,
        stretch_atr: float = 1.1,
    ):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)
        self.skew_window = int(skew_window)
        self.skew_floor = float(skew_floor)
        self.stretch_atr = float(stretch_atr)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "BTC-USD") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close", "volume"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 280:
            return []

        close = df["close"].astype(float)
        log_ret = np.log(close / close.shift(1))
        skew = log_ret.rolling(self.skew_window, min_periods=self.skew_window).skew()

        atr = _atr(df, 14)
        sma20 = close.rolling(20, min_periods=20).mean()
        sma200 = close.rolling(200, min_periods=200).mean()

        signals: list[dict] = []
        for i in range(220, len(df)):
            if (
                pd.isna(skew.iloc[i])
                or pd.isna(atr.iloc[i])
                or pd.isna(sma20.iloc[i])
                or pd.isna(sma200.iloc[i])
            ):
                continue
            c = float(close.iloc[i])
            a = float(atr.iloc[i])
            if a <= 0:
                continue
            if float(skew.iloc[i]) >= self.skew_floor:
                continue
            if c >= float(sma20.iloc[i]) - self.stretch_atr * a:
                continue
            if c <= float(sma200.iloc[i]):
                continue

            tp = c + a * self.tp_atr_mult
            sl = c - a * self.sl_atr_mult
            signals.append(
                {
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": c,
                    "take_profit": float(tp),
                    "stop_loss": float(sl),
                    "strength": 64,
                    "reason": "Extreme negative realized skew + stretched vs SMA20 in SMA200 bull",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "timestamp": df.index[i],
                    "bar_index": i,
                }
            )

        return signals
