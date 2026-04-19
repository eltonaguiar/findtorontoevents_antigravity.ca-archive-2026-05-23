"""
Amihud Illiquidity Reversal Strategy - Baby Strat
====================================================

Created by: Buffy / Codebuff
Date: 2026-04-19

Academic Source:
    Amihud, Y. (2002). "Illiquidity and stock returns: cross-section and time-series effects."
    Journal of Financial Markets, 5(1), 31-56.

Strategy Logic:
    - Amihud illiquidity ratio = |daily_return| / daily_volume (in millions)
    - When illiquidity spikes (ratio > 2σ above rolling mean), price discovery was inefficient
    - Inefficient price discovery in crypto (retail-dominated) → overreaction → mean reversion
    - Entry LONG:  illiquidity spike + price below 20-period MA by > 1.5× ATR
    - Entry SHORT: illiquidity spike + price above 20-period MA by > 1.5× ATR
    - Exit: ATR-based TP/SL or max hold period

Unique Value Proposition:
    Unlike RSI or Bollinger which measure price relative to its own history, the Amihud ratio
    measures the *cost efficiency* of price movement. A high Amihud means large moves on thin
    volume — exactly the signature of retail panic that mean-reverts. No existing baby strat
    uses volume-weighted illiquidity as the primary signal.

Asset Classes: CRYPTO (primary), EQUITY (secondary)
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional


SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT",
    "LINKUSDT", "LTCUSDT", "BCHUSDT", "SHIBUSDT", "SUIUSDT",
    "INJUSDT", "NEARUSDT", "HBARUSDT", "ARBUSDT", "OPUSDT",
    "FETUSDT", "TIAUSDT", "SEIUSDT", "AAVEUSDT", "ETCUSDT",
]


class AmihudIlliquidityReversalStrategy:
    NAME = "amihud_illiquidity_reversal"
    DESCRIPTION = "Mean reversion triggered by Amihud illiquidity spikes (large move on thin volume)"
    ENTRY_RULES = (
        "If amihud_ratio > rolling_mean + 2×rolling_std AND close < MA20 - 1.5×ATR14 → LONG; "
        "If amihud_ratio > rolling_mean + 2×rolling_std AND close > MA20 + 1.5×ATR14 → SHORT"
    )
    EXIT_RULES = (
        "Take profit at entry ± tp_atr_mult×ATR14; "
        "stop loss at entry ∓ sl_atr_mult×ATR14; "
        "max_hold_days hard exit if TP/SL not hit"
    )
    ACADEMIC_SOURCE = "Amihud, Y. (2002). Illiquidity and stock returns. Journal of Financial Markets, 5(1), 31-56."
    EXPECTED_WR = "55-65%"
    EXPECTED_TRADES_PER_YEAR = "8-15 per symbol"

    def __init__(self, tp_atr_mult=3.0, sl_atr_mult=2.0, max_hold_days=15):
        self.tp_atr_mult = tp_atr_mult
        self.sl_atr_mult = sl_atr_mult
        self.max_hold_days = max_hold_days

        # Internal constants (not tunable per the framework rules)
        self._illiq_window = 30       # Rolling window for Amihud mean/std
        self._illiq_zscore = 2.0      # Z-score threshold for illiquidity spike
        self._ma_window = 20          # Moving average window
        self._atr_period = 14         # ATR period
        self._deviation_mult = 1.5    # ATR deviation from MA for entry

    def compute_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add all required indicators to dataframe."""
        df = df.copy()

        # Daily return (absolute)
        df["abs_return"] = df["close"].pct_change().abs()

        # Volume in millions (normalize across asset scales)
        vol_col = "volume" if "volume" in df.columns else "Volume"
        df["vol_millions"] = df[vol_col] / 1_000_000.0

        # Amihud illiquidity ratio: |return| / volume_millions
        # Guard against zero volume
        df["amihud_raw"] = df["abs_return"] / df["vol_millions"].replace(0, np.nan)

        # Rolling statistics
        df["amihud_mean"] = df["amihud_raw"].rolling(
            window=self._illiq_window, min_periods=self._illiq_window
        ).mean()
        df["amihud_std"] = df["amihud_raw"].rolling(
            window=self._illiq_window, min_periods=self._illiq_window
        ).std()

        # Z-score of current Amihud vs rolling distribution
        df["amihud_z"] = (df["amihud_raw"] - df["amihud_mean"]) / df["amihud_std"].replace(0, np.nan)

        # ATR(14)
        prev_close = df["close"].shift(1)
        tr1 = df["high"] - df["low"]
        tr2 = (df["high"] - prev_close).abs()
        tr3 = (df["low"] - prev_close).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        df["atr_14"] = tr.rolling(
            window=self._atr_period, min_periods=self._atr_period
        ).mean()

        # 20-period MA
        df["ma20"] = df["close"].rolling(
            window=self._ma_window, min_periods=self._ma_window
        ).mean()

        return df

    def generate_signals(self, df: pd.DataFrame, symbol: str = "BTCUSDT") -> list[dict]:
        """
        Args:
            df: DataFrame with columns [open, high, low, close, volume], indexed by datetime
            symbol: Trading pair name
        Returns:
            List of signal dicts
        """
        df = self.compute_indicators(df.copy())
        signals = []

        for i in range(200, len(df)):
            row = df.iloc[i]
            atr14 = row["atr_14"]
            ma20 = row["ma20"]
            close = row["close"]
            amihud_z = row["amihud_z"]

            if pd.isna(atr14) or pd.isna(ma20) or pd.isna(amihud_z) or atr14 <= 0:
                continue

            # Illiquidity spike detected
            illiq_spike = amihud_z > self._illiq_zscore

            # Price deviation from MA
            deviation = self._deviation_mult * atr14
            below_ma = close < ma20 - deviation
            above_ma = close > ma20 + deviation

            # Confidence scales with illiquidity intensity
            confidence = min(0.55 + (amihud_z - self._illiq_zscore) * 0.05, 0.95)

            if illiq_spike and below_ma:
                signals.append({
                    "symbol": symbol,
                    "side": "LONG",
                    "entry_price": float(close),
                    "take_profit": float(close + self.tp_atr_mult * atr14),
                    "stop_loss": float(close - self.sl_atr_mult * atr14),
                    "strength": int(confidence * 100),
                    "reason": f"amihud_z={amihud_z:.1f}>{self._illiq_zscore}, close {float(close):.2f} below MA20 {float(ma20):.2f} by {float(deviation):.2f}",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "confidence": round(confidence, 3),
                })
            elif illiq_spike and above_ma:
                signals.append({
                    "symbol": symbol,
                    "side": "SHORT",
                    "entry_price": float(close),
                    "take_profit": float(close - self.tp_atr_mult * atr14),
                    "stop_loss": float(close + self.sl_atr_mult * atr14),
                    "strength": int(confidence * 100),
                    "reason": f"amihud_z={amihud_z:.1f}>{self._illiq_zscore}, close {float(close):.2f} above MA20 {float(ma20):.2f} by {float(deviation):.2f}",
                    "strategy": self.NAME,
                    "max_hold_days": self.max_hold_days,
                    "confidence": round(confidence, 3),
                })

        return signals
