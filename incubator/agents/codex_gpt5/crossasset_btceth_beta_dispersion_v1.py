"""
Cross-Asset BTC-ETH Beta Dispersion - Baby Strat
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


class MockETHDataBridge:
    @staticmethod
    def synth_eth_returns(btc_returns: pd.Series, seed: int = 101) -> pd.Series:
        rng = np.random.default_rng(seed)
        noise = rng.normal(0.0006, 0.022, len(btc_returns))
        regime = rng.choice([0.35, 0.65], size=len(btc_returns), p=[0.2, 0.8])
        eth = regime * btc_returns.values + (1 - regime) * noise
        return pd.Series(eth, index=btc_returns.index)


class CrossAssetBTCEthBetaDispersionStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.beta_window = self.params.get("beta_window", 50)
        self.z_window = self.params.get("z_window", 60)
        self.z_entry = self.params.get("z_entry", 1.9)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.2)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.4)
        self.bridge = MockETHDataBridge()

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < max(self.beta_window, self.z_window) + 15:
            return []
        c = data["close"]
        btc_r = c.pct_change().fillna(0)
        eth_r = self.bridge.synth_eth_returns(btc_r)

        cov = btc_r.rolling(self.beta_window).cov(eth_r)
        var = eth_r.rolling(self.beta_window).var()
        beta = cov / (var + 1e-12)
        resid = btc_r - beta * eth_r
        rz = (resid - resid.rolling(self.z_window).mean()) / (resid.rolling(self.z_window).std() + 1e-12)
        atr = self._atr(data, self.atr_period)

        z_now, px, a = rz.iloc[-1], c.iloc[-1], atr.iloc[-1]
        signals: List[Signal] = []
        if z_now < -self.z_entry:
            conf = min(0.95, 0.35 + (abs(z_now) - self.z_entry) * 0.22)
            signals.append(self._mk(symbol, "BUY", px, a, conf, f"BTC underperforming ETH-beta basket z={z_now:.2f}"))
        elif z_now > self.z_entry:
            conf = min(0.95, 0.35 + (z_now - self.z_entry) * 0.22)
            signals.append(self._mk(symbol, "SELL", px, a, conf, f"BTC overperforming ETH-beta basket z={z_now:.2f}"))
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
    np.random.seed(31)
    n = 300
    p = 50000 * np.exp(np.cumsum(np.random.normal(0.0004, 0.022, n)))
    df = pd.DataFrame({"open": p, "high": p * (1 + np.abs(np.random.normal(0, 0.011, n))),
                       "low": p * (1 - np.abs(np.random.normal(0, 0.011, n))), "close": p,
                       "volume": np.random.uniform(700, 2800, n)})
    print(len(CrossAssetBTCEthBetaDispersionStrategy().generate_signals(df)))

