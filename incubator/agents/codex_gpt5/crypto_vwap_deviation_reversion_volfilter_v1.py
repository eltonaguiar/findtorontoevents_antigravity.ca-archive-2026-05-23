"""
Crypto VWAP Deviation Reversion Volume Filter - Baby Strat
==========================================================
"""
import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class CryptoVWAPDeviationReversionVolFilterStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.vwap_window = self.params.get("vwap_window", 48)
        self.z_window = self.params.get("z_window", 48)
        self.z_entry = self.params.get("z_entry", 2.0)
        self.volume_window = self.params.get("volume_window", 24)
        self.volume_mult = self.params.get("volume_mult", 1.3)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 1.8)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.2)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < max(self.vwap_window, self.z_window, self.volume_window) + 5:
            return []
        c, h, l, v = data["close"], data["high"], data["low"], data["volume"]
        typical = (h + l + c) / 3.0
        pv = typical * v
        rvwap = pv.rolling(self.vwap_window).sum() / (v.rolling(self.vwap_window).sum() + 1e-12)
        dev = c - rvwap
        z = (dev - dev.rolling(self.z_window).mean()) / (dev.rolling(self.z_window).std() + 1e-12)
        vma = v.rolling(self.volume_window).mean()
        atr = self._atr(data, self.atr_period)

        px, z_now, vol_ratio, a = c.iloc[-1], z.iloc[-1], v.iloc[-1] / (vma.iloc[-1] + 1e-12), atr.iloc[-1]
        signals: List[Signal] = []
        if z_now < -self.z_entry and vol_ratio > self.volume_mult:
            conf = min(0.95, 0.35 + (abs(z_now) - self.z_entry) * 0.15)
            signals.append(self._mk(symbol, "BUY", px, a, conf, f"VWAP negative deviation z={z_now:.2f}"))
        elif z_now > self.z_entry and vol_ratio > self.volume_mult:
            conf = min(0.95, 0.35 + (z_now - self.z_entry) * 0.15)
            signals.append(self._mk(symbol, "SELL", px, a, conf, f"VWAP positive deviation z={z_now:.2f}"))
        return signals

    def _mk(self, s: str, d: str, px: float, a: float, conf: float, reason: str) -> Signal:
        tp = px + self.tp_atr_mult * a if d == "BUY" else px - self.tp_atr_mult * a
        sl = px - self.sl_atr_mult * a if d == "BUY" else px + self.sl_atr_mult * a
        return Signal(s, d, round(max(conf, 0.1), 3), round(px, 2), round(tp, 2), round(sl, 2), reason)

    def _atr(self, data: pd.DataFrame, p: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(p, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(7)
    n = 260
    p = 50000 * np.exp(np.cumsum(np.random.normal(0.0001, 0.022, n)))
    df = pd.DataFrame({"open": p, "high": p * (1 + np.abs(np.random.normal(0, 0.012, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.012, n))), "close": p,
                       "volume": np.random.lognormal(7.0, 0.7, n)})
    print(len(CryptoVWAPDeviationReversionVolFilterStrategy().generate_signals(df)))

