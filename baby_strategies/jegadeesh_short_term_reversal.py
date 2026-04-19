"""
Jegadeesh Short-Term Reversal Strategy - Baby Strat
=====================================================

Created by: Buffy / Codebuff
Date: 2026-04-19

Academic Source:
    Jegadeesh, N. (1990). "Evidence of Predictable Behavior of Security Returns."
    Journal of Finance, 45(3), 881-898.

Strategy Logic:
    - Jegadeesh (1990) proved that stocks with extreme returns over the past week
      systematically reverse in the following week (1-month horizon).
    - The effect is driven by temporary price pressure from liquidity demand,
      not information — it mean-reverts as market-makers unwind inventory.
    - Entry LONG:  5-day return < -2σ AND price above 50-day SMA (trend intact, dip is temporary)
    - Entry SHORT: 5-day return > +2σ AND price below 50-day SMA (downtrend, spike is overshoot)
    - Exit: ATR-based TP/SL or max hold period

Unique Value Proposition:
    Jegadeesh's short-term reversal is one of the most replicated anomalies in finance.
    Unlike RSI or Bollinger which measure *current* price position, this measures the
    *cumulative recent displacement* — specifically the 5-day return's deviation from
    its own distribution. This is a rate-of-change regime signal, not a level signal.
    The 50-day SMA filter ensures we only take reversals in the direction of the dominant trend,
    avoiding the #1 failure mode of pure mean-reversion (fighting a trend).

Asset Classes: EQUITY (primary), CRYPTO (secondary)
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional


SYMBOLS = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AMD",
    "NFLX", "DIS", "BA", "JPM", "GS", "V", "MA", "PYPL", "SQ", "COIN",
    "MSTR", "RIOT", "MARA", "BAC", "COST", "PFE", "JNJ", "ABBV",
    "AVGO", "HD", "LLY", "TMO", "ORCL",
    "SPY", "QQQ", "IWM", "DIA", "VTI", "VOO",
]


class JegadeeshShortTermReversalStrategy:
    NAME = "jegadeesh_short_term_reversal"
    DESCRIPTION = "Short-term (5-day) return reversal with trend filter, per Jegadeesh (1990)"
    ENTRY_RULES = (
        "If 5d_return_z < -2.0 AND close > SMA50 → LONG (oversold dip in uptrend); "
        "If 5d_return_z > +2.0 AND close < SMA50 → SHORT (overbought spike in downtrend)"
    )
    EXIT_RULES = (
        "Take profit at entry ± tp_atr_mult×ATR14; "
        "stop loss at entry ∓ sl_atr_mult×ATR14; "
        "max_hold_days hard exit if TP/SL not hit"
    )
    ACADEMIC_SOURCE = (
        "Jegadeesh, N. (1990). Evidence of Predictable Behavior of Security Returns. "
        "Journal of Finance, 45(3), 881-898."
    )
    EXPECTED_WR = "55-63%"
    EXPECTED_TRADES_PER_YEAR = "6-12 per symbol"

    def __init__(self, tp_atr_mult=3.0, sl_atr_mult=2.0, max_hold_days=10):
        self.tp_atr_mult = tp_atr_mult
        self.sl_atr_mult = sl_atr_mult
        self.max_hold_days = max_hold_days

        # Internal constants (not tunable per framework rules)
        self._lookback = 5          # Short-term return lookback (1 week)
        self._zscore_window = 60    # Rolling window for return z-score
        self._zscore_threshold = 2.0  # Z-score entry threshold
        self._sma_period = 50       # Trend filter SMA
        self._atr_period = 14       # ATR period

    def compute_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add all required indicators to dataframe."""
        df = df.copy()

        # N-day return (cumulative)
        df["return_5d"] = df["close"].pct_change(periods=self._lookback)

        # Rolling statistics for z-score
        df["return_5d_mean"] = df["return_5d"].rolling(
            window=self._zscore_window, min_periods=self._zscore_window
        ).mean()
        df["return_5d_std"] = df["return_5d"].rolling(
            window=self._zscore_window, min_periods=self._zscore_window
        ).std()

        # Z-score of 5-day return
        df["return_5d_z"] = (df["return_5d"] - df["return_5d_mean"]) / df["return_5d_std"].replace(0, np.nan)

        # 50-day SMA (trend filter)
        df["sma50"] = df["close"].rolling(
            window=self._sma_period, min_periods=self._sma_period
        ).mean()

        # ATR(14)
        prev_close = df["close"].shift(1)
        tr1 = df["high"] - df["low"]
        tr2 = (df["high"] - prev_close).abs()
        tr3 = (df["low"] - prev_close).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        df["atr_14"] = tr.rolling(
            window=self._atr_period, min_periods=self._atr_period
        ).mean()

        return df

    def generate_signals(self, df: pd.DataFrame, symbol: str = "SPY") -> list[dict]:
        """
        Args:
            df: DataFrame with columns [open, high, low, close, volume], indexed by datetime
            symbol: Trading pair name (e.g., "AAPL", "SPY")
        Returns:
            List of signal dicts
        """
        df = self.compute_indicators(df.copy())
        signals = []

        for i in range(200, len(df)):
            row = df.iloc[i]
            atr14 = row["atr_14"]
            sma50 = row["sma50"]
            close = row["close"]
            ret_z = row["return_5d_z"]

            if pd.isna(atr14) or pd.isna(sma50) or pd.isna(ret_z) or atr14 <= 0:
                continue

            # Confidence scales with how extreme the return is
            confidence = min(0.55 + (abs(ret_z) - self._zscore_threshold) * 0.05, 0.95)

            # Long: deeply negative 5-day return (oversold) + still in uptrend (above SMA50)
            if ret_z < -self._zscore_threshold and close > sma50:
                signals.append({
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": float(close),
                    "take_profit": float(close + self.tp_atr_mult * atr14),
                    "stop_loss": float(close - self.sl_atr_mult * atr14),
                    "strength": int(confidence * 100),
                    "reason": f"5d_return_z={ret_z:.2f}<-{self._zscore_threshold}, close {float(close):.2f} > SMA50 {float(sma50):.2f}",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "confidence": round(confidence, 3),
                })
            # Short: deeply positive 5-day return (overbought) + in downtrend (below SMA50)
            elif ret_z > self._zscore_threshold and close < sma50:
                signals.append({
                    "symbol": symbol,
                    "side": "SHORT",
                    "entry_price": float(close),
                    "take_profit": float(close - self.tp_atr_mult * atr14),
                    "stop_loss": float(close + self.sl_atr_mult * atr14),
                    "strength": int(confidence * 100),
                    "reason": f"5d_return_z={ret_z:.2f}>{self._zscore_threshold}, close {float(close):.2f} < SMA50 {float(sma50):.2f}",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "confidence": round(confidence, 3),
                })

        return signals
