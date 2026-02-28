"""
Crypto ICT Fair Value Gap Rebalance Golden - Baby Strat

Design reference:
- ICT displacement + fair value gap re-entry
- Linda Raschke style trend filter to avoid chop
"""
import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class CryptoICTFVGRebalanceGoldenStrategy:
    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.fast_ema = self.params.get("fast_ema", 20)
        self.slow_ema = self.params.get("slow_ema", 50)
        self.atr_period = self.params.get("atr_period", 14)
        self.vol_period = self.params.get("vol_period", 24)
        self.fvg_lookback = self.params.get("fvg_lookback", 36)
        self.displacement_atr_mult = self.params.get("displacement_atr_mult", 0.9)
        self.vol_spike_mult = self.params.get("vol_spike_mult", 1.1)
        self.retest_buffer_atr = self.params.get("retest_buffer_atr", 0.25)
        self.rr_target = self.params.get("rr_target", 2.3)
        self.min_sl_atr = self.params.get("min_sl_atr", 0.9)
        self.min_bars = 170

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < self.min_bars:
            return []

        open_ = data["open"]
        high = data["high"]
        low = data["low"]
        close = data["close"]
        volume = data["volume"]

        atr = self._atr(data, self.atr_period)
        ema_fast = close.ewm(span=self.fast_ema, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow_ema, adjust=False).mean()
        vol_ma = volume.rolling(self.vol_period, min_periods=1).mean()

        atr_now = float(atr.iloc[-1])
        px = float(close.iloc[-1])
        if atr_now <= 0:
            return []

        trend_up = float(ema_fast.iloc[-1]) > float(ema_slow.iloc[-1]) and px > float(ema_fast.iloc[-1])
        trend_down = float(ema_fast.iloc[-1]) < float(ema_slow.iloc[-1]) and px < float(ema_fast.iloc[-1])

        bull_gap = self._latest_fvg(
            open_=open_,
            high=high,
            low=low,
            close=close,
            volume=volume,
            atr=atr,
            vol_ma=vol_ma,
            direction="bull",
        )
        bear_gap = self._latest_fvg(
            open_=open_,
            high=high,
            low=low,
            close=close,
            volume=volume,
            atr=atr,
            vol_ma=vol_ma,
            direction="bear",
        )

        if trend_up and bull_gap is not None:
            gap_low, gap_high, disp_score = bull_gap
            retested = float(low.iloc[-1]) <= gap_high + self.retest_buffer_atr * atr_now
            reclaimed = px > gap_low and px > float(open_.iloc[-1])
            if retested and reclaimed:
                sl = min(gap_low - 0.12 * atr_now, px - self.min_sl_atr * atr_now)
                risk = px - sl
                if risk > 0:
                    tp = px + self.rr_target * risk
                    conf = self._confidence(disp_score, atr_now, px, volume, vol_ma)
                    return [
                        Signal(
                            symbol=symbol,
                            direction="BUY",
                            confidence=conf,
                            entry_price=round(px, 2),
                            take_profit=round(tp, 2),
                            stop_loss=round(sl, 2),
                            reason="ICT bullish FVG rebalance with displacement confirmation",
                        )
                    ]

        if trend_down and bear_gap is not None:
            gap_low, gap_high, disp_score = bear_gap
            retested = float(high.iloc[-1]) >= gap_low - self.retest_buffer_atr * atr_now
            reclaimed = px < gap_high and px < float(open_.iloc[-1])
            if retested and reclaimed:
                sl = max(gap_high + 0.12 * atr_now, px + self.min_sl_atr * atr_now)
                risk = sl - px
                if risk > 0:
                    tp = px - self.rr_target * risk
                    conf = self._confidence(disp_score, atr_now, px, volume, vol_ma)
                    return [
                        Signal(
                            symbol=symbol,
                            direction="SELL",
                            confidence=conf,
                            entry_price=round(px, 2),
                            take_profit=round(tp, 2),
                            stop_loss=round(sl, 2),
                            reason="ICT bearish FVG rebalance with displacement confirmation",
                        )
                    ]

        return []

    def _latest_fvg(
        self,
        open_: pd.Series,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        volume: pd.Series,
        atr: pd.Series,
        vol_ma: pd.Series,
        direction: str,
    ) -> Optional[Tuple[float, float, float]]:
        start = max(2, len(close) - self.fvg_lookback)
        for i in range(len(close) - 1, start - 1, -1):
            mid = i - 1
            if mid <= 0:
                continue

            displacement = abs(float(close.iloc[mid] - open_.iloc[mid]))
            atr_mid = float(atr.iloc[mid]) if float(atr.iloc[mid]) > 0 else 1e-9
            vol_ratio = float(volume.iloc[mid]) / (float(vol_ma.iloc[mid]) + 1e-12)

            has_displacement = displacement >= self.displacement_atr_mult * atr_mid
            has_volume = vol_ratio >= self.vol_spike_mult
            if not has_displacement or not has_volume:
                continue

            if direction == "bull":
                # Three-candle bullish FVG: candle 3 low above candle 1 high.
                if float(low.iloc[i]) > float(high.iloc[i - 2]):
                    gap_low = float(high.iloc[i - 2])
                    gap_high = float(low.iloc[i])
                    disp_score = displacement / (atr_mid + 1e-12)
                    return gap_low, gap_high, disp_score
            else:
                # Three-candle bearish FVG: candle 3 high below candle 1 low.
                if float(high.iloc[i]) < float(low.iloc[i - 2]):
                    gap_low = float(high.iloc[i])
                    gap_high = float(low.iloc[i - 2])
                    disp_score = displacement / (atr_mid + 1e-12)
                    return gap_low, gap_high, disp_score
        return None

    @staticmethod
    def _confidence(disp_score: float, atr_now: float, px: float, volume: pd.Series, vol_ma: pd.Series) -> float:
        vol_ratio_now = float(volume.iloc[-1]) / (float(vol_ma.iloc[-1]) + 1e-12)
        volatility_term = min(0.07, max(0.0, atr_now / (px + 1e-12) * 20))
        displacement_term = min(0.2, max(0.0, (disp_score - 0.8) * 0.12))
        volume_term = min(0.1, max(0.0, (vol_ratio_now - 1.0) * 0.08))
        conf = 0.56 + displacement_term + volume_term + volatility_term
        return round(min(0.95, conf), 3)

    @staticmethod
    def _atr(data: pd.DataFrame, period: int) -> pd.Series:
        high = data["high"]
        low = data["low"]
        close = data["close"]
        tr = pd.concat([(high - low), (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(34)
    n = 420
    ret = np.random.normal(0.0003, 0.021, n)
    px = 18000 * np.exp(np.cumsum(ret))
    df = pd.DataFrame(
        {
            "open": px * (1 + np.random.normal(0, 0.001, n)),
            "high": px * (1 + np.abs(np.random.normal(0, 0.011, n))),
            "low": px * (1 - np.abs(np.random.normal(0, 0.011, n))),
            "close": px,
            "volume": np.random.lognormal(7, 0.55, n),
        }
    )
    s = CryptoICTFVGRebalanceGoldenStrategy()
    print(len(s.generate_signals(df)))
