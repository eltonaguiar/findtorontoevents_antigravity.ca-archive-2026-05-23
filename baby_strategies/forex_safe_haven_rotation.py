"""
ForexSafeHavenRotationStrategy - Baby Strat
============================================

Strategy: Rotate into safe-haven currencies (CHF, JPY) during risk-off
          regimes detected via a VIX proxy, and back into risk-on pairs
          (AUD/JPY, USD/JPY) when conditions normalise.

Hypothesis:
    CHF and JPY strengthen during equity sell-offs because they are
    funding currencies for carry trades.  When realised volatility of the
    fx pair exceeds the 75th percentile of its 60-day distribution the
    regime is risk-off; below the 40th percentile it is risk-on.  Trading
    with regime direction rather than against it improves win rate.

Suitable for: USDCHF, USDJPY, EURCHF, AUDJPY (daily or 4H).

Parameters:
    vol_period       (default 20)  — realised vol window
    vol_hist_period  (default 60)  — history for percentile calculation
    risk_off_pct     (default 0.75) — vol percentile threshold for risk-off
    risk_on_pct      (default 0.40) — vol percentile threshold for risk-on
    atr_period       (default 14)
    tp_mult          (default 2.0)
    sl_mult          (default 1.2)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

SYMBOLS = ["USDCHF", "USDJPY", "EURCHF", "AUDJPY", "GBPJPY", "NZDJPY"]

SAFE_HAVEN_PAIRS = {"USDCHF", "EURCHF"}   # CHF strengthens in risk-off → SELL USD/CHF
RISK_ON_PAIRS = {"USDJPY", "AUDJPY", "GBPJPY", "NZDJPY"}  # carry → BUY in risk-on


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class ForexSafeHavenRotationStrategy:
    """Safe-haven rotation using realised volatility percentile regime filter."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.vol_period = int(p.get("vol_period", 20))
        self.vol_hist_period = int(p.get("vol_hist_period", 60))
        self.risk_off_pct = float(p.get("risk_off_pct", 0.75))
        self.risk_on_pct = float(p.get("risk_on_pct", 0.40))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 2.0))
        self.sl_mult = float(p.get("sl_mult", 1.2))

    # ------------------------------------------------------------------
    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "USDCHF",
    ) -> List[Signal]:
        min_len = self.vol_hist_period + self.vol_period + self.atr_period + 5
        if len(data) < min_len:
            return []

        close = data["close"].astype(float)
        log_ret = np.log(close / close.shift(1)).dropna()

        rolling_vol = log_ret.rolling(self.vol_period).std() * np.sqrt(252)
        vol_percentile = rolling_vol.rolling(self.vol_hist_period).rank(pct=True)

        current_pct = float(vol_percentile.iloc[-1])
        price = float(close.iloc[-1])
        atr = float(self._atr(data, self.atr_period).iloc[-1])

        regime = (
            "risk_off" if current_pct >= self.risk_off_pct
            else "risk_on" if current_pct <= self.risk_on_pct
            else "neutral"
        )

        signals: List[Signal] = []

        if regime == "risk_off" and symbol in SAFE_HAVEN_PAIRS:
            # CHF strengthens → SELL USD/CHF (price falls)
            confidence = min(0.82, 0.5 + (current_pct - 0.5) * 0.8)
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(price, 5),
                take_profit=round(price - self.tp_mult * atr, 5),
                stop_loss=round(price + self.sl_mult * atr, 5),
                reason=f"Risk-off regime (vol pct={current_pct:.2f}): CHF safe haven",
            ))

        elif regime == "risk_on" and symbol in RISK_ON_PAIRS:
            # Carry revival → BUY risk-on pairs (AUD/JPY, etc.)
            confidence = min(0.78, 0.5 + (0.5 - current_pct) * 0.8)
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 5),
                take_profit=round(price + self.tp_mult * atr, 5),
                stop_loss=round(price - self.sl_mult * atr, 5),
                reason=f"Risk-on regime (vol pct={current_pct:.2f}): carry pair BUY",
            ))

        return signals

    # ------------------------------------------------------------------
    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()
