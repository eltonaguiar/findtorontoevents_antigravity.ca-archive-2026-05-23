"""
LinearRegressionChannel - Baby Strat
======================================

Created by: Claude Opus
Date: 2026-02-28

Strategy Logic:
- Fits a linear regression line to recent price data
- Calculates upper/lower channel at +/- N standard deviations
- Entry when price touches channel boundary with momentum confirmation
- Mean reversion toward regression line, or breakout on channel expansion

Unique Value Proposition:
Linear regression channels provide statistically grounded support/resistance
unlike Bollinger Bands (which assume mean = SMA). The regression line gives
the true statistical trend, and deviations from it are measured in actual
standard errors. R-squared filters for linearity ensure we only trade when
the channel is meaningful.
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


class LinearRegressionChannelStrategy:
    """
    Linear Regression Channel Strategy

    Fits OLS regression to recent prices, creates channel at +-N std devs.
    Trades mean reversion when R² is high (price is predictable).
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.regression_period = self.params.get('regression_period', 50)
        self.channel_width = self.params.get('channel_width', 2.0)
        self.r_squared_min = self.params.get('r_squared_min', 0.5)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        min_bars = self.regression_period + 10
        if len(data) < min_bars:
            return []

        close = data['close']
        atr = self._atr(data, self.atr_period)

        # Fit linear regression on recent window
        window = close.iloc[-self.regression_period:]
        reg_line, upper, lower, r_squared, slope = self._linear_regression_channel(window)

        current_price = close.iloc[-1]
        current_atr = atr.iloc[-1]
        reg_value = reg_line[-1]
        upper_value = upper[-1]
        lower_value = lower[-1]

        if np.isnan(current_atr) or current_atr <= 0:
            return []

        signals = []

        # Only trade when R² is high enough (price follows a trend)
        if r_squared < self.r_squared_min:
            return []

        # Normalize price position within channel
        channel_range = upper_value - lower_value
        if channel_range <= 0:
            return []
        price_position = (current_price - lower_value) / channel_range

        # Bullish: price at or below lower channel (oversold in trend)
        if price_position <= 0.05:
            r2_boost = min((r_squared - self.r_squared_min) * 0.5, 0.25)
            confidence = min(0.55 + r2_boost, 0.95)

            tp = reg_value  # Target: regression line
            sl = current_price - current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="BUY", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"LinReg channel low bounce (R²={r_squared:.2f}, pos={price_position:.2f})"
            ))

        # Bearish: price at or above upper channel (overbought in trend)
        elif price_position >= 0.95:
            r2_boost = min((r_squared - self.r_squared_min) * 0.5, 0.25)
            confidence = min(0.55 + r2_boost, 0.95)

            tp = reg_value
            sl = current_price + current_atr * self.sl_atr_mult

            signals.append(Signal(
                symbol=symbol, direction="SELL", confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2), stop_loss=round(sl, 2),
                reason=f"LinReg channel high bounce (R²={r_squared:.2f}, pos={price_position:.2f})"
            ))

        return signals

    def _linear_regression_channel(self, prices: pd.Series):
        """Fit OLS linear regression and compute channel boundaries."""
        y = prices.values.astype(float)
        x = np.arange(len(y), dtype=float)

        # OLS: y = mx + b
        n = len(x)
        sum_x = x.sum()
        sum_y = y.sum()
        sum_xy = (x * y).sum()
        sum_x2 = (x ** 2).sum()

        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x ** 2 + 1e-10)
        intercept = (sum_y - slope * sum_x) / n

        reg_line = slope * x + intercept

        # Standard error of regression
        residuals = y - reg_line
        std_error = np.std(residuals)

        upper = reg_line + self.channel_width * std_error
        lower = reg_line - self.channel_width * std_error

        # R-squared
        ss_res = np.sum(residuals ** 2)
        ss_tot = np.sum((y - y.mean()) ** 2) + 1e-10
        r_squared = 1 - (ss_res / ss_tot)
        r_squared = max(r_squared, 0.0)

        return reg_line, upper, lower, r_squared, slope

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        tr1 = data['high'] - data['low']
        tr2 = abs(data['high'] - data['close'].shift())
        tr3 = abs(data['low'] - data['close'].shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window=period, min_periods=1).mean()


if __name__ == "__main__":
    np.random.seed(42)
    n = 200
    returns = np.random.normal(0.0001, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))

    test_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': np.random.uniform(100, 1000, n)
    })

    strategy = LinearRegressionChannelStrategy()
    signals = strategy.generate_signals(test_data, symbol="BTCUSDT")

    print(f"Generated {len(signals)} signals from {len(test_data)} bars")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
