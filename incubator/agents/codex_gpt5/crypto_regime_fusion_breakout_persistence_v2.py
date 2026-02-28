"""
Crypto Regime Fusion Breakout Persistence - Baby Strat

Design reference:
- Linda Raschke style "anti-chop trend persistence" filtering
- Donchian breakout confirmation with ADX/efficiency gating
"""
import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class CryptoRegimeFusionBreakoutPersistenceStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.fast_ema = self.params.get("fast_ema", 21)
        self.slow_ema = self.params.get("slow_ema", 55)
        self.atr_period = self.params.get("atr_period", 14)
        self.adx_period = self.params.get("adx_period", 14)
        self.er_period = self.params.get("er_period", 18)
        self.donchian_period = self.params.get("donchian_period", 34)
        self.vol_period = self.params.get("vol_period", 30)
        self.min_bars = 180

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.min_bars:
            return []

        open_ = data["open"]
        high = data["high"]
        low = data["low"]
        close = data["close"]
        volume = data["volume"]

        ema_fast = close.ewm(span=self.fast_ema, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow_ema, adjust=False).mean()
        atr = self._atr(data, self.atr_period)
        adx = self._adx(data, self.adx_period)
        er = self._efficiency_ratio(close, self.er_period)

        donchian_high = high.rolling(self.donchian_period, min_periods=1).max().shift(1)
        donchian_low = low.rolling(self.donchian_period, min_periods=1).min().shift(1)

        vol_ma = volume.rolling(self.vol_period, min_periods=1).mean()
        vol_std = volume.rolling(self.vol_period, min_periods=1).std().fillna(0.0)
        vol_z = (volume - vol_ma) / (vol_std + 1e-12)

        px = float(close.iloc[-1])
        atr_now = float(atr.iloc[-1])
        if atr_now <= 0:
            return []

        trend_up = float(ema_fast.iloc[-1]) > float(ema_slow.iloc[-1])
        trend_down = float(ema_fast.iloc[-1]) < float(ema_slow.iloc[-1])
        adx_now = float(adx.iloc[-1])
        adx_prev = float(adx.iloc[-2])
        er_now = float(er.iloc[-1])
        volz_now = float(vol_z.iloc[-1])

        # Regime gate: avoid low-quality chop and dead volume phases.
        if adx_now < 16 or er_now < 0.35 or volz_now < -0.4:
            return []

        breakout_up = (
            px > float(donchian_high.iloc[-1])
            and trend_up
            and adx_now > 19
            and adx_now >= adx_prev
            and er_now > 0.45
            and volz_now > 0.1
        )
        breakout_down = (
            px < float(donchian_low.iloc[-1])
            and trend_down
            and adx_now > 19
            and adx_now >= adx_prev
            and er_now > 0.45
            and volz_now > 0.1
        )

        # Continuation path: trend pullback reclaim with non-weak volume.
        pullback_long = (
            trend_up
            and float(close.iloc[-2]) < float(ema_fast.iloc[-2])
            and px > float(ema_fast.iloc[-1])
            and adx_now > 18
            and er_now > 0.42
            and volz_now > -0.1
        )
        pullback_short = (
            trend_down
            and float(close.iloc[-2]) > float(ema_fast.iloc[-2])
            and px < float(ema_fast.iloc[-1])
            and adx_now > 18
            and er_now > 0.42
            and volz_now > -0.1
        )

        candle_body = abs(float(close.iloc[-1] - open_.iloc[-1]))
        candle_range = float(high.iloc[-1] - low.iloc[-1]) + 1e-12
        close_strength = candle_body / candle_range

        signals: List[Signal] = []
        if breakout_up or pullback_long:
            tp_mult, sl_mult = self._risk_profile(adx_now, er_now, breakout=True if breakout_up else False)
            conf = self._confidence(adx_now, er_now, volz_now, close_strength, breakout_up)
            reason = "Regime-filtered Donchian breakout persistence" if breakout_up else "Trend pullback reclaim continuation"
            signals.append(self._mk(symbol, "BUY", px, atr_now, conf, tp_mult, sl_mult, reason))
        elif breakout_down or pullback_short:
            tp_mult, sl_mult = self._risk_profile(adx_now, er_now, breakout=True if breakout_down else False)
            conf = self._confidence(adx_now, er_now, volz_now, close_strength, breakout_down)
            reason = "Regime-filtered Donchian breakdown persistence" if breakout_down else "Trend pullback reject continuation"
            signals.append(self._mk(symbol, "SELL", px, atr_now, conf, tp_mult, sl_mult, reason))

        return signals

    @staticmethod
    def _risk_profile(adx_now: float, er_now: float, breakout: bool) -> tuple:
        if breakout and adx_now > 24 and er_now > 0.56:
            return 2.8, 1.1
        if adx_now > 21 and er_now > 0.5:
            return 2.4, 1.1
        return (2.1, 1.0) if breakout else (1.9, 1.0)

    @staticmethod
    def _confidence(adx_now: float, er_now: float, volz_now: float, close_strength: float, is_breakout: bool) -> float:
        base = 0.55 if is_breakout else 0.53
        adx_boost = min(0.16, max(0.0, (adx_now - 18.0) / 60.0))
        er_boost = min(0.14, max(0.0, (er_now - 0.4) * 0.5))
        vol_boost = min(0.08, max(0.0, volz_now / 8.0))
        structure_boost = min(0.06, max(0.0, (close_strength - 0.4) * 0.2))
        return round(min(0.95, base + adx_boost + er_boost + vol_boost + structure_boost), 3)

    def _mk(
        self,
        symbol: str,
        side: str,
        px: float,
        atr: float,
        conf: float,
        tp_mult: float,
        sl_mult: float,
        reason: str,
    ) -> Signal:
        if side == "BUY":
            tp = px + tp_mult * atr
            sl = px - sl_mult * atr
        else:
            tp = px - tp_mult * atr
            sl = px + sl_mult * atr
        return Signal(symbol, side, conf, round(px, 2), round(tp, 2), round(sl, 2), reason)

    @staticmethod
    def _efficiency_ratio(close: pd.Series, period: int) -> pd.Series:
        direction = (close - close.shift(period)).abs()
        volatility = close.diff().abs().rolling(period, min_periods=1).sum()
        return direction / (volatility + 1e-12)

    @staticmethod
    def _atr(data: pd.DataFrame, period: int) -> pd.Series:
        h = data["high"]
        l = data["low"]
        c = data["close"]
        tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()

    def _adx(self, data: pd.DataFrame, period: int) -> pd.Series:
        high = data["high"]
        low = data["low"]

        up_move = high.diff()
        down_move = -low.diff()
        plus_dm = pd.Series(np.where((up_move > down_move) & (up_move > 0), up_move, 0.0), index=data.index)
        minus_dm = pd.Series(np.where((down_move > up_move) & (down_move > 0), down_move, 0.0), index=data.index)

        atr = self._atr(data, period)
        plus_di = 100.0 * plus_dm.rolling(period, min_periods=1).mean() / (atr + 1e-12)
        minus_di = 100.0 * minus_dm.rolling(period, min_periods=1).mean() / (atr + 1e-12)
        dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di + 1e-12)
        return dx.rolling(period, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(42)
    n = 420
    r = np.random.normal(0.00035, 0.02, n)
    p = 20000 * np.exp(np.cumsum(r))
    df = pd.DataFrame(
        {
            "open": p * (1 + np.random.normal(0, 0.001, n)),
            "high": p * (1 + np.abs(np.random.normal(0, 0.012, n))),
            "low": p * (1 - np.abs(np.random.normal(0, 0.012, n))),
            "close": p,
            "volume": np.random.lognormal(7, 0.55, n),
        }
    )
    strat = CryptoRegimeFusionBreakoutPersistenceStrategy()
    print(len(strat.generate_signals(df)))
