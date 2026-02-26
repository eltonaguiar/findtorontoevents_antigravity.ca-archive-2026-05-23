"""
Crypto Kalman Trend Residual Reversion - Baby Strat
===================================================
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


class CryptoKalmanTrendResidualReversionStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.process_var = self.params.get("process_var", 1e-4)
        self.measurement_var = self.params.get("measurement_var", 1e-2)
        self.resid_window = self.params.get("resid_window", 50)
        self.resid_z_entry = self.params.get("resid_z_entry", 1.8)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 1.9)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.3)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.resid_window + 20:
            return []
        c = data["close"]
        trend = self._kalman_filter(c.values)
        resid = c.values - trend
        resid_s = pd.Series(resid, index=c.index)
        z = (resid_s - resid_s.rolling(self.resid_window).mean()) / (resid_s.rolling(self.resid_window).std() + 1e-12)
        atr = self._atr(data, self.atr_period)

        z_now, px, a = z.iloc[-1], c.iloc[-1], atr.iloc[-1]
        signals: List[Signal] = []
        if z_now < -self.resid_z_entry:
            conf = min(0.95, 0.35 + (abs(z_now) - self.resid_z_entry) * 0.2)
            signals.append(self._mk(symbol, "BUY", px, a, conf, f"Kalman residual oversold z={z_now:.2f}"))
        elif z_now > self.resid_z_entry:
            conf = min(0.95, 0.35 + (z_now - self.resid_z_entry) * 0.2)
            signals.append(self._mk(symbol, "SELL", px, a, conf, f"Kalman residual overbought z={z_now:.2f}"))
        return signals

    def _kalman_filter(self, obs: np.ndarray) -> np.ndarray:
        x, p = obs[0], 1.0
        out = np.zeros_like(obs, dtype=float)
        for i, z in enumerate(obs):
            p = p + self.process_var
            k = p / (p + self.measurement_var)
            x = x + k * (z - x)
            p = (1 - k) * p
            out[i] = x
        return out

    def _mk(self, s: str, d: str, px: float, a: float, conf: float, reason: str) -> Signal:
        tp = px + self.tp_atr_mult * a if d == "BUY" else px - self.tp_atr_mult * a
        sl = px - self.sl_atr_mult * a if d == "BUY" else px + self.sl_atr_mult * a
        return Signal(s, d, round(max(0.1, conf), 3), round(px, 2), round(tp, 2), round(sl, 2), reason)

    def _atr(self, data: pd.DataFrame, p: int) -> pd.Series:
        h, l, c = data["high"], data["low"], data["close"]
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(p, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(9)
    n = 300
    p = 50000 * np.exp(np.cumsum(np.random.normal(0.0002, 0.02, n)))
    df = pd.DataFrame({"open": p, "high": p * (1 + np.abs(np.random.normal(0, 0.01, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.01, n))), "close": p,
                       "volume": np.random.uniform(800, 4000, n)})
    print(len(CryptoKalmanTrendResidualReversionStrategy().generate_signals(df)))

