from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class RCLongStrategy:
    """RC_LONG: Recovery Continuation.

    Idea: after a local dump, require recovery above EMA support and continuation
    through prior bar highs.

    Signal requirements:
    - Recovery from local `lookback` low must be >= 3%.
    - Current close must break above prior bar high.
    - EMA21 support/trend condition must hold (price above EMA21, EMA21 rising).
    - RSI(14) must stay in [50, 78] to avoid weak/noisy and late-overbought entries.
    - Volume must exceed `volume_mult` * rolling `volume_window` average.

    TP/SL:
    - TP = entry + ATR(14) * `tp_atr_mult`
    - SL = entry - ATR(14) * `sl_atr_mult`
    """

    def __init__(self, params: Optional[Dict] = None):
        p = params or {}
        self.lookback = int(p.get("lookback", 30))
        self.volume_window = int(p.get("volume_window", 20))
        self.volume_mult = float(p.get("volume_mult", 1.05))
        self.tp_atr_mult = float(p.get("tp_atr_mult", 2.6))
        self.sl_atr_mult = float(p.get("sl_atr_mult", 1.4))
        # Confidence model tuning constants.
        self.base_conf = float(p.get("base_conf", 0.55))
        self.recovery_conf_mult = float(p.get("recovery_conf_mult", 1.7))
        self.volume_conf_mult = float(p.get("volume_conf_mult", 0.15))
        self.max_conf = float(p.get("max_conf", 0.90))
        self.min_conf = float(p.get("min_conf", 0.55))

    @staticmethod
    def _col(df: pd.DataFrame, *names: str) -> pd.Series:
        for n in names:
            if n in df.columns:
                return df[n].astype(float)
        raise KeyError(f"Missing required columns: {names}")

    @staticmethod
    def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        return tr.rolling(period, min_periods=1).mean()

    @staticmethod
    def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
        rs = gain / loss.replace(0, 1e-10)
        return 100 - 100 / (1 + rs)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = max(self.lookback + 4, self.volume_window + 4, 60)
        if not isinstance(data, pd.DataFrame) or len(data) < min_bars:
            return []

        close = self._col(data, "close", "Close")
        high = self._col(data, "high", "High")
        low = self._col(data, "low", "Low")
        volume = self._col(data, "volume", "Volume")

        ema21 = close.ewm(span=21, adjust=False).mean()
        atr = self._atr(high, low, close)
        rsi = self._rsi(close)
        vol_ma = volume.rolling(self.volume_window).mean()

        i = len(close) - 1
        current_price = float(close.iloc[i])
        current_atr = float(atr.iloc[i])
        if current_atr <= 0:
            return []

        local_low = float(low.iloc[max(0, i - self.lookback) : i].min())
        recovery_pct = (current_price / max(local_low, 1e-9)) - 1.0
        continuation_ok = current_price > float(high.iloc[i - 1])
        ema_support_ok = current_price > float(ema21.iloc[i]) and float(ema21.iloc[i]) >= float(ema21.iloc[i - 1])
        rsi_ok = 50 <= float(rsi.iloc[i]) <= 78
        vol_ratio = float(volume.iloc[i]) / max(float(vol_ma.iloc[i]), 1e-9)
        volume_ok = vol_ratio >= self.volume_mult

        if not (recovery_pct >= 0.03 and continuation_ok and ema_support_ok and rsi_ok and volume_ok):
            return []

        tp = current_price + current_atr * self.tp_atr_mult
        sl = current_price - current_atr * self.sl_atr_mult
        confidence = min(
            self.base_conf + recovery_pct * self.recovery_conf_mult + (vol_ratio - 1.0) * self.volume_conf_mult,
            self.max_conf,
        )

        return [
            Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(max(confidence, self.min_conf), 3),
                entry_price=round(current_price, 8),
                take_profit=round(tp, 8),
                stop_loss=round(sl, 8),
                reason=(
                    f"RC_LONG recovery {recovery_pct*100:.2f}% from local low {local_low:.4f}, "
                    f"continuation above prior high, vol={vol_ratio:.2f}x"
                ),
            )
        ]
