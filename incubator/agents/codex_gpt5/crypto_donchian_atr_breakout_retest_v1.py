"""
Crypto Donchian ATR Breakout Retest - Baby Strat
================================================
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


class CryptoDonchianATRBreakoutRetestStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.lookback = self.params.get("lookback", 30)
        self.retest_tolerance_atr = self.params.get("retest_tolerance_atr", 0.35)
        self.volume_window = self.params.get("volume_window", 20)
        self.volume_mult = self.params.get("volume_mult", 1.2)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.6)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.4)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.lookback + self.volume_window + 2:
            return []
        h, l, c, v = data["high"], data["low"], data["close"], data["volume"]
        atr = self._atr(data, self.atr_period)
        dc_high = h.rolling(self.lookback).max().shift(1)
        dc_low = l.rolling(self.lookback).min().shift(1)
        vma = v.rolling(self.volume_window).mean()

        px, prev_px = c.iloc[-1], c.iloc[-2]
        cur_atr = atr.iloc[-1]
        bh, bl = dc_high.iloc[-1], dc_low.iloc[-1]
        vol_ok = v.iloc[-1] > vma.iloc[-1] * self.volume_mult
        tol = self.retest_tolerance_atr * cur_atr

        long_setup = prev_px > bh and abs(px - bh) <= tol and vol_ok
        short_setup = prev_px < bl and abs(px - bl) <= tol and vol_ok
        signals: List[Signal] = []
        if long_setup:
            conf = min(0.95, 0.4 + ((v.iloc[-1] / (vma.iloc[-1] + 1e-12)) - self.volume_mult) * 0.2)
            signals.append(self._mk(symbol, "BUY", px, cur_atr, conf, f"Donchian breakout retest long @ {bh:.2f}"))
        elif short_setup:
            conf = min(0.95, 0.4 + ((v.iloc[-1] / (vma.iloc[-1] + 1e-12)) - self.volume_mult) * 0.2)
            signals.append(self._mk(symbol, "SELL", px, cur_atr, conf, f"Donchian breakout retest short @ {bl:.2f}"))
        return signals

    def _mk(self, symbol: str, direction: str, px: float, atr: float, conf: float, reason: str) -> Signal:
        tp = px + self.tp_atr_mult * atr if direction == "BUY" else px - self.tp_atr_mult * atr
        sl = px - self.sl_atr_mult * atr if direction == "BUY" else px + self.sl_atr_mult * atr
        return Signal(symbol, direction, round(max(0.1, conf), 3), round(px, 2), round(tp, 2), round(sl, 2), reason)

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(1)
    n = 240
    r = np.random.normal(0.0004, 0.018, n)
    p = 50000 * np.exp(np.cumsum(r))
    df = pd.DataFrame({"open": p, "high": p * (1 + np.abs(np.random.normal(0, 0.01, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.01, n))), "close": p,
                       "volume": np.random.lognormal(7, 0.5, n)})
    print(len(CryptoDonchianATRBreakoutRetestStrategy().generate_signals(df)))

