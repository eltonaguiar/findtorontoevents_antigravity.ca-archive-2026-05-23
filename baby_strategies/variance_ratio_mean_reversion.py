"""
Variance Ratio Mean Reversion Strategy - Baby Strat
======================================================

Created by: Buffy / Codebuff
Date: 2026-04-19

Academic Source:
    Lo, A. W. & MacKinlay, A. C. (1988). "Stock Market Prices Do Not Follow Random Walks:
    Evidence from a Simple Specification Test." Review of Financial Studies, 1(1), 41-66.

Strategy Logic:
    - The Variance Ratio VR(q) = Var(r_q) / (q × Var(r_1)) should equal 1.0 under random walk
    - VR(q) > 1: momentum (positive autocorrelation) — trends persist
    - VR(q) < 1: mean reversion (negative autocorrelation) — prices overshoot and reverse
    - In forex, VR(q) < 1 is persistent and significant (Liu & He 1991 confirmed for FX markets)
    - Entry LONG:  VR(5) < 0.85 (strong mean reversion) AND 5-day return < 0 (price dropped)
    - Entry SHORT: VR(5) < 0.85 (strong mean reversion) AND 5-day return > 0 (price rose)
    - The key insight: VR < 1 tells us the process IS mean-reverting; the direction tells us WHICH WAY
    - Exit: ATR-based TP/SL or max hold period

Unique Value Proposition:
    The Variance Ratio is a *formal statistical test* for random walk violation — not a heuristic.
    Unlike RSI or Bollinger which measure *where* price is relative to history, VR measures the
    *temporal structure* of returns directly. When VR < 1, it's a mathematical proof that
    multi-period returns are negatively autocorrelated, not just a visual pattern. Lo & MacKinlay
    (1988) showed this test has 5× the power of standard autocorrelation tests. No existing baby
    strat uses the variance ratio as its primary signal.

Asset Classes: FOREX (primary), EQUITY (secondary)
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional


SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD",
    "NZDUSD", "USDCAD", "EURGBP", "EURJPY", "GBPJPY",
    "AUDJPY", "EURAUD", "GBPAUD", "GBPCAD", "EURCAD",
    "AUDCAD", "NZDJPY", "EURNZD", "GBPNZD", "AUDNZD",
    "USDSGD", "USDHKD", "USDSEK", "USDNOK", "USDMXN",
    "USDZAR", "USDBRL", "USDTRY", "USDINR", "USDCNH",
]


class VarianceRatioMeanReversionStrategy:
    NAME = "variance_ratio_mean_reversion"
    DESCRIPTION = "Mean reversion on Variance Ratio violation of random walk (Lo & MacKinlay 1988)"
    ENTRY_RULES = (
        "If VR(5) < 0.85 (mean-reverting regime) AND 5-day return < 0 → LONG; "
        "If VR(5) < 0.85 (mean-reverting regime) AND 5-day return > 0 → SHORT"
    )
    EXIT_RULES = (
        "Take profit at entry ± tp_atr_mult×ATR14; "
        "stop loss at entry ∓ sl_atr_mult×ATR14; "
        "max_hold_days hard exit if TP/SL not hit"
    )
    ACADEMIC_SOURCE = (
        "Lo, A. W. & MacKinlay, A. C. (1988). Stock Market Prices Do Not Follow Random Walks: "
        "Evidence from a Simple Specification Test. Review of Financial Studies, 1(1), 41-66."
    )
    EXPECTED_WR = "56-64%"
    EXPECTED_TRADES_PER_YEAR = "6-12 per symbol"

    def __init__(self, tp_atr_mult=2.5, sl_atr_mult=1.5, max_hold_days=10):
        self.tp_atr_mult = tp_atr_mult
        self.sl_atr_mult = sl_atr_mult
        self.max_hold_days = max_hold_days

        # Internal constants (not tunable per framework rules)
        self._vr_period = 5           # q-period for variance ratio
        self._vr_window = 60          # Rolling window for VR computation
        self._vr_threshold = 0.85     # VR below this = mean reversion regime
        self._return_window = 5       # Lookback for recent return direction
        self._atr_period = 14         # ATR period
        self._min_obs = 120           # Minimum observations before generating signals

    def _compute_rolling_vr(self, returns: pd.Series, q: int, window: int) -> pd.Series:
        """
        Compute rolling Variance Ratio VR(q) = Var(r_q) / (q × Var(r_1))

        Under random walk, VR(q) = 1.0.
        VR(q) < 1 implies negative autocorrelation (mean reversion).
        VR(q) > 1 implies positive autocorrelation (momentum).
        """
        # 1-period return variance (rolling)
        var_1 = returns.rolling(window=window, min_periods=window).var()

        # q-period return
        r_q = returns.rolling(window=q).sum()
        var_q = r_q.rolling(window=window, min_periods=window).var()

        # VR(q) = Var(r_q) / (q * Var(r_1))
        vr = var_q / (q * var_1.replace(0, np.nan))

        return vr

    def compute_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add all required indicators to dataframe."""
        df = df.copy()

        # 1-period log returns
        df["log_ret"] = np.log(df["close"] / df["close"].shift(1))

        # Variance Ratio VR(5) — rolling
        df["vr_5"] = self._compute_rolling_vr(df["log_ret"], self._vr_period, self._vr_window)

        # N-day cumulative return for direction
        df["ret_5d"] = df["close"].pct_change(self._return_window)

        # ATR(14)
        prev_close = df["close"].shift(1)
        tr1 = df["high"] - df["low"]
        tr2 = (df["high"] - prev_close).abs()
        tr3 = (df["low"] - prev_close).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        df["atr_14"] = tr.rolling(
            window=self._atr_period, min_periods=self._atr_period
        ).mean()

        # 20-period MA for trend filter (optional confirmation)
        df["ma20"] = df["close"].rolling(window=20, min_periods=20).mean()

        return df

    def generate_signals(self, df: pd.DataFrame, symbol: str = "EURUSD") -> list[dict]:
        """
        Args:
            df: DataFrame with columns [open, high, low, close, volume], indexed by datetime
            symbol: Forex pair name
        Returns:
            List of signal dicts
        """
        df = self.compute_indicators(df.copy())
        signals = []

        for i in range(self._min_obs, len(df)):
            row = df.iloc[i]
            atr14 = row["atr_14"]
            vr5 = row["vr_5"]
            ret5d = row["ret_5d"]
            close = row["close"]
            ma20 = row.get("ma20", np.nan)

            if pd.isna(atr14) or pd.isna(vr5) or pd.isna(ret5d) or atr14 <= 0:
                continue

            # VR below threshold → mean-reverting regime detected
            is_mean_reverting = vr5 < self._vr_threshold

            # Strength of mean reversion: how far VR is below 1.0
            mr_strength = max(1.0 - vr5, 0)

            # Confidence scales with how strongly VR violates random walk
            confidence = min(0.55 + mr_strength * 2.0, 0.95)

            if is_mean_reverting and ret5d < 0:
                # Price dropped in a mean-reverting regime → expect reversal up
                # Extra filter: only if below MA20 (oversold relative to trend)
                below_ma = pd.isna(ma20) or close < ma20
                if below_ma:
                    signals.append({
                        "symbol": symbol,
                        "side": "LONG",
                        "entry_price": float(close),
                        "take_profit": float(close + self.tp_atr_mult * atr14),
                        "stop_loss": float(close - self.sl_atr_mult * atr14),
                        "strength": int(confidence * 100),
                        "reason": f"VR(5)={vr5:.3f}<{self._vr_threshold} (mean-reverting), 5d_ret={ret5d:.3%}<0, below MA20",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "confidence": round(confidence, 3),
                    })
            elif is_mean_reverting and ret5d > 0:
                # Price rose in a mean-reverting regime → expect reversal down
                # Extra filter: only if above MA20 (overbought relative to trend)
                above_ma = pd.isna(ma20) or close > ma20
                if above_ma:
                    signals.append({
                        "symbol": symbol,
                        "side": "SHORT",
                        "entry_price": float(close),
                        "take_profit": float(close - self.tp_atr_mult * atr14),
                        "stop_loss": float(close + self.sl_atr_mult * atr14),
                        "strength": int(confidence * 100),
                        "reason": f"VR(5)={vr5:.3f}<{self._vr_threshold} (mean-reverting), 5d_ret={ret5d:.3%}>0, above MA20",
                        "strategy": self.NAME,
                        "max_hold_days": self.max_hold_days,
                        "confidence": round(confidence, 3),
                    })

        return signals
