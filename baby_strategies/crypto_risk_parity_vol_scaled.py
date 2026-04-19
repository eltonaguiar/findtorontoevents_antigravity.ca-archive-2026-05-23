"""
CryptoRiskParityVolScaledStrategy - Baby Strat
================================================

Strategy: Volatility-adjusted position sizing across BTC, ETH, and selected
          alt-coins using the Risk Parity / Inverse-Volatility approach.

Hypothesis:
    Equal-risk allocation (each coin contributes equally to portfolio vol)
    outperforms equal-weight allocation over full market cycles.  When an
    asset's 20-day realised volatility spikes the engine reduces its weight;
    when vol is low it increases exposure.  A momentum gate (3-month return
    > 0) prevents allocating to assets in secular downtrends.

Required data: close OHLCV for each symbol.
Parameters:
    vol_period  (default 20)  — lookback for realised vol
    mom_period  (default 63)  — momentum lookback (≈3 months)
    atr_period  (default 14)  — ATR for TP/SL
    tp_mult     (default 3.0)
    sl_mult     (default 1.5)
    min_weight  (default 0.05) — floor weight per asset
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "AVAXUSDT", "LINKUSDT", "ADAUSDT", "DOTUSDT", "MATICUSDT",
]


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class CryptoRiskParityVolScaledStrategy:
    """Inverse-volatility allocation with momentum gate across crypto assets."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        p = params or {}
        self.vol_period = int(p.get("vol_period", 20))
        self.mom_period = int(p.get("mom_period", 63))
        self.atr_period = int(p.get("atr_period", 14))
        self.tp_mult = float(p.get("tp_mult", 3.0))
        self.sl_mult = float(p.get("sl_mult", 1.5))
        self.min_weight = float(p.get("min_weight", 0.05))

    # ------------------------------------------------------------------
    def generate_signals(
        self, data: Dict[str, pd.DataFrame]
    ) -> List[Signal]:
        min_len = max(self.vol_period, self.mom_period, self.atr_period) + 5

        # Compute per-symbol inverse-vol score with momentum gate
        inv_vols: Dict[str, float] = {}
        for sym, df in data.items():
            if df is None or len(df) < min_len:
                continue
            close = df["close"].astype(float)
            ret = np.log(close / close.shift(1)).dropna()
            if len(ret) < self.vol_period:
                continue
            vol = float(ret.tail(self.vol_period).std()) * np.sqrt(252)
            if vol <= 0:
                continue
            # Momentum gate: 3-month return must be positive
            mom = float(close.iloc[-1] / close.iloc[-self.mom_period] - 1)
            if mom <= 0:
                continue
            inv_vols[sym] = 1.0 / vol

        if not inv_vols:
            return []

        total = sum(inv_vols.values())
        weights = {sym: max(v / total, self.min_weight) for sym, v in inv_vols.items()}

        signals: List[Signal] = []
        for sym, weight in sorted(weights.items(), key=lambda x: -x[1]):
            df = data.get(sym)
            if df is None or len(df) < self.atr_period + 2:
                continue
            price = float(df["close"].iloc[-1])
            atr = float(self._atr(df, self.atr_period).iloc[-1])
            confidence = min(0.90, 0.50 + weight * 2)

            signals.append(Signal(
                symbol=sym,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(price, 2),
                take_profit=round(price + self.tp_mult * atr, 2),
                stop_loss=round(price - self.sl_mult * atr, 2),
                reason=f"Risk-parity weight={weight:.2%}, inv-vol allocation",
            ))

        return signals

    # ------------------------------------------------------------------
    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()
