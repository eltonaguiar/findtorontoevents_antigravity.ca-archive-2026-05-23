"""
Crypto Keltner Compression Expansion - Baby Strat
=================================================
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


class CryptoKeltnerCompressionExpansionStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.ema_period = self.params.get("ema_period", 30)
        self.atr_period = self.params.get("atr_period", 20)
        self.channel_mult = self.params.get("channel_mult", 1.8)
        self.compress_window = self.params.get("compress_window", 80)
        self.compress_quantile = self.params.get("compress_quantile", 0.25)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.3)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.3)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.compress_window + self.ema_period:
            return []
        c = data["close"]
        atr = self._atr(data, self.atr_period)
        ema = c.ewm(span=self.ema_period, adjust=False).mean()
        width = self.channel_mult * atr
        upper = ema + width
        lower = ema - width

        width_pct = (width / (ema + 1e-12)).rolling(self.compress_window)
        compress_threshold = width_pct.quantile(self.compress_quantile).iloc[-1]
        was_compressed = (width / (ema + 1e-12)).iloc[-2] <= compress_threshold

        px = c.iloc[-1]
        signals: List[Signal] = []
        if was_compressed and px > upper.iloc[-1]:
            conf = min(0.95, 0.4 + (px - upper.iloc[-1]) / (atr.iloc[-1] + 1e-12) * 0.2)
            signals.append(self._mk(symbol, "BUY", px, atr.iloc[-1], conf, "Post-compression Keltner upside expansion"))
        elif was_compressed and px < lower.iloc[-1]:
            conf = min(0.95, 0.4 + (lower.iloc[-1] - px) / (atr.iloc[-1] + 1e-12) * 0.2)
            signals.append(self._mk(symbol, "SELL", px, atr.iloc[-1], conf, "Post-compression Keltner downside expansion"))
        return signals

    def _mk(self, symbol: str, d: str, px: float, atr: float, conf: float, reason: str) -> Signal:
        tp = px + self.tp_atr_mult * atr if d == "BUY" else px - self.tp_atr_mult * atr
        sl = px - self.sl_atr_mult * atr if d == "BUY" else px + self.sl_atr_mult * atr
        return Signal(symbol, d, round(max(0.1, conf), 3), round(px, 2), round(tp, 2), round(sl, 2), reason)

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(3)
    n = 260
    p = 50000 * np.exp(np.cumsum(np.random.normal(0.0004, 0.02, n)))
    df = pd.DataFrame({"open": p, "high": p * (1 + np.abs(np.random.normal(0, 0.011, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.011, n))), "close": p,
                       "volume": np.random.uniform(400, 2500, n)})
    print(len(CryptoKeltnerCompressionExpansionStrategy().generate_signals(df)))

