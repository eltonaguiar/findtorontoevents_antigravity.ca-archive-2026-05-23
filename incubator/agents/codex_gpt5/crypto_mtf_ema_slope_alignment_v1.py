"""
Crypto MTF EMA Slope Alignment - Baby Strat
===========================================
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


class CryptoMTFEMASlopeAlignmentStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.fast = self.params.get("fast", 12)
        self.mid = self.params.get("mid", 48)
        self.slow = self.params.get("slow", 120)
        self.slope_bars = self.params.get("slope_bars", 5)
        self.pullback_mult = self.params.get("pullback_mult", 0.35)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.1)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.2)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.slow + self.slope_bars + 5:
            return []
        c = data["close"]
        ef = c.ewm(span=self.fast, adjust=False).mean()
        em = c.ewm(span=self.mid, adjust=False).mean()
        es = c.ewm(span=self.slow, adjust=False).mean()
        atr = self._atr(data, self.atr_period)

        sf = ef.iloc[-1] - ef.iloc[-1 - self.slope_bars]
        sm = em.iloc[-1] - em.iloc[-1 - self.slope_bars]
        ss = es.iloc[-1] - es.iloc[-1 - self.slope_bars]
        px, a = c.iloc[-1], atr.iloc[-1]

        signals: List[Signal] = []
        long_align = ef.iloc[-1] > em.iloc[-1] > es.iloc[-1] and sf > 0 and sm > 0 and ss > 0
        short_align = ef.iloc[-1] < em.iloc[-1] < es.iloc[-1] and sf < 0 and sm < 0 and ss < 0
        long_pullback = px <= ef.iloc[-1] + self.pullback_mult * a and px >= em.iloc[-1]
        short_pullback = px >= ef.iloc[-1] - self.pullback_mult * a and px <= em.iloc[-1]

        if long_align and long_pullback:
            conf = min(0.95, 0.4 + abs(sf / (a + 1e-12)) * 0.15)
            signals.append(self._mk(symbol, "BUY", px, a, conf, "MTF EMA slope aligned long pullback"))
        elif short_align and short_pullback:
            conf = min(0.95, 0.4 + abs(sf / (a + 1e-12)) * 0.15)
            signals.append(self._mk(symbol, "SELL", px, a, conf, "MTF EMA slope aligned short pullback"))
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
    np.random.seed(29)
    n = 320
    p = 50000 * np.exp(np.cumsum(np.random.normal(0.0005, 0.018, n)))
    df = pd.DataFrame({"open": p, "high": p * (1 + np.abs(np.random.normal(0, 0.01, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.01, n))), "close": p,
                       "volume": np.random.uniform(500, 3500, n)})
    print(len(CryptoMTFEMASlopeAlignmentStrategy().generate_signals(df)))

