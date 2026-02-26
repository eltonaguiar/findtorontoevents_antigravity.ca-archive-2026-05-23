"""
Crypto Choppiness Regime Switch - Baby Strat
============================================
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


class CryptoChoppinessRegimeSwitchStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.lookback = self.params.get("lookback", 28)
        self.trend_chop = self.params.get("trend_chop", 45)
        self.range_chop = self.params.get("range_chop", 60)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.1)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.3)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.lookback + self.atr_period + 5:
            return []
        h, l, c = data["high"], data["low"], data["close"]
        atr = self._atr(data, self.atr_period)
        chop = self._choppiness(data, self.lookback)
        hi = h.rolling(self.lookback).max().shift(1)
        lo = l.rolling(self.lookback).min().shift(1)

        px, cp, a = c.iloc[-1], chop.iloc[-1], atr.iloc[-1]
        signals: List[Signal] = []
        if cp < self.trend_chop and px > hi.iloc[-1]:
            conf = min(0.95, 0.4 + (self.trend_chop - cp) / 60)
            signals.append(self._mk(symbol, "BUY", px, a, conf, f"Trend regime breakout (CHOP={cp:.1f})"))
        elif cp < self.trend_chop and px < lo.iloc[-1]:
            conf = min(0.95, 0.4 + (self.trend_chop - cp) / 60)
            signals.append(self._mk(symbol, "SELL", px, a, conf, f"Trend regime breakout (CHOP={cp:.1f})"))
        elif cp > self.range_chop and px < lo.iloc[-1] + 0.25 * (hi.iloc[-1] - lo.iloc[-1]):
            conf = min(0.95, 0.35 + (cp - self.range_chop) / 80)
            signals.append(self._mk(symbol, "BUY", px, a, conf, f"Range regime lower-edge fade (CHOP={cp:.1f})"))
        elif cp > self.range_chop and px > hi.iloc[-1] - 0.25 * (hi.iloc[-1] - lo.iloc[-1]):
            conf = min(0.95, 0.35 + (cp - self.range_chop) / 80)
            signals.append(self._mk(symbol, "SELL", px, a, conf, f"Range regime upper-edge fade (CHOP={cp:.1f})"))
        return signals

    def _mk(self, s: str, d: str, px: float, a: float, conf: float, reason: str) -> Signal:
        tp = px + self.tp_atr_mult * a if d == "BUY" else px - self.tp_atr_mult * a
        sl = px - self.sl_atr_mult * a if d == "BUY" else px + self.sl_atr_mult * a
        return Signal(s, d, round(max(conf, 0.1), 3), round(px, 2), round(tp, 2), round(sl, 2), reason)

    def _atr(self, data: pd.DataFrame, p: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(p, min_periods=1).mean()

    def _choppiness(self, data: pd.DataFrame, n: int) -> pd.Series:
        tr = self._atr(data, 1)
        tr_sum = tr.rolling(n).sum()
        hh = data["high"].rolling(n).max()
        ll = data["low"].rolling(n).min()
        return 100 * np.log10(tr_sum / (hh - ll + 1e-12)) / np.log10(n)


if __name__ == "__main__":
    np.random.seed(13)
    n = 260
    p = 50000 * np.exp(np.cumsum(np.random.normal(0.0003, 0.02, n)))
    df = pd.DataFrame({"open": p, "high": p * (1 + np.abs(np.random.normal(0, 0.012, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.012, n))), "close": p,
                       "volume": np.random.uniform(500, 2500, n)})
    print(len(CryptoChoppinessRegimeSwitchStrategy().generate_signals(df)))

