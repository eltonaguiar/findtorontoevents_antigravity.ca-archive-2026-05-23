"""
Crypto Liquidity Wick Reversal - Baby Strat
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


class CryptoLiquidityWickReversalStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.sweep_window = self.params.get("sweep_window", 30)
        self.wick_ratio_min = self.params.get("wick_ratio_min", 0.55)
        self.volume_window = self.params.get("volume_window", 20)
        self.volume_mult = self.params.get("volume_mult", 1.25)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.2)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.sweep_window + self.volume_window + 2:
            return []
        o, h, l, c, v = data["open"], data["high"], data["low"], data["close"], data["volume"]
        atr = self._atr(data, self.atr_period)
        prev_low = l.rolling(self.sweep_window).min().shift(1)
        prev_high = h.rolling(self.sweep_window).max().shift(1)
        vma = v.rolling(self.volume_window).mean()

        candle_range = (h.iloc[-1] - l.iloc[-1]) + 1e-12
        lower_wick = (min(o.iloc[-1], c.iloc[-1]) - l.iloc[-1]) / candle_range
        upper_wick = (h.iloc[-1] - max(o.iloc[-1], c.iloc[-1])) / candle_range
        vol_ok = v.iloc[-1] > vma.iloc[-1] * self.volume_mult
        px, a = c.iloc[-1], atr.iloc[-1]

        long_sweep = l.iloc[-1] < prev_low.iloc[-1] and c.iloc[-1] > prev_low.iloc[-1] and lower_wick > self.wick_ratio_min
        short_sweep = h.iloc[-1] > prev_high.iloc[-1] and c.iloc[-1] < prev_high.iloc[-1] and upper_wick > self.wick_ratio_min
        signals: List[Signal] = []
        if long_sweep and vol_ok:
            conf = min(0.95, 0.35 + lower_wick * 0.5)
            signals.append(self._mk(symbol, "BUY", px, a, conf, f"Liquidity sweep below range reclaimed (wick={lower_wick:.2f})"))
        elif short_sweep and vol_ok:
            conf = min(0.95, 0.35 + upper_wick * 0.5)
            signals.append(self._mk(symbol, "SELL", px, a, conf, f"Liquidity sweep above range rejected (wick={upper_wick:.2f})"))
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
    np.random.seed(11)
    n = 260
    p = 50000 * np.exp(np.cumsum(np.random.normal(0.0002, 0.021, n)))
    df = pd.DataFrame({"open": p * (1 + np.random.normal(0, 0.001, n)),
                       "high": p * (1 + np.abs(np.random.normal(0, 0.013, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.013, n))),
                       "close": p, "volume": np.random.lognormal(7, 0.6, n)})
    print(len(CryptoLiquidityWickReversalStrategy().generate_signals(df)))

