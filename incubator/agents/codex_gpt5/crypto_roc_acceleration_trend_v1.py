"""
Crypto ROC Acceleration Trend - Baby Strat
==========================================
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


class CryptoROCAccelerationTrendStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.roc_fast = self.params.get("roc_fast", 6)
        self.roc_slow = self.params.get("roc_slow", 24)
        self.accel_min = self.params.get("accel_min", 0.004)
        self.ema_filter = self.params.get("ema_filter", 50)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.4)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.4)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.ema_filter + self.roc_slow + 3:
            return []
        c = data["close"]
        ema = c.ewm(span=self.ema_filter, adjust=False).mean()
        roc_f = c.pct_change(self.roc_fast)
        roc_s = c.pct_change(self.roc_slow)
        accel = roc_f - roc_s
        atr = self._atr(data, self.atr_period)

        px, e, a = c.iloc[-1], ema.iloc[-1], atr.iloc[-1]
        acc, rf, rs = accel.iloc[-1], roc_f.iloc[-1], roc_s.iloc[-1]
        signals: List[Signal] = []
        if px > e and acc > self.accel_min and rf > 0 and rs > 0:
            conf = min(0.95, 0.35 + (acc - self.accel_min) * 30)
            signals.append(self._mk(symbol, "BUY", px, a, conf, f"Momentum acceleration long (acc={acc:.4f})"))
        elif px < e and acc < -self.accel_min and rf < 0 and rs < 0:
            conf = min(0.95, 0.35 + (abs(acc) - self.accel_min) * 30)
            signals.append(self._mk(symbol, "SELL", px, a, conf, f"Momentum acceleration short (acc={acc:.4f})"))
        return signals

    def _mk(self, s: str, d: str, px: float, a: float, conf: float, reason: str) -> Signal:
        tp = px + self.tp_atr_mult * a if d == "BUY" else px - self.tp_atr_mult * a
        sl = px - self.sl_atr_mult * a if d == "BUY" else px + self.sl_atr_mult * a
        return Signal(s, d, round(max(0.1, conf), 3), round(px, 2), round(tp, 2), round(sl, 2), reason)

    def _atr(self, data: pd.DataFrame, p: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(p, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(17)
    n = 240
    p = 50000 * np.exp(np.cumsum(np.random.normal(0.0006, 0.019, n)))
    df = pd.DataFrame({"open": p, "high": p * (1 + np.abs(np.random.normal(0, 0.01, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.01, n))), "close": p,
                       "volume": np.random.uniform(600, 2800, n)})
    print(len(CryptoROCAccelerationTrendStrategy().generate_signals(df)))

