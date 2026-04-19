"""
Equity ATR Gap Reclaim (Daily) - Baby Strategy
==============================================

Asset class focus: Large-cap equities and broad ETFs

Idea:
- Large downside gaps in structurally healthy names often mean-revert when the
  session closes strong (close > open), indicating failed panic continuation.

Entry:
- LONG when open gaps down by at least 1 ATR vs previous close,
  then closes above open (reclaim day), with trend filter.

Exit:
- ATR TP/SL with max-hold safety.
"""

from __future__ import annotations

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


class EquityAtrGapReclaimStrategy:
    NAME = "equity_atr_gap_reclaim"
    DESCRIPTION = "Downside ATR gap with same-day reclaim in healthy trend."
    ENTRY_RULES = "Gap-down >= 1.0 ATR and close > open while above 200-day trend floor."
    EXIT_RULES = "ATR TP/SL + max-hold."
    ACADEMIC_SOURCE = "Short-horizon reversal around overreaction and opening-gap literature."
    EXPECTED_WR = "54-64%"
    EXPECTED_TRADES_PER_YEAR = "6-20 per symbol"

    def __init__(self, tp_atr_mult: float = 2.0, sl_atr_mult: float = 1.3, max_hold_days: int = 9):
        self.tp_atr_mult = float(tp_atr_mult)
        self.sl_atr_mult = float(sl_atr_mult)
        self.max_hold_days = int(max_hold_days)

    def generate_signals(self, df: pd.DataFrame, symbol: str = "SPY") -> list[dict]:
        df = _coerce_ohlcv(df)
        required = {"open", "high", "low", "close"}
        if not required.issubset(set(df.columns)):
            return []
        if len(df) < 260:
            return []

        open_ = df["open"].astype(float)
        close = df["close"].astype(float)
        atr = _atr(df, 14)
        sma200 = close.rolling(200, min_periods=200).mean()

        signals: list[dict] = []
        for i in range(220, len(df)):
            if pd.isna(atr.iloc[i]) or pd.isna(sma200.iloc[i]):
                continue
            if float(atr.iloc[i]) <= 0:
                continue

            prev_close = float(close.iloc[i - 1])
            today_open = float(open_.iloc[i])
            today_close = float(close.iloc[i])
            curr_atr = float(atr.iloc[i])

            # Trend floor keeps strategy out of deep structural breakdowns.
            if today_close < 0.90 * float(sma200.iloc[i]):
                continue

            gap_down = (today_open - prev_close) <= (-1.0 * curr_atr)
            reclaim = today_close > today_open

            if gap_down and reclaim:
                signals.append(
                    {
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": today_close,
                        "take_profit": float(today_close + curr_atr * self.tp_atr_mult),
                        "stop_loss": float(today_close - curr_atr * self.sl_atr_mult),
                        "strength": 67,
                        "reason": "ATR gap-down exhaustion with same-day reclaim",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "timestamp": df.index[i],
                        "bar_index": i,
                    }
                )

        return signals
